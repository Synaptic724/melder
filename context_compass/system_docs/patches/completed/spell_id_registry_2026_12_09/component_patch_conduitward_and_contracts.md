# component_patch_conduitward_and_contracts

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: ConduitWard and Contracts
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Component Purpose and Boundary
- Current boundary: an ownership transfer moves member ids between the two Books' `_spell_ids` and back on rollback.
- Target boundary: the registry entry moves with each id.

## Before/After Behavior Summary
- Before: the frame's links followed the Books' sets by reference.
- After: `move` on a shared registry, or release and claim across two registries.

## Interface Deltas
- None.

## State and Lifecycle Deltas
- None beyond the entry following the id.

## Failure Mode Deltas
- A move whose source is not the holder raises RuntimeError inside the transfer, which rolls back as today.

## Dependency and Ordering Constraints
1. The registry first.

## Validation Expectations
- After a transfer the target Book owns the ids in the registry; after a rollback the source does.

## Unknowns and Open Decisions
- UNKNOWN: none
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: nothing yet.
- What remains: the implementation and its tests.
- Next entrypoint: `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py`.
