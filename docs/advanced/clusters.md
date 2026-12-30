# Share one instance across a cluster

Prerequisites: [dynamic linking](../intermediate/dynamic-linking.md) and
[permissions](../intermediate/permissions.md). A named cluster groups dynamic
conduits for `unique_per_conduit_cluster` resolution.

The saved cluster lesson remains **Intermediate 25**, its original location.
Its topic belongs here as well, so both guides point to the same lesson.

## Establish the sharing structure

The example binds a cluster bus with `create` permissions, conjures two named
conduits, and links them. It creates the cluster through the cloud, adds the owner,
elects the owner as leader, and then adds the second member.

Leader election matters: the shared creations store belongs to the cluster, and it is
served only while a leader is elected. Membership alone does not serve it. A leader
change keeps the shared object, and deleting the cluster disposes it. Links matter
too: the sharing contracts use the relationship between the conduits.

The final assertion checks that both members resolve the **same bus object**.
Use that identity check when adapting the pattern, not merely the membership list.

## Leave a cluster, or delete it

`remove_conduit_from_cluster` takes one conduit out, and `delete_cluster` ends the
cluster for all of them. Either way, whoever goes gives back everything that the
cluster has lent it: the shared spells, and what they need. After that, a meld of one
of them raises `KeyError`.

An object of a conduit's own that was built with a shared one isn't handed out again.
Its next meld says what is missing, or builds a new object once the conduit is back in
a cluster.

A leave also cuts the links between the conduit and the others in the cluster, unless
something else is lent over them. Link them again before the conduit comes back,
otherwise it's served nothing.

When the cluster is deleted, the links between its conduits stay. So they can make
another cluster at once. What you've lent yourself stays in both cases.

A join, leave, election, unelection or refresh that meets the deletion of its
cluster is refused with a `RuntimeError` and changes nothing; one that started
first finishes first, and the deletion waits for it.
