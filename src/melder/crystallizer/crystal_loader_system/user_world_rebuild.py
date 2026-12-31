"""
Shared user-world rebuild lane (spell_index_graft 2026-07-12 follow-up).

S2 physical custody taught the RestoreEngine to rebuild ABSENT user
modules from retained text through the SyntheticModule lifecycle. The
graft lane needs the identical behavior against a live host, so the
mechanics live here as one free function with collector callbacks - the
engine keeps its all-or-nothing built-stack semantics, the graft runner
keeps its shortfall rows, and the LAWS stay in exactly one place: the
live file always wins, sys.modules entries are never masked, modules are
registered in the crystal's recorded topological load order (dot-depth
parents-first as the pre-load-order fallback) and run only when something
imports them (GitHub #539), a saved text runs only when it matches its
recorded hash, every kept module files the honest shortfall, and a
network path outside the user source roots is neither contacted nor run.
"""

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Mapping

from melder.crystallizer.crystal_analysis.recorded_path_rule import (
    RecordedPathRule,
)

if TYPE_CHECKING:
    from melder.crystallizer.synthetic_module import SyntheticModule


def rebuild_absent_user_modules(
        spell_id: str,
        crystal: Dict[str, object],
        on_built: Callable[[Any], None],
        on_shortfall: Callable[[str], None],
) -> bool:
    """
    Make ABSENT user modules importable from their retained source text, without running them.

    Purpose:
        The restore half of opt-in physical custody, shared by the
        RestoreEngine (world replays) and the GraftRunner (live-host
        grafts): retained `user_module_sources` payloads are registered as
        SyntheticModules behind Melder's import finder, so the ordinary
        import lane can then resolve the bind target. Importing runs a
        module and what it imports at its top, as in the program; a module
        imported inside a function runs when that function first runs
        (GitHub #539). Until #539 every kept module ran during the load.

    Contract:
        - THE LIVE FILE ALWAYS WINS: a retained module whose recorded
          backing path still exists is NEVER rebuilt from text; modules
          already in sys.modules, or registered already, are skipped.
        - A network path outside the running program's user source roots
          (`RecordedPathRule`) is neither contacted nor rebuilt, and
          `on_shortfall` says so: its text is never run in place of a
          file that wasn't looked at.
        - A text that doesn't match its recorded SHA256 is not registered:
          "kept_source_not_run_hash_mismatch: <module>".
        - Modules are registered in recorded `module_load_order` when the
          crystal carries it (dot-depth fallback otherwise). A parent
          package gets an empty shell only when it is nowhere: not
          imported, not kept and not on disk.
        - Every registered module, shells included, is handed to
          `on_built` (teardown custody is the CALLER'S semantics - the
          engine stacks for all-or-nothing, the graft runner keeps them as
          normal user activity); every kept module files
          "user_module_kept_ready_from_retained_source: <module>".
        - A module that fails when it runs is reported by the import that
          needed it.
        - Returns True only when at least one module was registered now
          (the caller retries its import exactly once); Melder's import
          finder is then installed.
        - Payloads without retention return False untouched.

    Args:
        spell_id:
            Custody identity (rides the SyntheticModule as its
            spell_crystal_id).
        crystal:
            The custody payload (folded or graft-carried).
        on_built:
            Receives each SyntheticModule once it is registered.
        on_shortfall:
            Receives each honest reason string.

    Returns:
        bool: True when a retry of the import lane is warranted.
    """
    from melder.crystallizer.synthetic_module import SyntheticModule

    sources = dict(crystal.get("user_module_sources", {}))
    if not sources:
        return False
    rule = RecordedPathRule.of_this_process()
    kept_any = False
    # load_order residue fix (patch persistence_loop_load_order_r11_2026_07_12):
    # the crystal's topological module_load_order is the true dependency
    # order when present - dot-depth is only the fallback for payloads
    # sealed before the analysis service recorded load order. Names the
    # order does not know still rebuild, appended in dot-depth order.
    recorded_order = [
        str(name)
        for name in crystal.get("module_load_order", [])
        if str(name) in sources
    ]
    unordered_names = sorted(
        (name for name in sources.keys() if name not in set(recorded_order)),
        key=lambda name: (name.count("."), name),
    )
    for module_name in (*recorded_order, *unordered_names):
        if module_name in sys.modules or SyntheticModule.build_registered_spec(module_name) is not None:
            continue
        payload = dict(sources[module_name])
        recorded_path = payload.get("module_path")
        if recorded_path is not None:
            recorded = str(recorded_path)
            if rule.is_network(recorded) and not rule.allows(recorded):
                on_shortfall(
                    "user_module_not_rebuilt: {0} was recorded on a network share outside the user source roots "
                    "({1}), so the share wasn't contacted and its saved copy wasn't run; add it to "
                    "user_source_root_paths to restore it".format(module_name, recorded)
                )
                continue
            if Path(recorded).exists():
                # Live file wins: never mask a real file with retained
                # text - whatever made its import fail stays visible.
                continue
        source_text = str(payload.get("source_text", ""))
        source_sha256 = str(payload.get("source_sha256", ""))
        if not SyntheticModule.source_matches(source_text, source_sha256):
            on_shortfall("kept_source_not_run_hash_mismatch: {0}".format(module_name))
            continue
        try:
            for shell in _missing_parent_shells(module_name, sources, spell_id):
                shell.register_in_import_registry(auto_parent_package_shells=False)
                on_built(shell)
            module = SyntheticModule(
                module_name=module_name,
                spell_crystal_id=spell_id,
                source_text=source_text,
                source_sha256=source_sha256,
                binding_signature="user_source_retained",
                parent_name=(
                    module_name.rsplit(".", 1)[0]
                    if "." in module_name
                    else None
                ),
                is_package=bool(payload.get("is_package", False)),
            )
            module.register_in_import_registry(auto_parent_package_shells=False)
        except Exception as error:
            on_shortfall(
                "user_module_rebuild_failed ({0}): {1}".format(
                    module_name, error
                )
            )
            return False
        on_built(module)
        on_shortfall(
            "user_module_kept_ready_from_retained_source: "
            "{0}".format(module_name)
        )
        kept_any = True
    if kept_any:
        SyntheticModule.install_import_hook()
    return kept_any


