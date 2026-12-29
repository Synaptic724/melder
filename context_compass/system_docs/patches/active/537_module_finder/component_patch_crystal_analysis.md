<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Crystallizer analysis, finding a module without loading it

- **From:** commit 3dfeac782 (Melder 0.2.8365). Not built.
- **Built from:** the plan in part 2 of #537, approved by the owner on 2026-12-29.

Allowed by the signed sentence: "Neither a bind nor the check before a load loads a module that the program hasn't
loaded."

## Purpose and boundary
A new component, `ModuleFinder` (`crystal_analysis/module_finder.py`): it finds a module as Python's import would, folder
by folder, and loads nothing. It keeps no state.

## Behavior (`src_components.md`, "Subsystem Decomposition" and the analyzer's sections)
- `FromImportStatementStrategy.visit_node`, `CrystalAnalyzer._replay_memoized_module_facts`,
  `CrystalAnalyzer._resolve_module_path_uncached` and `HydrationStrategy.analyze` ask `ModuleFinder`, no longer
  `importlib.util.find_spec`, which loads the parent of a dotted name.
- `CrystalAnalyzer._derive_current_package` gets the module's path: a package that isn't loaded counts as its own
  package for relative imports.
- `InstalledPackages.package_of(module, file=None)`: `SitePackageCustodyStrategy.harvest_provenance` hands over the file
  of a module that isn't loaded; the spell_id doesn't.
- The member probes and the passages about modules that aren't imported: a lookup loads nothing.

## Interface and failure modes
A bind no longer runs a module that the program hasn't loaded - it could run a script that exits, or wait on a module
that another thread is loading. A module that does something when it is loaded, such as signing itself in, has to be
imported by the program. A module that only comes into being when another is loaded, such as `six.moves`, is recorded
as "unknown" until then.

## State, lifecycle, ordering
The record of an unloaded module is the same as today's of a loaded one; what was found from its file counts until the
module is loaded, then it is looked up again. Old checkpoints load as before; spell_ids don't change.

## Same line elsewhere
The source graph: the new node, the four askers and `InstalledPackages`.

## Validation
Each row of the plan's table as a test that fails first; the record against that of a program that loaded everything;
`ModuleFinder` against Python's own search.

## Unknowns
1. A load that builds modules from kept source texts still runs all of them (`user_world_rebuild.py`, by reading), as
   today. Written down as a known limit.
