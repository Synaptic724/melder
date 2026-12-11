"""
Unit tests: `new_ulid()` mints from per-thread state and returns what the per-character encoding returns
(0.2.8326, GitHub #360, patch new_ulid_thread_minting_2026_12_09; the pair encoding of 0.2.8320, GitHub #355).

`new_ulid()` writes a 48-bit millisecond timestamp above 80 random bits as 26 Crockford base32 characters. Since
0.2.8326 each thread keeps its own minting state: a batch of 256 random 16-character suffixes cut from one
`os.urandom(4096)` draw - each byte's low 5 bits pick one character - the 10 characters of the millisecond it encoded
last, and its own copy of the pair table. The contract tests pin the clock and the random source, drop the thread's
state so the next mint draws from the pinned source, and compare the result with the per-character reference below,
so any difference in a single character fails. Every pinned test drops the state again when it ends, so no later
test on the same thread mints from a pinned batch.
"""

import os
import random
import threading
from collections import Counter
from types import SimpleNamespace
from typing import Callable, Iterator, List, Tuple

import pytest

from melder.utilities.helpers import ulid_factory
from melder.utilities.helpers.ulid_factory import ULID_Factory, new_ulid

_CROCKFORD32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

PinSources = Callable[[Callable[[], int], Callable[[int], bytes]], None]


def _reference_encoding(value: int) -> str:
    """
    Purpose:
        The per-character encoding `new_ulid` used through 0.2.8319: 26 five-bit lookups, most significant first.
    Args:
        value (int): A value below 2**128.
    Returns:
        str: Its 26-character Crockford base32 text.
    """
    return "".join(_CROCKFORD32[(value >> shift) & 0x1F] for shift in range(125, -1, -5))


def _random_value(random_bytes: bytes) -> int:
    """
    Purpose:
        The 80-bit value of the suffix drawn from 16 random bytes: one 5-bit digit per byte, its low 5 bits.
    Args:
        random_bytes (bytes): The 16 bytes one suffix is drawn from.
    Returns:
        int: The value, below 2**80.
    """
    value = 0
    for byte in random_bytes:
        value = (value << 5) | (byte & 31)
    return value


@pytest.fixture
def pin(monkeypatch: pytest.MonkeyPatch) -> Iterator[PinSources]:
    """
    Purpose:
        Give the test a function that fixes `new_ulid()`'s clock and random source and drops this thread's minting
        state, so the next mint draws a batch from the fixed source and encodes the fixed clock.
    Contract:
        - The clock source returns Unix milliseconds; the random source receives the byte count `os.urandom` was
          asked for and returns that many bytes.
        - At teardown - before monkeypatch restores the real clock and `os` - the thread's state is dropped again,
          so a later mint on this thread draws a real batch.
    Args:
        monkeypatch (pytest.MonkeyPatch): Restores the module's `time` and `os` after the test.
    Returns:
        Iterator[PinSources]: The pinning function, then the teardown.
    """

    def pin_sources(milliseconds: Callable[[], int], random_bytes: Callable[[int], bytes]) -> None:
        """Fix the clock and the random source; drop this thread's minting state."""
        monkeypatch.setattr(ulid_factory, "time", SimpleNamespace(time_ns=lambda: milliseconds() * 1_000_000))
        monkeypatch.setattr(ulid_factory, "os", SimpleNamespace(urandom=random_bytes))
        ulid_factory._forget_thread_mint()

    yield pin_sources
    ulid_factory._forget_thread_mint()


def _first_suffix_from(random_bytes: bytes) -> Callable[[int], bytes]:
    """
    Purpose:
        A random source whose first suffix is drawn from `random_bytes` (16 bytes); the rest of the batch is zeros.
    Args:
        random_bytes (bytes): The 16 bytes the first suffix comes from.
    Returns:
        Callable[[int], bytes]: The source.
    """
    return lambda count: random_bytes + bytes(count - len(random_bytes))


