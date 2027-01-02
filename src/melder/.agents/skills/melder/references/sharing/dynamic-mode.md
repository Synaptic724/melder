# Dynamic mode

Read this when you must register, replace or remove spells after conjure, or want conduits that can link.
Level: beginner to expert.

Surface: `md.Spellbook`, `md.Conduit` (`conjure(dynamic=True)`, `bind`, `cleanup_spell`, `create_lesser_conduit`,
`upgrade_to_normal`, `link`, `add_spell_to_contract`, `get_conduit_cloud`, `get_conduit_by_name`),
`md.UnresolvedInputError`

## Beginner: The first conjure picks the mode

The first conjure in a world decides its mode: `dynamic=True` makes it dynamic, a plain conjure makes it automatic.
Every later conjure there follows that choice, whatever its flag says. Only a dynamic world can bind after conjure and
link conduits. A world is an aetheric frame: `"default"`, unless a Spellbook names another.

```python
import melder as md


class Settings:
    """Bound before conjure."""


class Metrics:
    """Registered while the program runs."""


class Reports:
    """Registered too late, in an automatic world."""


def main() -> None:
    """Compare a dynamic world with an automatic one."""
    book = md.Spellbook()
    book.bind(spell=Settings, existence="unique")
    app = book.conjure(dynamic=True, name="app")  # the first conjure: this world is dynamic
    app.bind(spell=Metrics, existence="unique")
    print(type(app.meld(Metrics)).__name__)  # prints: Metrics
    plugins = md.Spellbook().conjure(name="plugins")  # no flag needed: it follows the world
    print(app.link(plugins))  # prints: True

    batch_book = md.Spellbook(aetheric_frame="batch")  # a second world
    batch = batch_book.conjure(name="batch")  # a plain first conjure: "batch" is automatic
    try:
        batch_book.bind(spell=Reports, existence="unique")
    except RuntimeError as error:
        print(error)  # prints: [SPELLBOOK] Bind is disabled after conjure for the current frame posture.
    batch.cleanup()
    plugins.cleanup()
    app.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Bind a dependency after its consumer

A dynamic world accepts a class before its dependency. Melding it raises `md.UnresolvedInputError` until you bind it.

```python
import melder as md


class Database:
    """Storage that arrives after the service that needs it."""


class Orders:
    """Needs a Database."""

    def __init__(self, database: Database) -> None:
        """Keep the database."""
        self.database = database


def main() -> None:
    """Bind a consumer first and its dependency later."""
    app = md.Spellbook().conjure(dynamic=True, name="app")
    app.bind(spell=Orders, existence="many")
    try:
        app.meld(Orders)
    except md.UnresolvedInputError:
        print("no Database yet")  # prints: no Database yet
    app.bind(spell=Database, existence="unique")
    print(type(app.meld(Orders).database).__name__)  # prints: Database
    app.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Replace or remove a registration

`cleanup_spell` unbinds a spell. Bind the same class again to change how it is shared.

```python
import melder as md


class Cache:
    """A cache whose sharing changes while the program runs."""

    def __init__(self) -> None:
        """Start open."""
        self.closed = False

    def close(self) -> None:
        """Release the cache."""
        self.closed = True


def main() -> None:
    """Unbind a spell, then bind the same class with another existence."""
    book = md.Spellbook()
    spell_id = book.bind(spell=Cache, existence="unique", disposal_method_names=["close"])
    app = book.conjure(dynamic=True, name="app")
    first = app.meld(Cache)

    app.cleanup_spell(spell_id=spell_id)
    try:
        app.meld(Cache)
    except KeyError:
        print("Cache is unbound")  # prints: Cache is unbound
    print(first.closed)  # prints: False

    rebound = app.bind(spell=Cache, existence="many", disposal_method_names=["close"])
    assert rebound == spell_id  # the same code keeps the same spell_id
    assert app.meld(Cache) is not app.meld(Cache)
    app.cleanup()
    print(first.closed)  # prints: True


if __name__ == "__main__":
    main()
```

## Expert: Promote a child scope to its own root

`upgrade_to_normal` turns a lesser conduit into a root with a name and an empty Spellbook of its own.

```python
import melder as md


class Queue:
    """Work queue owned by the factory."""


class Bench:
    """A tool the worker registers for itself."""


def main() -> None:
    """Promote a lesser conduit, bind on it and link it back to the factory."""
    book = md.Spellbook()
    queue_id = book.bind(spell=Queue, existence="unique")
    factory = book.conjure(dynamic=True, name="factory")
    worker = factory.create_lesser_conduit()
    worker.upgrade_to_normal(name="worker")  # the same object, now a root

    try:
        worker.meld(Queue)
    except KeyError:
        print("no Queue in the new book")  # prints: no Queue in the new book
    worker.bind(spell=Bench, existence="unique")
    print(type(worker.meld(Bench)).__name__)  # prints: Bench

    factory.link(worker)
    worker.add_spell_to_contract(spell_id=queue_id, conduit=factory)
    assert worker.meld(Queue) is factory.meld(Queue)
    assert factory.get_conduit_cloud().get_conduit_by_name("worker") is worker
    worker.cleanup()
    factory.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- The mode never changes once set, even after every conduit is cleaned up. Decide it at your first conjure.
- In an automatic world these raise `RuntimeError`: `book.bind` after conjure (message above), `conduit.bind`
  (`[CONDUIT] Bind is disabled for the current frame posture.`), `link` (`[CONDUIT] Linking is disabled for the
  current frame posture.`), `cleanup_spell` and `upgrade_to_normal` (`Dynamic environment is not enabled. ...`).
- `cleanup_spell` works only on the conduit whose Spellbook owns the spell; elsewhere it raises `ValueError`
  (`... is not owned by this conduit's Spellbook ...`).
- Unbinding ends every loan of the spell. Borrowers must borrow it again after you bind it again.
- Unbinding disposes nothing at once: built objects stay with their conduit, which disposes them at its cleanup.
- `upgrade_to_normal` needs a lesser conduit with no lesser conduits of its own, else `RuntimeError`
  (`Only lesser conduits can be upgraded.` or `Cannot upgrade a lesser with children. Clean up its lesser
  conduits first.`).
- After the upgrade the old spells are not visible to it. Objects it already built stay with it until it is cleaned.

## Next

- [linking](linking.md) to share spells between conduits.
- [late-binding](late-binding.md) for dependencies another conduit provides.
