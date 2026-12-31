"""A set that another thread keeps changing, for tests of what reads a set while a program changes it."""
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Set


@contextmanager
def changing(values: Set[int]) -> Iterator[None]:
    """
    Keep adding to a set and taking from it on a thread of its own until the block ends.

    Each step adds one number from 1,000,000 up and takes the one that was added 1,000 steps before, so the set keeps
    what it held and is up to about 1,000 entries larger while the block runs.

    Args:
        values: The set to change, in place. It holds no number from 999,000 up.

    Yields:
        None, once the thread is changing the set.

    Raises:
        AssertionError: When the thread doesn't start or doesn't stop within ten seconds.
    """
    stop = threading.Event()
    started = threading.Event()

    def churn() -> None:
        """Add and take until told to stop."""
        number = 1_000_000
        while not stop.is_set():
            values.add(number)
            values.discard(number - 1_000)
            number += 1
            started.set()

    writer = threading.Thread(target=churn)
    writer.start()
    try:
        assert started.wait(10)
        yield
    finally:
        stop.set()
        writer.join(10)
        assert not writer.is_alive()
