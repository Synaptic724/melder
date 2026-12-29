<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitWard and Creations, a managed transfer while an object is out

- **Signed off:** By the owner on 2026-12-29, with the plan of #519, as at 4e4d3b4e7 (D74).
- **Worked in:** 2026-12-29, into `src_components_design.md` and `tests_components_design.md`, going by
  b50461730 (0.2.8360).
- **Comes from:** #519, on the owner's idea of 2026-12-29. It adds to D16 and D72.
- **Builds on:** Nothing.

## What changes, for a part that has an entry

| Today | What it will say |
| --- | --- |
| A managed spell can be transferred without its objects while some are out, and such an object can later get into a pool that didn't build it | A managed spell can't be transferred without its objects while one of them is out. The transfer raises before anything changes, and says how many are out |

- An ordinary transfer takes the pool along, so what is out goes back into it, as today.
- D72 stays for the idle objects of a pool that was left behind.
- **Not covered:** an object given back by its class after its root ended, or after its spell was cleaned up and bound
  elsewhere, can still go into another pool; so can one that the caller built, which also makes the count wrong.

## Its checks

1. Transfer a managed spell without its objects while one is out. It's refused, and nothing has changed. Not run.
2. Give the object back, and transfer again. It goes through. Not run.
3. Transfer with the objects while one is out, and give it back. It goes into the moved pool. Not run.

## Why

- After a transfer without the objects, the new owner can lease an object that its pool never built (#519, run by
  melder_1).
- Turned down: a pool that records what it built, for its cost on each give-back, and refusing every transfer while
  an object is out.
