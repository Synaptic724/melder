"""
Candidate `new_ulid` implementations for #360, measured against melder's current one. Scratch only.

Every variant returns a 26-character Crockford ULID: the 48-bit millisecond timestamp as 10 characters (two zero bits
on top), then 80 random bits as 16 characters.

- v1_bytes_buffer: today's encoding, its 10 random bytes per call taken from a per-thread batch of os.urandom output
  (a zip of one bytes iterator, so each step is one C-level next and yields ten small ints).
- v2_suffix_buffer: the random part comes pre-encoded. A per-thread batch of os.urandom bytes is translated in C to
  Crockford characters (each byte's low 5 bits pick one; every character has exactly 8 of the 256 byte values, so
  the characters are uniform and independent) and cut into 16-character suffixes; a call takes the next suffix and
  joins it to the 10 timestamp characters with one f-string (BUILD_STRING, no tuple, no join lookup).
- v3_suffix_cached_prefix: v2 plus the 10 timestamp characters cached per thread for the current millisecond.
- v4_suffix_join: v2 with "".join over a tuple instead of the f-string, to isolate that piece.
- probe_local_read / probe_local_next: one thread-local attribute read, and one next() through it.
"""

import os
import threading
import time

from melder.utilities.helpers.ulid_factory import _CROCKFORD32, _CROCKFORD32_PAIRS

_SUFFIX_TABLE = bytes(ord(_CROCKFORD32[value & 31]) for value in range(256))


class _ThreadState(threading.local):
    """Per-thread batches: raw byte tuples (v1) and encoded suffixes (v2-v4), plus v3's cached prefix."""

    def __init__(self) -> None:
        self.byte_tuples = iter(())
        self.suffixes = iter(())
        self.prefix_ms = -1
        self.prefix = ""
        self.probe = iter(range(1 << 62))


_STATE = _ThreadState()


def _refill_byte_tuples(batch: int) -> tuple:
    """Draw `batch` ids' worth of random bytes in one os.urandom call; return the first 10-tuple."""
    tuples = zip(*[iter(os.urandom(10 * batch))] * 10)
    _STATE.byte_tuples = tuples
    return next(tuples)


def _refill_suffixes(batch: int) -> str:
    """Draw `batch` 16-character random suffixes from one os.urandom call; return the first."""
    text = os.urandom(16 * batch).translate(_SUFFIX_TABLE).decode("ascii")
    suffixes = iter([text[start:start + 16] for start in range(0, 16 * batch, 16)])
    _STATE.suffixes = suffixes
    return next(suffixes)


def v1_bytes_buffer() -> str:
    """Today's encoding with the random bytes from a per-thread batch."""
    try:
        r0, r1, r2, r3, r4, r5, r6, r7, r8, r9 = next(_STATE.byte_tuples)
    except StopIteration:
        r0, r1, r2, r3, r4, r5, r6, r7, r8, r9 = _refill_byte_tuples(256)
    _, _, t0, t1, t2, t3, t4, t5 = (time.time_ns() // 125 // 125 // 64).to_bytes(8, "big", signed=True)
    pairs = _CROCKFORD32_PAIRS
    return "".join((
        pairs[t0],
        pairs[(t1 << 2) | (t2 >> 6)], pairs[((t2 & 63) << 4) | (t3 >> 4)],
        pairs[((t3 & 15) << 6) | (t4 >> 2)], pairs[((t4 & 3) << 8) | t5],
        pairs[(r0 << 2) | (r1 >> 6)], pairs[((r1 & 63) << 4) | (r2 >> 4)],
        pairs[((r2 & 15) << 6) | (r3 >> 2)], pairs[((r3 & 3) << 8) | r4],
        pairs[(r5 << 2) | (r6 >> 6)], pairs[((r6 & 63) << 4) | (r7 >> 4)],
        pairs[((r7 & 15) << 6) | (r8 >> 2)], pairs[((r8 & 3) << 8) | r9],
    ))


def v2_suffix_buffer() -> str:
    """Timestamp pairs per call, the random suffix pre-encoded per thread, joined by one f-string."""
    try:
        suffix = next(_STATE.suffixes)
    except StopIteration:
        suffix = _refill_suffixes(256)
    _, _, t0, t1, t2, t3, t4, t5 = (time.time_ns() // 125 // 125 // 64).to_bytes(8, "big", signed=True)
    pairs = _CROCKFORD32_PAIRS
    return (f"{pairs[t0]}{pairs[(t1 << 2) | (t2 >> 6)]}{pairs[((t2 & 63) << 4) | (t3 >> 4)]}"
            f"{pairs[((t3 & 15) << 6) | (t4 >> 2)]}{pairs[((t4 & 3) << 8) | t5]}{suffix}")


def v3_suffix_cached_prefix() -> str:
    """v2 with the 10 timestamp characters cached per thread for the current millisecond."""
    state = _STATE
    try:
        suffix = next(state.suffixes)
    except StopIteration:
        suffix = _refill_suffixes(256)
    milliseconds = time.time_ns() // 125 // 125 // 64
    if milliseconds != state.prefix_ms:
        _, _, t0, t1, t2, t3, t4, t5 = milliseconds.to_bytes(8, "big", signed=True)
        pairs = _CROCKFORD32_PAIRS
        state.prefix = (f"{pairs[t0]}{pairs[(t1 << 2) | (t2 >> 6)]}{pairs[((t2 & 63) << 4) | (t3 >> 4)]}"
                        f"{pairs[((t3 & 15) << 6) | (t4 >> 2)]}{pairs[((t4 & 3) << 8) | t5]}")
        state.prefix_ms = milliseconds
    return f"{state.prefix}{suffix}"


def v4_suffix_join() -> str:
    """v2 with "".join over a tuple instead of the f-string."""
    try:
        suffix = next(_STATE.suffixes)
    except StopIteration:
        suffix = _refill_suffixes(256)
    _, _, t0, t1, t2, t3, t4, t5 = (time.time_ns() // 125 // 125 // 64).to_bytes(8, "big", signed=True)
    pairs = _CROCKFORD32_PAIRS
    return "".join((pairs[t0], pairs[(t1 << 2) | (t2 >> 6)], pairs[((t2 & 63) << 4) | (t3 >> 4)],
                    pairs[((t3 & 15) << 6) | (t4 >> 2)], pairs[((t4 & 3) << 8) | t5], suffix))


def probe_local_read() -> str:
    """One thread-local attribute read."""
    return _STATE.prefix


def probe_local_next() -> int:
    """One next() on a per-thread iterator reached through the thread-local."""
    return next(_STATE.probe)
