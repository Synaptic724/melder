<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Ownership Transfer and managed pools, a transfer while an object is out

- **From:** commit 90c5ae5c4 (Melder 0.2.8359). Not built.
- **Built from:** the second plan on #519, approved by the owner on 2026-12-29, and D74.
- **Design patch:** `component_design_patch_creations.md`, in this folder.

Allowed by the design patch: "A managed spell can't be transferred without its objects while one of them is out. The
transfer raises before anything changes, and says how many are out."

## Purpose and boundary
Unchanged. An ordinary transfer, leases, give-backs and D72 for the idle objects of a left-behind pool stay.

## Behavior (`src_architecture.md`)
- Sequence: Transfer Spell Ownership, step 1
  after: with `move_creations=False`, a managed spell with an object out is refused too, before the transaction.
- "Managed pools follow an ownership transfer" and "Ownership transfer: it moves by default and disposes nothing"
  after: the same refusal.
- Failure Modes, the transfer's refusals: one more.

## Behavior (`src_components.md`)
- Ownership Transfer: a new private check beside `refuse_taken_places`, called from the same place,
  `Conduit._discover_transfer_footprint`. It reads `count` and `idle_count` of the pool of every version of the spell,
  and of each dependency that comes along.
- Managed Spell Pools, the exception: "An object still lent out of it then isn't closed by Melder: (...)"
  after: a left-behind pool has nothing out any more, unless somebody melds during the transfer, or has given the pool
  an object of their own. The rest of the exception stays.
- Flow: Transfer Spell Ownership, step 1: the second refusal.

## Interface and failure modes
new: a RuntimeError that names the spell, how many objects are out, and two ways on: give them back, or transfer with
`move_creations=True`. A dropped object, which the pool counts as out for good, keeps such a transfer refused.

## State, lifecycle, ordering
The check holds nothing. No new lock, and no cost on a lease or a give-back.

## Migration, rollback, validation
One commit. The expected failure of the ticket becomes an ordinary test that expects the refusal; three tests of wave 3
are rewritten, because a transfer can't lead to their starting point any more. Not run here.

## Unknowns
1. Not covered by the plan: an object given back by its class after its root ended, or after its spell was cleaned up
   and bound elsewhere, can still go into another pool. This patch writes that down as a known limit.
