<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Spellbook Core

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Allowed by: entry Spellbook, "A call that isn't allowed here is refused with its reason, before anything has changed";
the cleanup law, "A borrower never ends what it borrowed".

## Behavior (#472)
- before: "`bind_inactive` takes a number or a text, which `bind` refuses, and in an automatic world runs the hooks
          before it refuses"
- after:  `bind_inactive` refuses `None`, numbers and texts with the errors of `bind`, and refuses an automatic world,
          before a transaction opens or a hook runs. Both ask one check.
- stays:  what it gives back for what it takes; its other refusals.

## State and cleanup (#493, #489)
- before: "its caching system ends the Book's logger, which it only borrows"
- after:  `CachingSystem` lets go of the Book's logger, and still ends one that it made itself.
- stays:  "It also ends a logger the caller passed in."
- after:  a scan's helper is cleaned up when the scan ends, also when it fails, from `Spellbook.scan` and
          `Conduit.scan`.

## Public change
- `bind_inactive` raises where it took a number or a text. The release note names it.

No change: locks, order of the teardown. Open: none.
