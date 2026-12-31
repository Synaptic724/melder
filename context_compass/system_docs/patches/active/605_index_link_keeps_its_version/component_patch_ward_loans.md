<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitWard, links and loans (#605)

- **From:** commit 31841dc29 (Melder 0.2.8400). Not built.
- **Built from:** section 2 of #605, approved by the owner on 2026-12-31.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "ConduitWard Contract Graph")
- `_give_back_over_link` and `_remove_root_from_contracts` ask `_find_governing_index_link` before they drop a loan with
  its last reason, as `_end_borrow_all_loans` does: a loan that an index link covers loses only the reason that goes.

## Checks
A cluster that shares everything and a plain cluster, a released root, a loan by hand released as a root, each then a
meld by index id and an unlink; borrow all and transfers as before; save and load.

## Docs that users read
The cluster guide's "a leave gives back everything that the cluster has lent" gets this exception.
