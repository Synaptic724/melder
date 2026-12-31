<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: an index link keeps only what it would hand over (#609)

- **From:** commit 7b9fe6d74 (Melder 0.2.8404). Not built.
- **Built from:** section 2 of #609, approved by the owner on 2026-12-31.

## Behavior (`src_architecture.md`: borrowing)
- When a loan loses its last reason, an index link keeps it only for a version that the link would hand over with its
  permission, not for every version the index lists. So a refused borrow, a given-back borrow, a cluster leave and a
  stopped borrow all no longer leave the borrower melding such a version.

## Boundaries
Nothing on the meld path, no new data, saved worlds as before. Refusing a hand borrow or a hand removal of an index
member stays as it is.
