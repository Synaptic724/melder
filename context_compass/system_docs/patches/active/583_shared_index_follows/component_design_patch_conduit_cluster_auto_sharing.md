<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing, a shared index follows

- **Signed off:** Not yet. This is a draft. The owner asked for it on 2026-12-30: a cluster shares chosen indexes and
  everyone gets them, and sharing by index is enough, without spell ids.
- **Worked in:** nothing yet.
- **Under investigation** (the owner, 2026-12-31, as melder_1 reported it on #599): a setting of a cluster for how its
  shares by hand go, by index (members follow) or by id (they stay on the version). Not decided, and no default yet.
  By id isn't "usable old version" today: once the lender notches away, the borrowed version is parked and can't be
  melded until it's notched back (D33), and a class that takes it is refused (D99).
- **Comes from:** #583, and D33 (a borrower follows the lender's index).
- **Builds on:** `518_cluster_shares_all` and `583_several_clusters`.

## What changes

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | A cluster that shares one spell shares its index: every member gets it, the ones there and the ones that join, and follows it. A version that is added comes too, and a notch changes what every member melds. |
| Promises | nothing | Taking the share back, or leaving, takes the index and every version of it. |
| Always holds | nothing | A version that the lender blocks never comes (D90). While it's active, the member has nothing in its place, and the error says why. |

**Known difference today** (run on 2026-12-30, a cluster without a leader, two linked conduits): after
`add_and_share_spell`, a new version is added to the index and notched to. A member that already had the share is then
refused ("has it on loan, but not the version its lender has active"), and one that joins afterwards gets the new
version. A cluster that shares everything follows the notch, for both.

**Stays:** the call that shares a spell. A cluster that shares everything borrows by index, as today, and doesn't add
spell ids. The permissions, the blocks, the leader. Nothing on the meld path.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New |
| --- | --- | --- |
| Follows | Share a spell, add a version, notch. Every member that had it melds the new version, and so does one that joins later | new |
| Follows | Notch back. Every member melds the first version again | new |
| Blocked | The new version is blocked by the lender. A member's meld is refused with the reason, and works after a notch back | new |
| Taken back | Stop sharing, or leave. The member's meld says it isn't there, and nothing stays lent | new |
| Saved | A saved and loaded world follows a notch in the same way | new |
| Cost | A warm meld isn't slower | new |

## From which day it counts

From the change that builds it. Shares that exist then follow.

## Why

- **The owner wants chosen indexes shared, and everyone to get them** (2026-12-30).
- **D33** already says that a borrower follows the lender's index. A hand-shared spell lends one version.
- **Index only:** sharing by index takes every version and follows notches; a second loan by spell id would add nothing
  to the set, only loans to make and undo at every join and bind.