def _missing_parent_shells(
        module_name: str,
        sources: Mapping[str, object],
        spell_id: str,
) -> List["SyntheticModule"]:
    """
    Return package shells for the parents of a kept module that are nowhere.

    A parent that is imported, registered, kept in this record or on disk gets none: a shell made for a package that
    exists would hide it from the import finder.

    Args:
        module_name:
            The kept module, such as "shop.parts.widgets".
        sources:
            The record's kept modules by name.
        spell_id:
            Custody identity, which the shells carry.

    Returns:
        List[SyntheticModule]: The shells to register, outermost first.
    """
    from melder.crystallizer.synthetic_module import SyntheticModule

    shells: List["SyntheticModule"] = []
    parts = module_name.split(".")
    for depth in range(1, len(parts)):
        parent = ".".join(parts[:depth])
        if (
                parent not in sys.modules
                and parent not in sources
                and SyntheticModule.build_registered_spec(parent) is None
                and not _package_is_on_disk(parent)
        ):
            shells.append(SyntheticModule.create_package_shell(parent, "{0}::{1}".format(spell_id, parent)))
    return shells


def _package_is_on_disk(name: str) -> bool:
    """
    Say whether a package of this name can be found on this machine, without importing anything.

    Contract:
        The finders answer for the top name; a nested package is a folder under one of the top package's search
        paths. The import system can't describe a nested namespace folder while its parent isn't imported.

    Args:
        name:
            A dotted package name.

    Returns:
        bool: True when the package, or the folder for it, exists.
    """
    parts = name.split(".")
    spec = importlib.util.find_spec(parts[0])
    if spec is None or spec.submodule_search_locations is None:
        return False
    return len(parts) == 1 or any(
        Path(location).joinpath(*parts[1:]).is_dir() for location in spec.submodule_search_locations
    )
