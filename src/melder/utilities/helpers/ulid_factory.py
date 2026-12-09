"""
Minimal internal ULID generator and reader.

Purpose:
    Replace the external `ulid` package for runtime ID generation. The
    package itself is small, but importing it drags `importlib.metadata`
    -> `email` -> `zipfile` into every process: ~27.7ms of the measured
    237.7ms cold-import wall, paid to mint 26-character ID strings.

Contract:
    - `new_ulid()` returns a spec-compliant ULID string: 26 uppercase
      Crockford base32 characters encoding 48 bits of millisecond Unix
      timestamp followed by 80 bits of `os.urandom` randomness.
    - Output is byte-for-byte format-compatible with `str(ulid.ULID())`
      (lexicographically sortable by creation time, first character 0-7).
    - Thread-safe without a lock: each thread mints from its own state
      (`_ThreadMint`, reached through the module's `threading.local()`)
      and threads share only immutable tables, so free-threaded callers
      never contend (GitHub #360, 0.2.8326; through 0.2.8325 every call
      read the shared pair table and called `os.urandom` itself).
    - Monotonicity within a single millisecond is NOT guaranteed (same as
      the default `ulid.ULID()` constructor melder previously used).
    - A process created by `fork` drops the minting state its forking
      thread inherited (`_forget_thread_mint`, registered at import where
      the platform has `os.register_at_fork`), so it never hands out its
      parent's random characters.
    - Zero melder imports: safe to import from any module without cycles.

Shape of this module - why minting is a bare function:
    `new_ulid()` is deliberately module-level rather than a method. It is
    the hot path (every object identity in the runtime passes through it),
    and a module global is one LOAD_GLOBAL where a class attribute is a
    LOAD_GLOBAL plus a descriptor lookup. Everything else - decoding,
    validation - is cold by comparison and lives on `ULID_Factory` so the
    read side has one obvious home instead of six loose functions.

    `ULID_Factory.new_ulid` is bound to the SAME function object, not a
    wrapper, so calling it through the class costs the attribute lookup and
    nothing else. Hot callers should still import `new_ulid` directly.

    The per-thread minting state sits at module scope (`_THREAD_MINTS`) and
    importing the module registers its fork hook: two deviations from the
    module-scope rule, raised and accepted for GitHub #360 (the owner's
    decision of 2026-12-09), because a call has to reach its thread's state
    in one global load to stay fast on many threads.
"""

from datetime import datetime, timezone
import os
import sys
import threading
import time
from typing import ClassVar, Iterator, Optional, Tuple

_CROCKFORD32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

# Every pair of Crockford characters, indexed by the 10-bit value they encode: entry (high << 5) | low is
# _CROCKFORD32[high] + _CROCKFORD32[low]. `new_ulid` encodes its 130-bit field as 13 such pairs instead of 26
# single characters (0.2.8320, GitHub #355). The pairs are interned, which makes them immortal on the free-threaded
# build, so threads minting at once never contend on their reference counts the way they would on 1,024 ordinary
# strings (single characters are immortal already). Built once at import, about 0.2 ms.
_CROCKFORD32_PAIRS = tuple(sys.intern(high + low) for high in _CROCKFORD32 for low in _CROCKFORD32)

# Canonical Crockford decoding: case-insensitive, and I/L decode as 1 while
# O decodes as 0. Those aliases never appear in our own output (the encode
# alphabet excludes them) but the spec accepts them, so hand-typed or
# externally produced ids still round-trip.
_DECODE = {c: i for i, c in enumerate(_CROCKFORD32)}
_DECODE.update({c.lower(): i for i, c in enumerate(_CROCKFORD32)})
_DECODE.update({"I": 1, "i": 1, "L": 1, "l": 1, "O": 0, "o": 0})

_ULID_LEN = 26
_TIMESTAMP_BITS = 48
_RANDOM_BITS = 80
_RANDOM_MASK = (1 << _RANDOM_BITS) - 1
# 26 chars x 5 bits = 130 bits of encoding space for a 128-bit value, so the
# leading character carries only 3 usable bits and cannot exceed 7.
_MAX_ULID = (1 << (_TIMESTAMP_BITS + _RANDOM_BITS)) - 1


