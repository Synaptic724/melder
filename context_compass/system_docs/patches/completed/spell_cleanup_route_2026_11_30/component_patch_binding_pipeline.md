# component_patch_binding_pipeline

## Metadata
- Patch ID: spell_cleanup_route_2026_11_30
- Component: Binding Pipeline (Bind, Spell, SpellIndex) - `Spell.cleanup` and the borrowed creation gate
- Status: implemented at 0.2.8318; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0
- Created: 2026-11-30T11:40:00Z
- Updated: 2026-11-30T17:20:00Z

## Component Purpose and Boundary
- Current boundary: a direct `Spell.cleanup()` of a live spell calls `Spellbook.cleanup_and_remove_spell` under the
  spell's removal lock; the local teardown runs only when the Book drives the cleanup (`_spellbook_cleanup` set).
  `_creation_gate` is resolved at the owner stamp, from the index of that moment, and never again.
- Target boundary: a direct `Spell.cleanup()` calls `Spellbook.cleanup_spell(spell=self)` under the removal lock -
  refused, with nothing changed, in an automatic frame and in one that refuses binding, whose spells go only with
  their Book; the local teardown
  stays reachable only through the Book's flag. `_repoint_creation_gate()` re-resolves
  `_creation_gate` from the version's current index.

## Before/After Behavior Summary
- Before: a direct cleanup skips the contract release and the borrower notice, refuses a parked version, and has its
  own refusal texts; a moved version keeps its old index's gate.
- After: a direct cleanup is `cleanup_spell`; a moved version is admitted on its new index's gate.

## Interface Deltas
- Inputs: none.
- Outputs: none.
- Error semantics: a direct `Spell.cleanup()` raises what `cleanup_spell` raises ("Dynamic environment is not
  enabled. cleanup_spell requires dynamic mode: ..." in an automatic frame, "cleanup_spell is disabled for the
  current frame posture: ..." in one that refuses binding, "cleanup_spell: spell <id> is the
  active member of a multi-member index, ...", "... is already being disposed by another call.", the cleaned-Book
  RuntimeError), and no longer "Spellbook could not resolve the requested local spell." for a parked version.

## State and Lifecycle Deltas
- Owned state changes: none; `_creation_gate` stays a borrowed reference.
- Lifecycle/cleanup changes: none.

## Failure Mode Deltas
- New failure mode: none.
- Removed failure mode: a direct cleanup leaving borrowers a disposed version.
- Changed failure mode: the direct cleanup's refusal texts.

## Dependency and Ordering Constraints
1. The removal lock is taken alone; the route takes the Book, ward, contract and frame locks after it.
2. `_repoint_creation_gate` takes the spell's own lock alone, after the Book-locked move.

## Validation Expectations
- The direct-cleanup tests of architecture_patch.md; the lock-order suite (0.2.8233) keeps passing.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch; the gates a root's teardown leaves registered wait on #209.
- Next entrypoint: none (completed).
