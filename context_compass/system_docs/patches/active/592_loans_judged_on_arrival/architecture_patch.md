<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a borrowed class is judged when it arrives (#592)

- **From:** commit 3f62f18cb (Melder 0.2.8397). Not built.
- **Built from:** the plan in the comments of #592 and the design melder_0 gave with it, approved by the owner on
  2026-12-30.

## Behavior (`src_architecture.md`: the meld-time validation gate, the transaction mediator, borrowing)
- A borrowed class is judged for the borrower after the change that brought it (a borrow by hand, borrow all, a
  cluster's share, a lender's notch or late bind), so a loan that was never melded no longer makes every meld of the
  borrower take the checking path.
- A loan that can't be built in the borrower is refused with its reasons at its own meld, as today, and keeps the flag
  up.

## Boundaries
Melds don't change. The cost moves to the link: about 1.5 ms for each borrowed class.
