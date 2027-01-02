# Managed spells: pooled objects you give back

Read this when objects are costly to build and should be reused: connections, sessions, buffers, device slots.
Level: beginner to expert.

Surface: `md.Existence.managed_spell_quantity`, `md.Spellbook`, `md.SpellBinder` (`as_managed_spell_quantity`),
`md.ManagedSpellMode`, `md.ReleaseManagedSpell` (`release`, `release_all`, `describe`),
`md.ManagedSpellExhaustedError`, `md.Conduit` (`managed_spell_meld`, `enter_lesser_conduit`, `cleanup_spell`,
`transfer_spell_ownership`)

A meld of a managed spell takes an idle object from the root's pool or builds one. Nothing gives it back for you.

## Beginner: Lease and give back

`managed_spell_meld` returns a lease that releases at the end of its `with` block. A plain meld you release by hand.

```python
import melder as md


class Connection:
    """Expensive to open, cheap to reuse."""

    def __init__(self) -> None:
        """Open."""
        self.queries = 0


def main() -> None:
    """Lease a connection, give it back and get it again."""
    book = md.Spellbook()
    book.bind(spell=Connection, existence="managed_spell_quantity")  # elastic: never refuses
    conduit = book.conjure()

    with conduit.managed_spell_meld(Connection) as connection:  # released when the block ends
        connection.queries += 1
    again = conduit.meld(Connection)
    print(again is connection)  # prints: True
    md.ReleaseManagedSpell().release(again)
    (state,) = md.ReleaseManagedSpell().describe(Connection)
    print(state["count"], state["idle_count"], state["out_count"])  # prints: 1 1 0
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Limit how many exist

`limited_quantity` refuses past the limit; `queue` waits up to its timeout for a release.

```python
import threading
from typing import List

import melder as md


class Seat:
    """A licence seat."""


class GpuSlot:
    """The one GPU slot."""


def main() -> None:
    """Hit a limit, then queue for a slot."""
    book = md.Spellbook()
    binder = md.SpellBinder(book).bind(Seat)
    binder.as_managed_spell_quantity(md.ManagedSpellMode.limited_quantity, limit=2).finalize()
    book.bind(
        spell=GpuSlot, existence="managed_spell_quantity", managed_spell_mode="queue",
        managed_spell_limit=1, managed_spell_timeout_seconds=5.0,
    )
    conduit = book.conjure()
    pool = md.ReleaseManagedSpell()
    seats = [conduit.meld(Seat), conduit.meld(Seat)]
    try:
        conduit.meld(Seat)
    except md.ManagedSpellExhaustedError as refused:
        print(refused.mode, refused.limit)  # prints: limited_quantity 2
    pool.release_all(seats)

    slot = conduit.meld(GpuSlot)
    received: List[GpuSlot] = []

    def wait_for_slot() -> None:
        """Wait for the only slot."""
        received.append(conduit.meld(GpuSlot))

    waiter = threading.Thread(target=wait_for_slot)
    waiter.start()
    pool.release(slot)
    waiter.join()
    print(received[0] is slot)  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Reset on release, and injected leases

Reset methods run on every release. Every injection is its own lease; the holder gives it back, here from its disposal
method inside a request scope.

```python
from typing import List

import melder as md


class Buffer:
    """Reused, so it must come back empty."""

    def __init__(self) -> None:
        """Start empty."""
        self.lines: List[str] = []

    def reset(self) -> None:
        """Empty the buffer."""
        self.lines.clear()


class Handler:
    """One per request, with a leased buffer."""

    def __init__(self, buffer: Buffer) -> None:
        """Keep the lease."""
        self.buffer = buffer
        self.done = False

    def finish(self) -> None:
        """Give the buffer back once."""
        if not self.done:
            self.done = True
            md.ReleaseManagedSpell().release(self.buffer)


def main() -> None:
    """Serve one request and return its buffers."""
    book = md.Spellbook()
    book.bind(spell=Buffer, existence="managed_spell_quantity", managed_spell_reset_methods=["reset"])
    book.bind(spell=Handler, existence="many", disposal_method_names=["finish"])
    root = book.conjure()
    with root.enter_lesser_conduit() as request:
        first, second = request.meld(Handler), request.meld(Handler)
        assert first.buffer is not second.buffer
        first.buffer.lines.append("hello")
    print(first.buffer.lines)  # prints: []
    (state,) = md.ReleaseManagedSpell().describe(Buffer)
    print(state["out_count"], state["idle_count"])  # prints: 0 2
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: Change the settings, move the pool

In a dynamic world, unbind and bind again with new settings: the pool and its objects stay. A transfer takes the pool.

```python
import melder as md


class Worker:
    """An export worker."""


def main() -> None:
    """Raise a limit, then hand the pool to another conduit."""
    book = md.Spellbook()
    worker_id = book.bind(
        spell=Worker, existence="managed_spell_quantity",
        managed_spell_mode="limited_quantity", managed_spell_limit=1,
    )
    reports = book.conjure(dynamic=True, name="reports")
    busy = reports.meld(Worker)
    reports.cleanup_spell(spell_id=worker_id)
    reports.bind(
        spell=Worker, existence="managed_spell_quantity",
        managed_spell_mode="limited_quantity", managed_spell_limit=2,
    )
    second = reports.meld(Worker)  # the busy one still counts
    pool = md.ReleaseManagedSpell()
    (state,) = pool.describe(Worker)
    print(state["limit"], state["count"])  # prints: 2 2
    pool.release_all([busy, second])

    archive = md.Spellbook().conjure(name="archive")
    reports.transfer_spell_ownership(spell=worker_id, target_conduit=archive)
    moved = archive.meld(Worker)
    print(moved is busy or moved is second)  # prints: True
    pool.release(moved)
    archive.cleanup()
    reports.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Release each object once, and only objects that a meld gave you. A lease releases for you at the end of its block.
- Leaving a lesser conduit or a spell space releases nothing by itself.
- Modes: `elastic` (default; `limit` is how many idle objects it keeps, 256 by default), `limited_quantity` (needs
  `managed_spell_limit`) and `queue` (needs limit and `managed_spell_timeout_seconds`). Wrong options: `ValueError`.
- At root teardown idle objects are disposed; objects still out stay yours, and releasing them then raises
  `ValueError`. A consumer melded on the root that releases in its disposal makes root cleanup raise
  `ExceptionGroup`; release from request scopes.
- `managed_spell_meld` of another existence raises `ValueError`; a released lease raises `RuntimeError` on `.object`.

## Next

- [../sharing/transfer](../sharing/transfer.md) for handing over spells.
- [../sharing/dynamic-mode](../sharing/dynamic-mode.md) for unbinding and binding again.
