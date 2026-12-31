<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: an index link keeps its version (#605)

- **From:** commit 31841dc29 (Melder 0.2.8400). Not built.
- **Built from:** section 2 of #605, approved by the owner on 2026-12-31.

## Behavior (`src_architecture.md`: borrowing)
- A borrowed index keeps a version when another reason for it goes: a cluster takes its loan back, or a root that pulled
  it is released. Until now a meld by the index id then raised `KeyError`. Unlinking the index still releases its
  versions.

## Boundaries
No new data: the saved record and the meld path don't change. Not in it: unlinking an index drops a loan made by hand or
by a cluster (#606), and a transfer leaves an index link behind when none of its versions is lent (#607).
