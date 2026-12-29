"""
Custody strategy for site-package (installed distribution) modules.

Site-package classification is path-driven: configured site roots first,
then the historical `site-packages` / `dist-packages` path-text fallback.
Source is still read for fact analysis (the walk descends through installed
packages), but this class makes NO fingerprint custody claim (S1 law).
Distribution name/version provenance - formerly "the future env-layer
decision" (gap map section 1.3 / 3) - landed 2026-07-11 as the
harvest_provenance verb (finishing slice 1): identity capture, never
retention. Since 0.2.8365 the answer is the one of `InstalledPackages`, which
the spell_id counts, too (GitHub #523).

Lane: EPIC-2026-07-09-crystallizer-subsystem-decomposition, story S1.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, ClassVar

from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.crystallizer.crystal_analysis.custody.source_custody_strategy import (
    SourceCustodyStrategy,
)
from melder.crystallizer.crystal_analysis.module_answer_cache import SiteRootSignature


class SitePackageCustodyStrategy(SourceCustodyStrategy):
    """
    Authority-class custody for installed site-package modules.

    Purpose:
        Claim modules whose backing files live under the interpreter's
        site-package roots (or match the historical path-text fallback)
        and expose their source for fact analysis without asserting any
        custody fingerprint over third-party code.

    Contract:
        - Path-driven; pathless modules never match.
        - The site-root tuple is fixed at construction.
        - `fingerprint` returns None (no custody claim in S1).

    Lifecycle / Cleanup:
        Owns the site-root tuple; cleanup deletes it (del posture). Borrows the
        Aether's `InstalledPackages` for one analysis, and only lets go of it.
        One that it had to make for itself is its own, and cleanup ends it.

    Registration:
        MELDER KERNEL - guarded. A per-analysis strategy in the analyzer's custody
        set; never user-constructed or bound.

    Subsystem Context:
        The site-package member of the `crystal_analysis` custody family (see
        `SourceCustodyStrategy`). Path-driven: it claims modules under the
        interpreter's site-package roots (or the historical site-/dist-packages
        path-text fallback), reads their source so the walk descends through
        installed packages, but makes NO fingerprint custody claim over
        third-party code. Its `harvest_provenance` verb names the package that a
        module comes from, with its version. The answer is the one of
        `InstalledPackages`, which the spell_id counts, too.

    System Context:
        Third-party code sits at a different trust boundary than a user's own
        source, and this strategy encodes that: the crystallizer does not
        fingerprint-and-retain installed packages (it does not own them), but it
        DOES record their distribution identity so a restored world can diff its
        environment against the sealed one - the env-layer sibling of source
        drift. Descending through site packages for fact analysis while declining
        custody is the deliberate line between "understand what this world
        imports" and "claim responsibility for code Melder did not author."

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Authority-class custody for installed site-package modules. Melder
        kernel machinery: read it to understand the runtime, do not drive it directly.
    """


    __slots__ = ("_site_package_root_paths", "_installed_packages", "_owns_installed_packages")

    def __init__(
            self,
            site_package_root_paths: Tuple[Path, ...],
            installed_packages: Optional[InstalledPackages] = None,
    ) -> None:
        """
        Initialize the strategy with the resolved site-package roots.

        Contract:
            Borrows `installed_packages` when it's given, and never ends it.
            Without it, the strategy makes one of its own, and ends it.

        Args:
            site_package_root_paths:
                Resolved interpreter site-package roots. An empty tuple is
                legal; the path-text fallback still applies.
            installed_packages:
                The Aether's, for an analysis that a save runs. None for a
                strategy that stands alone.

        Returns:
            None.
        """
        super().__init__()
        self._site_package_root_paths: Tuple[Path, ...] = tuple(
            site_package_root_paths
        )
        self._owns_installed_packages: bool = installed_packages is None
        self._installed_packages: InstalledPackages = (
            InstalledPackages() if installed_packages is None else installed_packages
        )

    def cleanup(self) -> None:
        """
        Idempotently release the owned site roots and the `InstalledPackages`.

        Contract:
            Ends the `InstalledPackages` only when the strategy made it for
            itself. A borrowed one goes on serving the Aether.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        if self._owns_installed_packages:
            self._installed_packages.cleanup()
        del self._installed_packages
        del self._owns_installed_packages
        del self._site_package_root_paths

    @property
    def kind(self) -> str:
        """
        Return the site-package authority-class name.

        Returns:
            str: `site_package`.
        """
        return "site_package"

    @property
    def descends(self) -> bool:
        """
        Site-package modules participate fully in the dependency walk.

        Returns:
            bool: True.
        """
        return True

    def matches(
            self,
            *,
            module_name: str,
            module_obj: Optional[Any],
            module_path: Optional[Path],
    ) -> bool:
        """
        Claim modules under site roots or the historical path-text fallback.

        Args:
            module_name:
                Canonical module name (unused; classification is path-driven).
            module_obj:
                Live module object (unused).
            module_path:
                Physical module path when available.

        Returns:
            bool:
                True when the resolved path is relative to any site root,
                or its text contains `site-packages` / `dist-packages`.
        """
        if module_path is None:
            return False
        resolved_path = self._normalize_path(module_path)
        if any(
                resolved_path.is_relative_to(root_path)
                for root_path in self._site_package_root_paths
        ):
            return True
        resolved_text = str(resolved_path)
        return "site-packages" in resolved_text or "dist-packages" in resolved_text

    def resolve_source(
            self,
            *,
            module_name: str,
            module_obj: Optional[Any],
            module_path: Optional[Path],
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Read `.py`/`.pyi` source text from the module's backing file.

        Args:
            module_name:
                Canonical module name whose source is requested.
            module_obj:
                Live module object (unused; disk is authoritative here).
            module_path:
                Physical module path when available.

        Returns:
            Tuple[Optional[str], Optional[str]]:
                `(source_text, error_text)` per the custody contract.
        """
        return self._read_source_like_file(module_name, module_path)

    @property
    def claims_sha256_source_fingerprint(self) -> bool:
        """
        Mirror of `fingerprint()`: site packages make no claim (S1 law).

        Returns:
            bool: False.
        """
        return False

    def fingerprint(self, source_text: str) -> Optional[str]:
        """
        Make no custody fingerprint claim over third-party code (S1 law).

        Args:
            source_text:
                Ignored.

        Returns:
            Optional[str]: None always.
        """
        return None

    def harvest_provenance(
            self,
            *,
            module_name: str,
            module_path: Optional[Path],
    ) -> Optional[Dict[str, object]]:
        """
        Name the installed package that one module comes from.

        Purpose:
            Distribution provenance (finishing slice 1, 2026-07-11):
            a restored world can say WHICH dependency versions the
            sealed world was built against. This retires the "future
            env-layer decision" note in the module docstring - the
            provenance lane is this verb.

        Contract:
            - Identity capture only, never retention: this is a
              SEPARATE verb from harvest_payload, whose seam stays
              retention-only by law.
            - The answer is the one of `InstalledPackages.package_of`:
              the package whose files hold the module, in the version
              of the load that is running, or in the installed one when
              the module isn't loaded. The spell_id of a class
              counts the same one (GitHub #523). Until 0.2.8364 the
              first package under the module's first name was taken,
              so a class of `google.cloud.storage` named
              `google-api-core`.
            - `all_distributions` has that one name. Until 0.2.8364 it
              listed every package under the first name.
            - Honest None when no package has the module (vendored
              trees, path-hacked imports), or when the files that
              describe the package can't be read: a record must never
              break the bind that makes it.
            - Every call returns a new dict.

        Args:
            module_name:
                Canonical module name being walked.
            module_path:
                Physical module path. It says where a module lies that
                isn't loaded (GitHub #537). For a loaded one,
                `InstalledPackages` takes the file that it was loaded
                from.

        Returns:
            Optional[Dict[str, object]]:
                {"distribution_name": str, "distribution_version": str,
                "all_distributions": List[str], "top_level": str} or
                None when unresolvable.

        Raises:
            RuntimeError: If the strategy has been cleaned, or the Aether
                that it borrows the `InstalledPackages` from.
        """
        self.check_cleaned()
        try:
            package, _, version = self._installed_packages.package_of(module_name, module_path).partition("==")
        except (OSError, ValueError):
            # The package's own files: one that can't be opened, or whose bytes aren't text.
            return None
        if package == "?":
            return None
        return {
            "distribution_name": package,
            "distribution_version": version,
            "all_distributions": [package],
            "top_level": module_name.partition(".")[0],
        }

    def site_root_signature(self) -> SiteRootSignature:
        """
        Return the state of this strategy's site roots that installed metadata depends on.

        Contract:
            One (path text, directory mtime_ns) pair per site root, in order;
            a root that cannot be stat'ed records -1. Adding, replacing or
            removing a distribution in a site root changes its directory's
            modification time, so the signature names one state of what is
            installed there. `CrystalAnalyzer` keeps it with a reused world that
            carries provenance, so that world is walked again when a site root
            changes (#331).

        Raises:
            RuntimeError: If the strategy has been cleaned.

        Returns:
            SiteRootSignature: The signature `ModuleAnswerCache` keeps
            with a world that names an installed package.
        """
        self.check_cleaned()
        signature: List[Tuple[str, int]] = []
        for root_path in self._site_package_root_paths:
            try:
                modified_ns = root_path.stat().st_mtime_ns
            except OSError:
                modified_ns = -1
            signature.append((str(root_path), modified_ns))
        return tuple(signature)
