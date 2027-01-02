---
name: melder
description: Use the Melder Python package (import melder as md) - bind classes and functions into a Spellbook, conjure conduits, meld objects with their dependencies filled in, choose how objects are shared, and clean them up. Read it before you write or change code that imports melder.
---

# Melder

Melder builds your program's objects for you. You bind classes and functions into a Spellbook, conjure a conduit from it,
and meld what you need: Melder fills in each object's dependencies and keeps track of what it built. It needs Python 3.14
or newer, built for the free-threaded 3.14t.

```text
Spellbook            what can be built: classes, functions and ready objects, each bound with how it is shared
  Conduit            conjured from a Spellbook; you meld objects out of it
    lesser conduit   a child scope with its own per-conduit objects
```

## The smallest program

```python
import melder as md


class Database:
    """The store."""

    def __init__(self) -> None:
        """Start with no rows."""
        self.rows: list = []


class Orders:
    """Reads and writes orders."""

    def __init__(self, database: Database) -> None:
        """Keep the Database that Melder passes in."""
        self.database = database


def main() -> None:
    """Bind, conjure, meld, clean up."""
    book = md.Spellbook()
    book.bind(spell=Database, existence="unique")
    book.bind(spell=Orders, existence="many")
    conduit = book.conjure()

    orders = conduit.meld(Orders)
    assert orders.database is conduit.meld(Database)  # unique: one shared object
    assert conduit.meld(Orders) is not orders  # many: a new one at every meld
    print("orders share one database:", conduit.meld(Orders).database is orders.database)  # True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules that hold everywhere

- `import melder as md`, and use only `md.` names.
- Bind, then `conjure()`. Binding after it raises `RuntimeError`, unless you conjured with `dynamic=True`.
- A Spellbook conjures one conduit; a second `conjure()` raises `RuntimeError`.
- Melding what isn't bound raises `KeyError`.
- A constructor parameter receives the bound class that its annotation names.

## Pages

The pages are under `references/`, in folders by subsystem. `md.__skills__.path` is the skills folder, so a page
reads as `(md.__skills__.path / "melder/references/<folder>/<page>.md").read_text(encoding="utf-8")`.
