<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a transfer moves or ends every loan of the spell

- **From:** commit 1288eb51b (Melder 0.2.8372). Not built.
- **Built from:** the plan in part 2 of #552, with #557, approved by the owner on 2026-12-30 with both choices as
  proposed.

Allowed by the promise: "with `force_unshare=False`, whoever borrowed the spell, or its index, holds it from the new
owner afterward, with the same permission. When the new owner can't lend to one of them, the transfer is refused before
anything changes. A cluster lends it from the new owner when the new owner is a member, and otherwise its members no
longer have it."

## Purpose and boundary
All in the transfer step. The default `force_unshare=True` still ends borrowers.

## Behavior (`src_components.md`: "Ownership Transfer", "Flow: Transfer Spell Ownership", "ConduitWard Contract Graph",
"ConduitCluster Auto-Sharing"; `src_architecture.md`: "Sequence: Transfer Spell Ownership", "Failed transfer", "Managed
pools" only if it names borrowers)
- The transfer looks for borrowers of every version in the index, an index borrower and a parked version's borrower
  included, and holds all of them for its whole span; a borrower whose root is just ending doesn't refuse it. The
  default mode ends those too (#557).
- `_repoint_borrowers` moves each loan: off the old owner, and lent from the new one over a link in the same direction,
  with the same permission; a parked version is held as exactly that version. Today it asks the new owner to borrow from
  the borrower and passes over the refusal.
- The preflight refuses a borrower that the new owner can't lend to (also of a dependency, with `include_dependencies`),
  naming each and why; nothing has changed.
- The target's own earlier loan of the spell ends, in both modes.
- Clusters: their loans of the spell are taken back and the old owner leaves their list; when the new owner is a member,
  the cluster lends from it inside the transfer, through the ward's calls, so there is no second transaction to block,
  also when the caller holds one. To lend, a member that held the spell (or the old owner) gets a link to the new owner
  in the direction of its old link. A failed lending is named in the result under `cluster_members_without_it`; when the
  new owner is no member, the members no longer have it, and the result names them.
- A borrower that holds it by hand and through the cluster: the loan by hand moves, and the cluster's is lent again
  under the new owner's name, so that a later leave takes it back.
- A move that fails partway gives every loan back to the old owner; a borrower's built objects stay.

## Interface and failure modes
new: the refusal for a borrower that can't be moved. The result names members that don't have the spell.

## State, lifecycle, ordering
The cluster lends inside the transfer (melder_1, 2026-12-30). No new owner or lock.

## Validation
A test per row of the plan's table, the refusal and the rollback; eight stand-in tests that expect the reversed call are
rewritten.

## Unknowns
1. The names of new report fields and refusals are read from the code at the merge.
