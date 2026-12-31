<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a conduit in several clusters (#598)

- **From:** commit 1a20b3b33. Not built.
- **Built from:** section 2 of #598, approved by the owner on 2026-12-30 with the lent spell lent as today, and the
  design patch of `583_several_clusters` (a draft).

## Behavior (`src_architecture.md`: the cluster sections, cluster admission, the team store)
- A conduit can be in more than one cluster, and in at most one that has a leader. The others work as overlays: a
  cluster without a leader that shares its spells.
- A spell that is unique per cluster is built in the store of the borrower's cluster with a leader, and refused without
  one. So a conduit has at most one set of shared objects.
- A link knows who holds it: the program from `link()` until `sever_link()`, a cluster while both ends are its members,
  and a borrow that had to make it while something of it is on it. It is severed when its last holder lets go and
  nothing is on it.

## Boundaries
The meld path and the saved format don't change. Nothing changes for a conduit in one cluster.
