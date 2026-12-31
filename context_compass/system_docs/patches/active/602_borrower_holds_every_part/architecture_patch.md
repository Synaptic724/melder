<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a borrower holds every part it builds with (#602)

- **From:** commit c88118920 (Melder 0.2.8399). Not built.
- **Built from:** the strict plan in the comments of #602, approved by the owner on 2026-12-31. #600 closes with it.

## Behavior (`src_architecture.md`: borrowing, the meld-time validation gate)
- A borrower holds every part of what it builds. A plain borrow brings the parts that exist; a part that is blocked, or
  can't be lent, refuses the borrow.
- A meld judges a borrowed class against the borrower's Book, as the check does, so a part the borrower doesn't hold
  refuses the meld and names it.
- Ends: a borrower building with the lender's part (#580). A part that appears after the borrow isn't brought along; the
  borrower borrows it.

## Boundaries
Warm melds don't change; only the recheck branch does. Borrow permissions stay as they are (`read` builds like
`create`). Nothing lends a part on by itself when it appears later.
