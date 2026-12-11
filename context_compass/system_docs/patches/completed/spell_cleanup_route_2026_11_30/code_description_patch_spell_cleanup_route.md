# code_description_patch_spell_cleanup_route

## Metadata
- Patch ID: spell_cleanup_route_2026_11_30
- Component: Spellbook Core, AethericFrame Services, Binding Pipeline (the spell cleanup route)
- Status: implemented at 0.2.8318; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0
- Created: 2026-11-30T11:40:00Z
- Updated: 2026-11-30T17:20:00Z

## Trigger Justification
- Concurrency and idempotency: the route runs with no transaction beside melds, notches and Book teardown, and the
  gate it now cleans is one melds admit on.

## Control-Flow Description (Pseudocode Level)
1. `Spell.cleanup()`: cleaned -> return; `_direct_removal_route()` -> (book, removal_lock) or None; with the removal
   lock, when still live: `book.cleanup_spell(spell=self)`; None -> the local teardown, unchanged.
2. `Spellbook.cleanup_spell(*, spell)`: `check_cleaned()`; under `_lock`: a Book torn down meanwhile -> return when
   the spell is cleaned, else the cleaned error; read `_conduit`. Conduit -> `conduit.cleanup_spell(spell=spell)`,
   which refuses an automatic frame (`__dynamic_environment__` False) and then one that refuses binding
   (`Spellbook._refuse_spell_cleanup_where_bind_is_refused`, bind's own posture check) before anything; none ->
   with no lock held, an automatic posture (`_is_dynamic_posture()` False) is refused, then a frame that refuses
   binding, else `_dispose_spell(spell)`.
3. `_dispose_spell`: the first `_lock` section opens with the same re-check (return None when the spell is cleaned);
   the rest unchanged - decision, refusals, contract release, then an active sole member through
   `spell.invalidate_spell(...)` (only once the Book is conjured: before conjure nothing is stamped or compiled)
   and `_cleanup_and_remove_spell(spell)`, a parked one as before.
4. `_cleanup_and_remove_spell(spell)`: one `_lock` section - re-check, resolve, refusal, the spell crystal removed;
   then the risk entry, `_unregister_owned_spell_id`, `_destroy_spell_index(index, spell_id, binding_key,
   owner_conduit_id)`, and the spell's local teardown last.
5. `_destroy_spell_index`: under `_lock` the Book maps; the address claim by spell_id; the frame index through
   `Aether._remove_single_spell_index` (the link stays); `SpellSystemStates.unregister_index`; the index's gate,
   when the Book is conjured: `_release_unwound_gate(controller, index.id)` (get, unregister, clean; a no-op when
   none is registered); the index crystal; `index.cleanup()`.
6. `_apply_add_to_index` / `_apply_remove_from_index`: after the Book-locked move, `spell._repoint_creation_gate()`;
   then, for add, an emptied source ends through `_destroy_spell_index`.
7. `Spell._repoint_creation_gate()`: under `_lock`, when live and stamped (a factory exists):
   `_creation_gate = factory.resolve_spell_index_gate(self)` - the gate registered under the current index id,
   created when absent (dynamic), None (automatic).
8. `_unregister_conduit_spells_from_aether(conduit_id)`: `Aether._remove_spells_from_aether(conduit_id, frame)` ->
   `AethericFrame.unregister_conduit_spells(conduit_id)`: pop the root's index set and link under the frame lock.

## Edge/Error and Rollback Semantics
- A meld still holding the ended index's gate is a meld of the version being disposed (every live version holds its
  own index's gate): lifecycle misuse, loud by the gate's contract, as a meld racing the spell's own teardown is.
- The re-point touches a parked version only (the moves refuse active ones), which no meld door admits.
- No rollback: the route has no transaction, as before.
- The posture refusal reads the frame posture with no Book lock held (bind's order): an automatic frame is refused
  before the decision, so nothing is marked, released or changed.

## Invariants and Idempotency Expectations
- A second cleanup of one spell refuses ("already disposed" / "already being disposed") or, through the removal
  lock, returns; the gate release is a no-op when nothing is registered; the frame drop is a no-op for an unknown
  root.

## Explicit Non-Goals
- No transaction for cleanup (#273); no change to the #330 unwind or the transfer.

## Validation Focus Points
- The frame's id reads after an emptying; the gate registry after each lineage end; the gate a moved version admits
  on; the direct cleanup against Book teardown (the 0.2.8233 suite).

## Context / Handoff Summary
- What changed: the control flow above, implemented with its tests.
- Remaining risks: see component_patch_spellbook_core.md.
- What remains: nothing in this patch; the gates a root's teardown leaves registered wait on #209.
- Next entrypoint: none (completed).
