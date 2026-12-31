<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: TransferOfOwnership and ConduitCluster (#607, #582, #610)

- **From:** commit 164841dbc (Melder 0.2.8408). Not built.
- **Built from:** section 2 of #607, #582 and #610, approved by the owner on 2026-12-31, built as one change (#599 not
  in it).

## Behavior (`src_components.md`: "Ownership Transfer", "ConduitWard and Contracts", "ConduitCluster Auto-Sharing")
- `transfer_of_ownership.py`: index-link holders are enumerated as borrowers; the three places that make a link record
  the conduit that made it. The lines "Not recorded: a transfer's new link from a third member (#582)" and "a transfer
  leaves an index link behind when none of its versions is lent (#607)" go.
- `ConduitCluster.add_and_share_spell`: lends to the current members with or without the parts. A member that gets the
  class alone holds it, and its meld is refused, naming the part, until it holds one. A call's own `link_dependencies`
  counts for the members there then; a later joiner follows the cluster's setting.

## Checks
Kept and ended loans, a refused transfer that changes nothing, a transfer given back; the saved records after a transfer
and after one given back; both ways of sharing without parts, stopping the share, a share with parts unchanged.