class _ThreadMint:
    """
    Purpose:
        One thread's minting state for `new_ulid()`: the random suffixes it has drawn and not yet handed out, the last
        millisecond it encoded with that millisecond's 10 characters, and its own copy of the pair table. A thread's
        first mint creates it and `_THREAD_MINTS` holds it, so no other thread ever reads or writes it.

    Why per thread (GitHub #360, measured on 3.14t with the GIL off, 32 CPUs):
        On 16 threads at once, loading the module's pair table cost 897 ns a call against 30 ns on one thread - the
        pair strings are immortal, but the tuple that holds them is not, and every minting thread updated its
        reference count - and `os.urandom(10)` cost 941 ns against 141 ns. Objects one thread alone touches keep their
        reference counts on that thread's fast path, and a batch draw turns 256 `os.urandom` calls into one.

    Contract:
        - `suffixes` steps over 16-character strings of Crockford characters, each handed out once. A batch holds 256,
          cut from one `os.urandom(BYTES_PER_DRAW)` draw: each byte's low 5 bits pick one of the 32 characters through
          `SUFFIX_TABLE`, where every character has exactly 8 of the 256 byte values, so a suffix carries 80 uniformly
          random bits.
        - `stamp` is `(milliseconds, characters)`: the last millisecond this thread encoded and its 10 characters,
          replaced as one tuple so the two always match. It starts as `(None, "")`, which no clock reading equals.
        - `pairs` is this thread's own copy of `_CROCKFORD32_PAIRS` - the same interned strings in a tuple only this
          thread touches - so encoding a new millisecond touches no shared mutable object either.

    Owned State:
        `suffixes`, `stamp` and `pairs`: strings, an int, tuples and an iterator, and no resource. About 30 KB a thread
        (the batch's 256 suffixes and their list, and the pair-table copy).

    Lifecycle / Cleanup:
        No `cleanup()`: the object holds no resource. It is released with its thread's slot of `_THREAD_MINTS` when the
        thread ends, and `_forget_thread_mint` drops it in a process created by `fork`. Raised and accepted as a
        deviation from the cleanup rule for GitHub #360 (the owner's decision of 2026-12-09).

    Threading / Concurrency:
        Never shared between threads, so never locked. A signal handler that mints on the same thread in the middle of
        a call takes the next suffix of the same iterator, or draws a batch of its own; a batch it replaces is dropped
        and never reused.
    """

    __slots__ = ("suffixes", "stamp", "pairs")

    # Each byte's low 5 bits pick a Crockford character, so every character has exactly 8 of the 256 byte values.
    SUFFIX_TABLE: ClassVar[bytes] = bytes(ord(_CROCKFORD32[value & 31]) for value in range(256))
    # 16 characters - 80 random bits - per suffix, one random byte per character.
    SUFFIX_LENGTH: ClassVar[int] = 16
    # 256 suffixes per draw.
    BYTES_PER_DRAW: ClassVar[int] = 4096

    def __init__(self) -> None:
        """
        Purpose:
            Start a thread's minting state: no suffix drawn yet, no millisecond encoded yet, and the thread's own copy
            of the pair table.

        Contract:
            - The first `next(suffixes)` raises StopIteration, so the first mint draws a batch.
            - `tuple(list(...))` builds a new tuple on purpose: `tuple()` of a tuple returns the same shared object.
        """
        self.suffixes: Iterator[str] = iter(())
        self.stamp: Tuple[Optional[int], str] = (None, "")
        self.pairs: Tuple[str, ...] = tuple(list(_CROCKFORD32_PAIRS))

    def draw(self) -> str:
        """
        Purpose:
            Refill this thread's batch of random suffixes from one `os.urandom` draw and return the batch's first.

        Contract:
            - Draws `BYTES_PER_DRAW` bytes, translates them to Crockford characters through `SUFFIX_TABLE` and cuts the
              text into suffixes of `SUFFIX_LENGTH` characters; their iterator replaces `suffixes`.
            - Every byte of the draw is used once, in one suffix.

        Returns:
            str: The batch's first suffix; later calls take the rest.

        Raises:
            OSError: When `os.urandom` cannot supply the bytes. `suffixes` keeps its spent iterator, so the next call
                draws again.
        """
        text = os.urandom(self.BYTES_PER_DRAW).translate(self.SUFFIX_TABLE).decode("ascii")
        length = self.SUFFIX_LENGTH
        suffixes = iter([text[start:start + length] for start in range(0, self.BYTES_PER_DRAW, length)])
        self.suffixes = suffixes
        return next(suffixes)

    def encode_stamp(self, milliseconds: int) -> str:
        """
        Purpose:
            Encode the 10 characters of one millisecond, keep them as this thread's stamp, and return them.

        Contract:
            - The characters encode the timestamp field: two zero bits above the low 48 bits of `milliseconds`, so the
              first character is 0-7.
            - Replaces `stamp` with `(milliseconds, characters)` as one tuple.

        Args:
            milliseconds (int): The clock reading in Unix milliseconds; a reading before 1970 or past 48 bits wraps to
                its low 48 bits, as `& 0xFFFFFFFFFFFF` would.

        Returns:
            str: The 10 timestamp characters.
        """
        # The low 48 bits are the last six of eight two's-complement bytes - what `& 0xFFFFFFFFFFFF` gives, for a
        # negative clock too - read with small-int arithmetic only (see the note in `new_ulid`).
        _, _, t0, t1, t2, t3, t4, t5 = milliseconds.to_bytes(8, "big", signed=True)
        pairs = self.pairs
        # The field is 2 zero bits and these 6 bytes, so its first pair is t0 itself (< 256, hence a leading 0-7), and
        # the next 5 bytes are 4 pairs. Unrolled on purpose: a loop over the shifts measured slower on one thread and
        # several times slower across threads (0.2.8320, GitHub #355).
        characters = (f"{pairs[t0]}{pairs[(t1 << 2) | (t2 >> 6)]}{pairs[((t2 & 63) << 4) | (t3 >> 4)]}"
                      f"{pairs[((t3 & 15) << 6) | (t4 >> 2)]}{pairs[((t4 & 3) << 8) | t5]}")
        self.stamp = (milliseconds, characters)
        return characters


