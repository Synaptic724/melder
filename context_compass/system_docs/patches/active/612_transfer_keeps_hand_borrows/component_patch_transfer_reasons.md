<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: TransferOfOwnership and the ward's loans (#612)

- **From:** commit 57054c48f (Melder 0.2.8407). Not built.
- **Built from:** section 2 of #612, approved by the owner on 2026-12-31. #607 is held and not in it.

## Behavior (`src_components.md`: "Ownership Transfer", "ConduitWard and Contracts")
- The move of an index link (`transfer_of_ownership.py`) carries each version's own reasons (by hand, a dependency) to
  the loans at the new owner, and lends by id any version that the moved link doesn't hand over.
- A failed transfer puts everything back.

## Checks
A borrow by hand before and after the index link; a dependency; a version the link doesn't hand over; the default
transfer; a failed transfer.
