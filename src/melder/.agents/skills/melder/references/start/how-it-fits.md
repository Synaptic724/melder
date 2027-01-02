# How it fits together

Read this when you are about to write or change your first program with Melder.
Level: beginner.

Surface: `md.Spellbook` (`bind`, `conjure`), `md.Conduit` (`meld`, `create_lesser_conduit`, `cleanup`)

## Beginner: The parts

```text
world (aetheric frame)   "default" unless a Spellbook names another; it keeps names unique and holds the mode
  Spellbook              what can be built; each bind adds one spell
    spell                one class, function or object, with how it is shared (existence) and its address
  Conduit                conjured from a Spellbook, once; you meld objects out of it
    lesser conduit       a child scope, for a request, a job or a thread
    spell space          a unit of work inside a conduit
```

## Beginner: Its life

1. **Bind.** `book.bind(spell=..., existence=...)` records a spell. Nothing is built yet.
2. **Conjure.** `conduit = book.conjure()` checks the whole graph and returns the root conduit.
3. **Meld.** `conduit.meld(Class)` builds the object and what it needs, or hands out one already built, as the
   existence says.
4. **Clean up.** `conduit.cleanup()` calls the disposal methods you named and ends the conduit and its children.

```python
import melder as md


class Mailer:
    """Closed when its conduit is cleaned up."""

    def __init__(self) -> None:
        """Start open."""
        self.closed = False

    def close(self) -> None:
        """Close."""
        self.closed = True


class Signup:
    """Needs a Mailer."""

    def __init__(self, mailer: Mailer) -> None:
        """Keep it."""
        self.mailer = mailer


def main() -> None:
    """Bind, conjure, meld in a child scope, clean up."""
    book = md.Spellbook()
    book.bind(spell=Mailer, existence="unique", disposal_method_names=["close"])
    book.bind(spell=Signup, existence="unique_per_conduit")
    root = book.conjure()
    request = root.create_lesser_conduit()
    signup = request.meld(Signup)
    print(signup.mailer is root.meld(Mailer))  # prints: True
    request.cleanup()
    print(signup.mailer.closed)  # prints: False
    root.cleanup()
    print(signup.mailer.closed)  # prints: True


if __name__ == "__main__":
    main()
```

## Beginner: Addresses and modes

- A spell is found by its class or function, or by its frame and binding name
  ([names and frames](../binding/names-and-frames.md)), or by the `spell_id` that `bind` returns.
- The first conjure in a world picks its mode: automatic (bind before conjure), or `dynamic=True` (bind after conjure,
  link conduits: [dynamic mode](../sharing/dynamic-mode.md)).

## Next

- [Rules and errors](rules.md)
- [The learning path](learning-path.md)
