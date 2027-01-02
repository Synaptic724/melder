# The conduit cloud: find conduits by name

Read this when code needs a conduit it was not handed.
Level: beginner to advanced.

Surface: `md.Spellbook`, `md.Conduit` (`get_conduit_cloud`, `conjure(name=...)`, `create_lesser_conduit(name=...)`,
`get_conduit_by_spell_id`, `link`, `add_spell_to_contract`), the cloud (`has_conduit_name`, `get_conduit_by_name`,
`find_conduit_id_by_name`, `get_conduit_by_id`, `list_conduit_names`, `count_conduits`, `frame_name`)

Every world (aetheric frame) has one cloud: a directory of its conduits. Reach it from any conduit; you never create
it. It works in automatic and dynamic worlds.

## Beginner: Look a conduit up by name

```python
import melder as md


def main() -> None:
    """Find root conduits by name."""
    billing = md.Spellbook().conjure(name="billing")
    audit = md.Spellbook().conjure(name="audit")

    cloud = audit.get_conduit_cloud()
    assert billing.get_conduit_cloud() is cloud  # one cloud per frame
    print(cloud.frame_name, cloud.count_conduits())  # prints: default 2
    print(cloud.has_conduit_name("billing"))  # prints: True
    assert cloud.get_conduit_by_name("billing") is billing
    assert cloud.get_conduit_by_id(billing.id) is billing
    print(cloud.find_conduit_id_by_name("shipping"))  # prints: None
    try:
        cloud.get_conduit_by_name("shipping")
    except ValueError as error:
        print(error)  # prints: Conduit with name shipping not found.
    audit.cleanup()
    billing.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Named child scopes come and go

A lesser conduit given a name is listed until it is cleaned up.

```python
import melder as md


def main() -> None:
    """Watch named job scopes in the cloud."""
    root = md.Spellbook().conjure(name="jobs")
    cloud = root.get_conduit_cloud()
    job = root.create_lesser_conduit(name="job-7")
    assert cloud.get_conduit_by_name("job-7") is job
    try:
        root.create_lesser_conduit(name="job-7")
    except ValueError as error:
        print(error)  # prints: Conduit with name job-7 already exists.
    print(cloud.list_conduit_names())  # prints: ('jobs', 'job-7')
    job.cleanup()
    print(cloud.list_conduit_names())  # prints: ('jobs',)
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Find the owner of a spell and borrow from it

Given only a `spell_id`, ask which conduit owns it, then link and borrow. Another world has its own cloud.

```python
import melder as md


class Rates:
    """Owned by a conduit the client never received."""


def main() -> None:
    """Locate a spell's owner by id and borrow the spell."""
    pricing_book = md.Spellbook()
    rates_id = pricing_book.bind(spell=Rates, existence="unique")
    pricing = pricing_book.conjure(dynamic=True, name="pricing")
    client = md.Spellbook().conjure(name="client")

    owner = client.get_conduit_by_spell_id(rates_id)
    print(owner.name)  # prints: pricing
    owner.link(client)
    client.add_spell_to_contract(spell_id=rates_id, conduit=owner)
    assert client.meld(Rates) is pricing.meld(Rates)

    batch = md.Spellbook(aetheric_frame="batch").conjure(name="client")  # the same name, another world
    print(batch.get_conduit_cloud().list_conduit_names())  # prints: ('client',)
    batch.cleanup()
    client.cleanup()
    pricing.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Conduit names are unique per frame: a second `billing` raises `ValueError`. An unnamed root is called `"default"`,
  so a second unnamed root in the same frame also fails (`Conduit with name default already exists.`).
- Give names at `conjure` or `create_lesser_conduit`; setting `conduit.name` later raises `RuntimeError`.
- A lesser conduit without a name is not listed.
- A lookup only borrows the conduit: whoever created it still cleans it up.
- `get_conduit_by_spell_id` with an unknown id raises `ValueError` (`Spell version ... not found in any conduit.`).
- `list_cloud_names()` lists conduit names; `list_cluster_names()` lists clusters.

## Next

- [linking](linking.md) once you have the other conduit.
- [clusters](clusters.md), which live on the cloud.
