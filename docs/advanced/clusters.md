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

## Share everything the members have

A cluster made with `share_everything=True` needs no links and no marked spells: each member gets every spell that each
other member owns, and what it binds later.

```python
cloud.create_cluster("team", share_everything=True)
cloud.add_conduit_to_cluster(orders, "team")
cloud.add_conduit_to_cluster(billing, "team")   # each now melds what the other owns
```

A join links the newcomer with each member, in a direction that both link policies allow, and borrows all by index both
ways, so late binds, notches, transfers and [blocks](../intermediate/permissions.md) work as they do with borrow all.
What you linked or borrowed by hand stays yours.

- Two members that can't be linked, such as two `inbound_only` ones, get nothing of each other. The join still adds the
  member, and raises a `RuntimeError` that names them.
- A `block_all` conduit may join. It gives only what it whitelisted, and gets what the others give.
- `add_and_share_spell` and `remove_and_strip_spell` are refused, and a spell that the cluster brought can't be given
  back on its own. Block it on the conduit that owns it instead.
- When a shared spell gives a class a second provider for a parameter that names none, the class's next meld raises
  `SpellbookValidationError` and names both. Name the one you want with a `SpellMap`. This holds for every borrowed
  spell, also one borrowed by hand.
- A `unique` is its owner's one object for every member, a `unique_per_conduit` is one for each member, and a
  `unique_per_conduit_cluster` is one for the cluster, served by its elected leader.
- A saved world keeps the cluster's kind and links, and a load makes no link that the saved world didn't have.

## Leave a cluster, or delete it

`remove_conduit_from_cluster` takes one conduit out, and `delete_cluster` ends the
cluster for all of them. Either way, whoever goes gives back everything that the
cluster has lent it: the shared spells, and what they need. After that, a meld of one
of them raises `KeyError`.

An object of a conduit's own that was built with a shared one is still handed out,
and nothing new is built from the shared spell. A class that takes it through a
`SpellContract` raises instead, and in a cluster that shares everything, such objects
aren't handed out again. The conduit's own objects aren't closed, but a deleted cluster
closes its shared objects, so a kept object can hold a closed one. See
[what a borrower keeps when a loan ends](../intermediate/ownership.md#what-a-borrower-keeps-when-a-loan-ends).

A leave also cuts the links between the conduit and the others in the cluster, unless
something else is lent over them. Link them again before the conduit comes back,
otherwise it's served nothing. A cluster that shares everything ends only the links
that it made itself, and links again when a conduit joins again.

When the cluster is deleted, the links between its conduits stay, except those that a
cluster that shares everything made. So they can make another cluster at once. What
you've lent yourself stays in both cases.

A join, leave, election, unelection or refresh that meets the deletion of its
cluster is refused with a `RuntimeError` and changes nothing; one that started
first finishes first, and the deletion waits for it.
