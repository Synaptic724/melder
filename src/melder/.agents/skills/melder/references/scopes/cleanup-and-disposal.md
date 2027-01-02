# Cleanup and disposal

Read this when your objects hold connections or files, or you shut down a program or a scope.
Level: beginner to advanced.

Surface: `md.Spellbook` (`bind`), `md.Conduit` (`cleanup`, `purge`, `enter_lesser_conduit`)

## Beginner: Say what to close

`disposal_method_names` lists the methods to call on the binding's objects when their conduit is cleaned up.

```python
import melder as md


class Log:
    """Collects close calls."""

    def __init__(self) -> None:
        """Start empty."""
        self.calls: list = []


class Database:
    """A shared connection."""

    def __init__(self, log: Log) -> None:
        """Keep the log."""
        self.log = log

    def close(self) -> None:
        """Close."""
        self.log.calls.append("database closed")


class Writer:
    """A resource with two steps."""

    def __init__(self, database: Database) -> None:
        """Keep the database."""
        self.database = database

    def flush(self) -> None:
        """Flush."""
        self.database.log.calls.append("writer flushed")

    def close(self) -> None:
        """Close."""
        self.database.log.calls.append("writer closed")


def main() -> None:
    """Meld, shut down, and read what was closed."""
    book = md.Spellbook()
    book.bind(spell=Log, existence="unique")
    book.bind(spell=Database, existence="unique", disposal_method_names=["close"])
    book.bind(spell=Writer, existence="many", disposal_method_names=["flush", "close"])
    conduit = book.conjure()
    conduit.meld(Writer)
    log = conduit.meld(Log)
    conduit.cleanup()  # closes what it built and cleans the Spellbook too
    print(log.calls)  # prints: ['writer flushed', 'writer closed', 'database closed']


if __name__ == "__main__":
    main()
```

## Beginner: The shape of a program

One function binds and conjures; the rest of the program only melds; a `with` block shuts everything down.

```python
import melder as md


class DbPool:
    """A shared resource."""

    def __init__(self) -> None:
        """Open."""
        self.closed = False

    def close(self) -> None:
        """Close."""
        self.closed = True


class Handler:
    """One per request."""

    def __init__(self, pool: DbPool) -> None:
        """Borrow the pool."""
        self.pool = pool


def build_world() -> md.Conduit:
    """The one place that binds and conjures."""
    book = md.Spellbook()
    book.bind(spell=DbPool, existence="unique", disposal_method_names=["close"])
    book.bind(spell=Handler, existence="many")
    return book.conjure()


def main() -> None:
    """Application code only melds."""
    with build_world() as conduit:
        pool: DbPool = conduit.meld(DbPool)
        print(conduit.meld(Handler).pool is pool, pool.closed)  # prints: True False
    print(pool.closed)  # prints: True


if __name__ == "__main__":
    main()
```

## Intermediate: Free objects early with purge

`purge` closes and forgets objects while the conduit keeps working; later melds build new ones.

```python
import melder as md


class Buffer:
    """Closed by purge or cleanup."""

    def __init__(self) -> None:
        """Open."""
        self.closed = False

    def close(self) -> None:
        """Release."""
        self.closed = True


def main() -> None:
    """Close one object, then all the others of the binding."""
    book = md.Spellbook()
    book.bind(spell=Buffer, existence="many", disposal_method_names=["close"])
    conduit = book.conjure()
    first, second, third = conduit.meld(Buffer), conduit.meld(Buffer), conduit.meld(Buffer)
    print(conduit.purge(first, purge_all=False), first.closed, second.closed)  # prints: 1 True False
    print(conduit.purge(Buffer), second.closed, third.closed)  # prints: 2 True True
    print(conduit.meld(Buffer).closed)  # prints: False
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Resources of long-lived objects

A `unique` object outlives child scopes, so give it `unique` resources.

```python
import melder as md


class Connection:
    """A closable resource."""

    def __init__(self) -> None:
        """Open."""
        self.closed = False

    def close(self) -> None:
        """Close."""
        self.closed = True


class Cache:
    """Lives as long as the program."""

    def __init__(self, connection: Connection) -> None:
        """Keep the connection."""
        self.connection = connection


def main() -> None:
    """A unique connection stays open when the child scope that built it ends."""
    book = md.Spellbook()
    book.bind(spell=Connection, existence="unique", disposal_method_names=["close"])
    book.bind(spell=Cache, existence="unique")
    root = book.conjure()
    with root.enter_lesser_conduit() as scope:
        cache = scope.meld(Cache)
    print(cache.connection.closed)  # prints: False
    root.cleanup()
    print(cache.connection.closed)  # prints: True


if __name__ == "__main__":
    main()
```

## Rules and errors

- The methods take no arguments and run in the order given. Within one conduit the newest objects are closed first;
  after a [transfer](../sharing/transfer.md), newest means the last to arrive.
- Only classes are disposed. On a function or a ready-made object the names are ignored without an error: close those
  yourself. A name the class lacks is skipped.
- Names can be set once for every class of a Spellbook
  ([configuration](../configuration/spellbook-configuration.md)). With no names at all, Melder never closes the object.
- Melder calls only the names you give: a class that extends `md.Cleanable`
  ([ids and helpers](../introspection/ids-and-helpers.md)) still needs `"cleanup"` among them.
- A `many` object that has disposal names belongs to the conduit that melded it, even when it was built as a dependency
  of a longer-lived object. Bound `many`, the `Connection` above would close with the child while `Cache` keeps it.
- A failing method does not stop the others. `cleanup()` then raises an `ExceptionGroup`, which can hold further
  groups; each failure is a `RuntimeError` with your exception as its `__cause__`, so `except* YourError` doesn't
  match. When a `with` block raised too, the group is what reaches you, with the block's error as its
  `__context__` ([errors](../errors/meld-and-cleanup.md)).
- Clean up the root conduit; it cleans its Spellbook too. Don't clean the Spellbook while its conduit lives.
- Melder holds `unique` and per-conduit objects, and `many` objects with disposal names, until cleanup. A `many` object
  without them is freed when you drop it.
- Spells and conduit names stay claimed until cleanup, so each test must clean up what it conjures.

## Next

- [Lesser conduits](lesser-conduits.md)
- [Existence](../lifetimes/existence.md)
- [Managed pools](../lifetimes/managed-pools.md)
- [Errors from meld and cleanup](../errors/meld-and-cleanup.md)
