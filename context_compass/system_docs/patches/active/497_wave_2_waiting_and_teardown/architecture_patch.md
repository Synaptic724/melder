<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Scope and non-goals
- Scope: #479, #473 (gates), #481, #474 (spell spaces), #415 (the end of a root), #477 (the lookup cache), #483
  (interrupted transactions).
- Not: warm melds in automatic worlds and through a conduit, D21, what each call raises otherwise; #295, #502, #503.

## Changed components
`component_patch_conduit_runtime.md` (gates, transactions, the end of a conduit), `_creations_and_spellspace.md`,
`_conduitward.md`, `_meld.md`, `_spellbook_core.md`, `_devops_control_plane.md`, and
`code_description_patch_conduit_runtime.md`.

## Boundary deltas (`src_architecture.md`)
- "Meld by SpellIndex id": "an automatic conduit, a SpellSpace and `managed_spell_meld` read without it" and "In a
  spell space the check and the build that follow can fail too (...) (`SpellSpace.meld`; run, GitHub #481)"
  after: in a dynamic world a space takes the gate's ticket too, so a notch can't land between. The finding goes.
- "Cross-object locks": "The end of a linked root is the exception: it writes both wards' registries without the peer
  ward's lock (...)" -> goes: it takes both locks.
- Sequence "Cleanup": "A root first closes every creation gate it owns (...) and gives the melds already inside up to
  one second" -> melds and checks share that second, and the links go before it.
- "Teardown closes creation gates first": the same, and see the open point below.

## Invariants
- MUST: warm melds in automatic worlds and through a conduit don't get slower.
- MUST: a gate that has ended never keeps another gate closed.
- MUST: the end of a root waits one second at most (D21), melds and checks together.
- MUST: a change holds up only the conduits that it holds up today, and their spaces.

## Migration, rollback
One landing. No stored data. Rollback: one commit.

## Validation
One test for each row of the plan that fails today, with the order forced, and one for the constructor that only
melds. The full suite wasn't run on the trial.

## Unknowns
In the component patches: one question on the terminal close, one on the error types.
