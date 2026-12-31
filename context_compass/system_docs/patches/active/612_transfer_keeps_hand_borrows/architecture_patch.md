<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a transfer keeps why each version was borrowed (#612)

- **From:** commit 57054c48f (Melder 0.2.8407). Not built.
- **Built from:** section 2 of #612, approved by the owner on 2026-12-31. #607 is held and not in it.

## Behavior (`src_architecture.md`: ownership transfer, borrowing)
- A transfer that keeps loans keeps what was borrowed by hand or for a pulled class as borrowed for that reason, also
  beside an index link; until now an unlink at the new owner then took it away.
- A transfer that ends loans, the default, is as before.

## Boundaries
Borrow all's and a cluster's reasons go their own way, as today. Not in it: a transfer leaving an index link behind
when none of its versions is lent (#607).
