<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitWard and the restore (#579)

- **From:** commit 1bacaaf42 (Melder 0.2.8387). Not built.
- **Built from:** the plan in the comments of #579, approved by the owner on 2026-12-30, all three points.

## Behavior (`src_components.md`: "ConduitWard and Contracts" with its Contract Graph, the Crystallizer's restore and
record version)
- `ConduitWard._link_spell_dependencies`: at the end of a pull that succeeded, records each contract it added to, and
  the borrower's conduit when it started a link. A failed pull is taken back as today and records nothing new.
- The contract record gains `made_by_a_pull`, from the contract's own mark; a load sets the mark again, so deleting a
  cluster cuts such a link as before the save.
- The load: two conduits with a saved loan and no saved link are linked, and the load goes on.

## Failure modes
Changed: a load that raised "No contract found for conduit ID ..." for such a save now succeeds.

## Order with other work
Built on top of #569 if that lands first; #569 takes record 6.2.0 and changes one line of `_link_spell_dependencies`.

## Checks
A borrow with dependencies, the same with one more borrow from that lender, with a link made by hand first, and then a
cluster's deletion; the cluster share; both load drivers; a failed pull; a transfer that pulls; an old record.
