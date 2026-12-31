<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing, a shared index follows

- **Signed off:** Not yet. This is a draft. The owner asked for it on 2026-12-30: a cluster shares chosen indexes and
  everyone gets them, and sharing by index is enough, without spell ids.
- **Worked in:** nothing yet.
- **The owner's direction since** (2026-12-31, #599 section 3; the plan is still to come): a cluster chooses how it
  shares, by index (the default) or by spell id, for shares by hand and for a cluster that shares everything. By id
  works as borrowing by id does today. That changes D95 once it's built.
- **For the plan** (run, 2026-12-31): borrow all by spell ids and by indexes behave the same after a notch, a newly
  added version, a blocked version and a notch back, so the setting differs for a cluster that shares everything only
  in index moves. A blocked version is already kept from an index borrower (D90, D94).
- **Comes from:** #583, and D33 (a borrower follows the lender's index).
- **Builds on:** `518_cluster_shares_all` and `583_several_clusters`.

## What changes

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | A cluster that shares one spell shares its index: every member gets it, the ones there and the ones that join, and follows it. A version that is added comes too, and a notch changes what every member melds. |
| Promises | nothing | Taking the share back, or leaving, takes the index and every version of it. |
| Always holds | nothing | A version that the lender blocks never comes (D90). While it's active, the member has nothing in its place, and the error says why. |

**Today** (run on 2026-12-30 and again on 2026-12-31): after `add_and_share_spell`, a new version is added to the
index and notched to. A member that already had the share is then refused: it was lent one version by its id, which
is parked. That is how a borrow by id works, and no fault (the owner, 2026-12-31). What differs: a member that joins
afterwards gets the new version, because the cluster keeps the share by its index and lends whatever is active at the
join. A cluster that shares everything follows the notch, for both.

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
- **D33** says that a borrower by index follows the lender. A share by hand lends one version by its id, so D33
  doesn't speak of it (corrected 2026-12-31).
- **Index only:** sharing by index takes every version and follows notches; a second loan by spell id would add nothing
  to the set, only loans to make and undo at every join and bind.