# Each minting thread's `_ThreadMint`, created by its first mint. A plain `threading.local()`, not a subclass that
# builds the object in `__init__`: on 3.14t with the GIL off a read of such a subclass cost 2,965 ns at 16 threads
# against 90 ns on one, where a plain one cost 88 against 76 (GitHub #360). Module-level per-thread state is a raised
# and accepted deviation from the module-scope rule (the owner's decision of 2026-12-09).
_THREAD_MINTS = threading.local()


def _forget_thread_mint() -> None:
    """
    Purpose:
        Drop the calling thread's minting state, so its next `new_ulid()` draws a fresh batch from `os.urandom` and
        encodes the clock anew.

    Contract:
        - Idempotent: a thread that has not minted, or already forgot, has nothing to drop.
        - The `after_in_child` fork hook where `os.register_at_fork` exists: the child's one thread is the thread that
          forked, which would otherwise hand out the same suffixes as its parent.
        - The seam the unit tests use to pin `os.urandom` and the clock.
    """
    vars(_THREAD_MINTS).clear()


# A process created by fork must not mint from the batch its forking thread inherited: it would hand out its parent's
# next suffixes. Platforms without fork (Windows) have no `register_at_fork`. Registering at import is a raised and
# accepted deviation from the module-scope rule (GitHub #360).
if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_forget_thread_mint)


