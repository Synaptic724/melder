# Binding: classes, functions and objects

Read this when you register something with a Spellbook, or `bind` refuses it.
Level: beginner to intermediate.

Surface: `md.Spellbook` (`bind`, `ensure_bound`, `check_if_bound`, `find_spell_by_spell_id`, `spells`, `conjure`,
`cleanup`), `md.Conduit` (`meld`, `cleanup`), `md.Spell`, `md.SpellIdCollisionError`

Bind everything first, then `conjure` once. Every `bind` names what to register and its `existence`: how many objects
it makes and who shares them ([existence](../lifetimes/existence.md)).

## Beginner: Classes, functions and objects

A class is built by Melder. A function is called once and its result is shared. An object you built yourself is handed
out as it is. A function answers to its own name and an object to its class's name, never to your variable name.

```python
import melder as md


class Users:
    """A plain class: no base class, no marker."""


class Orders:
    """Another one."""


class Settings:
    """Built by your own code, then bound as an object."""

    def __init__(self, dsn: str) -> None:
        """Keep the address."""
        self.dsn = dsn


class Connection:
    """Made by the factory below."""

    def __init__(self, dsn: str) -> None:
        """Keep the address."""
        self.dsn = dsn


def open_connection(settings: Settings) -> Connection:
    """Build the one shared connection; Melder passes in the bound Settings."""
    return Connection(settings.dsn)


def main() -> None:
    """Bind classes in a loop, an object, a factory and a registry, then meld them."""
    book = md.Spellbook()
    for cls in (Users, Orders):
        book.bind(spell=cls, existence="unique")
    settings = Settings("postgres://db.local/app")
    book.bind(spell=settings, existence="unique")
    book.bind(spell=open_connection, existence="unique")
    themes = {"dark": "#000", "light": "#fff"}
    book.bind(spell=themes, existence="unique", spellframe="ui", binding_name="themes")
    conduit = book.conjure()

    print(conduit.meld(Users) is conduit.meld("Users"))  # prints: True
    print(conduit.meld(Settings) is settings)  # prints: True
    connection = conduit.meld("open_connection")
    print(conduit.meld(open_connection) is connection, connection.dsn)  # prints: True postgres://db.local/app
    print(conduit.meld(spellframe="ui", binding_name="themes") is themes)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Beginner: One object is one spell

Binding the same class a second time raises `md.SpellIdCollisionError`, even under another name or existence. For one
shape in two roles, make two subclasses. When you cannot know whether something is bound already, call `ensure_bound`
with the same arguments: it returns the spell_id and whether this call bound it.

```python
import melder as md


class Buffer:
    """A shape that two roles share."""


class SharedBuffer(Buffer):
    """The buffer everyone uses."""


class ScratchBuffer(Buffer):
    """A fresh buffer for each use."""


def main() -> None:
    """Show the one-spell rule and the two ways to live with it."""
    book = md.Spellbook()
    shared_id = book.bind(spell=SharedBuffer, existence="unique")
    try:
        book.bind(spell=SharedBuffer, existence="many", binding_name="scratch")
    except md.SpellIdCollisionError as error:
        print(error.spell_id == shared_id)  # prints: True
    book.bind(spell=ScratchBuffer, existence="many")  # a subclass is a new class, so a new spell
    spell_id, bound_now = book.ensure_bound(spell=SharedBuffer, existence="unique")
    print(spell_id == shared_id, bound_now)  # prints: True False
    print(book.check_if_bound(SharedBuffer), book.check_if_bound(Buffer))  # prints: True False
    conduit = book.conjure()
    print(conduit.meld(SharedBuffer) is conduit.meld(SharedBuffer))  # prints: True
    print(conduit.meld(ScratchBuffer) is conduit.meld(ScratchBuffer))  # prints: False
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Lambdas

A lambda needs a `binding_name`. Melding it gives what the lambda returns.

```python
import melder as md


def main() -> None:
    """Bind a lambda under a frame and a name."""
    book = md.Spellbook()
    book.bind(spell=lambda: {"dark_mode": True}, existence="unique", spellframe="flags", binding_name="ui")
    conduit = book.conjure()
    flags = conduit.meld(spellframe="flags", binding_name="ui")
    print(flags)  # prints: {'dark_mode': True}
    print(conduit.meld(spellframe="flags", binding_name="ui") is flags)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Your own data on a registration

Extra keywords on `bind` are kept on the spell's record as `metadata`.

```python
import melder as md


class PaymentsApi:
    """Registered with facts about itself."""


class AuditLog:
    """Registered plainly."""


def main() -> None:
    """Tag a registration and read the registry back before cleanup."""
    book = md.Spellbook()
    spell_id = book.bind(spell=PaymentsApi, existence="unique", owner="payments", tier="gold")
    book.bind(spell=AuditLog, existence="many")

    record = book.find_spell_by_spell_id(spell_id)
    assert isinstance(record, md.Spell)
    print(record.spell_name, record.metadata)  # prints: PaymentsApi {'owner': 'payments', 'tier': 'gold'}
    print(book.find_spell_by_spell_id("no-such-id"))  # prints: None
    names = sorted(f"{spell.spell_name}:{spell.existence.name}" for spell in book.spells.values())
    print(names)  # prints: ['AuditLog:many', 'PaymentsApi:unique']
    book.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `existence` is required: `TypeError: Spellbook.bind() missing 1 required keyword-only argument: 'existence'`.
- Only a class can be anything but `unique`. A function or lambda raises `ValueError: Method and lambda spells must use
  Existence.unique.`; an object raises `ValueError: Existing-object spells must use Existence.unique. ...`. For a new
  object at every meld, bind a class `many`.
- A lambda without a name raises `ValueError`; the message asks for `name=`, but the keyword is `binding_name`.
- Strings, numbers and bytes are refused (`TypeError: [SPELLBOOK] bind received a primitive 'str', ...`), and so is
  `None` (`ValueError`). Put values in a class or a `dict`.
- A spell's identity is a hash of its code (for an object, of its class and data). A second bind of it raises
  `md.SpellIdCollisionError` (a `RuntimeError`) from any Spellbook, until the Spellbook holding it is cleaned up.
  Two classes with the same name and body are one spell.
- A misspelled option such as `binding_nmae=` raises nothing: it is just more metadata.
- After `conjure`, `bind` raises `RuntimeError: [SPELLBOOK] Bind is disabled after conjure for the current frame
  posture.` Binding later needs [dynamic mode](../sharing/dynamic-mode.md).
- Melder's own objects can't be bound: `md.Spellbook` or a conduit raises `md.InternalRegistrationError`. Pass the
  conduit to your code as an argument instead.
- A spell record is cleared by `cleanup()`: read it before.

## Next

- [Names, frames and addresses](names-and-frames.md)
- [Existence](../lifetimes/existence.md)
- [Constructor injection](../resolving/injection.md)
- [Errors from bind and conjure](../errors/bind-and-conjure.md)
