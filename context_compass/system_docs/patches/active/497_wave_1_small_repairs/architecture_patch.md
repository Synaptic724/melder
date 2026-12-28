<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Why: seven small faults in one landing: #475, #490 (the transfer), #493 (loggers), #472, #489 (binding), #491
(managed pools), #420 (the static viewer). Decided: the owner, in the plan.
Also considered: closing every transfer incident at the next passed check (no new code, hides what is missing).

## Before and after (`src_architecture.md`)

- "so a Book with an open incident has its flag up, with one exception: an `impacted_by_dependency` incident whose own
  reasons close before its root resolves stays open with its Book's flag down"
  after:  two exceptions. The second: an `ownership_transfer_failed` incident of an incomplete undo stays open until
          the spell leaves its Book, also with the flag down.
- Transfer Spell Ownership: "then the post-open check settles them when the lineage has no open reason left in that
  Book."
  after:  true for both kinds after a complete undo. After an incomplete one, a passed check and the post-open check
          leave `ownership_transfer_failed` open.
- "Rift teardown": "except the static room's `StaticFrameViewer.clone` and `list_spell_source_ids_for_frame`: run,
  GitHub #417"
  after:  the exception goes. Every viewer method is a door.
- **Stays:** the meld path, every lock order, what a transfer that works does, and the error that a failed one raises.

No change: boundaries, ways in, outside parts. Tests documents: no statement becomes untrue.

Components: `component_patch_ownership_transfer.md`, `_devops_control_plane.md`, `_conduit_ward.md`,
`_spellbook.md`, `_binding_pipeline.md`, `_managed_spell_pools.md`, `_ar_runtime_surface.md`.
