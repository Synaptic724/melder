# component_patch_transaction_admission_plane

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: Transaction Admission Plane (Scope Acquisition)
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Component Purpose and Boundary
- Current boundary: `extend_embargoes` records a request's late keys EXCLUSIVE without asking who holds them.
- Target boundary: it refuses the whole extension when another request holds any new key.

## Before/After Behavior Summary
- Before: two requests could hold one key exclusive at once (#359, measured).
- After: the second request's extension raises RuntimeError and records nothing.

## Interface Deltas
- `extend_embargoes` may raise RuntimeError.

## State and Lifecycle Deltas
- None.

## Failure Mode Deltas
- A widening window that meets another holder fails where it passed silently.

## Dependency and Ordering Constraints
- None.

## Validation Expectations
- Unit tests of the embargo manager: refusal, nothing recorded, the request's own keys and new free keys accepted.

## Unknowns and Open Decisions
- UNKNOWN: which flows widen into a held key today; the full suite names them
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: nothing yet.
- What remains: the implementation and its tests.
- Next entrypoint: `extend_embargoes`.
