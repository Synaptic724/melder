<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Creations, what a managed pool takes back

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** #519. It adds to D43.
- **Builds on:** Nothing.

## What changes, for a part that has an entry

| Today | What it will say |
| --- | --- |
| A release is trusted: whatever is given back by its class goes into the pool of that class | A pool takes back by its class only what it has built. Any other object is refused, and belongs to whoever has it |
| New | The pool records what it has built, and not who has it (D43). The record lets go of an object when the pool destroys it or lets go of it, and ends with the pool |

**One limit:** a class with only `__slots__` and no `__weakref__` can't be held weakly. Its pool goes by the
object's address, so after a leased object is dropped without being given back, a new object at the same address
can be taken.

## Its checks

1. Transfer a managed spell without its objects, and give back an object of the old pool by its class. It's refused.
   Not run.
2. Give back an object that the caller built, or one melded with `override`, by its class. Refused. Not run.
3. Leave a `with` block, and give back an object that was out during an ordinary transfer. Both go into the pool, as
   today. Not run.

## Why

- After one transfer without the objects, the new owner can lease an object built with the old owner's things, which
  may be closed by then, and no error says so (#519, run by melder_1).
- Turned down: leaving it, with the guide saying that such an object goes back by its `with` block (#519).