def test_new_ulid_matches_the_per_character_encoding_for_fixed_inputs(pin: PinSources) -> None:
    """
    Purpose:
        With the clock and the random bytes fixed, the id is byte for byte the per-character encoding of the field
        built from the clock's low 48 bits and the low 5 bits of each of the 16 bytes, over many deterministic
        samples and the timestamp's extremes - a clock before 1970 and one past 48 bits of milliseconds included,
        which both wrap to the low 48 bits as `& 0xFFFFFFFFFFFF` did.
    """
    rng = random.Random(360)
    samples = [(rng.getrandbits(48), rng.randbytes(16)) for _ in range(2000)]
    samples += [(0, bytes(16)), ((1 << 48) - 1, b"\xff" * 16), (1, bytes(16)), (0, bytes(15) + b"\x01")]
    samples += [(-1, bytes(16)), (-(1 << 47), b"\x5a" * 16), ((1 << 50) + 7, b"\x01" * 16)]
    for milliseconds, random_bytes in samples:
        pin(lambda: milliseconds, _first_suffix_from(random_bytes))
        field = ((milliseconds & 0xFFFFFFFFFFFF) << 80) | _random_value(random_bytes)
        assert new_ulid() == _reference_encoding(field)


def test_new_ulid_extremes_encode_as_the_spec_says(pin: PinSources) -> None:
    """
    Purpose:
        The all-zero value is 26 zeros, and the largest 128-bit value is '7' followed by 25 'Z' - the leading
        character carries 3 bits, and a byte of 0xFF picks the last character.
    """
    pin(lambda: 0, _first_suffix_from(bytes(16)))
    assert new_ulid() == "0" * 26
    pin(lambda: (1 << 48) - 1, _first_suffix_from(b"\xff" * 16))
    assert new_ulid() == "7" + "Z" * 25


def test_new_ulid_round_trips_through_the_decoders(pin: PinSources) -> None:
    """
    Purpose:
        The decoders read back the timestamp and the random bits a minted ULID carries.
    """
    random_bytes = bytes(range(16))
    pin(lambda: 1_765_000_000_123, _first_suffix_from(random_bytes))
    minted = new_ulid()
    assert ULID_Factory.is_ulid(minted)
    assert ULID_Factory.timestamp_ms(minted) == 1_765_000_000_123
    assert ULID_Factory.randomness(minted) == _random_value(random_bytes)
    assert ULID_Factory.to_int(minted) == (1_765_000_000_123 << 80) | _random_value(random_bytes)