def new_ulid() -> str:
    """
    Return one freshly minted 26-character ULID string.

    Contract:
        - The first 10 characters encode the low 48 bits of the wall clock in
          milliseconds at the call, two zero bits above them, so the first
          character is 0-7 and ids from different milliseconds sort by mint
          time. Ids from one millisecond are not ordered.
        - The last 16 characters are 80 uniformly random bits from
          `os.urandom`, one byte per character (its low 5 bits), drawn 256 ids
          at a time per thread (`_ThreadMint.draw`): a 2^80 space per
          millisecond. Each suffix is handed out once.
        - Each thread mints from its own `_ThreadMint`, reached through one
          read of `_THREAD_MINTS`. A call in the same millisecond as its
          thread's previous call reuses that millisecond's 10 characters and
          touches no shared mutable object; a new millisecond is encoded from
          the thread's own copy of the pair table. No lock.
        - A thread's first call builds its `_ThreadMint` once (26-41 us: the
          batch and the table copy); a process created by `fork` drops the
          one it inherited (`_forget_thread_mint`).
        - Measured on 3.14t with the GIL off, 32 CPUs, against 0.2.8325 in
          the same process (GitHub #360, 0.2.8326): 1,038 -> 316 ns a call on
          one thread and 3,430 -> 509 ns on each of 16 threads at once, for
          calls in the millisecond of the thread's previous call. A call in a
          new millisecond costs about 760 ns on one thread and 1,630 ns on
          each of 16.
        - History: through 0.2.8325 every call drew `os.urandom(10)` and
          encoded 13 character pairs from the shared table (0.2.8320, GitHub
          #355); through 0.2.8319 it took 26 generator steps over a 128-bit
          integer.

    Returns:
        str: A fresh 26-character ULID.

    Raises:
        OSError: When `os.urandom` cannot supply random bytes for a new batch;
            the next call draws again.
    """
    try:
        mint: _ThreadMint = _THREAD_MINTS.mint
    except AttributeError:
        # A thread's first mint: the plain threading.local has no attribute yet on a new thread. Catching that is the
        # raised and accepted alternative to a subclass that builds the object in `__init__`, whose reads contend
        # across threads (GitHub #360).
        mint = _THREAD_MINTS.mint = _ThreadMint()
    try:
        suffix = next(mint.suffixes)
    except StopIteration:
        suffix = mint.draw()
    # Small-int arithmetic only, on purpose. An int constant above 256 is a shared object that the free-threaded
    # build makes immortal only when the module's code is loaded from bytecode; compiled at import (as under
    # PYTHONDONTWRITEBYTECODE) each load of it updates its reference count across every minting thread, which
    # measured 1.6x slower than 0.2.8319 at 8 threads for a version with three such loads. So the milliseconds are
    # time_ns // 1_000_000 as three floor divisions by 125, 125 and 64 (their low 48 bits: `_ThreadMint.encode_stamp`).
    milliseconds = time.time_ns() // 125 // 125 // 64
    stamp = mint.stamp
    if milliseconds == stamp[0]:
        return f"{stamp[1]}{suffix}"
    return f"{mint.encode_stamp(milliseconds)}{suffix}"


