# component_patch_conduit_runtime_and_ward

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Conduit Runtime (Normal and Lesser); ConduitWard and Contracts
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Component Purpose and Boundary
- Current boundary: a lesser's pool return detaches it from its parent's lesser registry
  (`ConduitWard._detach_for_pool`); its hard teardown (`Conduit._cleanup_lesser_conduit` ->
  `ConduitWard.cleanup()`) clears its own children and deletes its parent pointer but never leaves the parent's
  registry.
- Target boundary: the ward's `cleanup()` also takes its conduit out of the parent's registry, so both ways a lesser
  ends detach it (#354). The Conduit facades `bind` and `bind_inactive` pass the five elastic options (#351).

## Before/After Behavior Summary
- Before: after `lesser.permanent_cleanup()` the live parent keeps the cleaned lesser in `_lesser_conduits`;
  `Aether.get_conduit_by_id(lesser_id)` returns it (`_cleaned` True), contrary to its contract, in automatic and
  dynamic frames; repeated hard retirements accumulate dead shells until the parent ends. Measured on 0.2.8318
  with the GIL off (scratch probe on #354).
- After: the lookup raises its not-found ValueError; siblings and the parent are unaffected; the parent's
  teardown, its pool return and `Conduit.cleanup_lesser_conduits()` still clean every child.

## Interface Deltas
- Inputs: `Conduit.bind` / `bind_inactive` gain five keyword-only options (None by default), passed to the Book.
- Outputs: none.
- Error semantics: `get_conduit_by_id` raises for a hard-retired lesser (as documented); the five options raise
  Bind's refusals.

## State and Lifecycle Deltas
- Owned state changes: none.
- Lifecycle/cleanup changes: `ConduitWard.cleanup()` pops its conduit from the parent ward's `_lesser_conduits`
  before it deletes `_parent_conduit`; `cleanup_all_lesser_conduits()` iterates a snapshot (`list(...)`), because
  each child's cleanup now removes the child from the dict being walked.

## Failure Mode Deltas
- Removed failure mode: a cleaned lesser answered by id; dead shells kept in a live parent.
- Changed failure mode: none.
- New failure mode: none (a parent's ward is deleted only after it cleaned every attached child, so no attached
  child's cleanup meets a missing parent ward; corrected 2026-12-06 at implementation: this said such a ward is
  tolerated).

## Dependency and Ordering Constraints
1. The pop runs before `del self._parent_conduit` and under the child ward's lock, the lock `_detach_for_pool` pops
   under; a parent walking its children snapshots them first, so the pop never mutates a dict mid-iteration.
2. The parent ward may already be deleted only when the parent's own teardown has finished; then there is nothing
   to pop.

## Validation Expectations
- Component test (GIL off): a hard-retired anonymous lesser is not found by id; a sibling still is; a lesser
  returned with `cleanup()` is not; the parent's map no longer holds the retired one; automatic and dynamic.
- `cleanup_lesser_conduits()` cleans every child of a parent with several children.
- Evidence target: #354's Notes.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
