# Constructor injection

Read this when a class needs other objects, or `conjure` or `meld` fails on a parameter.
Level: beginner to advanced.

Surface: `md.Spellbook` (`bind`, `conjure`, `cleanup`), `md.Conduit.meld`, `md.SpellMap`, `md.SpellContract`,
`md.SpellbookValidationError`, `md.UnresolvedInputError`, `md.MeldExecutionError`

Melder reads the annotations of a class's `__init__` (or a function's parameters) and passes in bound spells.

## Beginner: Annotate, and Melder passes it in

Bind order does not matter, and dependencies of dependencies are built too. A parameter with a default keeps it, even
when its class is bound: leave the default out to have it filled.

```python
from typing import Optional

import melder as md


class Database:
    """The store."""

    def query(self) -> str:
        """Answer."""
        return "42 rows"


class Tracer:
    """Bound, but not passed where there is a default."""


class ReportService:
    """Needs a Database; has two defaults."""

    def __init__(self, database: Database, title: str = "daily", tracer: Optional[Tracer] = None) -> None:
        """Keep them."""
        self.database = database
        self.title = title
        self.tracer = tracer


def main() -> None:
    """Meld the top of the graph."""
    book = md.Spellbook()
    book.bind(spell=ReportService, existence="unique")
    book.bind(spell=Database, existence="unique")
    book.bind(spell=Tracer, existence="unique")
    conduit = book.conjure()
    report = conduit.meld(ReportService)
    print(report.title, report.tracer, report.database.query())  # prints: daily None 42 rows
    print(report.database is conduit.meld(Database))  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: SpellMap, to ask for a framed or named spell

A class annotation finds only a spell bound bare. A `md.SpellMap` default names any address instead.

```python
import melder as md


class PrimaryStore:
    """Bound under a frame."""


class Cache:
    """Bound under a name."""


class Consumer:
    """Names the address of each dependency."""

    def __init__(
        self,
        store: PrimaryStore = md.SpellMap(spellframe="storage", binding_name="primary"),
        cache: Cache = md.SpellMap(Cache, binding_name="fast"),
    ) -> None:
        """Keep both."""
        self.store = store
        self.cache = cache


def main() -> None:
    """A SpellMap default is filled when the object is built."""
    book = md.Spellbook()
    book.bind(spell=PrimaryStore, existence="unique", spellframe="storage", binding_name="primary")
    book.bind(spell=Cache, existence="unique", binding_name="fast")
    book.bind(spell=Consumer, existence="unique")
    conduit = book.conjure()
    consumer = conduit.meld(Consumer)
    print(type(consumer.store).__name__, type(consumer.cache).__name__)  # prints: PrimaryStore Cache
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Every implementation at once

A `list[Shape]` parameter gets every spell bound under that frame, in bind order.

```python
from typing import Protocol

import melder as md


class Handler(Protocol):
    """A plugin shape."""

    def handle(self) -> str:
        """Do the work."""
        ...


class EmailHandler:
    """One plugin."""

    def handle(self) -> str:
        """Do the work."""
        return "email"


class SmsHandler:
    """Another plugin."""

    def handle(self) -> str:
        """Do the work."""
        return "sms"


class Dispatcher:
    """Receives every bound Handler."""

    def __init__(self, handlers: list[Handler]) -> None:
        """Keep them."""
        self.handlers = handlers


def main() -> None:
    """Bind two plugins under the Protocol and meld the dispatcher."""
    book = md.Spellbook()
    book.bind(spell=EmailHandler, existence="unique", spellframe=Handler, binding_name="email")
    book.bind(spell=SmsHandler, existence="unique", spellframe=Handler, binding_name="sms")
    book.bind(spell=Dispatcher, existence="unique")
    conduit = book.conjure()
    print([handler.handle() for handler in conduit.meld(Dispatcher).handlers])  # prints: ['email', 'sms']
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: When nothing can fill a parameter

A missing class raises `md.UnresolvedInputError` at the meld. Bind it, or pass the value with `override=`.

```python
import melder as md


class Clock:
    """Never bound."""


class Report:
    """Needs a Clock and a user name."""

    def __init__(self, clock: Clock, user: str) -> None:
        """Keep both."""
        self.clock = clock
        self.user = user


def main() -> None:
    """Read the error, then supply the values at the meld."""
    book = md.Spellbook()
    book.bind(spell=Report, existence="many")
    conduit = book.conjure()
    try:
        conduit.meld(Report)
    except md.UnresolvedInputError as error:
        print("override={'clock': ...}" in str(error))  # prints: True
    report = conduit.meld(Report, override={"clock": Clock(), "user": "ada"})
    print(report.user)  # prints: ada
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A class annotation must name the bound class itself: a base class does not find a subclass. A class bound only
  under a frame or name makes `conjure` raise `md.SpellbookValidationError` `[HIDDEN_PROVIDER]`, naming the
  `SpellMap` to use.
- A parameter annotated with a Protocol takes the spell bound with `spellframe=ThatProtocol`. Two such spells give
  `[AMBIGUOUS_PROVIDER]`.
- Only a `md.SpellMap` or `md.SpellContract` default is replaced. `md.SpellContract` waits for a
  [link](../sharing/late-binding.md); in automatic mode `conjure` refuses it.
- In automatic mode `list[...]` needs at least one implementation, or `conjure` raises
  `[collection_socket_no_providers]`; a dynamic world gives `[]`. A default, `Optional[list[...]] = None` too, is kept
  even when implementations exist.
- A missing `str` or `int` shows as `TypeError: ... missing 1 required positional argument`, inside
  `md.MeldExecutionError` when the class also has injected parameters.
- Two classes that need each other: `[CIRCULAR_DEPENDENCY]` at conjure.
- A dependency that lives shorter than its holder: `[scope_ordering_violation]`
  ([existence](../lifetimes/existence.md)).

## Next

- [Overrides](overrides.md)
- [Names, frames and addresses](../binding/names-and-frames.md)
- [Errors from bind and conjure](../errors/bind-and-conjure.md)
