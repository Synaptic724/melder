# Errors from bind and conjure

Read this when `bind` or `conjure` raises.
Level: beginner to intermediate.

Surface: `md.Spellbook` (`bind`, `conjure`), `md.SpellIdCollisionError`, `md.SpellbookValidationError`,
`md.InternalRegistrationError`, `md.HookExecutionError`

## Beginner: What bind refuses

```python
import melder as md


class Repo:
    """A plain class."""


def other_repo() -> type:
    """Another class that is also called Repo."""

    class Repo:
        """Same name, different code."""

        table = "other"

    return Repo


def main() -> None:
    """Raise the common bind errors."""
    book = md.Spellbook()
    try:
        book.bind(spell=Repo)
    except TypeError as error:
        print(error)  # prints: Spellbook.bind() missing 1 required keyword-only argument: 'existence'
    try:
        book.bind(spell=Repo, existence="singleton")
    except ValueError as error:
        print(str(error).split(". ")[0])  # prints: Invalid value 'singleton' for enum Existence
    try:
        book.bind(spell="repo", existence="unique")
    except TypeError as error:
        print(str(error).split(", ")[0])  # prints: [SPELLBOOK] bind received a primitive 'str'
    try:
        book.bind(spell=Repo(), existence="many")
    except ValueError as error:
        print(str(error).split(". ")[0])  # prints: Existing-object spells must use Existence.unique
    try:
        book.bind(spell=md.Spellbook, existence="unique")
    except md.InternalRegistrationError as error:
        print(str(error).split(" (")[0])  # prints: Registration blocked for Melder internal object

    book.bind(spell=Repo, existence="unique")
    try:
        book.bind(spell=Repo, existence="unique", binding_name="again")
    except md.SpellIdCollisionError as error:
        print(str(error).split(":")[0])  # prints: Spell ID collision detected
    try:
        book.bind(spell=other_repo(), existence="unique")
    except RuntimeError as error:
        print(str(error).split(":")[0])  # prints: Binding signature already active in this frame
    conduit = book.conjure()
    try:
        book.bind(spell=other_repo(), existence="unique", binding_name="late")
    except RuntimeError as error:
        print(error)  # prints: [SPELLBOOK] Bind is disabled after conjure for the current frame posture.
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Beginner: What conjure refuses

`conjure` checks the whole graph. The error names every broken spell, with a reason code in brackets.

```python
import melder as md


class Database:
    """Bound under a frame."""


class Reports:
    """Asks for it by class."""

    def __init__(self, database: Database) -> None:
        """Keep it."""
        self.database = database


def main() -> None:
    """Read the report, then fix the graph in a new Spellbook."""
    book = md.Spellbook()
    book.bind(spell=Database, existence="unique", spellframe="storage")
    book.bind(spell=Reports, existence="unique")
    try:
        book.conjure()
    except md.SpellbookValidationError as error:
        print(str(error).splitlines()[0])  # prints: Spellbook validation failed. Broken spells: Reports.
        print("[HIDDEN_PROVIDER]" in str(error))  # prints: True
        print([spell.spell_name for spell in error.broken_spells])  # prints: ['Reports']
    book.cleanup()  # releases the classes so they can be bound again

    book = md.Spellbook()
    book.bind(spell=Database, existence="unique")
    book.bind(spell=Reports, existence="unique")
    conduit = book.conjure()
    print(type(conduit.meld(Reports).database).__name__)  # prints: Database
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: A second Spellbook

Conduit names are shared by all Spellbooks of one world (aetheric frame), and each uses the `"default"` world unless it
names another. The default conduit name is `"default"`, so name a second root.

```python
import melder as md


class Repo:
    """Bound in the first Spellbook."""


class Job:
    """Bound in the second."""


def main() -> None:
    """Conjure two roots side by side."""
    first_book = md.Spellbook()
    first_book.bind(spell=Repo, existence="unique")
    first = first_book.conjure()
    second_book = md.Spellbook()
    second_book.bind(spell=Job, existence="unique")
    try:
        second_book.conjure()
    except ValueError as error:
        print(error)  # prints: Conduit with name default already exists.
    second = second_book.conjure(name="jobs")
    print(first.name, second.name)  # prints: default jobs
    second.cleanup()
    first.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

| Error | From | Meaning and fix |
| --- | --- | --- |
| `TypeError` missing `existence` | bind | pass an existence |
| `ValueError` invalid value | bind | `"unique"`, `"unique_per_conduit"`, `"many"`, ... |
| `TypeError` primitive, `ValueError` `None` | bind | bind a class, function or object |
| `ValueError` must use `Existence.unique` | bind | functions and objects are only `unique` |
| `TypeError` Protocol or spellframe | bind | add the missing members, or use a string frame |
| `md.SpellIdCollisionError` | bind, scan | already bound; `error.spell_id` names it |
| `RuntimeError` binding signature | bind | one address per spell: another frame or name |
| `RuntimeError` bind is disabled | bind | bind before conjure, or use dynamic mode |
| `md.InternalRegistrationError` | bind | don't bind Melder's own objects |
| `md.HookExecutionError` | bind | a [bind hook](../binding/hooks.md) raised; not a `RuntimeError` |
| `RuntimeError` already conjured | conjure | one conjure per Spellbook |
| `ValueError` name already exists | conjure | `conjure(name=...)`, or clean the other conduit |
| `md.SpellbookValidationError` | conjure | read the codes below |

Codes: `HIDDEN_PROVIDER` (bound only under a frame or name: use the `SpellMap` shown), `AMBIGUOUS_PROVIDER` (two spells
fit one parameter), `CIRCULAR_DEPENDENCY`, `scope_ordering_violation` (a dependency lives shorter than its holder),
`collection_socket_no_providers` (a `list[...]` with nothing to fill it).

All but `TypeError`, `ValueError` and `md.HookExecutionError` are `RuntimeError`s. After a failed conjure, call
`book.cleanup()` before binding the same classes again.

## Next

- [Errors from meld and cleanup](meld-and-cleanup.md)
- [Constructor injection](../resolving/injection.md)
- [Binding](../binding/bind.md)
