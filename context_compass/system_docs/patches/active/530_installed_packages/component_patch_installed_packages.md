<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: what a saved class names, and a package that cannot be read

- **From:** commit 2ede95da9 (Melder 0.2.8366). Not built.
- **Built from:** the plan in part 2 of #530 (with #538), approved by the owner on 2026-12-29.

Allowed by the signed sentences: "A saved class names each installed package that its modules import, with its
version." and "An installed package that can't be read stops no bind. A warning names it, and a class from it counts
with an unknown version."

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, "Installed third-party code" and "Subsystem Decomposition")
- `CrystalAnalyzer._follow_import_edges`: new, for each leaf of the kind `site_package` the record gets the package and
  its version (`distribution_provenance`); today only a walked node gets it (#530).
- "the one with the import's own name first, then the others in alphabetical order; (...) else the first distribution in
  sorted order that `packages_distributions()` maps it to"
  after: `InstalledPackages` searches the installed packages itself, not through `packages_distributions()`. What it
  can't read is left out, with one warning that names the package's folder and the error, written after the look-up and
  not under its lock (#538).
- new: a module of Python's standard library answers `?==?` at once, without a search; a class from a package that can't
  be read counts with `?==?`.

## Interface and failure modes
A bind no longer fails on a broken package. New: the warning, into the log that the program has given to Melder. A
class from the broken package gets another spell_id once it is installed again. Old checkpoints load as before.

## State, lifecycle, ordering
No new owner. The warning is written outside `InstalledPackages`' lock.

## Same line elsewhere
The docstrings the plan names; the source graph: `CrystalAnalyzer`, `InstalledPackages`.

## Validation
Each case of the plan's table as a test that fails first, one per kind of damage; Melder's search against Python's.

## Unknowns
1. Known limits of the plan, to be written down: what the packages need themselves is not recorded; versions are not
   compared at a load; after an upgrade, a later record of a module that isn't loaded can name the earlier version; a
   compiled module of one's own is recorded with its place only.
