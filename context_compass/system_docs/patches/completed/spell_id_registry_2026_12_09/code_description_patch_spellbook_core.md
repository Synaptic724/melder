# code_description_patch_spellbook_core

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Component: Spellbook Core (Binding and Conjure), with the registry it calls (AethericFrame Services)
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Trigger Justification
- Concurrency-sensitive: uniqueness across Books rests on one atomic dict call and on the claim and the owned-id set
  moving together on every path, with no lock of the registry's own.

## Control-Flow Description (Pseudocode Level)
1. `SpellIdRegistry.claim(spell_id, owner)`: `entry = (owner,)`; `held = self._owners.setdefault(spell_id, entry)`;
   None when `held is entry` (this call registered it), else `held[0]` - the Book already holding it, the caller
   itself included.
2. `bind` and `bind_inactive`, at their duplicate guard: `holder = registry.claim(new_spell.spell_id, self)`; a
   holder raises `SpellIdCollisionError.already_registered` (message unchanged), nothing published. Otherwise the
   claim stands. Their failure handler releases it when the id has not reached `self._spell_ids` - the checks after
   the guard (`bind_inactive`'s index checks, a refused address claim) leave nothing registered, and a retry is not
   refused as a collision.
3. `ensure_bound`: unchanged up to its bind; a `SpellIdCollisionError` from that bind (another Book claimed first)
   returns `(collision.spell_id, False)`.
4. Release, after each discard from `_spell_ids`: `_unregister_owned_spell_id` (removal of an active version, the
   late-bind unwind), `_dispose_spell`'s parked branch (the parked unwind comes through it), the Book's teardown
   (every owned id, then the registry reference is dropped), `_refresh_local_spell_ids` (its stale ids; its missing
   ids are claimed, and one held by another Book is logged and not added).
5. Transfer: for each member id moved, `registry.move(id, source_book, target_book)` before the source gives the id
   up, and the id joins the target's `_spell_ids` (the active member's id never reached it before). Both Books always
   share the registry: a transfer across frames is refused (0.2.8280). The rollbacks move an entry back while the
   target holds it.
6. `_spell_id_registered(spell_id)`: `registry.owner_of(spell_id) is not None`. `Aether._check_for_spell`: the named
   frame's registry, the same lookup. Conjure runs no duplicate preflight.
7. `extend_embargoes`: under its lock, for every key new to the request, any record of another request refuses the
   whole extension with RuntimeError before anything is recorded.

## Edge/Error and Rollback Semantics
- A Book binding an object it already owns is refused as before (the claim returns the Book itself).
- A registry torn down with its frame (per-frame ids) releases nothing afterwards; a claim on it raises its cleaned
  RuntimeError.
- A bind body that raises after its id reached `_spell_ids` keeps the claim, matching the id it keeps: the
  registry mirrors the owned-id set, not the bind's success.
- `extend_embargoes` refusing a bind's binding key is reachable only when a `cleanup_spell` (no transaction, #273)
  frees an address while another window holds its key; the refusal raises from the window body, which unwinds
  nothing - the existing behaviour of a raising body.

## Invariants and Idempotency Expectations
- Owner in the registry <=> id in that Book's `_spell_ids`, in the regime's scope.
- `release` is idempotent and removes only the caller's own entry; `move` checks the source is the holder.

## Explicit Non-Goals
- A lock on the claim or read path (release, move and cleanup take the registry's leaf lock); a "being bound"
  state; ordering `cleanup_spell`; changing the index registry; sealing the regime when Nexus creates the first frame
  (`Aether._create_frame` does not seal it - a pre-existing gap, filed in #209).

## Validation Focus Points
- Racing Books on one object, before and after conjure, in one frame and across frames: one owner, the other
  refused or found. A refused bind leaves nothing registered and a retry succeeds once the holder releases.

## Context / Handoff Summary
- What changed: implemented as above (uncommitted).
- Remaining unknowns: the tests that rely on two Books holding one object.
- Next entrypoint: the affected-area run's failures.
