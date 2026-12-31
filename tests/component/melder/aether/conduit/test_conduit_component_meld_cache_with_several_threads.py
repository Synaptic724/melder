"""
Component: melds by distinct objects on several threads, past the limit of the lookup cache (wave 2 of #497; #477,
0.2.8357).

A Meld remembers which spell an input led to, up to a limit. Until 0.2.8357, a thread that made room there could meet
another one that was just writing. The meld failed with "dictionary changed size during iteration", and the cache grew
past its limit.
"""
import threading
from typing import Any, Callable, Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._threads_beside_changes_support import Threads, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Service:
    """Bound once. Each meld names it with another object of the class, which the cache takes for a new input."""


class _TellsWhenItLooksForTheOldest(Dict[Any, str]):
    """
    A lookup cache that lets another thread act while somebody looks for its oldest entry.

    Contract:
        - A walk over it calls `meanwhile` between its beginning and its first entry.
        - A write calls `before_write` first. That is where a thread has made room, and hasn't written yet.
        - Everything else is the dict's own.
    """

    def __init__(self, meanwhile: Callable[[], None], before_write: Callable[[], None]) -> None:
        """
        Start empty.

        Args:
            meanwhile: Called on the thread that looks.
            before_write: Called on the thread that writes.
        """
        super().__init__()
        self._meanwhile = meanwhile
        self._before_write = before_write

    def __setitem__(self, key: Any, value: str) -> None:
        """
        Store an entry, and say so before it.

        Args:
            key: The input.
            value: The spell that it led to.
        """
        self._before_write()
        super().__setitem__(key, value)

    def __iter__(self) -> Iterator[Any]:
        """Return a walk that lets the other thread act first."""
        walk = super().__iter__()
        self._meanwhile()
        return walk


def _doors(root: Conduit) -> Dict[str, Callable[[], object]]:
    """
    Return the four doors that remember a lookup, each with an input that it doesn't know yet.

    Args:
        root: The conduit.

    Returns:
        Dict[str, Callable[[], object]]: A meld through each door.
    """

    def _in_a_space(probe: bool) -> object:
        """Meld, or only look, in a new space."""
        with root.enter_spellspace() as space:
            if probe:
                return space._meld.meld_existing_spell(spell=Service())
            return space.meld(spell=Service())

    return {
        "conduit": lambda: root.meld(spell=Service()),
        "conduit, existing": lambda: root.meld_existing_spell(spell=Service()),
        "space": lambda: _in_a_space(False),
        "space, existing": lambda: _in_a_space(True),
    }


@pytest.mark.parametrize("door", ["conduit", "conduit, existing"])
def test_a_meld_makes_room_in_the_cache_while_another_thread_writes(door: str) -> None:
    """Between the look for the oldest entry and its removal, the other thread has made room and hasn't written yet."""
    book = new_book("cache-beside-a-write")
    book.bind(spell=Service, existence="unique")
    root = book.conjure(dynamic=True, name="root")
    root.meld("Service")
    meld = _doors(root)[door]
    threads = Threads()
    started: List[threading.Thread] = []
    about_to_write, looked = threading.Event(), threading.Event()

    def _let_another_make_room() -> None:
        """Let another thread meld once, and give it time to get to its write, if it can."""
        if not started:
            started.append(threads.start(meld))
            about_to_write.wait(0.3)

    def _hold_the_other() -> None:
        """Hold the other thread for a moment, right before its write. It may hold the lock by then."""
        if threading.current_thread() in started:
            about_to_write.set()
            looked.wait(0.3)

    cache = _TellsWhenItLooksForTheOldest(_let_another_make_room, _hold_the_other)
    root._meld._input_resolution_cache = cache
    root._meld._max_resolution_cache_size = 3
    try:
        for _ in range(5):
            meld()
    finally:
        looked.set()
    threads.join()

    assert started, "the cache has to have been full, or this shows nothing"
    assert len(cache) == 3


@pytest.mark.parametrize("door", ["conduit", "conduit, existing", "space", "space, existing"])
def test_melds_by_distinct_objects_on_eight_threads_all_work_and_keep_the_limit(door: str) -> None:
    """Every meld gets the one object, and the cache never keeps more than it should."""
    book = new_book("cache-of-eight")
    book.bind(spell=Service, existence="unique")
    root = book.conjure(dynamic=False, name="root")
    expected = root.meld("Service")
    root._meld._max_resolution_cache_size = 16
    meld = _doors(root)[door]
    wrong: List[object] = []

    def _work() -> None:
        """Meld many times, each time by a new object."""
        for _ in range(200):
            made = meld()
            if made is not expected:
                wrong.append(made)

    with Threads() as threads:
        for number in range(8):
            threads.start(_work, f"worker-{number}")

    assert wrong == []
    assert len(root._meld._input_resolution_cache) <= 16


def test_a_lookup_that_is_in_the_cache_takes_no_lock() -> None:
    """Another thread holds the Meld's lock, and the same input still melds at once."""
    book = new_book("cache-hit")
    book.bind(spell=Service, existence="unique")
    root = book.conjure(dynamic=True, name="root")
    named = Service()
    first = root.meld(spell=named)
    melded: List[object] = []
    with root._meld._lock:
        with Threads() as threads:
            threads.start(lambda: melded.append(root.meld(spell=named)))
    assert melded == [first]
