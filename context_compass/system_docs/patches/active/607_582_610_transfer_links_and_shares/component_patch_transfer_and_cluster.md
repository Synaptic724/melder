<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: TransferOfOwnership and ConduitCluster (#607, #582, #610)

- **From:** commit 164841dbc (Melder 0.2.8408). Not built.
- **Built from:** section 2 of #607, #582 and #610, approved by the owner on 2026-12-31, built as one change with
  #599 (below).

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

## Sharing by index or by spell id (#599, built with the rest)
`src_components.md`: "ConduitCluster Auto-Sharing", "ConduitCloud Registry", "ConduitWard and Contracts", the cluster's
saved record and the load. From section 2 of #599, approved by the owner on 2026-12-31.
- new: `create_cluster(name, share_by=)`: by SpellIndex by default, or `"spell_ids"`; it holds for the cluster's life, a
  save records it, and a saved cluster without it loads as by index.
- By index, a tool shared by hand follows its owner's versions, also after `add_and_share_spell`, and share-everything
  borrows all by index. By spell id, members stay on the version shared, and share-everything borrows all by spell id. A
  version that isn't active stays inactive by id; a block on a version or an index applies both ways.
- Shares, joins, stopping a share and the share-everything switch go by the setting; `ConduitWard`'s switch records which
  way it borrows. A later joiner of a loaded world gets the shares. Meld isn't touched.
- Checks: both ways for members and later joiners, a notch and back, blocks, stop, leave and delete, a loaded world, the
  parts off, a warm meld timed.
- What a cluster shares by itself (its cluster spells, or everything) follows notches and takes in later versions,
  binds and transfers: by index through the index, by spell id by lending the new ids too. Only a share of one spell by
  its id stays on that version.
