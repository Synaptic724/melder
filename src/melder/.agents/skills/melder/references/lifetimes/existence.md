# Existence: how many objects, and who shares them

Read this when you choose `existence`, or an object is shared or rebuilt when you did not expect it.
Level: beginner to advanced.

Surface: `md.Spellbook` (`bind`, `conjure`, `cleanup`), `md.Existence`, `md.Conduit` (`meld`,
`create_lesser_conduit`, `link`, `add_spell_to_contract`, `get_conduit_cloud`), `md.SpellbookValidationError`

| existence | one object for |
| --- | --- |
| `"unique"` | the binding: shared by the root conduit and all its children |
| `"unique_per_conduit"` | each conduit |
| `"many"` | each meld, and each injected parameter |
| `"unique_per_conduit_lineage"` | a root and its children, not shared over links |
| `"unique_per_conduit_cluster"` | a cluster of linked conduits (dynamic mode) |
| `"unique_per_spell_space"` | a spell space: [spell spaces](../scopes/spellspace.md) |
| `"managed_spell_quantity"` | objects leased from a pool: [managed pools](managed-pools.md) |

## Beginner: unique, per conduit, many

Each `many` object has its own state, and two parameters of one `many` class get two objects.

```python
import melder as md


class Config:
    """Settings the whole program shares."""


class Session:
    """State that belongs to one conduit."""


class Basket:
    """A unit of work with its own items."""

    def __init__(self) -> None:
        """Start empty."""
        self.items: list = []


class Checkout:
    """Takes two baskets."""

    def __init__(self, current: Basket, saved: Basket) -> None:
        """Keep both."""
        self.current = current
        self.saved = saved


def main() -> None:
    """Meld each from a root conduit and a child of it."""
    book = md.Spellbook()
    book.bind(spell=Config, existence="unique")
    book.bind(spell=Session, existence=md.Existence.unique_per_conduit)  # the enum works too
    book.bind(spell=Basket, existence="many")
    book.bind(spell=Checkout, existence="many")
    root = book.conjure()
    child = root.create_lesser_conduit()
    print(child.meld(Config) is root.meld(Config))  # prints: True
    print(child.meld(Session) is root.meld(Session))  # prints: False
    print(child.meld(Session) is child.meld(Session))  # prints: True
    root.meld(Basket).items.append("apples")
    print(root.meld(Basket).items)  # prints: []
    checkout = root.meld(Checkout)
    print(checkout.current is checkout.saved)  # prints: False
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: A dependency may not be shorter-lived than its holder

A `unique` object would keep one conduit's `Session` after that conduit is gone, so `conjure` refuses it.

```python
import melder as md


class Session:
    """One per conduit."""


class Cache:
    """Keeps a Session."""

    def __init__(self, session: Session) -> None:
        """Keep it."""
        self.session = session


def main() -> None:
    """Show the refusal, then the fix."""
    book = md.Spellbook()
    book.bind(spell=Session, existence="unique_per_conduit")
    book.bind(spell=Cache, existence="unique")
    try:
        book.conjure()
    except md.SpellbookValidationError as error:
        print("scope_ordering_violation" in str(error))  # prints: True
    book.cleanup()  # releases both classes for a new Spellbook

    book = md.Spellbook()
    book.bind(spell=Session, existence="unique_per_conduit")
    book.bind(spell=Cache, existence="unique_per_conduit")
    conduit = book.conjure()
    print(conduit.meld(Cache).session is conduit.meld(Session))  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Lineage, one per family

Inside one tree of conduits it shares like `unique`. Over a [link](../sharing/linking.md) it does not: the other
conduit gets its own.

```python
import melder as md


class Catalog:
    """unique: the same object over a link."""


class Ledger:
    """lineage: one per family."""


def main() -> None:
    """Compare the two in a child and in a linked conduit."""
    book = md.Spellbook()
    catalog_id = book.bind(spell=Catalog, existence="unique", permissions="create")
    ledger_id = book.bind(spell=Ledger, existence="unique_per_conduit_lineage", permissions="create")
    owner = book.conjure(dynamic=True, name="owner")
    child = owner.create_lesser_conduit()
    print(child.meld(Ledger) is owner.meld(Ledger))  # prints: True

    other = md.Spellbook().conjure(name="other")
    owner.link(other)
    other.add_spell_to_contract(spell_id=catalog_id, conduit=owner)
    other.add_spell_to_contract(spell_id=ledger_id, conduit=owner)
    print(other.meld(Catalog) is owner.meld(Catalog))  # prints: True
    print(other.meld(Ledger) is owner.meld(Ledger))  # prints: False
    other.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: One per cluster

A cluster is a named group of linked conduits. It needs an elected leader before its objects can be built.

```python
import melder as md


class Bus:
    """One per cluster."""


def main() -> None:
    """Two linked conduits in one cluster share a bus."""
    owner_book = md.Spellbook()
    owner_book.bind(spell=Bus, existence="unique_per_conduit_cluster", permissions="create")
    owner = owner_book.conjure(dynamic=True, name="bus-owner")
    member = md.Spellbook().conjure(name="bus-member")  # later books are dynamic too
    owner.link(member)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("workers")
    cloud.add_conduit_to_cluster(owner, "workers")
    cloud.get_cluster("workers").elect_leader(owner.id)
    cloud.add_conduit_to_cluster(member, "workers")
    print(member.meld(Bus) is owner.meld(Bus))  # prints: True
    member.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Write a string or an `md.Existence` member. A wrong string raises `ValueError: Invalid value 'singleton' for enum
  Existence. Expected one of: [...]`.
- Functions and ready-made objects can only be `unique`.
- `unique` and lineage spells refuse a `unique_per_conduit` dependency, and `unique` refuses a lineage one:
  `md.SpellbookValidationError` at conjure, `[scope_ordering_violation]`.
- A longer-lived holder of a `many` object keeps that one object. If it has to be closed, see
  [cleanup and disposal](../scopes/cleanup-and-disposal.md).
- A cluster spell in automatic mode conjures, but its meld raises `RuntimeError: cluster_creations is disabled: no
  elected cluster leader.`
- The link and cluster programs need dynamic mode, which the first conjure picks: after a plain conjure, `dynamic=True`
  changes nothing ([dynamic mode](../sharing/dynamic-mode.md)).

## Next

- [Lesser conduits](../scopes/lesser-conduits.md)
- [Cleanup and disposal](../scopes/cleanup-and-disposal.md)
- [Clusters](../sharing/clusters.md)
- [Managed pools](managed-pools.md)
- [Spell spaces](../scopes/spellspace.md)
