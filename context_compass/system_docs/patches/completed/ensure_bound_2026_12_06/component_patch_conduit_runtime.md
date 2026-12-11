# component_patch_conduit_runtime

## Metadata
- Patch ID: ensure_bound_2026_12_06
- Component: Conduit Runtime (Normal and Lesser)
- Status: implemented at 0.2.8325; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T14:43:25Z
- Updated: 2026-12-06T15:01:03Z

## Component Purpose and Boundary
- Current boundary: `Conduit.bind` and `bind_inactive` are facades over the Spellbook's, refusing a conduit that is
  not normal and a posture that refuses binding before they delegate.
- Target boundary: `Conduit.ensure_bound` is the same facade over `Spellbook.ensure_bound`;
  `Conduit.check_if_bound(target)` delegates to `Spellbook.check_if_bound`, from any live conduit.

## Before/After Behavior Summary
- Before: an agent on a conduit reached the registration question through `conduit.spellbook`.
- After: `conduit.ensure_bound(...)` and `conduit.check_if_bound(target)` answer it directly.

## Interface Deltas
- Inputs: `ensure_bound` takes `Conduit.bind`'s arguments; `check_if_bound(target: Any)`.
- Outputs: `Tuple[str, bool]`; `bool`.
- Error semantics: `ensure_bound` refuses a cleaned conduit, a conduit that is not normal ("Only normal conduits can
  bind spells.") and a posture that refuses binding, as `bind` does, before delegating; `check_if_bound` refuses only
  a cleaned conduit.

## State and Lifecycle Deltas
- None: both delegate to the conduit's Spellbook, which a lesser shares with its root.

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. Spellbook Core's methods before the facades delegate to them.

## Validation Expectations
- Component tests: the facade's found and bound answers, its refusal on a lesser conduit, `check_if_bound` from a
  root and from a lesser.
- Evidence target: the Notes of #358.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #358).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
