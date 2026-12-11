# component_patch_aetheric_frame_services

## Metadata
- Patch ID: spell_cleanup_route_2026_11_30
- Component: AethericFrame Services, with Aether's forwarder `_remove_spells_from_aether`
- Status: implemented at 0.2.8318; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0
- Created: 2026-11-30T11:40:00Z
- Updated: 2026-11-30T17:20:00Z

## Component Purpose and Boundary
- Current boundary: `unregister_conduit_spells(conduit_id, spell_set)` removes the given indexes and drops the root's
  entry and its link to the Book's `_spell_ids` when the root's set empties - a root-lifetime effect on an
  index-level call.
- Target boundary: `unregister_conduit_spells(conduit_id)` is the root-lifetime verb: it drops the root's entry and
  link, whatever the frame holds; `register_spell_index` / `unregister_spell_index` change one index and never touch
  the link.

## Before/After Behavior Summary
- Before: emptying a root's set through the conduit-wide verb drops the link; the frame's id reads (`has_spell`,
  `spells_in_index` and their `_unless_cleaned` forms) then miss every id the Book binds later.
- After: the link lives from conjure to the root's teardown; the frame keeps no entry for a torn-down root.

## Interface Deltas
- Inputs: `unregister_conduit_spells(conduit_id)`; `Aether._remove_spells_from_aether(conduit_id,
  aetheric_frame_name="default")`.
- Outputs: none.
- Error semantics: unchanged (no-op for an unknown root; the frame's cleaned check first).

## State and Lifecycle Deltas
- Owned state changes: none.
- Lifecycle/cleanup changes: a root's entry ends only with the root.

## Failure Mode Deltas
- New failure mode: none.
- Removed failure mode: the dropped link (C1); a torn-down root's empty set and link left in the frame.
- Changed failure mode: none.

## Dependency and Ordering Constraints
1. The only caller is the root's teardown, through `Spellbook._unregister_conduit_spells_from_aether`.

## Validation Expectations
- An emptied Book's later ids stay visible; a torn-down root leaves no entry.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the verbs above, implemented with their tests.
- Remaining risks: none known.
- What remains: nothing in this patch; the gates a root's teardown leaves registered wait on #209.
- Next entrypoint: none (completed).
