# Lesser conduits: child scopes for requests and jobs

Read this when each request, job or thread needs its own objects.
Level: beginner to advanced.

Surface: `md.Spellbook` (`bind`, `conjure`), `md.Conduit` (`create_lesser_conduit`, `enter_lesser_conduit`,
`meld`, `cleanup`, `permanent_cleanup`, `prewarm_lesser_conduits`, `get_conduit_cloud`)

A Spellbook conjures one root conduit. Every further scope is a lesser (child) conduit of it.

## Beginner: A child of the root

A child shares `unique` objects with the root and has its own `unique_per_conduit` ones.

```python
import melder as md


class Config:
    """Shared by the whole tree."""


class Session:
    """One per conduit."""


def main() -> None:
    """Open a child and compare what it shares."""
    book = md.Spellbook()
    book.bind(spell=Config, existence="unique")
    book.bind(spell=Session, existence="unique_per_conduit")
    root = book.conjure()
    try:
        book.conjure(name="second")
    except RuntimeError as error:
        print(str(error).split(".")[0])  # prints: This Spellbook has already conjured a Conduit
    child = root.create_lesser_conduit()
    print(child.meld(Config) is root.meld(Config))  # prints: True
    print(child.meld(Session) is root.meld(Session))  # prints: False
    print(child.meld(Session) is child.meld(Session))  # prints: True
    child.cleanup()
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Beginner: One child per request, with `with`

`with` cleans the child when the block ends. `enter_lesser_conduit` returns the same kind of child as
`create_lesser_conduit`; the name says it's meant for a `with` block, and without `with` you call `cleanup()`
yourself. Threads may open children of one root at the same time.

```python
import threading

import melder as md


class Settings:
    """One for the program."""


class Request:
    """One per request scope."""

    def __init__(self, settings: Settings) -> None:
        """Keep the shared settings."""
        self.settings = settings


def serve(root: md.Conduit, seen: list) -> None:
    """Handle one request in its own child conduit."""
    with root.enter_lesser_conduit() as scope:
        request = scope.meld(Request)
        seen.append((request, scope.meld(Request) is request))


def main() -> None:
    """Serve eight requests on eight threads."""
    book = md.Spellbook()
    book.bind(spell=Settings, existence="unique")
    book.bind(spell=Request, existence="unique_per_conduit")
    root = book.conjure()
    seen: list = []
    workers = [threading.Thread(target=serve, args=(root, seen)) for _ in range(8)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    print(len({id(request) for request, _ in seen}), all(stable for _, stable in seen))  # prints: 8 True
    print(len({id(request.settings) for request, _ in seen}))  # prints: 1
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Named children

A name lets other code find a running child. `cleanup` removes it.

```python
import melder as md


class JobBuffer:
    """The job's own work list."""

    def __init__(self) -> None:
        """Start empty."""
        self.items: list = []


def main() -> None:
    """Find a running job by name, then let the name go."""
    book = md.Spellbook()
    book.bind(spell=JobBuffer, existence="unique_per_conduit")
    root = book.conjure(name="jobs")
    cloud = root.get_conduit_cloud()
    job = root.create_lesser_conduit(name="job-41")
    job.meld(JobBuffer).items.append("invoice")
    print(cloud.get_conduit_by_name("job-41") is job)  # prints: True
    try:
        root.create_lesser_conduit(name="job-41")
    except ValueError as error:
        print(error)  # prints: Conduit with name job-41 already exists.
    job.cleanup()
    print(cloud.has_conduit_name("job-41"), cloud.find_conduit_id_by_name("job-41"))  # prints: False None
    print(cloud.list_conduit_names())  # prints: ('jobs',)
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Children are pooled

A cleaned child goes back to a pool, and the next one may be the same object with empty stores.
`prewarm_lesser_conduits` builds pooled children before traffic arrives.

```python
import melder as md


class Session:
    """One per conduit."""


def main() -> None:
    """Watch a child come back from the pool."""
    book = md.Spellbook()
    book.bind(spell=Session, existence="unique_per_conduit")
    root = book.conjure()
    with root.create_lesser_conduit() as first:
        session = first.meld(Session)
    with root.create_lesser_conduit() as second:
        print(second is first, second.meld(Session) is session)  # prints: True False
    print(root.prewarm_lesser_conduits(4))  # prints: 4
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- One conjure per Spellbook. For another root, use another Spellbook and `conjure(name="...")`.
- Don't use a child after you cleaned it up: drop your reference. It goes back to a pool; `permanent_cleanup()`
  destroys it instead.
- A child can't bind or link: `RuntimeError: Only normal conduits can bind spells.` In dynamic mode
  `upgrade_to_normal` makes it a root that can ([dynamic mode](../sharing/dynamic-mode.md)).
- A name is unique among the conduits of a world (aetheric frame); a taken one raises `ValueError`.
  `get_conduit_by_name` raises `ValueError` for an unknown name, `find_conduit_id_by_name` returns `None`.
- Cleaning the root cleans every child.

## Next

- [Cleanup and disposal](cleanup-and-disposal.md)
- [Existence](../lifetimes/existence.md)
- [Dynamic mode](../sharing/dynamic-mode.md)
- [Spell spaces](spellspace.md)
