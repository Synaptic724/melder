# Ids and helpers

Read this when you need a sortable id, want the creation time inside a Melder id, or write a class that owns
resources.

Level: beginner to advanced.

Surface: `md.new_ulid()`, `md.ULID_Factory` (`new_ulid()`, `is_ulid()`, `timestamp_ms()`, `timestamp()`,
`datetime()`, `randomness()`, `to_int()`), `md.Cleanable` (`cleanup()`, `check_cleaned()`, `cleaned`, `is_cleaned`,
`using_cleanup()`, `async_using_cleanup()`, `async_cleanup()`)

Melder names its live objects with ULIDs and tears them down through one cleanup contract. Both are yours to use:
`new_ulid()` for ids that sort by time, `md.Cleanable` for classes with a lifecycle.

## Beginner: Mint ids and read the time inside them

```python
"""Mint an id, read its creation time back, and tell ULIDs from a spell_id."""

import time
from datetime import timezone

import melder as md


class Service:
    """A spell, so there are Melder ids to look at."""


def main() -> None:
    """Mint, read and compare ids."""
    before = int(time.time() * 1000)
    new_id = md.new_ulid()  # 26 characters: 10 of time, then 16 random
    after = int(time.time() * 1000)
    assert len(new_id) == 26 and md.ULID_Factory.is_ulid(new_id)
    assert before <= md.ULID_Factory.timestamp_ms(new_id) <= after
    assert md.ULID_Factory.timestamp(new_id) == md.ULID_Factory.timestamp_ms(new_id) / 1000  # seconds
    assert md.ULID_Factory.datetime(new_id).tzinfo is timezone.utc  # always aware, always UTC

    book = md.Spellbook()
    spell_id = book.bind(spell=Service, existence="unique")
    conduit = book.conjure(name="ids")
    # Live objects such as conduits and spell indexes have ULIDs; a spell_id is a hash of what was bound.
    assert md.ULID_Factory.is_ulid(conduit.id)
    assert md.ULID_Factory.is_ulid(book.find_spell_by_spell_id(spell_id).spell_index.id)
    assert md.ULID_Factory.datetime(conduit.id) <= md.ULID_Factory.datetime(md.new_ulid())
    assert len(spell_id) == 64 and not md.ULID_Factory.is_ulid(spell_id)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Give your classes a cleanup lifecycle

```python
"""Subclass md.Cleanable for a class that owns a resource, and let Melder dispose of it."""

import asyncio

import melder as md


class Connection(md.Cleanable):
    """Owns one open flag; cleanup() closes it once, and may be called again."""

    def __init__(self) -> None:
        """Open the connection."""
        super().__init__()  # starts with cleaned False
        self.open: bool = True

    def query(self) -> str:
        """Answer while open."""
        self.check_cleaned()  # refuse use after cleanup
        return "rows"

    def cleanup(self) -> None:
        """Close once."""
        if self.cleaned:
            return
        self.open = False
        self._cleaned = True  # your cleanup sets the flag

    async def async_cleanup(self) -> None:
        """Close from async code."""
        self.cleanup()


async def use_once() -> Connection:
    """Open a connection in an async with block and return it after the block."""
    async with Connection().async_using_cleanup() as opened:
        return opened


def main() -> None:
    """Use the guard, both with blocks, and Melder's disposal."""
    connection = Connection()
    with connection.using_cleanup() as same:  # cleanup() runs on exit, also after an error
        assert same is connection and same.query() == "rows"
    assert connection.cleaned and connection.is_cleaned and not connection.open
    connection.cleanup()
    try:
        connection.query()
    except RuntimeError as refused:
        assert "Connection has already been cleaned" in str(refused)

    context = Connection().using_cleanup()
    with context:
        pass
    try:
        with context:  # a used context holds no object any more
            pass
    except RuntimeError as spent:
        assert "no longer owns" in str(spent)
    assert asyncio.run(use_once()).cleaned
    try:
        md.Cleanable()  # abstract: subclass it and write cleanup()
    except TypeError as abstract:
        assert "cleanup" in str(abstract)

    # Melder calls only the disposal methods you name: subclassing Cleanable is not enough.
    class Forgotten(Connection):
        """Bound without naming its disposal method."""

    book = md.Spellbook()
    book.bind(spell=Connection, existence="unique", disposal_method_names=["cleanup"])
    book.bind(spell=Forgotten, existence="unique")
    conduit = book.conjure(name="app")
    named, forgotten = conduit.meld(Connection), conduit.meld(Forgotten)
    conduit.cleanup()
    assert named.cleaned and not forgotten.cleaned
    forgotten.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Ids under threads and from outside, cleanup that races

```python
"""Validate ids you did not make, and make a cleanup that many threads may call run once."""

import threading
import time
from typing import Callable, List

import melder as md


class Journal(md.Cleanable):
    """Owns buffered lines; threads may call cleanup() at once and it flushes once."""

    def __init__(self) -> None:
        """Start with one line."""
        super().__init__()
        self._lock = threading.Lock()  # kept after cleanup, so a late caller still finds it
        self.lines: List[str] = ["buffered"]
        self.flushes: int = 0

    def cleanup(self) -> None:
        """Check, lock, check again: only one caller flushes."""
        if self.cleaned:
            return
        with self._lock:
            if self.cleaned:
                return
            self.flushes += 1
            self.lines.clear()
            self._cleaned = True


def run_together(call: Callable[[], None]) -> None:
    """Run one call on eight threads and wait for all of them."""
    threads = [threading.Thread(target=call) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10.0)


def main() -> None:
    """Race a cleanup, mint on many threads, and check strangers' ids."""
    journal = Journal()
    run_together(journal.cleanup)
    assert journal.flushes == 1 and journal.lines == []

    minted: List[str] = []

    def mint() -> None:
        """Add a thousand new ids."""
        minted.extend(md.new_ulid() for _ in range(1000))

    run_together(mint)  # each thread mints without a lock
    assert len(set(minted)) == 8000

    first = md.new_ulid()
    time.sleep(0.002)
    assert first < md.new_ulid()  # different milliseconds sort by time; ids of one millisecond do not
    assert md.ULID_Factory.to_int(first) >> 80 == md.ULID_Factory.timestamp_ms(first)
    assert md.ULID_Factory.randomness(first) < 2 ** 80

    assert not md.ULID_Factory.is_ulid(None) and not md.ULID_Factory.is_ulid("abc")  # is_ulid never raises
    assert md.ULID_Factory.is_ulid(first.lower())  # decoding ignores case
    try:
        md.ULID_Factory.timestamp_ms("8" + "0" * 25)  # more than 128 bits
    except ValueError as overflow:
        assert "overflows" in str(overflow)
    try:
        md.ULID_Factory.timestamp_ms("U" * 26)
    except ValueError as letter:
        assert "Invalid Crockford" in str(letter)
    try:
        md.ULID_Factory.timestamp_ms(None)
    except TypeError as wrong:
        assert "must be a str" in str(wrong)


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError` `... has already been cleaned`: `check_cleaned()` on a cleaned object. Make a new one.
- `ValueError` from the decoders: not 26 Crockford characters, or a first character above 7. `TypeError`: not a
  `str`. Ask `is_ulid()` first for input you don't trust.
- `ULID_Factory` holds static methods only: call them on the class.
- A `Cleanable` that owns other objects must clean them in its own `cleanup()`.

## Next

- [Incidents and validation](../introspection/incidents-and-validation.md): what Melder records when things fail.
- [Transactions](../runtime-change/transactions.md): changing a running world.
- [Frame viewer](../introspection/frame-viewer.md): looking at live conduits and spells.
