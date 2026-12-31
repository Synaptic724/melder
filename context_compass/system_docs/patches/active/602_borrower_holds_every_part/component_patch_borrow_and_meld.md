<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: the borrow calls and the meld gate (#602)

- **From:** commit c88118920 (Melder 0.2.8399). Not built.
- **Built from:** the strict plan in the comments of #602, approved by the owner on 2026-12-31. #600 closes with it.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "Meld Resolution Runtime")
- `Conduit.add_spell_to_contract` and `add_index_to_contract`: `link_dependencies` defaults to True.
- The meld gate's recheck of a borrowed class reads the borrower's Book, where it read the lender's since #580.

## Interface and failure modes
Changed: a borrow that was accepted is refused when a part is blocked or can't be lent; a meld of a borrowed class is
refused, naming the part, when the borrower doesn't hold one, also one that appeared after the borrow.

## Checks
A blocked part behind a plain borrow and behind an index; a part bound or borrowed by the lender afterwards; the cases
of #580 and #600; warm melds timed.
