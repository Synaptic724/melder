
import sys
from pathlib import PureWindowsPath
from types import ModuleType
from typing import Dict, List, Optional

from melder.crystallizer.crystal_analysis.crystal_analyzer import (
    CrystalAnalyzer,
)
from melder.crystallizer.crystal_analysis.module_finder import ModuleFinder
from melder.crystallizer.crystal_analysis.preflight.persistence_analysis_strategy import (
    PersistenceAnalysisStrategy,
)


class HydrationStrategy(PersistenceAnalysisStrategy):
    """
    Detect custody that cannot rebuild its bind target.

    Purpose:
        The bootloader's hardest failures are hydration failures. This
        pass pre-flights every custody payload: replay-required target
        kinds, synthetic roots sealed BEFORE the M3 source capture,
        unresolvable importable roots, classes from the file of another
        program, and custody whose owning book is absent from the bundle.

    Contract:
        - "blocker": the anchor will NOT rebuild (missing book, pre-M3
          synthetic root, unfindable module, a class that the started file
          doesn't have), or another program has saved it.
        - "warning": the restore completes but this custody shortfalls
          (replay_required target kinds).
        - Whether a module is there, `ModuleFinder` says, and it loads
          nothing. Until 0.2.8365, Python's `find_spec` was asked, which
          ran the package of each module, also when the load was refused
          after that (GitHub #537).
        - A class from the file that was started (`__main__`) isn't looked
          up that way, because Python can't (0.2.8362, GitHub #515). It
          rebuilds when a program with that file name runs, and has the
          class. Where one of the two has no file, such as a notebook, the
          class alone counts. A worker process counts as the program that
          started it: there, `__main__` is the started file, too. Retained
          source text doesn't help here, because `__main__` is always
          loaded.

    Threading:
        Stateless - no instance state and no locks. It reads the process's
        `__main__` module, and never changes it. One analyzer pass
        calls `analyze` once and the strategy retains nothing between
        calls, so a single instance is safe to reuse across bundles.

    Registration:
        MELDER KERNEL - guarded. Preflight strategies are constructed by
        `PersistenceAnalyzer`, never bound as spells.

    Subsystem Context:
        The heaviest of the eleven DEFAULT preflight rows and the only one
        that emits blockers for the CUSTODY family. It reads the
        `SpellCrystal` payload - `rebindability`, `root_module_kind`,
        `synthetic_module_sources`, `user_module_sources` - which the
        crystal derives at bind from the shared `crystal_analysis`
        service. It divides labour with the two integrity rows cleanly:
        this pass asks "can the anchor rebuild AT ALL", while
        `SyntheticSourceIntegrityStrategy` and
        `UserSourceIntegrityStrategy` ask "is the material we would
        rebuild FROM trustworthy".

    System Context:
        Hydration failures are the bootloader's hardest failures, which
        is why this row is allowed to refuse. At the `RestoreEngine`
        fold->preflight seam a "blocker" verdict raises a teach-grade
        error naming the offending rows BEFORE any replay begins - and
        that ordering matters because the restore is ALL-OR-NOTHING: a
        failure mid-replay tears down every unit built so far in reverse
        order. Refusing early is therefore strictly cheaper than
        discovering an unimportable root halfway through.
        The probe never imports, honouring the rule that a
        probe must not cause the effect it is checking for.
        The S2 downgrade encodes opt-in physical custody: an absent
        module whose source text was RETAINED drops from blocker to
        info, because the engine's rebuild lane can reconstruct it
        through the synthetic-module path with an honest shortfall.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Detect custody that cannot rebuild its bind target. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """


    @property
    def name(self) -> str:
        """
        Return the strategy's stable report name.

        Returns:
            str: "hydration".
        """
        return "hydration"

    def analyze(
            self,
            payload_bundle: Dict[str, Dict[str, Dict[str, object]]],
    ) -> List[Dict[str, object]]:
        """
        Pre-flight every custody payload's rebuild path.

        Args:
            payload_bundle:
                {kind: {key: payload}} bundle under analysis.

        Returns:
            List[Dict[str, object]]: Blocker/warning rows per custody.
        """
        books = dict(payload_bundle.get("spellbook", {}))
        findings: List[Dict[str, object]] = []
        started_file_classes: Dict[str, Dict[str, object]] = {}
        for spell_id, payload in dict(
                payload_bundle.get("spell_crystal", {})
        ).items():
            book_id = str(payload.get("spellbook_id"))
            if book_id not in books:
                findings.append(self._finding(
                    "blocker", spell_id,
                    "owning spellbook {0!r} is not in this bundle; the "
                    "custody cannot bind".format(book_id),
                ))
                continue
            if str(payload.get("rebindability")) != "hydratable":
                findings.append(self._finding(
                    "warning", spell_id,
                    "target kind {0!r} is replay_required; the restore "
                    "will shortfall this custody".format(
                        payload.get("root_target_kind")
                    ),
                ))
                continue
            module_name = str(payload.get("root_module_name"))
            if str(payload.get("root_module_kind")) == "synthetic_module":
                if not dict(payload.get("synthetic_module_sources", {})):
                    findings.append(self._finding(
                        "blocker", spell_id,
                        "synthetic root {0!r} was sealed before the M3 "
                        "source capture; it cannot rebuild".format(
                            module_name
                        ),
                    ))
                continue
            if module_name == "__main__":
                started_file_classes[spell_id] = payload
                continue
            if ModuleFinder.find(module_name) is None:
                # S2 physical custody: retained source text downgrades
                # the absent-module blocker - the engine's rebuild lane
                # reconstructs it through the synthetic module path with
                # an honest shortfall, so the load can proceed.
                if module_name in dict(
                        payload.get("user_module_sources", {})
                ):
                    findings.append(self._finding(
                        "info", spell_id,
                        "root module {0!r} is absent but its source is "
                        "RETAINED (opt-in physical custody); the engine "
                        "rebuilds it through the synthetic lane".format(
                            module_name
                        ),
                    ))
                    continue
                findings.append(self._finding(
                    "blocker", spell_id,
                    "root module {0!r} is not importable in this "
                    "environment; hydration will fail".format(
                        module_name
                    ),
                ))
        findings.extend(self._started_file_findings(started_file_classes))
        return findings

    def _started_file_findings(
            self,
            classes: Dict[str, Dict[str, object]],
    ) -> List[Dict[str, object]]:
        """
        Internal

        Check the classes and functions that were saved from the file of a program.

        Purpose:
            Python calls the file that was started `__main__`, whatever its name is, so that name says nothing about
            the program. The path of the file is in the record of each class. The program is known by the name in it.

        Contract:
            - A blocker for each one that another program has saved. It names both programs.
            - A blocker for each one that the running program doesn't have: it was deleted or renamed, or the program
              loads before it's defined.
            - Imports nothing: `__main__` is loaded in every process.

        Args:
            classes: The recorded payloads whose module is `__main__`, by their key.

        Returns:
            List[Dict[str, object]]: One row for each of them that can't be rebuilt.
        """
        started = sys.modules["__main__"]
        running = self._program_name(CrystalAnalyzer.resolve_module_path("__main__", started))
        findings: List[Dict[str, object]] = []
        for spell_id, payload in classes.items():
            qualname = str(payload.get("root_target_qualname"))
            saved = self._program_name(payload.get("root_module_path"))
            if saved is not None and running is not None and saved != running:
                findings.append(self._finding(
                    "blocker", spell_id,
                    f"{qualname!r} was saved by the program {saved!r}, and the program {running!r} runs now",
                ))
            elif not self._is_there(started, qualname):
                program = "the running program" if running is None else f"the program {running!r}"
                findings.append(self._finding(
                    "blocker", spell_id,
                    f"{program} has no {qualname!r}. Load after its classes are defined, or start under a new profile "
                    "when it's gone for good",
                ))
        return findings

    @staticmethod
    def _program_name(path: object) -> Optional[str]:
        """
        Internal

        Return the name by which a started file is known.

        Contract:
            - `shop` for `shop.py`, in whichever folder it lies.
            - The file of every package that is started with `-m` is called `__main__.py`, so such a package is known by
              the name of its folder.
            - Reads a path of any system, because a record can come from another computer.

        Args:
            path: The path of the file, or None for a program without one, such as a notebook.

        Returns:
            Optional[str]: The name, or None without a file.
        """
        if path is None:
            return None
        file = PureWindowsPath(str(path))
        return file.parent.name if file.stem == "__main__" else file.stem

    @staticmethod
    def _is_there(module: ModuleType, qualname: str) -> bool:
        """
        Internal

        Return whether the load would find this class or function in the module.

        Args:
            module: The module of the started file.
            qualname: The name of the class in it, such as `Outer.Inner`.

        Returns:
            bool: True when it's there. A class that is defined inside a function never is.
        """
        target: object = module
        for part in qualname.split("."):
            # The name is only known from the record, and the module is the user's own.
            target = getattr(target, part, None)
        return target is not None

    def _finding(
            self,
            severity: str,
            spell_id: str,
            detail: str,
    ) -> Dict[str, object]:
        """
        Build one custody finding row.

        Args:
            severity:
                "blocker" or "warning" per the class contract.
            spell_id:
                Custody anchor.
            detail:
                Human-facing explanation with remediation context.

        Returns:
            Dict[str, object]: The finding row.
        """
        return {
            "strategy": self.name,
            "severity": severity,
            "kind": "spell_crystal",
            "key": spell_id,
            "detail": detail,
        }
