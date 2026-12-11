# component_patch_aether_singleton

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: Aether Singleton (Global Runtime)
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Component Purpose and Boundary
- Current boundary: the Aether keeps no spell-id store; `_check_for_spell` walks the named frame and, under
  process-wide ids, every other frame; `_get_all_spell_ids` unions every frame's links for conjure's preflight.
- Target boundary: the Aether owns the shared `SpellIdRegistry` for process-wide unique spell ids;
  `_check_for_spell` asks the named frame's registry; `_get_all_spell_ids` goes.

## Before/After Behavior Summary
- Before: a miss cost one membership test per conjured Book per frame; a hit then copied every index's members.
- After: one dict lookup, either way.

## Interface Deltas
- `_check_for_spell(spell_id, aetheric_frame_name) -> bool`; `_add_spells_to_aether` loses `spell_ids`;
  `_get_all_spell_ids` retired.

## State and Lifecycle Deltas
- `_spell_id_registry` built in `__init__`, cleaned in `cleanup()`.

## Failure Mode Deltas
- None new.

## Dependency and Ordering Constraints
1. AethericFrame Services' registry type first.

## Validation Expectations
- The walk benchmark flat; the Aether's tests of the sweeps rewritten to the registry.

## Unknowns and Open Decisions
- UNKNOWN: none beyond the architecture patch's
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: nothing yet.
- What remains: the implementation and its tests.
- Next entrypoint: `src/melder/aether/aether.py:Aether._check_for_spell`.
