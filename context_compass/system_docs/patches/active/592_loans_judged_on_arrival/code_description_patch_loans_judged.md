<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Code description patch: order of the judging (#592)

- **From:** commit 3f62f18cb (Melder 0.2.8397). Not built.
- **Built from:** the plan in the comments of #592 and the design melder_0 gave with it, approved by the owner on
  2026-12-30.

## Order
1. A change adds or reactivates a borrowed copy and registers the callback under its key; the same key registers once.
2. The root session commits and releases its claims; only then do the callbacks run. An aborted session runs none.
3. A late bind of a lender has no session: the ward calls it after it has lent.
4. The judging claims the borrower's Book as a check does, and each lender's Book shared, so a lender's change waits for
   it. It takes each compiled class as its first meld would; it raises nothing, and a class it doesn't judge stays owed.

## Checks
Warm melds timed after each way of borrowing, a loan that lacks a part, a notch of a lent index, cluster joins.
