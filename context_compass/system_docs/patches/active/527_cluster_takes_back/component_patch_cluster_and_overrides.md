<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: what a cluster lent goes back, and a star key on a class without dependencies

- **From:** commit e612b93ca (Melder 0.2.8369). Not built.
- **Built from:** the plans in part 2 of #527 and #542, approved by the owner on 2026-12-29. They land together.

## Purpose and boundary
Unchanged. The meld path isn't touched.

## Behavior, #527 (`src_components.md`: "ConduitCluster Auto-Sharing", "ConduitWard and Contracts";
`src_architecture.md`: "Cluster team store", "Root teardown: it leaves its cluster")
- A leave and both ways to end a cluster take back everything that carries the cluster's mark (the `cluster:<name>:`
  sources in a contract's details), over all contracts of the conduit: also a version that is parked by now, and a
  dependency that a third conduit lends. `cleanup()` does it in one CLUSTER_LEAVE window over all members, after the
  unelection and before it leaves the cloud's maps.
- A new internal method of ConduitWard gives back by mark. It drops what this conduit has built with it, as
  `_remove_spell_from_contract` does (D48), and ends no link, except one that a pull with dependencies made itself, once
  nothing else is lent over it. `Contract` gets a flag for that, and `_link` on an existing link clears it.
- `share_to_borrower` looks inside its window whether both are still members.
- What two conduits lend each other by hand stays, also when the cluster had lent the same.

## Behavior, #542 ("Override Key-Set Plans")
- A class without dependencies reads the keys with a star through `OverrideKeyResolver`, as the others do
  (`solo_overrides_codegen_creation_compiler.py`), with the same rules and errors.

## Interface and failure modes
After a leave the link stays, and an object built with what goes back isn't handed out any more. A deletion takes back
what it lent, so a member can no longer meld it.

## State, lifecycle, ordering
The flag belongs to the contract and ends with it. No new owner or lock.

## Validation
Each case of the plans as a test that fails first.

## Unknowns
1. Known limits, to be written down: after a load from a checkpoint, what a cluster lent counts as lent by hand (#548);
   a leave, join or election on another thread at the moment of a deletion can get an internal error (#549).
