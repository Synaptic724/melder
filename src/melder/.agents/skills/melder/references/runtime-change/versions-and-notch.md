# Versions and notch

Read this when you replace a class in a running world and want to switch back if the new one is wrong.

Level: beginner to advanced.

Surface: `bind_inactive()`, `notch_spell()`, `add_to_spell_index()`, `remove_from_spell_index()`,
`cleanup_spell()`, `meld(spell_index_id=...)`, `md.SpellIndex`, `md.SpellbookValidationError`,
`md.SpellIdCollisionError`

A `SpellIndex` holds the versions of one spell, and one of them is active. `bind_inactive()` adds a version without
using it; `notch_spell()` makes a version the active one. Both need a dynamic world.

## Beginner: stage a version, switch to it, switch back

```python
"""Goal: stage a second version of a spell, switch to it, and switch back."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every version is bound under: the address, which never moves."""

    rate: int


class PriceV1:
    """Version 1."""

    rate: int = 100


class PriceV2:
    """Version 2."""

    rate: int = 250


def main() -> None:
    """Bind, stage, notch, roll back."""
    book = md.Spellbook()
    first = book.bind(spell=PriceV1, spellframe=Pricing, existence="unique")
    conduit = book.conjure(dynamic=True, name="root")
    active = conduit.get_spell_by_spell_id(first)
    assert active is not None
    index: md.SpellIndex = active.spell_index
    old = conduit.meld(spellframe=Pricing)
    # Stage: bound the way the first version was (same frame and binding_name); not used yet.
    second = conduit.bind_inactive(spell=PriceV2, spell_index=index, spellframe=Pricing, existence="unique")
    assert index.spells_in_index() == {first, second} and conduit.meld(spellframe=Pricing) is old

    conduit.notch_spell(spell_index=index, spell_id=second)  # switch; the version itself is checked here, not all of it
    assert conduit.meld(spellframe=Pricing).rate == 250
    assert conduit.meld(spell_index_id=index.id).rate == 250  # "whatever is active in this index"
    try:
        conduit.meld(spell_id=first)  # a parked version is not built
        raise AssertionError("expected KeyError")
    except KeyError as error:
        assert "parked" in str(error)
    conduit.notch_spell(spell_index=index, spell_id=first)  # rolling back is the same call
    assert conduit.meld(spellframe=Pricing) is old  # its object was kept
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- A spell_id is the SHA256 of the class's code. `bind_inactive()` returns it; `book.registered_spell_id(cls)` asks
  for it without binding. A notch to the active version does nothing.

## Intermediate: who sees the new version

```python
"""Goal: what picks up a notch: new builds and index borrowers, not stored objects or spell_id borrowers."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every version is bound under."""

    rate: int


class PriceV1:
    """Version 1."""

    rate: int = 100


class PriceV2:
    """Version 2."""

    rate: int = 250


class Till:
    """A new one at every meld."""

    def __init__(self, price: Pricing) -> None:
        """Keep the price."""
        self.price = price


class Register:
    """One, kept."""

    def __init__(self, price: Pricing) -> None:
        """Keep the price."""
        self.price = price


def main() -> None:
    """Notch in the owner, then look from everywhere."""
    book = md.Spellbook()
    first = book.bind(spell=PriceV1, spellframe=Pricing, existence="unique")
    book.bind(spell=Till, existence="many")
    book.bind(spell=Register, existence="unique")
    owner = book.conjure(dynamic=True, name="owner")
    follower = md.Spellbook().conjure(dynamic=True, name="follower")
    pinned = md.Spellbook().conjure(dynamic=True, name="pinned")
    owner.link(follower)
    owner.link(pinned)
    active = owner.get_spell_by_spell_id(first)
    assert active is not None
    index = active.spell_index
    follower.add_index_to_contract(index=index, conduit=owner)  # borrows the index
    pinned.add_spell_to_contract(spell_id=first, conduit=owner)  # borrows this one version
    register = owner.meld(Register)

    second = owner.bind_inactive(spell=PriceV2, spell_index=index, spellframe=Pricing, existence="unique")
    owner.notch_spell(spell_index=index, spell_id=second)
    assert owner.meld(Till).price.rate == 250  # built now: the new version
    assert owner.meld(Register) is register and register.price.rate == 100  # built before: keeps the old one
    assert follower.meld(spellframe=Pricing).rate == 250  # an index loan follows
    try:
        pinned.meld(spellframe=Pricing)  # a version loan does not
        raise AssertionError("expected KeyError")
    except KeyError as error:
        assert "follow a notch" in str(error)
    owner.notch_spell(spell_index=index, spell_id=first)
    assert pinned.meld(spellframe=Pricing).rate == 100
    pinned.cleanup()  # borrowers first
    follower.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

- `borrow_all_indexes()` and `borrow_all_spell_ids()` follow too: both hold the new version.

## Advanced: a broken version, moving versions, retiring them

