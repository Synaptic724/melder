<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a cluster that shares everything (#584)

- **From:** commit 4e583c893 (Melder 0.2.8390). Not built.
- **Built from:** part 2 of #584 with its four picks and the architect's check, approved by the owner on 2026-12-30, and
  the design patch `518_cluster_shares_all` (approved the same day). Takes in #581.

## Behavior (`src_architecture.md`: "Cluster team store", borrowing, the meld-time validation gate, persistence)
- `create_cluster(name, share_everything=True)` makes a cluster whose members have what each other owns, without
  anybody linking them. The default stays today's cluster.
- It is built from links and borrow all by index, so late binds, notches, transfers and blocks need nothing new.
- A borrowed copy that gives a class two providers for a request that names none makes that class's next meld raise and
  name both. This holds for every borrowed copy, not only a cluster's.
- The cluster's kind and links are saved; a load makes no link the saved world didn't have. Record 6.4.0.

## Boundaries
Default clusters don't change. A conduit is in one cluster at most. A warm meld costs nothing more.
