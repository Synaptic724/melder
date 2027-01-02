# Hooks: run code as objects are built or registered

Read this when you need to log, check or finish objects as Melder builds or registers them.
Level: intermediate to advanced.

Surface: `md.Spellbook` (`bind`, `add_bind_hooks`, `clear_bind_hooks`), `md.SpellBinder`, `md.SpellbookConfiguration`,
`md.Conduit` (`meld`, `bind`, `clear_bind_hooks`), `md.HookExecutionError`, `md.Spell`

Meld hooks run when objects are melded. Bind hooks run when spells are registered.

## Intermediate: Hooks on a spell

`pre_hooks` and `post_hooks` take no arguments and run around each meld of the spell, also one that builds nothing.
`activation_hooks` get each new object built for a meld of the spell, not one built as another spell's dependency.
SpellBinder has the same as `with_pre_hook`, `with_activation_hook` and `with_post_hook`.

```python
import melder as md


class Engine:
    """Gets its hooks from bind."""

    def __init__(self) -> None:
        """Start stopped."""
        self.started = False


class Job:
    """A new one at every meld, hooked through SpellBinder."""


def main() -> None:
    """Record when each hook fires."""
    events: list = []
    built: list = []

    def before() -> None:
        """Run before each meld of Engine."""
        events.append("pre")

    def start(engine: Engine) -> None:
        """Run on the new object."""
        engine.started = True
        events.append("activation")

    def after() -> None:
        """Run after each meld of Engine."""
        events.append("post")

    book = md.Spellbook()
    book.bind(spell=Engine, existence="unique", pre_hooks=[before], activation_hooks=[start], post_hooks=[after])
    md.SpellBinder(book).bind(Job).as_many().with_activation_hook(built.append).finalize()
    conduit = book.conjure()
    engine = conduit.meld(Engine)
    conduit.meld(Engine)
    print(engine.started, events)  # prints: True ['pre', 'activation', 'post', 'pre', 'post']
    jobs = [conduit.meld(Job), conduit.meld(Job)]
    print(built == jobs)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: See every construction

No hook runs for every object, because dependencies skip them. Wrap the class's `__init__` with `functools.wraps`, which
keeps its signature, and Melder still fills its parameters.

```python
import functools
from typing import List

import melder as md


class Trace:
    """Records each construction of the classes it watches."""

    def __init__(self) -> None:
        """Start empty."""
        self.built: List[str] = []

    def watch(self, cls: type) -> type:
        """Wrap the __init__ of a class that has its own."""
        original = cls.__init__

        @functools.wraps(original)
        def record(instance: object, *args: object, **kwargs: object) -> None:
            """Build, then record."""
            original(instance, *args, **kwargs)
            self.built.append(type(instance).__name__)

        cls.__init__ = record
        return cls


class Repository:
    """Built as a dependency."""

    def __init__(self) -> None:
        """Nothing to set up."""


class Service:
    """Melded by name."""

    def __init__(self, repository: Repository) -> None:
        """Keep the repository."""
        self.repository = repository


def main() -> None:
    """Both constructions are seen."""
    trace = Trace()
    book = md.Spellbook()
    book.bind(spell=trace.watch(Repository), existence="unique")
    book.bind(spell=trace.watch(Service), existence="unique")
    conduit = book.conjure()
    assert isinstance(conduit.meld(Service).repository, Repository)
    print(trace.built)  # prints: ['Repository', 'Service']
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: A hook that fails

The meld raises `md.HookExecutionError`, with your exception as its `__cause__`.

```python
import melder as md


class Engine:
    """Raises in its hook."""


def check(engine: Engine) -> None:
    """Fail."""
    raise ValueError("engine has no fuel")


def main() -> None:
    """Read the error a failing hook raises."""
    book = md.Spellbook()
    book.bind(spell=Engine, existence="unique", activation_hooks=[check])
    conduit = book.conjure()
    try:
        conduit.meld(Engine)
    except md.HookExecutionError as error:
        print(error)  # prints: [HOOK][activation] Hook 'check' failed: ValueError: engine has no fuel
        print(type(error.__cause__).__name__)  # prints: ValueError
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Hooks at registration

Bind hooks see each registration: `pre` gets what you passed to `bind`, `activation` the new `md.Spell` before anyone
can find it, `post` the registered one.

```python
import melder as md


class Report:
    """Annotated as it is registered."""


class Metrics:
    """Registered after the hooks are cleared."""


def main() -> None:
    """Watch one registration, then clear the hooks."""
    seen: list = []

    def check(reference: type) -> None:
        """Run before anything is built."""
        seen.append("pre " + reference.__name__)

    def tag(spell: md.Spell) -> None:
        """Run on the new spell."""
        spell.metadata["reviewed"] = True
        seen.append("activation")

    def record(spell: md.Spell) -> None:
        """Run once it is registered."""
        seen.append("post " + spell.spell_name)

    book = md.Spellbook()
    book.add_bind_hooks(pre=[check], activation=[tag], post=[record])
    report_id = book.bind(spell=Report, existence="unique")
    print(seen)  # prints: ['pre Report', 'activation', 'post Report']
    print(book.find_spell_by_spell_id(report_id).metadata)  # prints: {'reviewed': True}
    book.clear_bind_hooks()
    book.bind(spell=Metrics, existence="unique")
    print(len(seen))  # prints: 3
    book.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Bind hooks from configuration and from a conduit

A configuration can give every new Spellbook its hooks. After conjure, the conduit clears or adds them.

```python
import melder as md


class Report:
    """Bound before conjure."""


class Metrics:
    """Bound after conjure, through the conduit."""


def main() -> None:
    """Seed a hook from configuration, then clear it through the conduit."""
    seen: list = []

    def note(reference: type) -> None:
        """Run before each registration."""
        seen.append(reference.__name__)

    configuration = md.SpellbookConfiguration().with_defaults()
    configuration.with_bind_hooks(pre=[note])
    book = md.Spellbook(configuration=configuration)
    book.bind(spell=Report, existence="unique")
    conduit = book.conjure(dynamic=True, name="hooked")
    conduit.clear_bind_hooks()
    conduit.bind(spell=Metrics, existence="unique")
    print(seen)  # prints: ['Report']
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Meld hooks run only for the spell you meld. A spell built as another's dependency runs none of them, and when it was
  first built that way, its activation hooks never run on that object. Work an object can't do without belongs in
  `__init__`.
- A hook that raises gives `md.HookExecutionError`, which is not a `RuntimeError`. A `pre` bind hook that raises also
  stops the registration: `[HOOK][pre_bind] Hook 'check' failed: ...`.
- Bind hooks apply to binds made after they are added.
- The first conjure picks the mode, so `conjure(dynamic=True)` after a plain conjure stays automatic and the conduit
  can't bind ([dynamic mode](../sharing/dynamic-mode.md)).

## Next

- [Hooks from a configuration](../configuration/hooks.md)
- [Hooks on conduits, melds and links](../configuration/conduit-hooks.md)
- [SpellBinder](spellbinder.md)
- [Errors from meld and cleanup](../errors/meld-and-cleanup.md)
