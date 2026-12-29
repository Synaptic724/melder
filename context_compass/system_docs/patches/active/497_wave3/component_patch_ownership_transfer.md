<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Ownership Transfer: what it refuses, moves and takes back

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

## Purpose and boundary
Unchanged. It closes nothing (D16).

## Behavior (`src_components.md`, the Ownership Transfer subcomponent)
- The checks "a live normal root (...), the frame posture (...), dynamic mode (...) and then that the target conduit's
  `_aetheric_frame_name` equals its own" after: and that the target is a root (#478). Today a child is accepted, and
  then nobody can meld the spell.
- "replacing, undisposed, whatever the target held under that id" after: before the transaction, it looks for every
  version of the spell, and with `include_dependencies` for each dependency that comes along, whether an arriving
  object's place is taken at the target. If so, it raises and nothing has changed (D71).
- "disposes nothing" stays. new: an error while the objects move comes out, and the transfer is taken back. Today it is
  passed over, and the transfer counts as done. The way back takes out only what had come.

## Interface and failure modes
- new: the refusal for a taken place. It names the ways out: purge one of the two objects and transfer again, or
  transfer with `move_creations=False`, after which nobody closes the old owner's object unless it is purged there
  first. It gives the version, and for a `unique` the conduit that owns the spell, which alone can purge.
- new: the refusal for a target that is not a root.
- A place can be taken with a `unique_per_conduit` once both conduits have built one, and with a `unique` only when the
  object of a parked version was left behind by `move_creations=False`, the new owner has built one, and the spell comes
  back. Cluster, lineage and SpellSpace objects don't move, so those transfers work as today.

## State, lifecycle, ordering
The `dict` and `many` rules are in the Creations patch. No new lock.

## Same line elsewhere
`src_architecture.md`: the transfer's paragraph on `move_creations`.

## Validation
The plan's rows for #458 and #478: both objects untouched after a refusal, each way out, a dependency that comes along,
a `unique` that comes back, and an object finished by a meld while the spell moves.

## Unknowns
None.