class ULID_Factory:
    """

    Purpose:
        Mint and read ULIDs without the external `ulid` dependency. Minting
        alone would make this module write-only, which throws away the
        reason to prefer a ULID over a UUID: the creation time is IN the id.

    Responsibilities:
        - Expose minting via `new_ulid` (aliased, not reimplemented).
        - Decode the 48-bit timestamp back out as ms, seconds, or datetime.
        - Decode the 80 random bits for tie-breaking within one millisecond.
        - Validate untrusted strings without raising.

    Contract:
        - Every method is a static helper; this is a namespace, not an object
          with a lifetime. Never instantiate it.
        - `timestamp()` and `datetime()` mirror the `.timestamp` / `.datetime`
          accessors on the external `ulid` package, so callers migrating off
          it find what they expect.
        - All decoders raise on malformed input; `is_ulid()` is the ask-first
          counterpart that never raises.
        - Decoding accepts the full Crockford alphabet case-insensitively,
          which is a superset of what `new_ulid()` emits.

    Owned State:
        None. The decoders and the validator are stateless and therefore
        thread-safe. Minting (`new_ulid`, the same function as
        `ULID_Factory.new_ulid`) keeps per-thread state in the module
        (`_ThreadMint`), which no two threads share, so there is no shared
        counter to contend on under free threading.

    Lifecycle / Cleanup:
        No instances and no cleanup contract. Deliberately not `Cleanable` -
        there is nothing to release.

    Subsystem Context:
        One of the `utilities/helpers/` static namespaces alongside
        `IDBuilder` (identity FORMAT), `EnumHelpers` and `InitHelpers`.
        `IDBuilder.create_id()` mints through this module; this class owns the
        id VALUE, `IDBuilder` owns how values are joined into lineage strings.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Static namespace for ULID values. new_ulid() mints;
        timestamp_ms()/timestamp()/datetime() read the creation time back out;
        randomness() breaks same-millisecond ties; is_ulid() validates. Stateless -
        call the methods directly, never instantiate.
    """

    # Bound to the SAME function object defined above, not a wrapper around it.
    # `ULID_Factory.new_ulid is new_ulid` -> True, so routing through the class
    # adds an attribute lookup and no call frame.
    new_ulid = staticmethod(new_ulid)

    @staticmethod
    def to_int(value: str) -> int:
        """
        Decode one ULID string back to its 128-bit integer value.

        Contract:
            - Accepts the canonical Crockford alphabet case-insensitively,
              including the I/L -> 1 and O -> 0 aliases.
            - Rejects anything that is not 26 valid characters, and rejects a
              leading character above 7 (which would overflow 128 bits).

        Args:
            value:
                The 26-character ULID string to decode.

        Returns:
            int: The 128-bit value encoded by the string.

        Raises:
            TypeError: If `value` is not a string.
            ValueError: If `value` is not a well-formed 26-character ULID.
        """
        if not isinstance(value, str):
            raise TypeError(f"ULID must be a str, got {type(value).__name__}.")
        if len(value) != _ULID_LEN:
            raise ValueError(f"ULID must be {_ULID_LEN} characters, got {len(value)}.")
        result = 0
        for position, char in enumerate(value):
            try:
                result = (result << 5) | _DECODE[char]
            except KeyError:
                raise ValueError(
                    f"Invalid Crockford base32 character {char!r} at position {position}."
                ) from None
        if result > _MAX_ULID:
            raise ValueError("ULID overflows 128 bits; the leading character must be 0-7.")
        return result

    @staticmethod
    def timestamp_ms(value: str) -> int:
        """
        Return the creation time encoded in a ULID, in Unix milliseconds.

        Contract:
            - Reads the high 48 bits, which `new_ulid()` fills from the
              millisecond wall clock at mint time.
            - Milliseconds is the id's true resolution; prefer this over
              `timestamp()` when you do not want float rounding.

        Args:
            value:
                The 26-character ULID string to read.

        Returns:
            int: Milliseconds since the Unix epoch.

        Raises:
            TypeError: If `value` is not a string.
            ValueError: If `value` is not a well-formed 26-character ULID.
        """
        return ULID_Factory.to_int(value) >> _RANDOM_BITS

    @staticmethod
    def timestamp(value: str) -> float:
        """
        Return the creation time encoded in a ULID, in Unix seconds.

        Contract:
            - Mirrors `ulid.ULID(...).timestamp` on the external package.
            - Millisecond resolution; the fractional part never carries more
              than three significant digits because that is all the id stores.

        Args:
            value:
                The 26-character ULID string to read.

        Returns:
            float: Seconds since the Unix epoch.

        Raises:
            TypeError: If `value` is not a string.
            ValueError: If `value` is not a well-formed 26-character ULID.
        """
        return ULID_Factory.timestamp_ms(value) / 1000

    @staticmethod
    def datetime(value: str) -> "datetime":
        """
        Return the creation time encoded in a ULID as an aware datetime.

        Contract:
            - Always UTC. Never returns a naive datetime, so callers cannot
              accidentally compare it against local time.
            - Millisecond resolution, matching what the id actually stores.
            - Mirrors `ulid.ULID(...).datetime` on the external package.

        Args:
            value:
                The 26-character ULID string to read.

        Returns:
            datetime: Creation time in UTC.

        Raises:
            TypeError: If `value` is not a string.
            ValueError: If `value` is not a well-formed 26-character ULID.
        """
        # `datetime` here resolves to the module-level import, not this method:
        # method bodies never see class scope. The return annotation is a string
        # for the same reason - it IS evaluated in class scope, where the name
        # would otherwise bind to this staticmethod.
        return datetime.fromtimestamp(
            ULID_Factory.timestamp_ms(value) / 1000, tz=timezone.utc
        )

    @staticmethod
    def randomness(value: str) -> int:
        """
        Return the 80 random bits of a ULID with the timestamp stripped off.

        Contract:
            - Distinguishes two ids minted in the same millisecond, where the
              timestamp alone cannot tell them apart.

        Args:
            value:
                The 26-character ULID string to read.

        Returns:
            int: The low 80 bits of the id.

        Raises:
            TypeError: If `value` is not a string.
            ValueError: If `value` is not a well-formed 26-character ULID.
        """
        return ULID_Factory.to_int(value) & _RANDOM_MASK

    @staticmethod
    def is_ulid(value: object) -> bool:
        """
        Return whether a value is a well-formed ULID string.

        Contract:
            - Never raises. This is the ask-first counterpart to the decoders,
              for call sites validating untrusted input.
            - A value that is not a `str` is answered False before any decoding
              (the decoders raise TypeError for one, which this caught).

        Args:
            value:
                Candidate to test. Any type is accepted.

        Returns:
            bool: True when `value` decodes as a 26-character ULID.
        """
        if not isinstance(value, str):
            return False
        try:
            ULID_Factory.to_int(value)
        except (TypeError, ValueError):
            return False
        return True
