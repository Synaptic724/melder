<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: what was already made stays usable (#604)

- **From:** commit f0ebd736b (Melder 0.2.8405). Not built.
- **Built from:** section 2 of #604, approved by the owner on 2026-12-31.

## Behavior (`src_architecture.md`: borrowing, the meld-time validation gate, clusters)
- A loan that ends takes the means to make new objects, not the ones already made: what a conduit holds in its own
  creations is still handed out, also after leaving or deleting a cluster that shares everything, and for a class that
  takes what was lent through a `SpellContract`.
- Replaces the accepted line of #527 (D85) and row 6 of #518.

## Boundaries
Nothing new is made from a spell whose loan has ended; a share-everything cluster's own store and the meld path don't
change. A kept object can hold a closed one, as with a plain cluster today.
