"""
One-operation probes for #360: which loads and calls slow down when 16 threads run them at once. Scratch only.

Each probe does one thing per call so the 1-thread and 16-thread latencies can be compared operation by operation.
"""

import os
import threading
import time
from threading import get_ident

from melder.utilities.helpers.ulid_factory import _CROCKFORD32_PAIRS


class _SubclassLocal(threading.local):
    """A threading.local subclass whose __init__ runs once per thread."""

    def __init__(self) -> None:
        self.value = "x"


_SUBCLASS_LOCAL = _SubclassLocal()
_PLAIN_LOCAL = threading.local()
_BY_IDENT: dict = {}
_OWN_TUPLE = tuple(str(n) for n in range(1024))


def _owned_slot() -> list:
    """This thread's slot in _BY_IDENT, created on first use."""
    slot = _BY_IDENT.get(get_ident())
    if slot is None:
        slot = _BY_IDENT[get_ident()] = ["x"]
    return slot


def p_subclass_local_read() -> str:
    """Read one attribute of a threading.local subclass instance."""
    return _SUBCLASS_LOCAL.value


def p_plain_local_read() -> str:
    """Read one attribute of a plain threading.local instance (set lazily per thread)."""
    try:
        return _PLAIN_LOCAL.value
    except AttributeError:
        _PLAIN_LOCAL.value = "x"
        return "x"


def p_dict_by_ident() -> str:
    """Find this thread's slot in a module dict keyed by thread id."""
    try:
        return _BY_IDENT[get_ident()][0]
    except KeyError:
        return _owned_slot()[0]


def p_get_ident() -> int:
    """Call threading.get_ident through a module global."""
    return get_ident()


def p_global_pairs_index() -> str:
    """Load the interned pair table (a module global) and index it."""
    return _CROCKFORD32_PAIRS[517]


def p_global_plain_tuple_index() -> str:
    """Load a module-global tuple of non-interned strings and index it."""
    return _OWN_TUPLE[517]


def p_time_attr_load() -> object:
    """Load time.time_ns without calling it."""
    return time.time_ns


def p_time_call() -> int:
    """Call time.time_ns through the module."""
    return time.time_ns()


def p_urandom_call() -> bytes:
    """Call os.urandom(10) through the module."""
    return os.urandom(10)


def p_to_bytes(value: int = 0) -> bytes:
    """Convert a fresh int to 8 signed big-endian bytes."""
    return (time.time_ns() // 125 // 125 // 64).to_bytes(8, "big", signed=True)


def p_join_13() -> str:
    """Join a fresh 13-tuple of interned pairs."""
    pairs = _CROCKFORD32_PAIRS
    return "".join((pairs[1], pairs[2], pairs[3], pairs[4], pairs[5], pairs[6], pairs[7], pairs[8], pairs[9],
                    pairs[10], pairs[11], pairs[12], pairs[13]))


def p_fstring_13() -> str:
    """Build the same 26 characters with one f-string."""
    pairs = _CROCKFORD32_PAIRS
    return (f"{pairs[1]}{pairs[2]}{pairs[3]}{pairs[4]}{pairs[5]}{pairs[6]}{pairs[7]}{pairs[8]}{pairs[9]}{pairs[10]}"
            f"{pairs[11]}{pairs[12]}{pairs[13]}")


def p_empty() -> None:
    """Do nothing: the call and loop overhead."""
    return None
