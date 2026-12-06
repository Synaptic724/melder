# component_patch_spellbook_core

## Metadata
- Patch ID: ensure_bound_2026_12_06
- Component: Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8325; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T14:43:25Z
- Updated: 2026-12-06T15:01:03Z

## Component Purpose and Boundary
- Current boundary: `bind` refuses an object already registered with `SpellIdCollisionError`;
  `registered_spell_id(target)` asks the guard's test without binding and without a lock, so a caller that probes
  and then binds can still meet the refusal. The regime is readable only through the Aether.
- Target boundary: `ensure_bound` answers a hit at once and otherwise runs the test again and binds in one bind
  transaction; `check_if_bound` asks the test as a bool; `process_wide_unique_spell_ids` reads the Aether's regime
  through the Book.

## Before/After Behavior Summary
- Before: binding an object that may already be registered needs a probe, a bind and a catch of the collision.
- After: `ensure_bound(spell=..., existence=..., ...)` returns `(spell_id, True)` when it bound the object and
  `(spell_id, False)` when the object was already registered, and never raises `SpellIdCollisionError`.

## Interface Deltas
- Inputs: `ensure_bound` takes `bind`'s keyword arguments, `**kwargs` included; `check_if_bound(target: Any)`.
- Outputs: `Tuple[str, bool]` - the spell_id and whether this call bound it; `bool`; the property's `bool` (True for
  process-wide spell ids, False for per-frame ones).
- Error semantics: `ensure_bound` raises what opening a bind window or `bind` raises (posture, admission, target and
  binding rules, a late bind's commit refusal), never `SpellIdCollisionError` for a hit; the reads raise the
  cleaned RuntimeError on a cleaned Book.

## State and Lifecycle Deltas
- A hit registers, builds and mutates nothing and runs no bind hook. A miss is a plain `bind` joined to the window
  `ensure_bound` opened, so its late-bind commit and unwind come at `ensure_bound`'s exit, or at an outer window's
  when one was already open on the thread.

## Failure Mode Deltas
- None for existing calls. A hit is not a failure: nothing is logged.

## Dependency and Ordering Constraints
1. `Bind.spell_id_for` (Binding Pipeline) before `ensure_bound` uses it.

## Validation Expectations
- Component tests with real Spellbooks, the GIL off: the found and bound cases, both regimes across frames, the
  release-and-rebind case, the posture refusal, no hook run on a hit, racing threads on one Book, `check_if_bound`
  against `registered_spell_id`, the property against the Aether.
- Evidence target: the Notes of #358.

## Unknowns and Open Decisions
- UNKNOWN: none in scope (cross-Book ordering is out of scope; see the architecture patch).
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #358).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
