<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Meld Resolution Runtime

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Behavior (#477)
- before: "Shared `Meld` core owns: (...) input-resolution cache"
- after:  the cache keeps its limit of 2,048 entries with several threads; only a lookup that isn't in it takes a lock.
  must hold: a lookup that is in the cache takes none.
- goes:   melds by distinct objects failing on several threads.

## Spell spaces (#481)
- `SpellSpaceMeld`'s dynamic doors run under the root conduit's ticket (Creations and SpellSpace).

No change: warm melds, results, errors otherwise. Validation: 8 threads that meld by distinct objects, past the limit.
Unknowns: none.
