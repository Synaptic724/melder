<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitWard, the end of a loan (#604)

- **From:** commit f0ebd736b (Melder 0.2.8405). Not built.
- **Built from:** section 2 of #604, approved by the owner on 2026-12-31.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "ConduitCluster Auto-Sharing", "Creations and
SpellSpace")
- Where a loan ends (the share-everything drop, and the paths that reach `SpellContract` consumers) the classes are
  still marked to be checked at their next build, and their stored objects stay. A new loan still lets go, so a consumer
  is built with what is new.

## Checks
Each way a loan ends, for both cases: the stored object is handed out, something new that needs it is built with it, a
new one is refused, and all is closed at the conduit's end. The tests of #527 and #584 that expect the drop change.
