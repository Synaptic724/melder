<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: index links move with a transfer, links are recorded, shares reach members (#607, #582, #610)

- **From:** commit 164841dbc (Melder 0.2.8408). Not built.
- **Built from:** section 2 of #607, #582 and #610, approved by the owner on 2026-12-31, built as one change with
  #599 (below).

## Behavior (`src_architecture.md`: ownership transfer, persistence, clusters)
- The holder of an index link counts as a borrower in a transfer, also when no version is lent: kept loans move the link
  to the new owner (refused, as for any borrower, when the link policies keep the new owner from it); a transfer that
  ends loans ends it.
- A transfer records every link it makes, as `link()` does.
- A spell shared in a cluster without its parts reaches the current members too.
- #599: a cluster shares by SpellIndex by default, or by spell id (`share_by=`), and keeps that over a save; by index
  a hand-shared tool now follows its owner's versions. It changes D95.
