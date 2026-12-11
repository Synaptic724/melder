# component_patch_spellbook_core

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Component Purpose and Boundary
- Current boundary: the duplicate guard reads this Book's `_spell_ids` and the frame's links, a separate step from
  the registration; conjure's preflight unions the frame; two Books can both own one spell_id.
- Target boundary: the guard is the registry's atomic claim; every point that gives an id up releases it; conjure
  checks nothing.

## Before/After Behavior Summary
- Before: two Books binding one object, or conjuring with one, could both own it (#359).
- After: the second bind is refused (`ensure_bound`: found), before conjure or after, whatever the timing.

## Interface Deltas
- No signature changes. `_spell_id_registered` reads the registry; `_spell_id_integrity_checker` and its message
  helper retired.

## State and Lifecycle Deltas
- The Book borrows its frame's registry at construction and releases every owned id at teardown.

## Failure Mode Deltas
- `SpellIdCollisionError` moves from the second Book's conjure (RuntimeError "Conjure refused") to its bind.

## Dependency and Ordering Constraints
1. The registry and the frame's placement first.

## Validation Expectations
- Component tests with real Books and racing threads, the GIL off; #359's probes.

## Unknowns and Open Decisions
- UNKNOWN: the tests that bind one object in two Books of one scope
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: nothing yet.
- What remains: the implementation and its tests.
- Next entrypoint: `src/melder/aether/spellbook/spellbook.py:Spellbook.bind`.
