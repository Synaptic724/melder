# Deep graph overrides

Read this when one meld has to change a value several constructors down.
Level: advanced to expert.

Surface: `Conduit.meld(override=)`, `md.MeldExecutionError` (`.inner`)

An override key is a chain of parameter names from the root (`a>b>c`), `*name` (exactly one) or `**name` (all).

## Advanced: paths, branches, precedence and refusals

```python
"""Goal: change values deep in one meld, and read why a key is refused."""

from typing import Dict

import melder as md


class Credentials:
    """A leaf value."""

    def __init__(self, label: str = "real") -> None:
        """Keep the label."""
        self.label = label


class Upstream:
    """Needs credentials."""

    def __init__(self, credentials: Credentials) -> None:
        """Keep them."""
        self.credentials = credentials


class Gateway:
    """One branch."""

    def __init__(self, upstream: Upstream) -> None:
        """Keep the upstream."""
        self.upstream = upstream


class Mirror:
    """The other branch."""

    def __init__(self, upstream: Upstream) -> None:
        """Keep the upstream."""
        self.upstream = upstream


class Edge:
    """The root."""

    def __init__(self, gateway: Gateway, mirror: Mirror) -> None:
        """Keep both branches."""
        self.gateway = gateway
        self.mirror = mirror


def cause(conduit: md.Conduit, override: Dict[str, object]) -> str:
    """Return why this override is refused."""
    try:
        conduit.meld(Edge, override=override)
    except md.MeldExecutionError as error:
        return str(error.inner)
    raise AssertionError(f"{override} was accepted")


def main() -> None:
    """Override by path, by branch and by broadcast."""
    book = md.Spellbook()
    for spell in (Credentials, Upstream, Gateway, Mirror, Edge):
        book.bind(spell=spell, existence="many")
    conduit = book.conjure()

    # A path reaches one socket; its twin on the other branch keeps its own value.
    one = conduit.meld(Edge, override={"gateway>upstream>credentials>label": "path"})
    assert (one.gateway.upstream.credentials.label, one.mirror.upstream.credentials.label) == ("path", "real")
    # An exact path beats a broadcast on the socket they share.
    both = conduit.meld(Edge, override={"**label": "all", "gateway>upstream>credentials>label": "one"})
    assert (both.gateway.upstream.credentials.label, both.mirror.upstream.credentials.label) == ("one", "all")
    # A short path replaces the whole branch. A key below it then does nothing, without an error.
    grafted = conduit.meld(Edge, override={
        "gateway>upstream": Upstream(Credentials("graft")),
        "gateway>upstream>credentials": Credentials("lost"),
    })
    assert grafted.gateway.upstream.credentials.label == "graft"
    # A list supplies the root's positional parameters.
    first = conduit.meld(Edge, override=[Gateway(Upstream(Credentials("first")))])
    assert first.gateway.upstream.credentials.label == "first"

    assert "expected exactly one" in cause(conduit, {"*credentials": Credentials()})
    assert "No sockets found for override path 'gateway>upstrem'" in cause(conduit, {"gateway>upstrem": None})
    assert "override path 'credentials'" in cause(conduit, {"credentials": Credentials()})  # root has no such name
    twice = {"gateway>upstream": Upstream(Credentials()), "gateway > upstream": Upstream(Credentials())}
    assert "Conflicting overrides" in cause(conduit, twice)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: shared objects

```python
"""Goal: see what an override does to a shared object."""

import melder as md


class Cache:
    """One shared object."""

    def __init__(self, size: int = 1) -> None:
        """Keep the size."""
        self.size = size


class Job:
    """A new object each time, over the shared cache."""

    def __init__(self, cache: Cache) -> None:
        """Keep the cache."""
        self.cache = cache


def main() -> None:
    """Override before and after the shared object exists."""
    book = md.Spellbook()
    book.bind(spell=Cache, existence="unique")
    book.bind(spell=Job, existence="many")
    conduit = book.conjure()

    # The meld that BUILDS the shared object decides it for everyone.
    conduit.meld(Job, override={"cache>size": 5})
    assert conduit.meld(Cache).size == 5
    try:
        conduit.meld(Job, override={"cache>size": 9})
    except md.MeldExecutionError as error:
        assert "Shared instances cannot be overridden after creation" in str(error)
    else:
        raise AssertionError("a built shared object must refuse an override")
    # Handing one new object its own Cache is allowed and leaves the shared one alone.
    assert conduit.meld(Job, override={"cache": Cache(7)}).cache.size == 7
    assert conduit.meld(Cache).size == 5
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Every refusal is `md.MeldExecutionError`; the cause is in `.inner` (the shared-instance refusal is in the message).
- Refused: a path or name that matches nothing, `*name` that matches more than one, two keys of equal rank on one
  socket, and any override of a shared object that already exists.
- Rank, highest first: positional list, exact path, `*name`, `**name`.
- Override values are not type-checked: a wrong object is passed straight to the constructor.

## Next

- [Overrides](overrides.md)
- [Constructor injection](injection.md)
- [Errors from meld and cleanup](../errors/meld-and-cleanup.md)
