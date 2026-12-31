<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing, a shared index follows

- **Signed off:** By the owner, 2026-12-31: the plan of #599, section 2, with the cluster's setting. Built in 0.2.8409 (d24be3161);
  the sections on "today" below describe the code before it. Worked into the component design on 2026-12-31. The rule in one
  sentence and where the books are kept are not ruled, and wait.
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
| Promises | nothing | A cluster has a setting for how it shares: by SpellIndex, the default, or by spell id. It holds for the cluster's life and is saved; a saved cluster without it loads as by index (D100). |
| Promises | nothing | By index, a spell shared by hand is followed by every member, those there and those that join: a version that is added comes too, and a notch changes what they meld. Sharing everything borrows all by index. |
| Promises | nothing | By spell id, members keep the version shared, and a version that isn't active stays inactive. Sharing everything borrows all by spell id. |
| Promises | nothing | A member that joins later gets the same as the others. Stopping a share takes it all back. |
| Promises | nothing | What a cluster shares by itself, its cluster spells or everything, carries every change, a notch and a later bind, in either setting. Only a spell shared by hand by its id stays on its version (the owner, 2026-12-31, as melder_1 reported it). |
| Always holds | nothing | A version that the lender blocks never comes (D90). While it's active, the member has nothing in its place, and the error says why. |

**The owner's rule** (2026-12-31): a share by index gets the new version after a notch, a share by spell does too, and
only a share of an explicit spell id is refused after a notch to an id that wasn't provided.

**Today** (run on 2026-12-31): a borrow by index follows. A borrow by spell id is refused. A borrow that is handed the
spell itself is refused too, against the rule. `add_and_share_spell` takes a spell: a member that had it is refused,
against the rule, and one that joins after the notch gets the new version.

A cluster without share-everything doesn't carry a notch or a later bind of its cluster spells today (melder_1, run on
0.2.8408).

**The rule, in one sentence** (*proposed*; the owner is open to it, and hasn't ruled, 2026-12-31): a cluster only
adds its own loans on top of what a member holds, and leaving takes off only those. There is no state to save or
restore, because what the member asked for is never changed.

Run on 2026-12-31 on a cluster that shares everything (the member holds it, the owner notches to V2 while it's in):

| Before joining | As a member | After leaving |
| --- | --- | --- |
| Nothing | Melds V2 | Holds nothing |
| V1 by id | Melds V2 | Holds V1 only; refused until the owner is back on V1 or V2 is borrowed |
| V1 by index | Melds V2 | Still follows, melds V2 |
| V1 by id, `read` | Melds V2 | Holds V1 only, `read` again |

Leaving restores what can be borrowed, not what was built: stored objects stay (D98), and so does a `link()` (D97).

**How it's kept** (the owner's direction, 2026-12-31: copy the mechanics of borrow all, with low overhead; the
details are melder_architect's):

- A cluster without share-everything uses the same switch for each pair of members as one with it, limited to cluster
  spells. The switch records whether it goes by index or by id (D100).
- Changes reach members on the paths that borrow all uses: a bind, a new version, a notch, an unblock, a transfer in.
  No new path, and nothing on the meld path.
- Lending only its cluster spells, it also brings the parts each one needs, also a part that a new version adds (D99).
  Sharing everything brings them anyway.
- Cost: a spell that isn't a cluster spell is left out before any member is visited, and a Book with no such switch
  pays nothing new.
- What a member had before it joined is as it was after it leaves: its links, and what it borrowed by hand, by index or
  by id (D97). The cluster's switch adds its own reason to a loan and takes back only its own. A spell held by id before
  the join, and followed while a member, is at that id again after the leave.
- A link made between two members after they joined starts no sharing until a refresh, as today (run, 2026-12-31),
  unless the owner says otherwise.

**A plain borrow** outside a cluster, handed the spell or its id, keeps that version; only a borrow by index follows
(the owner, 2026-12-31). No change.

**Stays:** the call that shares a spell. The permissions, the blocks, the leader. Nothing on the meld path.

## Where a cluster keeps its books (being weighed; the owner, 2026-12-31: not ruled)

The question: the links between conduits carry what a cluster did, or the cluster has a ward of its own for it, laid
over the links. In both, a borrowed spell can stay in the member's Book, so melding doesn't change.

| | On the links (today) | In the cluster (a ward of its own) |
| --- | --- | --- |
| Record of a cluster's loan | A reason on each pair's link | One list in the cluster, per member |
| Leave | Each link drops the cluster's reasons (run: works) | The cluster takes back what its list holds; same result |
| Links, sharing everything | One for each pair: 10 members, 45 links | The same, unless members link only to the cluster: 10 |
| What a conduit carries | What the cluster did, on its links | Only the borrowed spells themselves |
| Save and load | As today | The cluster's record gains its list; Melder migrates nothing (D69) |
| Faults found so far | Were here: holders and marks (#598, #601) | New code, its faults unknown |
| Work | None | A rewrite of how both kinds of cluster lend and take back |
| Members linked only to the cluster | Not possible | Needs a new lookup in front of the Book, on the meld path |

melder_architect's recommendation: stay on the links for now. A ward of the cluster's own earns its place when the
cluster has to know something the links can't hold, such as which member built what, or when clusters grow large.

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
