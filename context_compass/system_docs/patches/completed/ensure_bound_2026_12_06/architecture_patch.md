# architecture_patch

## Metadata
- Patch ID: ensure_bound_2026_12_06
- Status: implemented at 0.2.8325; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T14:43:25Z
- Updated: 2026-12-06T15:01:03Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8325), GitHub #358, written by the MelderOps lead on the owner's request as a follow-up
  to #356; the owner's decisions of 2026-12-06:
  - `Spellbook.ensure_bound(spell, ...) -> Tuple[str, bool]`, with the same entry on `Conduit`, takes `bind`'s
    arguments: it runs the duplicate spell-ID guard's own test and returns `(spell_id, False)` for a target
    registered where that test counts - nothing built, no bind hook run - and otherwise opens one bind transaction,
    runs the test again inside it, and binds the target there, returning `(spell_id, True)`;
  - "registered" is that test (`Spellbook._spell_id_registered`): this Book's active or parked versions, or the
    frame's registry, which spans every frame of the process under process-wide spell ids and only this Book's frame
    under per-frame spell ids, so the answer follows the Aether's regime;
  - `check_if_bound(target) -> bool` on `Spellbook` and `Conduit`: the same test as a bool, `registered_spell_id`
    answering it;
  - `Spellbook.process_wide_unique_spell_ids`, a read-only property returning `Aether.process_wide_unique_spell_ids`.
- Non-goals: any change to `bind`, `bind_inactive` or `registered_spell_id`, whose collisions still raise
  `SpellIdCollisionError`; an `ensure_bound` for `bind_inactive`; a comparison of the binding a hit was registered
  with; any ordering of binds across Books (out of scope by the owner's decision).

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (Binding and Conjure) | modify | `ensure_bound`, `check_if_bound`, the regime property | Bind |
| Binding Pipeline (Bind, Spell, SpellIndex) | modify | `Bind.spell_id_for`: the memoized digest's id | none |
| Conduit Runtime (Normal and Lesser) | modify | the `ensure_bound` and `check_if_bound` facades | Spellbook Core |

## Interface and Boundary Deltas
- Additive: `Spellbook.ensure_bound(...)`, `Spellbook.check_if_bound(target)`,
  `Spellbook.process_wide_unique_spell_ids`, `Conduit.ensure_bound(...)`, `Conduit.check_if_bound(target)` and
  `Bind.spell_id_for(spell)` (kernel).
- Behaviour: none changes for existing calls.

## Cross-Component Invariants
- `ensure_bound` returns `(spell_id, False)` exactly when `bind` of the same target would raise
  `SpellIdCollisionError` at that moment: both read `_spell_id_registered`. `check_if_bound(target)` is True exactly
  then too.
- Within one Book the deciding check and the bind are one step: both run inside one bind transaction, whose exclusive
  claims (the Book's bind transaction-owner scope, and its root conduit's scope once conjured) make every other
  bind-family transaction of the Book - `bind`, `bind_inactive`, `scan`, `ensure_bound`'s window - wait for it.
  Racing threads on one Book: one binds, the others return the same spell_id with False. No lock is added. A hit is
  answered before the window opens: a registration leaves only through `cleanup_spell`, which no window orders.
- A Spellbook's regime answer is the Aether's, read through on every call; the Book keeps no copy.

## Migration and Rollout Order
1. Ticket #358's decisions and this patch, with the consumption mapping in its Notes.
2. Failing-first tests with the GIL off: found and bound, the regime cases, racing threads, the posture refusal,
   `check_if_bound`, the regime property, the Conduit facades, `Bind.spell_id_for`.
3. `Bind.spell_id_for`, `Spellbook.ensure_bound`, `check_if_bound`, `process_wide_unique_spell_ids`, the Conduit
   facades.
4. One full run with the GIL off; system documents, the agent guide, the release note, the notch (0.2.8325), the
   asset and bundle rebuild.

## Rollback Strategy
- Rollback trigger: a regression the change reaches.
- Rollback steps: revert the change's commits; nothing persisted or cached reads the new methods.
- Post-rollback verification: the suites the change reached pass again.

## Validation Expectations and Evidence Plan
- `ensure_bound` binds an unregistered target and returns `(spell_id, True)` with bind's spell_id; returns
  `(spell_id, False)` for a target registered by plain `bind`, parked by `bind_inactive`, or registered in another
  conjured Book of the frame or another frame under the regime; binds again after `cleanup_spell`; runs no bind
  hook and registers nothing for a hit; refuses where the frame posture refuses binding.
- Racing threads on one Book: exactly one True, every call the same spell_id, none raises.
- `check_if_bound` agrees with `registered_spell_id`; the property answers the Aether's regime.
- Evidence source: the Notes of #358.

## Ticket Coverage Map
- Epic: none
- Story: none
- Tasks: #358 (bind atomically when an object may already be registered)

## Unknowns and Decision Requests
- Decided 2026-12-06 (the owner): the name `ensure_bound`, the `(spell_id, bound)` return, "registered" as the
  guard's test following the regime, no new lock, `check_if_bound` as a bool, the regime property on the Spellbook.
- UNKNOWN, out of scope by the owner's decision: whether binds of one object in two Books can interleave between one
  Book's check and its registration; bind's claims name only its own Book, root conduit and clusters.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #358).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
