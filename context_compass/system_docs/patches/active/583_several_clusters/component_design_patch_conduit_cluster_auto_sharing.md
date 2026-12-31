<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing, several clusters for one conduit

- **Signed off:** Not yet. This is a draft. The owner agreed to the idea on 2026-12-30 (#583), and asked that it be
  tested before it's built. Lines marked (the owner) are what the owner said; lines marked (*proposed*) are the
  architect's. Row 10 and the link rule under the table are signed off (the owner, 2026-12-31, #598).
- **Worked in:** 2026-12-31, at 0.2.8402: rows 1 to 6, 8 and 10 and the link rule, into the component design (D97).
  Row 9 stands as D96. Waiting: what is kept after a share-everything leave and by a `SpellContract` (#604).
- **Comes from:** #583.
- **Builds on:** `518_cluster_shares_all`.

## The idea

A conduit can belong to several clusters: one with a leader, for the objects of its role, and any number without one,
which share their spells as overlays. So there can be a base of general spells, and overlays with special skills and
finer tools on top, and joining one gives all of its tools at once.

## Promises

| # | It will say | Whose |
| --- | --- | --- |
| 1 | A conduit can be in more than one cluster. | the owner |
| 2 | Many clusters may have leaders. A conduit is in at most one of those. Its other clusters are overlays. | the owner |
| 3 | A spell that is unique per cluster is used only in a cluster with a leader, as today. So a conduit has at most one set of shared objects, and meld doesn't change. | the owner |
| 4 | Joining an overlay that shares everything gives its spells, and leaving takes them back. | the owner |
| 5 | Joining a cluster with a leader is refused to a conduit that is in another one with a leader, and says which to leave first. | the owner |
| 6 | Electing a leader is refused while a member is in another cluster with a leader, and names the member. | the owner |
| 7 | Withdrawn (2026-12-30, with the plan of #598, as melder_1 reported it): an overlay lends a unique-per-cluster spell as any cluster does today. It's built in the borrower's own cluster with a leader, and refused without one. | *proposed* |
| 8 | Leaving a cluster takes back only what that cluster brought. Nothing is let go from the store of the cluster with the leader: what it holds stays unless it is purged. | the owner, as melder_1 reported it, correcting an earlier report |
| 9 | Two overlays that offer one interface raise at the next meld of a class that names none (D96). No overlay wins over another. | *proposed* |
| 10 | A link that you made with `link()` stays until you call `sever_link()`. A cluster's hold on a link goes when the conduit leaves that cluster. | the owner |

**A link knows who holds it** (the owner, 2026-12-31; `sdd_links.md`): your `link()` holds it until your
`sever_link()`, each cluster that has both its ends holds it, also before it has lent anything over it, and a
borrow that had to make it holds it while something of it is on it. It's severed when the last holder lets go and
nothing is on it. *Why:* a link remembers one cluster today, so leaving that one leaves an empty link for good, and
leaving the other can cut a link that is still needed (melder_1's trials on #583).

## What was run

At 0.2.8390, on a throwaway copy with the limit of one cluster removed: a conduit `w` in a cluster with a leader and
in an overlay.

- `w` used the object of its cluster with the leader, as it should.
- **Row 7:** `w` borrowed a unique-per-cluster spell through the overlay, and built it into the store of its own
  cluster with the leader, although the owner of that spell can't use it at all.
- **Row 8:** when `w` left the overlay, it lost the objects of its cluster with the leader: a leave shuts a conduit's
  one window, whichever cluster it's for.

## To test before there is a plan

- Rows 5 and 6, also with joins and elections from several threads at once.
- Leave, delete, a member torn down and a leader stepping down, for a cluster with a leader and for an overlay.
- Two overlays and one cluster with a leader; a link that two clusters use is cut only when neither needs it.
- A saved and loaded world with several memberships.
- A warm meld timed: nothing on the meld path changes.

## Settled

- **No overlay is declared** (2026-12-30). An overlay is a cluster that has no leader. The owner's rule is about the
  conduit: it can't be in two clusters that have leaders. So rows 5 and 6 hold at both doors, joining and electing,
  and each check and its change are under one lock (two joins at once got past separate checks in 192 of 200 rounds,
  melder_1 on #583).
- **A lent spell that needs a unique-per-cluster one** (the owner, 2026-12-30): lent as today. It builds that one in
  the borrower's own cluster with a leader, and is refused when the borrower has none. From #602 (the owner,
  2026-12-31) the borrower also has to hold that one; a borrow brings it by default, and without it the meld is refused.
- **A cluster that gets its leader after its members joined** gives them its unique-per-cluster spells then, as today
  (*proposed*, the architect).

