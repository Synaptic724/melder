<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Aether Singleton (Global Runtime)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

## Behavior and interface
- new: the Aether owns one `StorageFolders`; its Crystallizer and its Spellbooks use that one.
- new: `AetherConfiguration.with_melder_home(path)` and its builder; `Aether().storage_folders`.
- must hold: while a world exists, another path MUST be refused, as for the setting on spell ids. A checkpoint doesn't
  record the path, and a load doesn't change it.

## State, lifecycle and cleanup
- The Aether ends its `StorageFolders` with itself.

No change: the meld path, the failure modes of the load and the singleton. Order: after `StorageFolders`.
Validation: a path set before the first world is used by both Crystallizer and Spellbook; a second path is refused.
Open: none.
