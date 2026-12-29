<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Crystallizer (the public calls)

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of
older versions hold only what changed, and load as before, with those before them in their line."

## Purpose and boundary
Unchanged: the thin facade over the three subsystems.

## Before and after
- "`flush_checkpoint(id|None=all)` / `reload_cached_checkpoint` (insert-if-absent, no retention on reload) /
  `list_cached_checkpoint_ids` remain the byte-compatible facade lane"
  after: same calls; `flush_checkpoint()` takes only what isn't there yet.
- "The ticker is ACTIVITY-DRIVEN": stays. Each automatic checkpoint now holds the whole world.

## Interface
- `describe_checkpoint` loses `sequence_range` and `journal_entry_count`. The release note names it.

No change: state and lifecycle, failure modes, order. Validation: through the facade. Unknowns: none of its own.
