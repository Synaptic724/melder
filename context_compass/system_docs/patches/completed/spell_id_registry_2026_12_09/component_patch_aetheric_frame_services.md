# component_patch_aetheric_frame_services

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: AethericFrame Services
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Component Purpose and Boundary
- Current boundary: at conjure the frame stores, per root, the root's SpellIndex set and a live link to the Book's
  `_spell_ids`; `has_spell` and `spells_in_index` walk every link, and the Aether's sweeps call them.
- Target boundary: the frame holds a `SpellIdRegistry` - the Aether's shared one under process-wide unique spell
  ids, its own under per-frame ones - and keeps its index registry and address claims. The links and their readers
  go.

## Before/After Behavior Summary
- Before: "is this spell_id taken in this frame" walks every conjured Book's set; a pre-conjure Book is invisible.
- After: one lookup in the frame's registry, which every Book of the scope writes at bind.

## Interface Deltas
- New: `SpellIdRegistry` (`claim`, `release`, `move`, `owner_of`, `cleanup`) in
  `src/melder/aether/aetheric_frame/spell_id_registry.py`; `AethericFrame.spell_id_registry`.
- Changed: `register_conduit_spells(conduit_id, spell_set)` (no `spell_ids`).
- Retired: `has_spell`, `spells_in_index`, `_has_spell_unless_cleaned`, `_spells_in_index_unless_cleaned`.

## State and Lifecycle Deltas
- The frame picks its registry at construction from the Aether's regime; it cleans the registry only when it owns
  it (per-frame ids) and drops a borrowed one's reference.

## Failure Mode Deltas
- None new; the registry's claim on a cleaned registry raises its cleaned RuntimeError.

## Dependency and Ordering Constraints
1. The registry type before the frame and the Aether use it.

## Validation Expectations
- Unit tests of the registry; the frame's placement per regime; the retired frame tests rewritten to the registry.

## Unknowns and Open Decisions
- UNKNOWN: none beyond the architecture patch's
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: nothing yet.
- What remains: the implementation and its tests.
- Next entrypoint: `src/melder/aether/aetheric_frame/spell_id_registry.py`.
