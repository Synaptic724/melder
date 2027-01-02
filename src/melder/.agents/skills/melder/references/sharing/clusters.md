# Clusters: one object for a group of conduits

Read this when several conduits must share one object as a group, or share everything they own.
Level: beginner to expert.

Surface: `md.Existence.unique_per_conduit_cluster`, `md.Spellbook`, `md.SpellBinder`
(`as_unique_per_conduit_cluster`), `md.Conduit` (`link`, `get_links`, `get_conduit_cloud`,
`get_spell_by_spell_id`, `bind_inactive`, `notch_spell`), the cloud (`create_cluster`, `add_conduit_to_cluster`,
`get_cluster`, `get_clusters_for_conduit`, `has_cluster_name`, `remove_conduit_from_cluster`, `delete_cluster`)
and the cluster (`elect_leader`, `unelect_leader`, `add_and_share_spell`)

A cluster is created on the frame's conduit cloud. A default cluster shares its members'
`unique_per_conduit_cluster` spells over the links you made, and makes them once a leader is elected.

## Beginner: One object for a team

Link, create the cluster, add the members, elect one of them.

```python
import melder as md


class Bus:
    """One message bus for the whole team."""


def main() -> None:
    """Share one bus between two conduits."""
    lead_book = md.Spellbook()
    md.SpellBinder(lead_book).bind(Bus).as_unique_per_conduit_cluster().finalize()
    lead = lead_book.conjure(dynamic=True, name="lead")
    member = md.Spellbook().conjure(name="member")
    lead.link(member)  # a default cluster shares over links: link before adding

    cloud = lead.get_conduit_cloud()
    cloud.create_cluster("workers")  # share_everything=False by default
    cloud.add_conduit_to_cluster(lead, "workers")
    cloud.add_conduit_to_cluster(member, "workers")
    try:
        lead.meld(Bus)
    except RuntimeError as error:
        print(error)  # prints: cluster_creations is disabled: no elected cluster leader.
    cloud.get_cluster("workers").elect_leader(lead.id)
    print(member.meld(Bus) is lead.meld(Bus))  # prints: True
    member.cleanup()
    lead.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Share everything

With `share_everything=True`, joining links the members and each borrows all that the others own, also later binds.

```python
import melder as md


class Catalog:
    """Owned by the first member."""


class Billing:
    """Bound by the second member after it joined."""


def main() -> None:
    """Share everything without linking by hand."""
    book = md.Spellbook()
    book.bind(spell=Catalog, existence="unique")
    first = book.conjure(dynamic=True, name="first")
    second = md.Spellbook().conjure(name="second")

    cloud = first.get_conduit_cloud()
    cloud.create_cluster("office", share_everything=True)
    cloud.add_conduit_to_cluster(first, "office")
    cloud.add_conduit_to_cluster(second, "office")
    print([conduit.name for conduit in second.get_links()])  # prints: ['first']
    assert second.meld(Catalog) is first.meld(Catalog)
    second.bind(spell=Billing, existence="unique")
    assert first.meld(Billing) is second.meld(Billing)

    cloud.remove_conduit_from_cluster(second, "office")  # leaving takes it all back
    try:
        second.meld(Catalog)
    except KeyError:
        print("second left the office")  # prints: second left the office
    second.cleanup()
    first.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Change the leader

The team's objects belong to the cluster, not to the leader: a new leader serves the same ones.

```python
import melder as md


class Ledger:
    """One per cluster."""


def main() -> None:
    """Move leadership and delete the cluster."""
    book = md.Spellbook()
    book.bind(spell=Ledger, existence="unique_per_conduit_cluster")
    first = book.conjure(dynamic=True, name="first")
    second = md.Spellbook().conjure(name="second")
    first.link(second)
    cloud = first.get_conduit_cloud()
    cloud.create_cluster("books")
    cloud.add_conduit_to_cluster(first, "books")
    cloud.add_conduit_to_cluster(second, "books")
    cluster = cloud.get_cluster("books")
    cluster.elect_leader(first.id)
    ledger = second.meld(Ledger)

    cluster.unelect_leader()  # no cluster objects are served until the next election
    cluster.elect_leader(second.id)
    print(first.meld(Ledger) is ledger)  # prints: True
    print(cloud.get_clusters_for_conduit(second.id))  # prints: ['books']
    cloud.delete_cluster("books")
    print(cloud.has_cluster_name("books"))  # prints: False
    second.cleanup()
    first.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: Share one spell by hand, by index or by spell_id

`add_and_share_spell` lends one spell to the members. It follows the owner's versions with the default
`share_by="indexes"`, and stays on the shared version with `share_by="spell_ids"`.

```python
import melder as md


class ModelA:
    """First version."""

    def name(self) -> str:
        """Return the version name."""
        return "model-a"


class ModelB:
    """Second version."""

    def name(self) -> str:
        """Return the version name."""
        return "model-b"


def main() -> None:
    """Switch versions under both ways of sharing."""
    book = md.Spellbook()
    a_id = book.bind(spell=ModelA, existence="many", spellframe="model", binding_name="main")
    owner = book.conjure(dynamic=True, name="owner")
    member = md.Spellbook().conjure(name="member")
    owner.link(member)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("research")  # share_by="indexes"
    cloud.add_conduit_to_cluster(owner, "research")
    cloud.add_conduit_to_cluster(member, "research")
    cloud.get_cluster("research").add_and_share_spell(owner, owner.get_spell_by_spell_id(a_id))
    index = owner.get_spell_by_spell_id(a_id).spell_index
    b_id = owner.bind_inactive(
        spell=ModelB, spell_index=index, existence="many", spellframe="model", binding_name="main",
    )
    owner.notch_spell(spell_index=index, spell_id=b_id)
    print(member.meld(spellframe="model", binding_name="main").name())  # prints: model-b

    cloud.delete_cluster("research")
    cloud.create_cluster("archive", share_by="spell_ids")
    cloud.add_conduit_to_cluster(owner, "archive")
    cloud.add_conduit_to_cluster(member, "archive")
    cloud.get_cluster("archive").add_and_share_spell(owner, owner.get_spell_by_spell_id(b_id))
    owner.notch_spell(spell_index=index, spell_id=a_id)
    try:
        member.meld(spellframe="model", binding_name="main")
    except KeyError:
        print("the shared version is no longer active")  # prints: the shared version is no longer active
    member.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Cluster names are unique per frame: `ValueError` (`Cluster with name workers already exists.`).
- Only `share_everything=True` links members on join. In a default cluster, link members first; a link made after
  joining shares nothing until `cloud.refresh_cluster_shares_for_conduit(owner)`.
- A default cluster shares `unique_per_conduit_cluster` spells and what they need; no leader, no objects.
- One leader at a time (`a leader is already elected`), and a conduit belongs to at most one cluster with a leader.
  Elect one of the members.
- A `share_everything` cluster refuses `add_and_share_spell`: block the spell on its owner instead.
- Only root conduits of a dynamic world join (`Conduit-cluster operations require a normal conduit.` or
  `... require dynamic mode.`). A spell bound with `permissions="block"` is not shared.

## Next

- [linking](linking.md) for what a link shares.
- [lending-control](lending-control.md) to block a shared spell.
- [../scopes/spellspace](../scopes/spellspace.md) for the scopes inside one conduit.
