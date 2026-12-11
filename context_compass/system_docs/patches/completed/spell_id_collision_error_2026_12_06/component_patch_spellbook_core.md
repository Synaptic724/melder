# component_patch_spellbook_core

## Metadata
- Patch ID: spell_id_collision_error_2026_12_06
- Component: Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8324; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T12:48:06Z
- Updated: 2026-12-06T13:01:41Z

## Component Purpose and Boundary
- Current boundary: `bind` and `bind_inactive` each test the new spell_id against the Book's `_spell_ids` and
  `Aether._check_for_spell(spell_id, frame)` inline, log, and raise a plain `RuntimeError` whose text starts "Spell
  ID collision detected"; no public question asks whether an object is registered.
- Target boundary: one private check (`_spell_id_registered`) answers that test for both raise sites and the new
  public lookup; the raise sites raise `SpellIdCollisionError.already_registered(spell_id=...)`.

## Before/After Behavior Summary
- Before: a collision raises `RuntimeError` with the message; the caller can only match its text.
- After: the same collision raises `SpellIdCollisionError` (a `RuntimeError`) with the same message and the
  colliding `spell_id`; `registered_spell_id(target)` answers the same test without binding.

## Interface Deltas
- Inputs: `Spellbook.registered_spell_id(target: Any) -> Optional[str]`.
- Outputs: the spell_id `bind(target)` would collide on, or None.
- Error semantics: the guard's error type narrows from `RuntimeError` to its subclass; a cleaned Book refuses the
  lookup through `check_cleaned()`, as its other lookups do.

## State and Lifecycle Deltas
- None: the lookup reads the Book's id set and the frame registry and writes nothing; it derives the id with
  `Bind.spell_id_inspector`, which builds and cleans its own digest per call.

## Failure Mode Deltas
- None: the guard refuses in the same cases, logs the same line and raises the same text.

## Dependency and Ordering Constraints
1. The error module exists before the raise sites import it (`utilities/custom_exceptions`, which imports nothing
   from the runtime).

## Validation Expectations
- Component tests with a real Spellbook: both raise sites raise the typed error with the spell_id and the unchanged
  message; the lookup's answers (active, parked, another Book of the frame, unbound, after `cleanup_spell`) each
  agree with whether bind refuses; the lookup registers nothing.
- Evidence target: the Notes of #356.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #356).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
