# Binding by scanning a module

Read this when classes should declare their own registration where they are defined.
Level: intermediate.

Surface: `md.scan_bind`, `md.Spellbook` (`scan`, `bind`, `check_if_bound`, `spells`), `md.Existence`,
`md.Permissions`, `md.SpellIdCollisionError`

`@md.scan_bind(...)` only records what you want. Nothing is registered until `book.scan(module)`.

## Intermediate: Tag, then scan

```python
import sys

import melder as md


@md.scan_bind(existence="unique", permissions="create")
class MetricsHub:
    """Declares itself unique."""


@md.scan_bind(existence=md.Existence.many, permissions=md.Permissions.create)
class JobTicket:
    """Declares itself many."""


class Untagged:
    """Not declared, so not bound."""


def main() -> None:
    """Bind every tagged object of this module."""
    book = md.Spellbook()
    spell_ids = book.scan(sys.modules[__name__])
    print(len(spell_ids))  # prints: 2
    print(book.check_if_bound(Untagged))  # prints: False
    conduit = book.conjure()
    print(conduit.meld(MetricsHub) is conduit.meld("MetricsHub"))  # prints: True
    print(conduit.meld(JobTicket) is conduit.meld(JobTicket))  # prints: False
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Options on the decorator

The decorator takes the keywords of `bind`: frame, name, disposal names, hooks and your own metadata. Functions can be
tagged too.

```python
import sys

import melder as md


@md.scan_bind(existence="unique", permissions="create", spellframe="stores", binding_name="main", team="data")
class Store:
    """Framed, named and tagged at its definition."""


@md.scan_bind(existence="unique", permissions="create")
def default_limits() -> dict:
    """A factory can be tagged too."""
    return {"retries": 3}


def main() -> None:
    """Scan, then meld by the declared address."""
    book = md.Spellbook()
    book.scan(sys.modules[__name__])
    conduit = book.conjure()
    print(type(conduit.meld(spellframe="stores", binding_name="main")).__name__)  # prints: Store
    print(conduit.meld("default_limits"))  # prints: {'retries': 3}
    tags = [spell.metadata for spell in book.spells.values() if spell.spell_name == "Store"]
    print(tags)  # prints: [{'team': 'data'}]
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- The decorator requires both `existence` and `permissions` (`bind` defaults permissions to `"create"`):
  `TypeError: scan_bind() missing 1 required keyword-only argument: 'permissions'`.
- `scan` returns the spell_ids it bound. It looks at that module's own objects; submodules are not walked.
- A tagged object imported into the scanned module is refused: `ValueError: scan_module rejects re-exports. Object
  'Hub' originates from module 'app.parts', not 'app.main'.` Scan the module that defines it.
- A tag is not inherited: a subclass of a tagged class is bound only when it is tagged itself.
- Scanning the same module twice, or a class you already bound, raises `md.SpellIdCollisionError`.
- After `conjure`, in automatic mode: `RuntimeError: [SPELLBOOK] Scan is disabled after conjure for the current frame
  posture.`

## Next

- [Binding](bind.md)
- [Names, frames and addresses](names-and-frames.md)
- [Errors from bind and conjure](../errors/bind-and-conjure.md)
