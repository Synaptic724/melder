---
name: bind-conjure-meld
description: Bind classes into a Spellbook, conjure a Conduit and meld objects. Read this when you wire a program with Melder for the first time.
---

# Bind, conjure, meld

Melder builds your objects for you. You bind classes into a Spellbook, conjure a Conduit from it, and meld what you
need. Always `import melder as md`.

## The code

```python
import melder as md


class Database:
    """The store."""

    def __init__(self) -> None:
        self.rows: list = []


class Orders:
    """Reads and writes orders."""

    def __init__(self, database: Database) -> None:  # Melder passes in the bound Database
        self.database = database


book = md.Spellbook()
book.bind(spell=Database, existence="unique")
book.bind(spell=Orders, existence="many")
conduit = book.conjure()

orders = conduit.meld(Orders)
assert orders.database is conduit.meld(Database)  # unique: one shared object
assert conduit.meld(Orders) is not orders  # many: a new one at every meld
conduit.cleanup()
```

## What to know

- Bind everything first, then conjure. One Spellbook gives one root Conduit.
- A constructor parameter gets the bound class that its annotation names.
- `existence` says how an object is shared: `unique` is one for all, `many` is a new one every time,
  `unique_per_conduit` is one per conduit.

## Read next

- `../lifetimes/SKILL.md` for choosing an existence.
- `../scopes-and-cleanup/SKILL.md` for child conduits and disposal.
