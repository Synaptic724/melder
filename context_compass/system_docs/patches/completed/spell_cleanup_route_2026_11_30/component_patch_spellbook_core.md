# component_patch_spellbook_core

## Metadata
- Patch ID: spell_cleanup_route_2026_11_30
- Component: Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8318; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0
- Created: 2026-11-30T11:40:00Z
- Updated: 2026-11-30T17:20:00Z

## Component Purpose and Boundary
- Current boundary: four public calls retire a spell. `cleanup_spell` (through the root conduit once conjured) runs
  `_dispose_spell` with the contract release; `cleanup_and_remove_spell` and a direct `Spell.cleanup()` remove an
  active version with no contract release and no borrower notice. A lineage ends inline in
  `cleanup_and_remove_spell` when its last version was active, in `_destroy_spell_index` when it was parked.
- Target boundary: `cleanup_spell` is the Book's way into the one route; `_cleanup_and_remove_spell` is a private
  step of it; ending a lineage is `_destroy_spell_index` for every case.

## Before/After Behavior Summary
- Before: `cleanup_and_remove_spell` removes the index from the frame with the conduit-wide verb, which drops the
  frame's link to `_spell_ids` when it was the Book's last index (C1); no lineage end unregisters the index's
  creation gate (C2); an index move leaves the moved version on its old index's gate (C3); the root's teardown
  removes from the frame only the indexes the Book lists, and nothing when it lists none.
- After: `_cleanup_and_remove_spell` retires the version (risk, id maps, Nexus record, crystal) and hands the index
  to `_destroy_spell_index`, which ends it - Book maps, address claim, frame membership through the single-index
  verb (the link stays), lineage state, the index's gate (unregistered and cleaned), the index crystal, the index -
  then the spell is torn down; `_apply_add_to_index` and `_apply_remove_from_index` re-point the moved version's gate
  before anything ends; `_unregister_conduit_spells_from_aether` drops the root's whole frame entry,
  unconditionally; `cleanup_spell` and `_dispose_spell` re-check the Book under its lock, so a call a teardown
  overtook returns for the spell the teardown cleaned and raises the cleaned error otherwise; `cleanup_spell`
  refuses an automatic frame before conjure (its root conduit refuses one after), both doors refuse a frame that
  refuses binding (`_refuse_spell_cleanup_where_bind_is_refused`), and `_dispose_spell` invalidates an active
  version only once the Book is conjured (the owner's posture decisions of 2026-11-30).

## Interface Deltas
- Inputs: unchanged for `cleanup_spell(*, spell)`.
- Outputs: none.
- Error semantics: `cleanup_and_remove_spell` is gone (AttributeError on the old name); `cleanup_spell` and
  `_dispose_spell` raise the cleaned-Book RuntimeError, never AttributeError, for a teardown that overtook them;
  `cleanup_spell` raises "Dynamic environment is not enabled. cleanup_spell requires dynamic mode: ..." for an
  automatic frame and "cleanup_spell is disabled for the current frame posture: ..." for a frame that refuses
  binding, before anything changes.

## State and Lifecycle Deltas
- Owned state changes: none added.
- Lifecycle/cleanup changes: the active last version's index is cleaned before the spell, the parked path's order.

## Failure Mode Deltas
- New failure mode: none.
- Removed failure mode: C1 (an emptied Book's later spell ids invisible to every duplicate check); C2 (one gate left
  registered per post-conjure `bind_inactive` and per index `cleanup_spell` ends).
- Changed failure mode: a direct `Spell.cleanup()` refuses as `cleanup_spell` refuses, with its texts; an
  automatic frame's spell, and one of a frame that refuses binding, is refused at every way in (a direct cleanup
  removed it, and `cleanup_spell` failed at the invalidation); a dynamic Book's `cleanup_spell` before conjure
  retires an active version (it failed at the invalidation).

## Dependency and Ordering Constraints
1. The re-point runs after the Book-locked move and before an emptied source index ends.
2. The gate release runs after `SpellSystemStates.unregister_index` and before the index is cleaned.
3. `_destroy_spell_index` runs before the retired spell's local teardown.

## Validation Expectations
- The C1 and C2 tests of architecture_patch.md; the existing Spellbook suites.
- Evidence target: the new component test file.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: an order change in the active last version's removal (lineage state now unregistered after the
  id maps); tests decide.
- What remains: nothing in this patch; the gates a root's teardown leaves registered wait on #209.
- Next entrypoint: none (completed).
