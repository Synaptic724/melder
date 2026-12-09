"""
#360 candidates, all top-level functions (a nested function is itself a shared object whose reference count every
caller touches), on a plain threading.local. Scratch only.

- x2_three_reads: suffix iterator, cached millisecond and cached prefix as three thread-local attributes.
- x3_cache_tuple: suffix iterator and a (millisecond, prefix) tuple: two thread-local reads per call.
- x4_slotted_box: one thread-local read fetches this thread's slotted box (suffix iterator, millisecond, prefix,
  pair table copy); the rest are slot reads on an object only this thread touches.
- x4_miss: x4's path with the millisecond never matching (every call in a new millisecond), using the box's own copy
  of the pair table so a miss touches no shared mutable object either.
"""

import os
import threading
import time

from melder.utilities.helpers.ulid_factory import _CROCKFORD32, _CROCKFORD32_PAIRS

_SUFFIX_TABLE = bytes(ord(_CROCKFORD32[value & 31]) for value in range(256))
_STATE = threading.local()


def _suffix_batch() -> list:
    """256 fresh 16-character suffixes from one os.urandom call."""
    text = os.urandom(4096).translate(_SUFFIX_TABLE).decode("ascii")
    return [text[start:start + 16] for start in range(0, 4096, 16)]


def _prefix(milliseconds: int, pairs: tuple) -> str:
    """The 10 timestamp characters of `milliseconds`."""
    _, _, t0, t1, t2, t3, t4, t5 = milliseconds.to_bytes(8, "big", signed=True)
    return (f"{pairs[t0]}{pairs[(t1 << 2) | (t2 >> 6)]}{pairs[((t2 & 63) << 4) | (t3 >> 4)]}"
            f"{pairs[((t3 & 15) << 6) | (t4 >> 2)]}{pairs[((t4 & 3) << 8) | t5]}")


def _x2_refill() -> str:
    """Give this thread a fresh batch for x2/x3; return its first suffix."""
    suffixes = iter(_suffix_batch())
    _STATE.suffixes = suffixes
    return next(suffixes)


def x2_three_reads() -> str:
    """Three thread-local attributes."""
    state = _STATE
    try:
        suffix = next(state.suffixes)
        cached_ms = state.milliseconds
    except (AttributeError, StopIteration):
        suffix = _x2_refill()
        cached_ms = -1
    milliseconds = time.time_ns() // 125 // 125 // 64
    if milliseconds != cached_ms:
        state.prefix = _prefix(milliseconds, _CROCKFORD32_PAIRS)
        state.milliseconds = milliseconds
    return f"{state.prefix}{suffix}"


def x3_cache_tuple() -> str:
    """Suffix iterator plus a (millisecond, prefix) tuple."""
    state = _STATE
    try:
        suffix = next(state.suffixes)
        cached = state.cache
    except (AttributeError, StopIteration):
        suffix = _x2_refill()
        cached = (-1, "")
    milliseconds = time.time_ns() // 125 // 125 // 64
    if milliseconds == cached[0]:
        return f"{cached[1]}{suffix}"
    prefix = _prefix(milliseconds, _CROCKFORD32_PAIRS)
    state.cache = (milliseconds, prefix)
    return f"{prefix}{suffix}"


class _Box:
    """One thread's minting state; only the thread that made it touches it."""

    __slots__ = ("suffixes", "milliseconds", "prefix", "pairs")

    def __init__(self) -> None:
        self.suffixes = iter(())
        self.milliseconds = -1
        self.prefix = ""
        self.pairs = tuple(list(_CROCKFORD32_PAIRS))


def _new_box() -> _Box:
    """Create this thread's box on its first mint."""
    box = _STATE.box = _Box()
    return box


def x4_slotted_box() -> str:
    """One thread-local read, then slot reads on this thread's own box."""
    try:
        box = _STATE.box
    except AttributeError:
        box = _new_box()
    try:
        suffix = next(box.suffixes)
    except StopIteration:
        box.suffixes = suffixes = iter(_suffix_batch())
        suffix = next(suffixes)
    milliseconds = time.time_ns() // 125 // 125 // 64
    if milliseconds == box.milliseconds:
        return f"{box.prefix}{suffix}"
    prefix = box.prefix = _prefix(milliseconds, box.pairs)
    box.milliseconds = milliseconds
    return f"{prefix}{suffix}"


def x5_miss_shared_table() -> str:
    """x4_miss, but the prefix is encoded from the shared module table instead of the box's own copy."""
    try:
        box = _STATE.box
    except AttributeError:
        box = _new_box()
    try:
        suffix = next(box.suffixes)
    except StopIteration:
        box.suffixes = suffixes = iter(_suffix_batch())
        suffix = next(suffixes)
    milliseconds = time.time_ns() // 125 // 125 // 64
    prefix = box.prefix = _prefix(milliseconds, _CROCKFORD32_PAIRS)
    box.milliseconds = milliseconds
    return f"{prefix}{suffix}"


def x4_miss() -> str:
    """x4 with every call in a new millisecond."""
    try:
        box = _STATE.box
    except AttributeError:
        box = _new_box()
    try:
        suffix = next(box.suffixes)
    except StopIteration:
        box.suffixes = suffixes = iter(_suffix_batch())
        suffix = next(suffixes)
    milliseconds = time.time_ns() // 125 // 125 // 64
    prefix = box.prefix = _prefix(milliseconds, box.pairs)
    box.milliseconds = milliseconds
    return f"{prefix}{suffix}"
