# component_patch_binding_pipeline

## Metadata
- Patch ID: ensure_bound_2026_12_06
- Component: Binding Pipeline (Bind, Spell, SpellIndex)
- Status: implemented at 0.2.8325; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T14:43:25Z
- Updated: 2026-12-06T15:01:03Z

## Component Purpose and Boundary
- Current boundary: `_bind_logic` derives the spell_id from the Bind's own `SpellCodeDigest`, which memoizes code
  digests, under the Bind's lock; `spell_id_inspector` builds and cleans a fresh digest per call.
- Target boundary: `Bind.spell_id_for(spell)` gives the same id from the Bind's memoized digest under the same lock,
  for `Spellbook.ensure_bound`'s check.

## Before/After Behavior Summary
- Before: a Book could derive a target's spell_id only through `spell_id_inspector` (measured 104 us a class with
  eight methods on 3.14t, the GIL off, against 274 us a whole pre-conjure bind).
- After: `spell_id_for` derives it from the memoized digest (measured 35-41 us), and the bind that may follow reuses
  the memoized code digests.

## Interface Deltas
- Inputs: `Bind.spell_id_for(spell: Any)`.
- Outputs: `str`, the 64-character spell_id; equal to `spell_id_inspector(spell)` and to the id `_bind_logic` gives.
- Error semantics: a cleaned Bind refuses through `check_cleaned()`.

## State and Lifecycle Deltas
- The memo gains the target's code digests, weakly keyed by code object, as a bind of the target would add them.

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. None.

## Validation Expectations
- A unit test: `spell_id_for` equals `spell_id_inspector` and the id `bind` returns, for a class, a function and an
  existing object.
- Evidence target: the Notes of #358.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #358).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
