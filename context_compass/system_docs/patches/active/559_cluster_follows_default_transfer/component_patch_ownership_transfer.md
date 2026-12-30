<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a default transfer moves the cluster's list and loans

- **From:** commit c4b5c7296 (Melder 0.2.8374). Not built.
- **Built from:** the plan in part 2 of #559, approved by the owner on 2026-12-30 with its sentence for the design.

Allowed by the sentence: "after a transfer, with or without `force_unshare`, a cluster lends the spell from the new
owner when the new owner is a member, and otherwise its members no longer have it."

## Purpose and boundary
Only the default mode changes; `force_unshare=False` works like this already.

## Behavior (`src_components.md`: "Ownership Transfer", "Flow: Transfer Spell Ownership", "ConduitCluster Auto-Sharing";
`src_architecture.md`: "Sequence: Transfer Spell Ownership")
- "That is with `force_unshare=False`; with the default the loans end as before, and the cluster's list still names the
  old owner."
  after: in both modes the transfer takes a cluster's loans back before the default ends the loans made by hand, and
  lends from the new owner after that; the list names the new owner when it is a member, and the old owner comes off.
- A member that the new owner can't lend to loses the spell; the report names it, and the transfer isn't refused.
- A member that borrowed it by hand as well loses the loan by hand and keeps the cluster's.
- When the new owner leaves the cluster, it comes off the list and the members lose the spell.

## Interface and failure modes
With the default, a cluster's loan now follows the spell. The report's `cluster_members_without_it` is filled under the
default too.

## State, lifecycle, ordering
The order matters: lending before the default's ending took the old owner's new loan away again (the plan's first
trial).

## Validation
A test per row of the plan's table.

## Unknowns
None.
