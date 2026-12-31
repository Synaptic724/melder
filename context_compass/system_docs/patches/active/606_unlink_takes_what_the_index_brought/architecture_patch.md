<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: unlinking an index takes what the index brought (#606)

- **From:** commit f0ebd736b (Melder 0.2.8405). Not built.
- **Built from:** section 2 of #606, with the proposed choice, approved by the owner on 2026-12-31.

## Behavior (`src_architecture.md`: borrowing)
- A version stays while something that brought it holds it: a borrow by hand (before or after the index link), a
  cluster's share or a dependency survives an unlink of the index, which takes only what the index alone brought.

## Boundaries
No new saved data, meld untouched. Removing one index member by hand stays refused while the index is linked.
