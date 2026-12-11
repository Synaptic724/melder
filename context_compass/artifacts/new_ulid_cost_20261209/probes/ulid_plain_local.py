"""
#360 candidates on a PLAIN threading.local (a subclass with __init__ contends at 16 threads; a plain one does not).
Scratch only.

- w1_no_cache: pre-encoded random suffix per thread; the 10 timestamp characters encoded every call from the shared
  pair table (one contended load of the table per call).
- w2_cached_prefix: w1, but the timestamp characters are kept per thread for the current millisecond, so a call in
  the same millisecond as this thread's previous one touches no shared mutable object.
- w2_batch_N: w2 with a refill of N suffixes, to price the refill size.
- w_miss: w2's path when every call lands in a new millisecond (the cache always misses), by clearing the cached
  millisecond before each call.
- plain_local_next: one next() through a plain threading.local.
"""

import os
import threading
import time
from typing import Callable

from melder.utilities.helpers.ulid_factory import _CROCKFORD32, _CROCKFORD32_PAIRS

_SUFFIX_TABLE = bytes(ord(_CROCKFORD32[value & 31]) for value in range(256))
_STATE = threading.local()


def _refill(batch: int) -> str:
    """Draw `batch` suffixes from one os.urandom call into this thread's state; return the first."""
    text = os.urandom(16 * batch).translate(_SUFFIX_TABLE).decode("ascii")
    suffixes = iter([text[start:start + 16] for start in range(0, 16 * batch, 16)])
    _STATE.suffixes = suffixes
    return next(suffixes)


def _prefix(milliseconds: int) -> str:
    """The 10 timestamp characters of `milliseconds`, from the shared pair table."""
    _, _, t0, t1, t2, t3, t4, t5 = milliseconds.to_bytes(8, "big", signed=True)
    pairs = _CROCKFORD32_PAIRS
    return (f"{pairs[t0]}{pairs[(t1 << 2) | (t2 >> 6)]}{pairs[((t2 & 63) << 4) | (t3 >> 4)]}"
            f"{pairs[((t3 & 15) << 6) | (t4 >> 2)]}{pairs[((t4 & 3) << 8) | t5]}")


def w1_no_cache() -> str:
    """Suffix from the thread's batch; timestamp characters encoded every call."""
    try:
        suffix = next(_STATE.suffixes)
    except (AttributeError, StopIteration):
        suffix = _refill(256)
    return f"{_prefix(time.time_ns() // 125 // 125 // 64)}{suffix}"


def _make_cached(batch: int) -> Callable[[], str]:
    """Build w2 with a given refill size (a nested function: itself a shared object every caller touches)."""

    def w2() -> str:
        """Suffix from the thread's batch; timestamp characters cached for the thread's current millisecond."""
        state = _STATE
        try:
            suffix = next(state.suffixes)
            cached_ms = state.milliseconds
        except (AttributeError, StopIteration):
            suffix = _refill(batch)
            cached_ms = -1
        milliseconds = time.time_ns() // 125 // 125 // 64
        if milliseconds != cached_ms:
            state.prefix = _prefix(milliseconds)
            state.milliseconds = milliseconds
        return f"{state.prefix}{suffix}"

    w2.__name__ = f"w2_batch_{batch}"
    return w2


w2_cached_prefix = _make_cached(256)
w2_batch_64 = _make_cached(64)
w2_batch_1024 = _make_cached(1024)


def w_miss() -> str:
    """w2's path with the cache cleared first, as when every call lands in a new millisecond."""
    _STATE.milliseconds = -1
    return w2_cached_prefix()


def plain_local_next() -> int:
    """One next() through a plain threading.local."""
    try:
        return next(_STATE.counter)
    except AttributeError:
        _STATE.counter = iter(range(1 << 62))
        return next(_STATE.counter)
