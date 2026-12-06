# component_patch_public_api

## Metadata
- Patch ID: spell_id_collision_error_2026_12_06
- Component: Public API and Runtime Guardrails
- Status: implemented at 0.2.8324; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T12:48:06Z
- Updated: 2026-12-06T13:01:41Z

## Component Purpose and Boundary
- Current boundary: the package root exports eleven error types from `utilities/custom_exceptions`; none names a
  spell-ID collision.
- Target boundary: the root also exports `SpellIdCollisionError`; `docs/api.toml` lists it in the errors group.

## Before/After Behavior Summary
- Before: `from melder import SpellIdCollisionError` fails.
- After: it imports the type the guard raises.

## Interface Deltas
- Inputs: none.
- Outputs: one new root export and `__all__` entry.
- Error semantics: none.

## State and Lifecycle Deltas
- None.

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. The rebuilt bind guard manifest gains the class (636 -> 637 entries): like every Melder class it cannot be bound.

## Validation Expectations
- A unit test imports the type from the root; the asset rebuild's checks pass; the docs build check passes with the
  api.toml entry.
- Evidence target: the Notes of #356.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #356).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
