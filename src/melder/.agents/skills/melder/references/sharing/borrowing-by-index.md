# Borrowing by index, borrowing everything and giving back

Read this when a borrower must follow the owner's new versions, borrow many spells at once, or give loans back.
Level: intermediate to advanced.

Surface: `md.Spellbook`, `md.Conduit` (`link`, `add_spell_to_contract`, `add_index_to_contract`,
`remove_index_from_contract`, `borrow_all_indexes`, `borrow_all_spell_ids`, `stop_borrowing_all`,
`add_spells_to_contract`, `remove_spells_from_contract`, `remove_root_from_contracts`, `transaction`,
`bind_inactive`, `notch_spell`, `get_spell_by_spell_id`, `get_all_spells_in_contracts`,
`get_contracted_conduits`), `md.Spell.spell_index`

An index holds the versions of one spell; one of them is active. `add_spell_to_contract` borrows one version. An
index loan borrows the index, so the borrower follows whichever version the owner makes active.

## Intermediate: Follow the owner's new version

```python
from typing import Protocol

import melder as md


class Greeter(Protocol):
    """What callers ask for."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class PlainGreeter:
    """The version bound first."""

    def greet(self) -> str:
        """Greet plainly."""
        return "hello"


class WarmGreeter:
    """A new version staged while the program runs."""

    def greet(self) -> str:
        """Greet warmly."""
        return "welcome"


def main() -> None:
    """Borrow one way by index and the other by spell_id, then switch versions."""
    owner_book = md.Spellbook()
    first_id = owner_book.bind(spell=PlainGreeter, existence="many", spellframe=Greeter, binding_name="main")
    owner = owner_book.conjure(dynamic=True, name="owner")
    follower = md.Spellbook().conjure(name="follower")
    pinned = md.Spellbook().conjure(name="pinned")
    owner.link(follower)
    owner.link(pinned)
    index = owner.get_spell_by_spell_id(first_id).spell_index
    follower.add_index_to_contract(index=index, conduit=owner)
    pinned.add_spell_to_contract(spell_id=first_id, conduit=owner)

    second_id = owner.bind_inactive(  # staged, not yet active; bound the same way as the first
        spell=WarmGreeter, spell_index=index, existence="many", spellframe=Greeter, binding_name="main",
    )
    owner.notch_spell(spell_index=index, spell_id=second_id)  # now it is the active version
    print(follower.meld(spellframe=Greeter, binding_name="main").greet())  # prints: welcome
    try:
        pinned.meld(spellframe=Greeter, binding_name="main")
    except KeyError:
        print("the spell_id loan does not follow")  # prints: the spell_id loan does not follow

    follower.remove_index_from_contract(index_id=index.id, conduit=owner)
    follower.cleanup()
    pinned.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Borrow everything a conduit owns

`borrow_all_indexes` takes every spell the lender owns, also what it binds later, except blocked ones. Loans you made
by hand stay when you stop. `borrow_all_spell_ids` does the same, holding each version by its `spell_id`.

```python
import melder as md


class Config:
    """Borrowed by hand before borrow-all."""


class Reader:
    """Only borrow-all brings it."""


class Vault:
    """Bound so that no conduit can borrow it."""


class Auditor:
    """Bound after borrow-all."""


def main() -> None:
    """Borrow all, see a late bind arrive, give back what borrow-all brought."""
    owner_book = md.Spellbook()
    config_id = owner_book.bind(spell=Config, existence="unique")
    owner_book.bind(spell=Reader, existence="unique")
    owner_book.bind(spell=Vault, existence="unique", permissions="block")
    owner = owner_book.conjure(dynamic=True, name="store")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)
    client.add_spell_to_contract(spell_id=config_id, conduit=owner)

    client.borrow_all_indexes(conduit=owner)
    owner.bind(spell=Auditor, existence="unique")
    print(client.meld(Auditor) is owner.meld(Auditor))  # prints: True
    try:
        client.meld(Vault)
    except KeyError:
        print("a blocked spell never comes")  # prints: a blocked spell never comes
    print([conduit.name for _, conduit in client.get_contracted_conduits()])  # prints: ['store']

    print(client.stop_borrowing_all(conduit=owner))  # prints: True
    assert client.meld(Config) is owner.meld(Config)  # the hand loan stays
    try:
        client.meld(Reader)
    except KeyError:
        print("Reader given back")  # prints: Reader given back
    client.borrow_all_spell_ids(conduit=owner)
    assert client.meld(Reader) is owner.meld(Reader)
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Borrow and give back in batches

The batch verbs and every single-loan removal run inside a `"link"` transaction that names both conduits.

```python
import melder as md


class Repository:
    """Part of the service."""


class Service:
    """Uses the repository."""

    def __init__(self, repository: Repository) -> None:
        """Keep the repository."""
        self.repository = repository


class Clock:
    """A second, unrelated spell."""


def main() -> None:
    """Borrow two spells at once, then give one back with its parts."""
    owner_book = md.Spellbook()
    owner_book.bind(spell=Repository, existence="unique")
    service_id = owner_book.bind(spell=Service, existence="unique")
    clock_id = owner_book.bind(spell=Clock, existence="unique")
    owner = owner_book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)

    with client.transaction("link", conduits=[client, owner]):
        added = client.add_spells_to_contract([service_id, clock_id], conduit=owner)
    assert added == {service_id: True, clock_id: True}

    with client.transaction("link", conduits=[client, owner]):
        client.remove_root_from_contracts(root_spell_id=service_id, conduit=owner)  # its parts go too
    try:
        client.meld(Repository)
    except KeyError:
        print("Repository went with Service")  # prints: Repository went with Service
    assert client.meld(Clock) is owner.meld(Clock)  # still borrowed
    with client.transaction("link", conduits=[client, owner]):
        client.remove_spells_from_contract(spell_ids=[clock_id], conduit=owner)
    assert client.get_all_spells_in_contracts() is None  # nothing borrowed any more
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `add_spell_to_contract`, `add_index_to_contract`, the borrow-all verbs and `remove_index_from_contract` run on their
  own. `add_spells_to_contract`, `remove_spell_from_contract`, `remove_spells_from_contract` and
  `remove_root_from_contracts` outside a link transaction raise `RuntimeError`
  (`[CONDUIT] Contract mutation requires an active link transaction. ...`).
- While you borrow all from a lender, giving back one of its loans raises `RuntimeError` (`... borrows all from
  conduit ... Call stop_borrowing_all first.`).
- Borrow-all with another permission while it is on raises `RuntimeError`; call `stop_borrowing_all` first.
- A staged version must be bound like the first one: same spellframe and `binding_name`. Else `ValueError`
  (`bind_inactive refused: SpellIndex ... keeps the binding its first version was bound with ...`).
- Only the owner stages and notches, on its own index.

## Next

- [linking](linking.md) for the basics.
- [lending-control](lending-control.md) to stop lending a spell while loans stand.
