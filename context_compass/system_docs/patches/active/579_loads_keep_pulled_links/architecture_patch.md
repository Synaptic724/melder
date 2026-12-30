<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a load keeps the links a pull made (#579)

- **From:** commit 1bacaaf42 (Melder 0.2.8387). Not built.
- **Built from:** the plan in the comments of #579, approved by the owner on 2026-12-30, all three points.

## Behavior (`src_architecture.md`: borrowing, persistence and restore)
- A borrow with its dependencies records what it added: each contract it added to, and the borrower when it started a
  link. So a saved world holds pulled links and loans, which until now were lost or failed the load.
- A saved contract says whether only a pull made the link (`made_by_a_pull`), and a load sets that again.
- Record version 6.3.0 (6.2.0 is #569's). Older versions ignore the new key.
- For worlds saved before this: where a saved loan has no link, the load makes the link instead of failing. A loan
  that was never saved stays lost.

## Boundaries
No new component and no new public call. Nothing on the meld path.
