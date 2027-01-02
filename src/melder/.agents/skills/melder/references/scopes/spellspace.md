# Spell spaces and conduit lineage

Read this when one unit of work needs its own objects without a new conduit, or a family of conduits must share one.
Level: beginner to expert.

Surface: `md.Existence.unique_per_spell_space`, `md.Existence.unique_per_conduit_lineage`, `md.Spellbook`,
`md.SpellBinder` (`as_unique_per_spell_space`), `md.Conduit` (`enter_spellspace`, `create_spellspace`,
`get_active_spellspace`, `prewarm_spellspaces`, `create_lesser_conduit`, `link`, `add_spell_to_contract`),
`md.SpellSpace` (`meld`, `purge`, `cleanup`)

## Beginner: One object per space

Meld through the space. The block's end disposes what the space holds.

```python
from typing import List

import melder as md


class Cart:
    """One per unit of work."""

    def __init__(self) -> None:
        """Start empty."""
        self.items: List[str] = []


def main() -> None:
    """Open two spaces, one after the other."""
    book = md.Spellbook()
    book.bind(spell=Cart, existence="unique_per_spell_space")
    conduit = book.conjure()
    with conduit.enter_spellspace() as space:
        cart = space.meld(Cart)
        cart.items.append("book")
        print(space.meld(Cart) is cart)  # prints: True
    with conduit.enter_spellspace() as space:
        print(space.meld(Cart).items)  # prints: []
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: What a space holds, and nesting

A space disposes its own objects, including `many` objects melded or injected in it. `unique` spells stay the
conduit's. Spaces nest.

```python
import melder as md


class Config:
    """One for all."""


class Cursor:
    """Closed when its space ends."""

    def __init__(self) -> None:
        """Start open."""
        self.closed = False

    def close(self) -> None:
        """Close."""
        self.closed = True


class Request:
    """One per space, with a cursor of its own."""

    def __init__(self, config: Config, cursor: Cursor) -> None:
        """Keep both."""
        self.config = config
        self.cursor = cursor


def main() -> None:
    """Meld, nest and purge inside spaces."""
    book = md.Spellbook()
    book.bind(spell=Config, existence="unique")
    book.bind(spell=Cursor, existence="many", disposal_method_names=["close"])
    md.SpellBinder(book).bind(Request).as_unique_per_spell_space().finalize()
    conduit = book.conjure()
    with conduit.enter_spellspace() as space:
        request = space.meld(Request)
        assert request.config is conduit.meld(Config)
        try:
            conduit.meld(Request)
        except RuntimeError:
            print("meld it through the space")  # prints: meld it through the space
        with conduit.enter_spellspace() as inner:
            assert conduit.get_active_spellspace() is inner
            assert inner.meld(Request) is not request
        spare = space.meld(Cursor)
        print(space.purge(spare, purge_all=False), spare.closed)  # prints: 1 True
    print(request.cursor.closed)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: One object per conduit family

`unique_per_conduit_lineage` is one object for a root and all its lesser conduits. A child's cleanup keeps it; a
borrowing root gets its own.

```python
import melder as md


class Ledger:
    """One per family."""


def main() -> None:
    """Share a ledger down a family, but not across roots."""
    book = md.Spellbook()
    ledger_id = book.bind(spell=Ledger, existence="unique_per_conduit_lineage")
    root = book.conjure(dynamic=True, name="family")
    child = root.create_lesser_conduit()
    ledger = child.meld(Ledger)
    assert child.create_lesser_conduit().meld(Ledger) is ledger
    child.cleanup()
    print(root.meld(Ledger) is ledger)  # prints: True

    other = md.Spellbook().conjure(name="other")
    root.link(other)
    other.add_spell_to_contract(spell_id=ledger_id, conduit=root)
    print(other.meld(Ledger) is ledger)  # prints: False
    other.cleanup()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: A space you close yourself

`create_spellspace` gives a space that you use directly and end with `cleanup()`. `prewarm_spellspaces` builds idle
spaces before traffic arrives.

```python
import melder as md


class Scratch:
    """One per space."""


def main() -> None:
    """Manage a space by hand."""
    book = md.Spellbook()
    book.bind(spell=Scratch, existence="unique_per_spell_space")
    conduit = book.conjure()
    print(conduit.prewarm_spellspaces(4))  # prints: 4
    space = conduit.create_spellspace()
    assert space.meld(Scratch) is space.meld(Scratch)
    print(conduit.get_active_spellspace())  # prints: None
    space.cleanup()  # done: don't use it again
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Meld a space spell through its space. `conduit.meld` raises `RuntimeError` (`... must be built from a
  spellspace.`), also inside the block; so does a lesser conduit under the root's space.
- A longer-lived spell cannot depend on a space spell: conjure raises `md.SpellbookValidationError`.
- Don't use a space after its block ends or after `cleanup()`. A space from `create_spellspace()` is not entered,
  so do not use it with `with`.
- Spaces are per thread: another thread does not see your active space.

## Next

- [../sharing/clusters](../sharing/clusters.md) for one object across several root conduits.
- [../lifetimes/managed-pools](../lifetimes/managed-pools.md) for pooled objects given back by hand.
