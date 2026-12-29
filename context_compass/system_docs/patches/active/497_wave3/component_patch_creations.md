<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Creations and managed pools: letting go and arriving

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, "Component: Creations and SpellSpace" and "Managed Spell Pools")
- "When the managed class is itself a SpellContract consumer, a pull, an uncontract, a clear or a sever that marks it
  extracts its pool as well, and later melds of that class fail: OPEN FINDING, GitHub #404."
  after: letting go of a spell's objects is a step of its own in the store: it keeps a managed spell's pool, lets go of
  the idle objects that were built on what went, and makes room for new ones. An object that somebody holds goes back
  into the pool as always, since Melder doesn't record who holds one (D43); the next pull lets go of it. Only one given
  back after that pull can reach the next holder with what it was built on.
- "`extract_spell_creations` returns the whole shelf (...) (a singleton slot holding a dict is left in place, as
  before)" after: an object that is a `dict` is treated like every other object.
- "`restore_spell_creations` drops every slot on the target's shelf and the bare spell id key, undisposed, then files
  each row" after: it replaces nothing. A place that is taken raises; the target's own `many` objects stay and end with
  its conduit (D11).
- "a transfer drops the new owner's own `many` objects (#458)" in "Not kept today": goes.

## Interface and failure modes
new: the store raises when an arriving object's place is taken, and answers whether it is, for the transfer's check.

## State, lifecycle, ordering
The pool stays with the store that had it. Disposal order is unchanged (#470 stays open).

## Validation
The plan's rows for #404, #458 and #468, and cases 1 to 9, 14, 15 and 24 of the Creations draft as far as they concern
them; a `queue` pool, and a pool with an object lent out.

## Unknowns
None beside the names of the new store steps, to be read from the code.
