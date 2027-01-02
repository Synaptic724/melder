# Melding: ask a conduit for objects

Read this when you fetch objects, or a meld raises `KeyError`.
Level: beginner to intermediate.

Surface: `md.Conduit` (`meld`, `has_live_creation`, `describe_live_creation_status`, `get_spell_by_spell_id`),
`md.Spellbook` (`bind`, `conjure`)

## Beginner: By class or by name

Hand the conduit to the code that needs objects, and annotate what you meld so your editor knows the type.

```python
import melder as md


class WeatherService:
    """A plain object with a method."""

    def today(self) -> str:
        """Report."""
        return "sunny, 24C"


def report(conduit: md.Conduit) -> str:
    """Use a conduit passed in from the caller."""
    weather: WeatherService = conduit.meld("WeatherService")
    return weather.today()


def main() -> None:
    """Meld the same object two ways."""
    book = md.Spellbook()
    book.bind(spell=WeatherService, existence="unique")
    conduit = book.conjure()
    print(conduit.meld(WeatherService) is conduit.meld("weatherservice"))  # prints: True
    print(report(conduit))  # prints: sunny, 24C
    print(type(conduit.meld(WeatherService)) is WeatherService)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: By spell_id or index id

`bind` returns the spell_id. A spell's index id (`spell.spell_index.id`) is another handle to it. Both work for any
address, so you need no name.

```python
import melder as md


class Billing:
    """Bound bare."""


class Ledger:
    """Bound under a frame."""


def main() -> None:
    """Meld by the ids of two spells."""
    book = md.Spellbook()
    billing_id = book.bind(spell=Billing, existence="unique")
    ledger_id = book.bind(spell=Ledger, existence="unique", spellframe="finance", binding_name="ledger")
    conduit = book.conjure()
    print(conduit.meld(spell_id=billing_id) is conduit.meld(Billing))  # prints: True
    index_id = conduit.get_spell_by_spell_id(ledger_id).spell_index.id
    ledger = conduit.meld(spellframe="finance", binding_name="ledger")
    print(conduit.meld(spell_index_id=index_id) is ledger)  # prints: True
    try:
        conduit.meld(billing_id)  # a positional string is a name, not an id
    except KeyError:
        print("pass ids as spell_id=")  # prints: pass ids as spell_id=
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Has it been built yet?

`has_live_creation` looks the object up like `meld` does, but never builds it.

```python
import melder as md


class ExpensiveEngine:
    """Built only on demand."""


def main() -> None:
    """Check for an object without building it."""
    book = md.Spellbook()
    book.bind(spell=ExpensiveEngine, existence="unique")
    conduit = book.conjure()
    print(conduit.has_live_creation(spell=ExpensiveEngine))  # prints: False
    conduit.meld(ExpensiveEngine)
    print(conduit.has_live_creation(spell=ExpensiveEngine))  # prints: True
    status = conduit.describe_live_creation_status(spell=ExpensiveEngine)
    print(status["is_live"], status["creation_count"], status["existence"])  # prints: True 1 unique
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `meld(Cls)` or `meld("Name")` for a bare bind (names ignore case); add `binding_name=` for a named one;
  `meld(spellframe=..., binding_name=...)` for a framed one ([addresses](../binding/names-and-frames.md)).
- A miss raises `KeyError`: `[MELD] No spell found for frame='...', binding='...'.` or
  `[MELD] No spell found with spell_id: ...`.
- `spell` together with `spell_id` raises `ValueError: meld accepts either `spell` or `spell_id`, not both.`;
  `spell_index_id` takes no other selector.
- What you get is your own object, not a wrapper. For a type checker `meld` returns `Optional[Any]`, so annotate the
  variable.
- A `many` object without disposal methods is not tracked: `has_live_creation` stays `False` for it.

## Next

- [Constructor injection](injection.md)
- [Overrides](overrides.md)
- [Names, frames and addresses](../binding/names-and-frames.md)
- [Errors from meld and cleanup](../errors/meld-and-cleanup.md)
