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

## Read these two now

Before you write code that imports `melder`, read [how it fits together](references/start/how-it-fits.md) and
[rules and errors](references/start/rules.md). Read every other page when your task needs it.

## Find what you need

| You want to | Read | Level |
| --- | --- | --- |
| **Start here** | | |
| Understand the parts and their life | [How it fits together](references/start/how-it-fits.md) | beginner |
| Know the rules and read the first errors | [Rules and errors](references/start/rules.md) | beginner |
| Learn Melder in order | [The learning path](references/start/learning-path.md) | beginner to expert |
| **Binding** | | |
| Register a class, a function or an object you built | [Binding](references/binding/bind.md) | beginner to intermediate |
| Have two implementations of one thing, or group spells | [Names, frames and addresses](references/binding/names-and-frames.md) | beginner to intermediate |
| Chain the options of a registration | [SpellBinder](references/binding/spellbinder.md) | intermediate |
| Have classes declare their own registration | [Scanning](references/binding/scanning.md) | intermediate |
| Run code when objects are built or registered | [Hooks](references/binding/hooks.md) | intermediate to advanced |
| **How objects are shared** | | |
| Decide what is shared and what is new | [Existence](references/lifetimes/existence.md) | beginner to advanced |
| Pool objects that are leased and given back | [Managed pools](references/lifetimes/managed-pools.md) | beginner to expert |
| **Getting objects** | | |
| Get objects out of a conduit | [Melding](references/resolving/meld.md) | beginner to intermediate |
| Have a class receive its dependencies | [Constructor injection](references/resolving/injection.md) | beginner to advanced |
| Pass values in at meld time, or swap one object deep in a graph | [Overrides](references/resolving/overrides.md) | intermediate to expert |
| **Scopes and cleanup** | | |
| Give each request, job or thread its own objects | [Lesser conduits](references/scopes/lesser-conduits.md) | beginner to advanced |
| Close resources when a scope or the program ends | [Cleanup and disposal](references/scopes/cleanup-and-disposal.md) | beginner to advanced |
| Have objects per unit of work, or one per conduit family | [Spell spaces](references/scopes/spellspace.md) | beginner to expert |
| **Sharing between conduits** | | |
| Add, replace or remove spells after conjure | [Dynamic mode](references/sharing/dynamic-mode.md) | beginner to expert |
| Use another conduit's spells | [Linking](references/sharing/linking.md) | beginner to expert |
| Follow new versions, borrow everything or give loans back | [Borrowing by index](references/sharing/borrowing-by-index.md) | intermediate to advanced |
| Depend on what another conduit provides later | [Late binding](references/sharing/late-binding.md) | beginner to advanced |
| Decide who may borrow a spell, or which conduits may link | [Permissions](references/sharing/permissions.md) | beginner to expert |
| Stop lending a spell on loan, or lend one from a closed conduit | [Lending control](references/sharing/lending-control.md) | intermediate to expert |
| Share one object, or everything, among several conduits | [Clusters](references/sharing/clusters.md) | beginner to expert |
| Move a spell and its objects to another conduit | [Transfer](references/sharing/transfer.md) | beginner to advanced |
| Find a conduit by name, or the owner of a spell | [The conduit cloud](references/sharing/conduit-cloud.md) | beginner to advanced |
| **Configuration** | | |
| Set teardown names, compile workers or timeouts | [Spellbook configuration](references/configuration/spellbook-configuration.md) | beginner to expert |
| Trace melds and conduits from a configuration | [Hooks from a configuration](references/configuration/hooks.md) | intermediate to advanced |
| Hook a running conduit, or watch links and loans | [Hooks on conduits, melds and links](references/configuration/conduit-hooks.md) | advanced to expert |
| **Errors** | | |
| Know why bind or conjure raised | [Errors from bind and conjure](references/errors/bind-and-conjure.md) | beginner to intermediate |
| Know what meld and cleanup raise, and what to catch | [Errors from meld and cleanup](references/errors/meld-and-cleanup.md) | beginner to advanced |

## Rules that hold everywhere

- `import melder as md`, and use only `md.` names.
- Bind, then `conjure()`. Binding after it raises `RuntimeError`, unless the world is dynamic: its first conjure passed
  `dynamic=True`.
- A Spellbook conjures one conduit, and conduit names are unique per world (`"default"` unless you give one).
- Melding what isn't bound raises `KeyError`.
- A constructor parameter receives the spell its annotation names when that class is bound bare and the parameter has
  no default.

Each page holds whole programs that run as they stand and print what their comments say. `md.__skills__.path` is the
skills folder, so a page reads as
`(md.__skills__.path / "melder/references/<folder>/<page>.md").read_text(encoding="utf-8")`.
