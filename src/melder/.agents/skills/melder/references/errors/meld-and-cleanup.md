# Errors from meld and cleanup

Read this when `meld` or `cleanup` raises, or you want to know what to catch.
Level: beginner to advanced.

Surface: `md.Spellbook`, `md.Conduit` (`meld`, `cleanup`, `enter_spellspace`), `md.MeldExecutionError`,
`md.UnresolvedInputError`, `md.HookExecutionError`, `md.SpellSpaceScopeError`, `md.ManagedSpellExhaustedError`,
`md.ReleaseManagedSpell`

## Beginner: A wrong address

```python
import melder as md


class Repo:
    """A plain class."""


def main() -> None:
    """Ask for things that are not there."""
    book = md.Spellbook()
    book.bind(spell=Repo, existence="unique")
    conduit = book.conjure()
    try:
        conduit.meld("Nope")
    except KeyError as error:
        print(error)  # prints: "[MELD] No spell found for frame='nope', binding='__default__'."
    try:
        conduit.meld(binding_name="primary")
    except ValueError as error:
        print(error)  # prints: normalize_spell_key requires at least one of `spell` or `spellframe`.
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Your constructor raised

The exception reaches you unwrapped when the melded class has no injected parameters, and wrapped in
`md.MeldExecutionError` (as `__cause__`) when it has.

```python
import melder as md


class Broken:
    """Fails to build."""

    def __init__(self) -> None:
        """Fail."""
        raise ConnectionError("database down")


class Service:
    """Takes the broken one."""

    def __init__(self, broken: Broken) -> None:
        """Keep it."""
        self.broken = broken


def main() -> None:
    """The same failure arrives two ways."""
    book = md.Spellbook()
    book.bind(spell=Broken, existence="unique")
    book.bind(spell=Service, existence="unique")
    conduit = book.conjure()
    try:
        conduit.meld(Broken)
    except ConnectionError as error:
        print(error)  # prints: database down
    try:
        conduit.meld(Service)
    except md.MeldExecutionError as error:
        print(type(error.__cause__).__name__, error.__cause__)  # prints: ConnectionError database down
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Nothing to fill a parameter

`md.UnresolvedInputError` is a `md.MeldExecutionError`, so catch it first.

```python
import melder as md


class Clock:
    """Never bound."""


class Report:
    """Needs a Clock."""

    def __init__(self, clock: Clock) -> None:
        """Keep it."""
        self.clock = clock


def main() -> None:
    """Catch it, then supply the value."""
    book = md.Spellbook()
    book.bind(spell=Report, existence="many")
    conduit = book.conjure()
    try:
        conduit.meld(Report)
    except md.UnresolvedInputError as error:
        print(isinstance(error, md.MeldExecutionError), isinstance(error, RuntimeError))  # prints: True True
    print(type(conduit.meld(Report, override={"clock": Clock()}).clock).__name__)  # prints: Clock
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Pools and spell spaces

```python
import melder as md


class Connection:
    """Pooled, at most one out at a time."""


class Scratch:
    """Lives in a spell space."""


def main() -> None:
    """Raise the pool and scope errors."""
    book = md.Spellbook()
    book.bind(spell=Connection, existence="managed_spell_quantity", managed_spell_mode="limited_quantity",
              managed_spell_limit=1)
    book.bind(spell=Scratch, existence="unique_per_spell_space")
    conduit = book.conjure()
    first = conduit.meld(Connection)
    try:
        conduit.meld(Connection)
    except md.ManagedSpellExhaustedError as error:
        print(error.mode, error.limit)  # prints: limited_quantity 1
    md.ReleaseManagedSpell().release(first)

    with conduit.enter_spellspace() as space:
        space.meld(Scratch)
    try:
        conduit.meld(Scratch)
    except RuntimeError as error:
        print(str(error).split(") ")[-1])  # prints: must be built from a spellspace.
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

| Error | Is a | When |
| --- | --- | --- |
| `KeyError` | | nothing at that address or id |
| `ValueError` | | wrong selectors, such as `binding_name` alone |
| `md.MeldExecutionError` | `RuntimeError` | a constructor or an override failed |
| `md.UnresolvedInputError` | `md.MeldExecutionError` | nothing is bound for a class or `SpellMap` parameter |
| `md.ManagedSpellExhaustedError` | `md.MeldExecutionError` | a limited or queue pool has no object free |
| `md.SpellSpaceScopeError` | `RuntimeError` | a spell space used outside its scope |
| `md.HookExecutionError` | `Exception` only | one of your hooks raised |
| `ExceptionGroup` | `Exception` | disposal methods failed during `cleanup()` |

- A `unique` object whose constructor failed is built again at the next meld.
- Also exported: `md.PhaseSchedulerError` (a `RuntimeError`), its subclasses `md.PhaseExecutionError` and
  `md.PhaseTimeoutError`, and `md.DeadReferenceError` (a `ReferenceError`).
- Clean up the conduit, not its Spellbook.

## Next

- [Errors from bind and conjure](bind-and-conjure.md)
- [Overrides](../resolving/overrides.md)
- [Cleanup and disposal](../scopes/cleanup-and-disposal.md)
- [Managed pools](../lifetimes/managed-pools.md)
