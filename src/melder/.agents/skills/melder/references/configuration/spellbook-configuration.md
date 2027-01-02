# Spellbook configuration

Read this when you set teardown method names, compile workers or timeouts for a Spellbook.
Level: beginner to expert.

Surface: `md.SpellbookConfiguration` (`with_defaults`, `set_property`, `get_property`, `with_disposal_method_names`,
`with_enforce_priority_disposal_methods`, `with_phase_scheduler_workers`, `with_phase_scheduler_barrier_timeout`),
`md.Spellbook` (`configuration=`, `get_configuration`), `md.PhaseTimeoutError`

A configuration is a Spellbook's settings. Build it, pass it to `md.Spellbook(configuration=...)`, and conjure checks
and freezes it. A Spellbook made without one already has the defaults: no disposal names, 5 workers, 60000 ms.

## Beginner: Set it before conjure

```python
import melder as md


class Service:
    """Any class."""


def main() -> None:
    """Tune the compile step, then conjure."""
    configuration = md.SpellbookConfiguration()
    configuration.with_phase_scheduler_workers(1).with_phase_scheduler_barrier_timeout(30_000)
    configuration.with_defaults()  # fills what you did not set
    book = md.Spellbook(configuration=configuration)
    book.bind(spell=Service, existence="unique")
    conduit = book.conjure()  # validates and freezes the configuration
    print(book.get_configuration().get_property("phase_scheduler_workers_per_spellbook"))  # prints: 1
    try:
        configuration.set_property("phase_scheduler_workers_per_spellbook", 8)
    except RuntimeError as error:
        print(error)  # prints: Cannot modify configuration after it is frozen.
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Method names that dispose your objects

Name the teardown methods once for the whole book; a spell adds its own with `disposal_method_names=`. Cleanup calls
each name the object has: the book's names in the book's order, placed last, or first with enforce priority.

```python
from typing import List

import melder as md


class Channel:
    """Records which teardown methods ran."""

    def __init__(self) -> None:
        """Start with no calls."""
        self.calls: List[str] = []

    def flush(self) -> None:
        """Flush pending output."""
        self.calls.append("flush")

    def close(self) -> None:
        """Close."""
        self.calls.append("close")

    def release(self) -> None:
        """Give the handle back."""
        self.calls.append("release")


def teardown(book_first: bool) -> List[str]:
    """Build one Channel under the book's names and return the calls its cleanup made."""
    configuration = md.SpellbookConfiguration()
    configuration.with_disposal_method_names(["flush", "close"])  # before with_defaults: set once
    configuration.with_enforce_priority_disposal_methods(book_first)
    book = md.Spellbook(configuration=configuration.with_defaults())
    book.bind(spell=Channel, existence="unique", disposal_method_names=["close", "release", "missing"])
    conduit = book.conjure()
    channel = conduit.meld(Channel)
    conduit.cleanup()
    return channel.calls


def main() -> None:
    """Show both orders."""
    print(teardown(book_first=False))  # prints: ['release', 'flush', 'close']
    print(teardown(book_first=True))  # prints: ['flush', 'close', 'release']


if __name__ == "__main__":
    main()
```

## Advanced: What a configuration refuses

```python
import melder as md


class Job:
    """Any class."""


def main() -> None:
    """Trigger each refusal once."""
    configuration = md.SpellbookConfiguration().with_defaults()
    try:
        configuration.set_property("phase_sceduler_workers", 4)
    except KeyError as error:
        print(error)  # prints: "Unknown SpellbookConfiguration property: 'phase_sceduler_workers'."
    try:
        configuration.with_disposal_method_names(["close"])  # the defaults already set the names
    except RuntimeError as error:
        print(error)  # prints: Cannot modify idempotent property 'disposal_method_names' once set.

    configuration.set_property("phase_scheduler_workers_per_spellbook", "2")  # types are checked at conjure
    book = md.Spellbook(configuration=configuration)
    book.bind(spell=Job, existence="unique")
    try:
        book.conjure()
    except ValueError as error:
        print(str(error).split(":")[0])  # prints: Invalid type for property 'phase_scheduler_workers_per_spellbook'
    book.cleanup()

    bare = md.Spellbook(configuration=md.SpellbookConfiguration())
    try:
        bare.conjure()
    except ValueError as error:
        print(error)  # prints: Missing required configuration property: 'disposal'.
    bare.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: One policy for many books and frames

Build each book's configuration with one function. A configuration belongs to one frame: name it for a Spellbook on
another frame.

```python
import melder as md


def team_configuration(frame: str = "default") -> md.SpellbookConfiguration:
    """Build one Spellbook's copy of the team policy."""
    configuration = md.SpellbookConfiguration(frame)
    configuration.with_disposal_method_names(["close"])
    return configuration.with_defaults()


class Store:
    """Closed by the team policy."""

    def __init__(self) -> None:
        """Start open."""
        self.closed = False

    def close(self) -> None:
        """Close."""
        self.closed = True


def main() -> None:
    """Give two worlds the same policy."""
    book = md.Spellbook(aetheric_frame="billing", configuration=team_configuration("billing"))
    book.bind(spell=Store, existence="unique")
    conduit = book.conjure(name="billing")
    store = conduit.meld(Store)
    try:
        md.Spellbook(aetheric_frame="billing", configuration=team_configuration())
    except RuntimeError as error:
        print(error)  # prints: SpellbookConfiguration name does not match the aetheric frame.
    conduit.cleanup()
    print(store.closed)  # prints: True


if __name__ == "__main__":
    main()
```

## Rules and errors

- `disposal` and `disposal_method_names` are set once. Set them before `with_defaults()`, or not at all. A Spellbook
  made without a configuration already has them, so build your own first to name teardown methods.
- The properties: `disposal`, `disposal_method_names`, `enforce_priority_disposal_methods`,
  `generalized_singleton_specialization_enabled`, `phase_scheduler_workers_per_spellbook` and
  `phase_scheduler_barrier_timeout_milliseconds`.
- A conjure phase that outlasts the barrier timeout raises `md.PhaseTimeoutError`; raise the timeout.
- Give each Spellbook its own configuration object: cleaning up one Spellbook also cleans the object it was given.

## Next

- [conduit-hooks](conduit-hooks.md), which can be registered on a configuration.
- [../sharing/dynamic-mode](../sharing/dynamic-mode.md) for the other conjure decision.
