# architecture_patch

## Metadata
- Patch ID: spell_id_collision_error_2026_12_06
- Status: implemented at 0.2.8324; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T12:48:06Z
- Updated: 2026-12-06T13:01:41Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8324), GitHub #356, written by the MelderOps lead on the owner's request; the owner's
  decisions of 2026-12-06:
  - the duplicate spell-ID guard of `Spellbook.bind` and `Spellbook.bind_inactive` raises `SpellIdCollisionError`,
    a `RuntimeError` subclass carrying `spell_id`, with its message unchanged, from
    `melder.utilities.custom_exceptions.spell_id_collision_error`, exported from the package root;
  - `Spellbook.registered_spell_id(target) -> Optional[str]` answers, with no side effect, the spell_id under which
    `target` is registered exactly when `bind(target)` would refuse it with that error - this Book's active and
    parked versions, or the frame's registry under the spell-id regime (the process by default, the frame under
    per-frame spell ids) - and None otherwise.
- Non-goals: a Conduit facade for the lookup (the owner kept it on the Spellbook); any other refusal's type; a
  change to when the guard refuses.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (Binding and Conjure) | modify | the guard raises the typed error through one private check; the lookup reuses that check | none |
| Public API and Runtime Guardrails | modify | `SpellIdCollisionError` exported from the root and listed in docs/api.toml; the bind guard manifest gains it | none |

## Interface and Boundary Deltas
- Additive: `melder.SpellIdCollisionError` (a `RuntimeError`), its `spell_id` attribute and its builder
  `already_registered(spell_id=...)`; `Spellbook.registered_spell_id(target)`.
- Behaviour: none changes. The guard refuses in exactly the same cases with exactly the same message; code that
  catches `RuntimeError`, or matches the message, keeps working.

## Cross-Component Invariants
- `Spellbook.registered_spell_id(target)` is not None exactly when `Spellbook.bind(target)` or `bind_inactive`
  would raise `SpellIdCollisionError`, at the moment of the call: both read one private check.
- The lookup registers, builds and mutates nothing; it takes no Book lock, so a bind on another thread can make its
  answer stale - the guard's refusal stays the authority.

## Migration and Rollout Order
1. Ticket #356's decision and this patch, with the consumption mapping in its Notes.
2. Failing-first tests with the GIL off: the error type, both raise sites, the lookup's answers.
3. The error module, the guard's private check, the two raise sites, the lookup, the root export and api.toml.
4. One full run with the GIL off; system documents, the agent guide, the release note, the notch (0.2.8324), the
   asset and bundle rebuild.

## Rollback Strategy
- Rollback trigger: a regression the change reaches.
- Rollback steps: revert the change's commits; nothing persisted names the error type.
- Post-rollback verification: the suites the change reached pass again.

## Validation Expectations and Evidence Plan
- The error is a `RuntimeError`, carries the colliding spell_id and keeps the message text byte for byte; both
  raise sites raise it; `except RuntimeError` still catches it.
- The lookup answers the spell_id for an active and a parked version and for an object registered by another Book
  of the frame, None before a bind and after `cleanup_spell`, and registers nothing; for each case it is not None
  exactly when bind refuses.
- Evidence source: the Notes of #356.

## Ticket Coverage Map
- Epic: none
- Story: none
- Tasks: #356 (typed spell-ID collision error and registration lookup)

## Unknowns and Decision Requests
- Decided 2026-12-06 (the owner): the error's name, base and module as #356 proposes; the lookup answers exactly when
  bind would refuse; the lookup on the Spellbook only.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: all four steps of the migration order at 0.2.8324 (the Notes of #356); the full suite passes
  with the GIL off.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
