# Rules and errors

Read this when you write code that binds, conjures or melds, or reads one of their errors.
Level: beginner.

Surface: `md.Spellbook` (`bind`, `conjure`), `md.Conduit` (`meld`, `cleanup`), `md.UnresolvedInputError`

## Beginner: The rules

- `import melder as md`, and use only `md.` names.
- Every `bind` names an `existence`: how many objects there are and who shares them.
- Bind first, then conjure once per Spellbook. Binding after conjure needs a dynamic world, which its first conjure
  picks.
- A constructor parameter receives the spell its annotation names when that class is bound bare and the parameter has no
  default ([injection](../resolving/injection.md)).
- Conduit names are unique per world and default to `"default"`: name a second root conduit.
- Clean up the conduit, not the Spellbook. Only classes are disposed, by the names in `disposal_method_names`.

## Beginner: The errors you will meet first

```python
import melder as md


class Repo:
    """Bound."""


class Clock:
    """Never bound."""


class Report:
    """Needs a Clock."""

    def __init__(self, clock: Clock) -> None:
        """Keep it."""
        self.clock = clock


def main() -> None:
    """Raise the three errors a first program meets."""
    book = md.Spellbook()
    book.bind(spell=Repo, existence="unique")
    book.bind(spell=Report, existence="many")
    conduit = book.conjure()
    try:
        book.bind(spell=Clock, existence="unique")
    except RuntimeError as error:
        print(error)  # prints: [SPELLBOOK] Bind is disabled after conjure for the current frame posture.
    try:
        conduit.meld("Invoice")
    except KeyError as error:
        print(error)  # prints: "[MELD] No spell found for frame='invoice', binding='__default__'."
    try:
        conduit.meld(Report)
    except md.UnresolvedInputError:
        print("nothing fills Report's clock")  # prints: nothing fills Report's clock
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- The rest: [errors from bind and conjure](../errors/bind-and-conjure.md) and
  [errors from meld and cleanup](../errors/meld-and-cleanup.md).

## Next

- [How it fits together](how-it-fits.md)
- [The learning path](learning-path.md)
