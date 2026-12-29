<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: link policies, the contract switch, and a refused bind

- **From:** commit c322bc468 (Melder 0.2.8369). Not built.
- **Built from:** the plan in part 2 of #419, first landing (#500, #422, #426, #482), approved by the owner on
  2026-12-29 with the seven choices as proposed.
- **Comes after:** the patch in `527_cluster_takes_back`, where the two meet in the ward and the cluster.

## Purpose and boundary
Unchanged. The meld path isn't touched. The rooms (#419, #421, #425, #428) are a later landing, after the access rules'
design is signed.

## Behavior (`src_components.md`: "ConduitWard and Contracts", the Policies subcomponent, "ConduitCluster Auto-Sharing",
the Conduit's contract calls, the loader's restore, Binding Pipeline; `src_architecture.md` where it says the same)
- `block_all` (#422): the conduit takes part in no contract - no link from either side, no cluster. It can be set only
  on a conduit with no link, no loan and in no cluster; `set_new_policy` refuses otherwise, and nothing is cut unasked.
- `whitelist_all` (#422): lends every spell for what the borrower asks, `create` or `read`. It can be set while links
  exist. A borrow that asks for `block` is refused, under `default` too.
- `inbound_only`, `outbound_only` (#426): say who may start a link; only the texts change.
- `disable_contract_mutation` (#482): the contract calls in `conduit.py` refuse the program's own adding and removing of
  contracts, never the cleanup: ending a root, leaving a cluster, severing and a transfer still remove them, and the
  cluster and the loader go around the switch.
- Restore: a saved link, loan or cluster membership of a `block_all` conduit, or a loan asked as `block`, is left out
  and named in the load report, where an all-or-nothing load would have failed.
- A bind refused by the Protocol check or by `Spell` itself (#500): the `SpellIndex` that it made is cleaned, or never
  made.

## Interface and failure modes
Breaking: a `block_all` conduit can't link; a borrow of `block` fails; contract calls fail when the switch is on; a
conduit leaves its cluster before it can set `block_all`.

## State, lifecycle, ordering
No new owner or lock.

## Validation
A test for each row of the plan's second table.

## Unknowns
1. The names of new refusals and report rows are read from the code at the merge.