def test_new_ulid_random_characters_cover_the_alphabet_evenly(pin: PinSources) -> None:
    """
    Purpose:
        A batch drawn from every byte value, 16 times over, gives each of the 32 characters exactly 128 times across
        the batch's 256 suffixes: every character has exactly 8 of the 256 byte values, so random bytes give uniform
        characters, and every byte of the draw is used once.
    """
    pin(lambda: 1_765_000_000_000, lambda count: bytes(range(256)) * (count // 256))
    suffixes = [new_ulid()[10:] for _ in range(256)]
    assert Counter("".join(suffixes)) == {character: 128 for character in _CROCKFORD32}


def test_new_ulid_draws_os_urandom_once_per_256_ids(pin: PinSources) -> None:
    """
    Purpose:
        A thread minting 1,000 ids asks `os.urandom` four times, for 4,096 bytes each - one draw per 256 ids - and
        every id differs.
    """
    requests: List[int] = []

    def counted(count: int) -> bytes:
        """Record the request, then draw real random bytes."""
        requests.append(count)
        return os.urandom(count)

    pin(lambda: 1_765_000_000_000, counted)
    minted = [new_ulid() for _ in range(1000)]
    assert requests == [4096] * 4
    assert len(set(minted)) == 1000


def test_each_thread_draws_its_own_batch(pin: PinSources) -> None:
    """
    Purpose:
        Four threads minting at once each draw a batch of their own: four `os.urandom(4096)` requests from four
        different threads, and four different ids.
    """
    requests: List[Tuple[int, int]] = []
    lock = threading.Lock()

    def counted(count: int) -> bytes:
        """Record which thread asked for how many bytes, then draw real random bytes."""
        with lock:
            requests.append((threading.get_ident(), count))
        return os.urandom(count)

    pin(lambda: 1_765_000_000_000, counted)
    minted: List[str] = []
    barrier = threading.Barrier(4)

    def mint() -> None:
        """Mint once while all four threads are alive, so no thread id is reused."""
        barrier.wait()
        minted.append(new_ulid())
        barrier.wait()

    threads = [threading.Thread(target=mint) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(count for _, count in requests) == [4096] * 4
    assert len({ident for ident, _ in requests}) == 4
    assert len(set(minted)) == 4


def test_forgetting_the_thread_mint_draws_a_fresh_batch(pin: PinSources) -> None:
    """
    Purpose:
        `_forget_thread_mint()` - the fork hook - drops this thread's batch: the next mint draws a new one instead of
        taking the old batch's next suffix.
    """
    draws = iter([bytes([1]) * 4096, bytes([2]) * 4096])
    pin(lambda: 1_765_000_000_000, lambda count: next(draws))
    first = new_ulid()
    ulid_factory._forget_thread_mint()
    second = new_ulid()
    assert first[10:] == "1" * 16
    assert second[10:] == "2" * 16


@pytest.mark.skipif(not hasattr(os, "fork"), reason="os.fork exists only on POSIX platforms")
def test_new_ulid_in_a_forked_child_never_reuses_its_parents_batch() -> None:
    """
    Purpose:
        A process created by fork does not hand out its parent's next suffix: the fork hook drops the batch the
        child's thread inherited, so the child draws its own.
    """
    ulid_factory._forget_thread_mint()
    new_ulid()
    read_end, write_end = os.pipe()
    child = os.fork()
    if child == 0:
        try:
            os.close(read_end)
            os.write(write_end, new_ulid()[10:].encode("ascii"))
        finally:
            os._exit(0)
    os.close(write_end)
    parent_suffix = new_ulid()[10:]
    child_suffix = os.read(read_end, 16).decode("ascii")
    os.close(read_end)
    os.waitpid(child, 0)
    assert len(child_suffix) == 16
    assert child_suffix != parent_suffix


def test_new_ulid_follows_the_clock_into_a_new_millisecond_and_back(pin: PinSources) -> None:
    """
    Purpose:
        The 10 timestamp characters a thread keeps for its current millisecond are replaced when the clock moves -
        forward, or back to an earlier millisecond - so every id carries the millisecond of its own call.
    """
    readings = iter([1_000, 1_000, 1_001, 1_000, 1_002])
    pin(lambda: next(readings), os.urandom)
    minted = [new_ulid() for _ in range(5)]
    assert [ULID_Factory.timestamp_ms(value) for value in minted] == [1_000, 1_000, 1_001, 1_000, 1_002]
    assert len(set(minted)) == 5


def test_new_ulid_propagates_a_failed_draw_and_draws_again(pin: PinSources, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        When `os.urandom` raises, `new_ulid()` raises the same error and keeps no partial batch; once the source
        works again, the next mint draws and returns a well-formed id.
    """

    def failing(count: int) -> bytes:
        """Fail as an exhausted entropy source would."""
        raise OSError("no random bytes available")

    pin(lambda: 1_765_000_000_000, failing)
    with pytest.raises(OSError, match="no random bytes available"):
        new_ulid()
    monkeypatch.setattr(ulid_factory, "os", SimpleNamespace(urandom=os.urandom))
    minted = new_ulid()
    assert ULID_Factory.is_ulid(minted)
    assert ULID_Factory.timestamp_ms(minted) == 1_765_000_000_000


def test_new_ulid_live_output_is_well_formed_and_sorts_by_time() -> None:
    """
    Purpose:
        Unpatched output: 26 characters of the encode alphabet, the first one 0-7; an id minted in a later
        millisecond sorts after an earlier one.
    """
    first = new_ulid()
    assert len(first) == 26
    assert set(first) <= set(_CROCKFORD32)
    assert first[0] in "01234567"
    earlier = ULID_Factory.timestamp_ms(first)
    later = first
    while ULID_Factory.timestamp_ms(later) == earlier:
        later = new_ulid()
    assert later > first


def test_new_ulid_minted_on_many_threads_is_unique_and_valid() -> None:
    """
    Purpose:
        Sixteen threads minting 4,000 ids each, at once, each from its own state: every id is valid and none repeats.
    """
    minted: List[List[str]] = [[] for _ in range(16)]
    barrier = threading.Barrier(16)

    def mint(slot: int) -> None:
        """Mint 4,000 ids into this thread's own list."""
        barrier.wait()
        minted[slot].extend(new_ulid() for _ in range(4000))

    threads = [threading.Thread(target=mint, args=(slot,)) for slot in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    every_id = [ulid for ids in minted for ulid in ids]
    assert len(every_id) == 64000
    assert len(set(every_id)) == 64000
    assert all(ULID_Factory.is_ulid(ulid) for ulid in every_id)


def test_ulid_factory_new_ulid_is_the_module_function() -> None:
    """
    Purpose:
        The class alias still is the module function itself, so routing through the class adds no call frame.
    """
    assert ULID_Factory.new_ulid is new_ulid
