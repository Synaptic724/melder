# Binding: names, frames and addresses

Read this when you have two implementations of something, want to group spells, or two binds collide.
Level: beginner to intermediate.

Surface: `md.Spellbook` (`bind`), `md.Conduit` (`meld`), `md.SpellMap`

Every spell has one address: its `spellframe` (or else its own name) and its `binding_name` (or else the default
slot).

## Beginner: Two implementations, two names

A `binding_name` tells them apart, and a meld must give the same name.

```python
import melder as md


class PostgresStore:
    """One implementation."""

    kind = "postgres"


class SqliteStore:
    """Another implementation."""

    kind = "sqlite"


def main() -> None:
    """Bind two stores under names and meld each one."""
    book = md.Spellbook()
    book.bind(spell=PostgresStore, existence="unique", binding_name="primary")
    book.bind(spell=SqliteStore, existence="unique", binding_name="local")
    conduit = book.conjure()
    print(conduit.meld(PostgresStore, binding_name="primary").kind)  # prints: postgres
    print(conduit.meld("SqliteStore", binding_name="local").kind)  # prints: sqlite
    try:
        conduit.meld(PostgresStore)  # nothing is bound in the default slot of that name
    except KeyError as error:
        print(error)  # prints: "[MELD] No spell found for frame='postgresstore', binding='__default__'."
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Beginner: Frames group spells like a dictionary

A string `spellframe` is a category: a member is found by `(spellframe, binding_name)`.

```python
import melder as md


class UsersRepo:
    """Users storage."""


class OrdersRepo:
    """Orders storage."""


class EmailNotifier:
    """Sends mail."""


def main() -> None:
    """Bind a nested dictionary of classes and meld one frame back as a dictionary."""
    world = {
        "repositories": {"users": UsersRepo, "orders": OrdersRepo},
        "notifiers": {"email": EmailNotifier},
    }
    book = md.Spellbook()
    for frame, members in world.items():
        for name, cls in members.items():
            book.bind(spell=cls, existence="unique", spellframe=frame, binding_name=name)
    conduit = book.conjure()

    repos = {name: conduit.meld(spellframe="repositories", binding_name=name) for name in world["repositories"]}
    print(sorted(repos))  # prints: ['orders', 'users']
    print(type(repos["users"]).__name__)  # prints: UsersRepo
    print(conduit.meld(spellframe="Repositories", binding_name="Users") is repos["users"])  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: A Protocol as the frame

With a `typing.Protocol` class as the `spellframe`, `bind` checks that the class has its members, and constructor
parameters can ask by the Protocol. With two implementations, a `md.SpellMap` default says which one.

```python
from typing import Protocol

import melder as md


class Notifier(Protocol):
    """What every notifier can do."""

    def send(self, message: str) -> str:
        """Send one message."""
        ...


class ConsoleNotifier:
    """Loud implementation."""

    def send(self, message: str) -> str:
        """Send one message."""
        return "console: " + message


class LogNotifier:
    """Quiet implementation."""

    def send(self, message: str) -> str:
        """Send one message."""
        return "log: " + message


class Mute:
    """Has no send method."""


class Alerts:
    """Asks for one named implementation."""

    def __init__(self, notifier: Notifier = md.SpellMap(spellframe=Notifier, binding_name="quiet")) -> None:
        """Keep the notifier."""
        self.notifier = notifier


def main() -> None:
    """Bind two notifiers under the Protocol and pick between them."""
    book = md.Spellbook()
    book.bind(spell=ConsoleNotifier, existence="unique", spellframe=Notifier, binding_name="loud")
    book.bind(spell=LogNotifier, existence="unique", spellframe=Notifier, binding_name="quiet")
    try:
        book.bind(spell=Mute, existence="unique", spellframe=Notifier, binding_name="mute")
    except TypeError as error:
        print(error)  # prints: Class 'Mute' does not structurally implement Protocol 'Notifier'. Missing members: send
    book.bind(spell=Alerts, existence="unique")
    conduit = book.conjure()
    print(conduit.meld(spellframe=Notifier, binding_name="loud").send("disk full"))  # prints: console: disk full
    print(conduit.meld(Alerts).notifier.send("disk full"))  # prints: log: disk full
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Names, frames and binding names ignore case.
- One address holds one spell. Two classes both named `Service` collide: `RuntimeError: Binding signature already
  active in this frame: ...`. Give one a frame or a binding name.
- `meld(SomeClass)` and `meld("Name")` look up the address made from the name, so they find neither a framed bind
  (pass `spellframe=`) nor a named one (pass `binding_name=`). A miss raises `KeyError`.
- With `spellframe=`, a class or name passed beside it is not checked:
  `conduit.meld("Wrong", spellframe="repositories", binding_name="users")` returns the users repository.
- `meld(binding_name=...)` alone raises `ValueError: normalize_spell_key requires at least one of `spell` or
  `spellframe`.` A binding name is never an address by itself.
- A spellframe is a string or a `typing.Protocol` class. Any other class, an abstract base class too, raises
  `TypeError: spellframe must be a string category or a Protocol contract; ...`.
- With one implementation under a Protocol, a parameter annotated with it is filled. `meld(Notifier)` finds it only
  when it was bound without a `binding_name`.

## Next

- [Melding](../resolving/meld.md)
- [Constructor injection](../resolving/injection.md)
- [Binding](bind.md)
