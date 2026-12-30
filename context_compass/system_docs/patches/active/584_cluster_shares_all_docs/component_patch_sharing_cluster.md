<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitCluster, ConduitCloud, the ward, meld and the restore (#584)

- **From:** commit 4e583c893 (Melder 0.2.8390). Not built.
- **Built from:** part 2 of #584 with its four picks and the architect's check, approved by the owner on 2026-12-30, and
  the design patch `518_cluster_shares_all` (approved the same day). Takes in #581.

## Behavior (`src_components.md`: "ConduitCluster Auto-Sharing", "ConduitCloud Registry", "ConduitWard and Contracts",
"Meld Resolution Runtime", the restore and record version)
- A join links the newcomer with each member, in a direction both link policies allow and where no link is there, and
  switches borrow all by index on both ways as the cluster's own. So `stop_borrowing_all` doesn't end the cluster's, a
  leave doesn't end yours, and what was borrowed by hand stays.
- A join that can't give something still adds the member, then raises naming who didn't get what.
- A leave takes back what the cluster brought and cuts only the links the cluster made, once empty; `delete_cluster`
  does so for everyone. What was built with a spell that is gone isn't handed out again, and isn't closed.
- A `block_all` member may join: it gives only what it whitelisted and gets what the others give.
- Meld: a borrowed copy that gives a class two providers for a request without a name raises at that class's next meld,
  through the recheck that runs after a notch.

## Interface and failure modes
new: `share_everything=` on `create_cluster`. On a sharing cluster `add_and_share_spell` and `remove_and_strip_spell`
are refused and say to block instead; a single shared spell can't be given back; the room command `create_cluster`
keeps making today's kind. Changed for others: a class that two borrowed providers reach now raises until it names one.

## Checks
The design patch's checks: each way of ending a membership (leave, delete, teardown, a cluster with a leader), what was
built after a leave and a deletion, joins beside binds, notches, transfers, blocks and melds, and a load.
