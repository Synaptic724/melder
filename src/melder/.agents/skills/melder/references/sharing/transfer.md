# Handing a spell to another conduit

Read this when a spell, with the objects built from it, must move to another conduit.
Level: beginner to advanced.

Surface: `md.Spellbook`, `md.Conduit` (`transfer_spell_ownership`: `move_creations`, `include_dependencies`,
`force_unshare`; `get_conduit_by_spell_id`, `link`, `add_spell_to_contract`), `md.UnresolvedInputError`

The owner hands a spell over in a dynamic world. Afterwards the target owns it and the source can no longer meld it.

## Beginner: Move a spell and its object

```python
import melder as md


class Session:
    """State that must survive the handover."""


def main() -> None:
    """Move a spell from one conduit to another."""
    old_book = md.Spellbook()
    session_id = old_book.bind(spell=Session, existence="unique")
    old = old_book.conjure(dynamic=True, name="old")
    new = md.Spellbook().conjure(name="new")
    session = old.meld(Session)

    old.transfer_spell_ownership(spell=session_id, target_conduit=new)  # no link is needed
    print(new.meld(Session) is session)  # prints: True
    try:
        old.meld(Session)
    except KeyError:
        print("old no longer has Session")  # prints: old no longer has Session
    print(old.get_conduit_by_spell_id(session_id).name)  # prints: new
    new.cleanup()
    old.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: The parts stay behind unless you ask

`include_dependencies=True` also moves the direct parts the source owns. `move_creations=False` leaves the built
objects behind, so the target builds its own.

```python
import melder as md


class Repository:
    """A part."""


class Service:
    """Needs a repository."""

    def __init__(self, repository: Repository) -> None:
        """Keep the repository."""
        self.repository = repository


class Index:
    """A second part."""


class Search:
    """Needs an index."""

    def __init__(self, index: Index) -> None:
        """Keep the index."""
        self.index = index


def main() -> None:
    """Move one spell without its part and one with it."""
    book = md.Spellbook()
    book.bind(spell=Repository, existence="unique")
    service_id = book.bind(spell=Service, existence="unique")
    book.bind(spell=Index, existence="unique")
    search_id = book.bind(spell=Search, existence="unique")
    source = book.conjure(dynamic=True, name="source")
    target = md.Spellbook().conjure(name="target")

    source.transfer_spell_ownership(spell=service_id, target_conduit=target, move_creations=False)
    try:
        target.meld(Service)
    except md.UnresolvedInputError:
        print("target has no Repository")  # prints: target has no Repository

    source.transfer_spell_ownership(spell=search_id, target_conduit=target, include_dependencies=True)
    assert target.meld(Search).index is target.meld(Index)
    target.cleanup()
    source.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Loans follow only when you say so

A transfer ends every loan made by hand, unless you pass `force_unshare=False`: then borrowers hold it from the new
owner. The call returns a report of what it did.

```python
import melder as md


class Feed:
    """Borrowed by a client when it moves."""


class Alerts:
    """Borrowed too, and moved with its loan."""


def main() -> None:
    """Transfer two borrowed spells in both ways."""
    book = md.Spellbook()
    feed_id = book.bind(spell=Feed, existence="unique")
    alerts_id = book.bind(spell=Alerts, existence="unique")
    source = book.conjure(dynamic=True, name="source")
    target = md.Spellbook().conjure(name="target")
    client = md.Spellbook().conjure(name="client")
    source.link(client)
    target.link(client)
    client.add_spell_to_contract(spell_id=feed_id, conduit=source)
    client.add_spell_to_contract(spell_id=alerts_id, conduit=source)
    alerts = client.meld(Alerts)

    report = source.transfer_spell_ownership(spell=feed_id, target_conduit=target)
    print(len(report["borrowers"]))  # prints: 1
    try:
        client.meld(Feed)
    except KeyError:
        print("the loan of Feed ended")  # prints: the loan of Feed ended

    source.transfer_spell_ownership(spell=alerts_id, target_conduit=target, force_unshare=False)
    print(client.meld(Alerts) is alerts)  # prints: True
    client.cleanup()
    target.cleanup()
    source.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Dynamic world only: an automatic one raises `RuntimeError` (`[CONDUIT] Ownership transfer is disabled for the
  current frame posture.`).
- Only the owner transfers (`[CONDUIT] Transfer-ownership could not resolve the source spell on this conduit.`), and
  only to another root conduit of the same frame: a lesser target, the source itself or another frame raise.
- `move_creations=True` (the default) moves the built objects; a `unique` stays one object.
- The target cleans up what moved to it, the last to arrive first. When close order matters, move a graph one spell
  at a time, parts first.
- Parts left behind are closed when the source is cleaned up, also while a moved object still uses them.
- What the spell depends on stays with the source unless `include_dependencies=True`. A new build on the target
  without it raises `md.UnresolvedInputError`.

## Next

- [linking](linking.md) to share a spell instead of moving it.
- [../lifetimes/managed-pools](../lifetimes/managed-pools.md): a pooled spell moves with its pool.