```python
"""Goal: get back from a broken version, split it off and move it back, then dispose versions for good."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every version is bound under."""

    rate: int


class PriceV1:
    """The working version."""

    rate: int = 100


class PriceBroken:
    """Asks for a price, which is itself."""

    rate: int = 0

    def __init__(self, price: Pricing) -> None:
        """Keep it."""
        self.price = price


class PriceBare:
    """A version bound for another address."""


class Till:
    """Built on the price."""

    def __init__(self, price: Pricing) -> None:
        """Keep it."""
        self.price = price


class PriceCycle:
    """Needs the till, which needs the price."""

    rate: int = 0

    def __init__(self, till: Till) -> None:
        """Keep it."""
        self.till = till


def main() -> None:
    """Notch a broken version, get back, move it out and in, dispose."""
    book = md.Spellbook()
    first = book.bind(spell=PriceV1, spellframe=Pricing, existence="unique")
    book.bind(spell=Till, existence="many")
    conduit = book.conjure(dynamic=True, name="root")
    active = conduit.get_spell_by_spell_id(first)
    assert active is not None
    index = active.spell_index
    broken = conduit.bind_inactive(spell=PriceBroken, spell_index=index, spellframe=Pricing, existence="unique")
    try:
        conduit.notch_spell(spell_index=index, spell_id=broken)  # switches, then reports
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError as error:
        assert "notch back to" in str(error)  # the first line names the version to return to
    assert index.selected_spell_id == broken  # nothing was undone, and its melds raise the same way
    conduit.notch_spell(spell_index=index, spell_id=first)  # the way out
    assert conduit.meld(spellframe=Pricing).rate == 100

    # A cycle through another class passes the notch: only a meld or validate_resolution() finds it.
    cycle = conduit.bind_inactive(spell=PriceCycle, spell_index=index, spellframe=Pricing,
                                  existence="unique")
    conduit.notch_spell(spell_index=index, spell_id=cycle)  # returns
    try:
        conduit.meld(spellframe=Pricing)
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError:
        conduit.notch_spell(spell_index=index, spell_id=first)
    conduit.cleanup_spell(spell_id=cycle)

    try:
        conduit.bind_inactive(spell=PriceBare, spell_index=index, existence="unique")  # no spellframe
        raise AssertionError("expected ValueError")
    except ValueError as error:
        assert "keeps the binding" in str(error)
    try:
        conduit.bind_inactive(spell=PriceBroken, spell_index=index, spellframe=Pricing, existence="unique")
        raise AssertionError("expected SpellIdCollisionError")
    except md.SpellIdCollisionError as error:
        assert error.spell_id == broken  # the same code is the same spell

    conduit.remove_from_spell_index(spell_id=broken, source_index=index)  # only a parked version moves
    split = conduit.get_spell_by_spell_id(broken)
    assert split is not None and split.spell_index.id != index.id and index.spells_in_index() == {first}
    try:
        conduit.notch_spell(spell_index=split.spell_index, spell_id=broken)
        raise AssertionError("expected RuntimeError")
    except RuntimeError as error:
        assert "held by spell_id" in str(error)  # the first index still serves this address
    conduit.add_to_spell_index(spell_id=broken, target_index=index)

    try:
        conduit.cleanup_spell(spell_id=first)  # the active version while another is parked
        raise AssertionError("expected RuntimeError")
    except RuntimeError as error:
        assert "active member" in str(error)
    conduit.cleanup_spell(spell_id=broken)  # gone for good
    conduit.cleanup_spell(spell_id=first)  # the last version: the index goes with it
    assert conduit.get_spell_by_index_id(index.id) is None
    assert book.registered_spell_id(PriceV1) is None  # free to bind again
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- `notch_spell(..., validate=False)` switches without checking; the version's first direct meld or
  `validate_resolution()` checks it. Use it to notch several and check once.

## Rules and errors

- `RuntimeError`: these calls in an automatic world; moving an active version; splitting out an index's only version;
  notching to an address that another spell holds; disposing the active version while others are parked; a notch
  from a constructor or hook of a meld it would have to wait for.
- `ValueError`: a version bound another way than the index; both or neither of `spell` and `spell_id`; a version
  this Spellbook does not own, or one of another index. `TypeError`: a wrong argument type.
- `md.SpellIdCollisionError`: this code is already registered; `error.spell_id` names it.
- `md.SpellbookValidationError`: the notched version fails its check. It is active and broken: notch back.
- A notch does not prove that the version can be built: a cycle through another class, something unbound or a
  constructor that raises shows at its first meld. Meld it before you call it good, and notch back if it fails.

## Next

- [Transactions](../runtime-change/transactions.md): what a notch holds while it switches.
- [Live rewiring](../runtime-change/live-rewiring.md): links and hot swaps in a running world.
- [Incidents and validation](../introspection/incidents-and-validation.md): read what a broken version left behind.
