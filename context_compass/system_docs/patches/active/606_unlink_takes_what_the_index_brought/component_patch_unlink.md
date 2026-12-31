<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitWard, loans beside an index link (#606)

- **From:** commit f0ebd736b (Melder 0.2.8405). Not built.
- **Built from:** section 2 of #606, with the proposed choice, approved by the owner on 2026-12-31.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "An index link keeps its version")
- A borrow or a share records its own reason also when the index lends the version already.
- `_remove_index_from_contract` removes only the versions that have no other reason. The line "unlinking an index drops
  a loan made by hand or by a cluster (#606)" goes.

## Checks
A borrow by hand before and after the index link, a cluster's share; after the unlink each loan still ends its own way;
transfers as before; save and load.
