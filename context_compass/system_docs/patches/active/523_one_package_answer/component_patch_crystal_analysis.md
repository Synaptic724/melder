<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Crystallizer analysis, the record asks InstalledPackages

- **From:** commit 9b0a37832 (Melder 0.2.8364). Not built.
- **Built from:** the plan in part 2 of #523, approved by the owner on 2026-12-29.

## Purpose and boundary
Only one place knows which package holds a module: the Aether's `InstalledPackages`.

## Behavior (`src_components.md`)
- new: the Crystallizer borrows `InstalledPackages` from the Aether and hands it down - `create_spell_crystal`,
  `SpellCrystal`, `CrystalAnalyzer`, `SitePackageCustodyStrategy`. `harvest_provenance` asks `package_of()`, no longer
  `importlib.metadata`, so the record names the package that the spell_id counts.
- "and site-package provenance while the site roots' directories keep their modification times" (`ModuleAnswerCache`)
  after: goes, with the map of all distributions; `InstalledPackages` keeps its answers itself.

## Interface and failure modes
The record keeps its four fields; when no package has the module, nothing is recorded. `all_distributions` has one
name, the right one, where it listed every package of the first name; a name can be spelled as the import is. An older
checkpoint loads as before and keeps what it says.

## State, lifecycle, ordering
The Aether owns `InstalledPackages` (D64). The analyzer and the strategy borrow it for one save and let go of it at
their cleanup; `SpellCrystal` doesn't keep it. A strategy built without one makes its own and ends it.

## Same line elsewhere
The source graph: the custody strategy, the analyzer, `ModuleAnswerCache` and the edges to `InstalledPackages`.

## Validation
Two packages with one first name, alone and through a Spellbook; the same after an upgrade; an own and a borrowed one
at cleanup. One test of the old look-up goes.

## Unknowns
1. A record made later than the bind, after an upgrade and a reload, names the new version while the bound spell has
   the old one's id. Left out on purpose by the plan.
