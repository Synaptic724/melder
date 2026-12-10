# component_patch_crystallizer_record

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Crystallizer Root, Persistence Record, And Module-World Surfaces
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Component Purpose and Boundary
- Current boundary: a managed spell's crystal records its four options (record 4.2.0);
  `SpellCrystal.managed_bind_options(payload)` hands them to restore and graft, which bind with them.
- Target boundary: the crystal records the five elastic options too and replay passes them (#351); the record
  version moves to 5.1.0 (new keys, read alike by 5.x readers).

## Before/After Behavior Summary
- Before: a restored elastic pool always has today's retention.
- After: it has the retention its binding recorded; a record without the keys (5.0.x, or a binding that set none)
  replays them unset - today's retention - and rebuilds the same binding hash.

## Interface Deltas
- Inputs: none.
- Outputs: a managed crystal's `describe()` payload gains each of the five keys the binding set (an unset one is
  not written, so a payload that sets none is the one 5.0 wrote); `managed_spell_options` returns all five (None
  when unset); `managed_bind_options()` passes all five, None where the payload lacks one (corrected 2026-12-06
  at implementation: this said every key is written and only the set ones are passed).
- Error semantics: none new.

## State and Lifecycle Deltas
- Owned state changes: five more plain fields on a managed crystal, deleted at its cleanup.
- `RecordVersion.CURRENT`: "5.0.1" -> "5.1.0".

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. Replay reads the keys with `.get`, so an older payload needs no migration.

## Validation Expectations
- Unit: a managed crystal records the options; `managed_bind_options` of a payload with and without them.
- Component: a checkpoint of an elastic binding with options restores a pool with those options and the same
  binding hash; graft likewise.
- Evidence target: #351's Notes.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
