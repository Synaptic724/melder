"""
Unit tests: `new_ulid()` encodes by character pairs and returns what the per-character encoding returned
(0.2.8320; GitHub #355, patch elastic_retention_and_small_fixes_2026_12_06).

`new_ulid()` packs a 48-bit millisecond timestamp above 80 random bits and writes the 128-bit value as 26 Crockford
base32 characters. Through 0.2.8319 it took 26 five-bit steps; it now takes 13 ten-bit lookups in a table of 1,024
character pairs. The contract test pins the clock and the random bytes and compares the result with the
per-character reference below, so any difference in a single character fails.
"""

import random
import threading
from types import SimpleNamespace
from typing import List

import pytest

from melder.utilities.helpers import ulid_factory
from melder.utilities.helpers.ulid_factory import ULID_Factory, new_ulid

_CROCKFORD32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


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


def _mint_with(monkeypatch: pytest.MonkeyPatch, milliseconds: int, random_bytes: bytes) -> str:
    """
    Purpose:
        Call `new_ulid()` with its clock and its random source fixed.
    Args:
        monkeypatch (pytest.MonkeyPatch): The test's monkeypatch, which restores both module globals.
        milliseconds (int): The Unix time the clock reports, in milliseconds.
        random_bytes (bytes): The 10 bytes `os.urandom(10)` returns.
    Returns:
        str: The minted ULID.
    """
    monkeypatch.setattr(ulid_factory, "time", SimpleNamespace(time_ns=lambda: milliseconds * 1_000_000))
    monkeypatch.setattr(ulid_factory, "os", SimpleNamespace(urandom=lambda count: random_bytes[:count]))
    return new_ulid()


def test_new_ulid_matches_the_per_character_encoding_for_fixed_inputs(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        The pair encoding returns, byte for byte, what the per-character encoding returns for the same timestamp and
        random bytes, over many deterministic samples and the timestamp's extremes - a clock before 1970 and one past
        48 bits of milliseconds included, which both wrap to the low 48 bits as `& 0xFFFFFFFFFFFF` did.
    """
    rng = random.Random(355)
    samples = [(rng.getrandbits(48), rng.getrandbits(80).to_bytes(10, "big")) for _ in range(5000)]
    samples += [(0, bytes(10)), ((1 << 48) - 1, b"\xff" * 10), (1, bytes(10)), (0, b"\x00" * 9 + b"\x01")]
    samples += [(-1, bytes(10)), (-(1 << 47), b"\x5a" * 10), ((1 << 50) + 7, b"\x01" * 10)]
    for milliseconds, random_bytes in samples:
        field = ((milliseconds & 0xFFFFFFFFFFFF) << 80) | int.from_bytes(random_bytes, "big")
        assert _mint_with(monkeypatch, milliseconds, random_bytes) == _reference_encoding(field)


def test_new_ulid_extremes_encode_as_the_spec_says(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        The all-zero value is 26 zeros, and the largest 128-bit value is '7' followed by 25 'Z' - the leading
        character carries 3 bits.
    """
    assert _mint_with(monkeypatch, 0, bytes(10)) == "0" * 26
    assert _mint_with(monkeypatch, (1 << 48) - 1, b"\xff" * 10) == "7" + "Z" * 25


def test_new_ulid_round_trips_through_the_decoders(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        The decoders read back the timestamp and the random bits a minted ULID carries.
    """
    random_bytes = bytes(range(10))
    minted = _mint_with(monkeypatch, 1_765_000_000_123, random_bytes)
    assert ULID_Factory.is_ulid(minted)
    assert ULID_Factory.timestamp_ms(minted) == 1_765_000_000_123
    assert ULID_Factory.randomness(minted) == int.from_bytes(random_bytes, "big")
    assert ULID_Factory.to_int(minted) == (1_765_000_000_123 << 80) | int.from_bytes(random_bytes, "big")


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
        Eight threads minting at once share only the immutable pair table: every id is valid and none repeats.
    """
    minted: List[List[str]] = [[] for _ in range(8)]
    barrier = threading.Barrier(8)

    def mint(slot: int) -> None:
        """Mint 2,000 ids into this thread's own list."""
        barrier.wait()
        minted[slot].extend(new_ulid() for _ in range(2000))

    threads = [threading.Thread(target=mint, args=(slot,)) for slot in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    every_id = [ulid for ids in minted for ulid in ids]
    assert len(every_id) == 16000
    assert len(set(every_id)) == 16000
    assert all(ULID_Factory.is_ulid(ulid) for ulid in every_id)


def test_ulid_factory_new_ulid_is_the_module_function() -> None:
    """
    Purpose:
        The class alias still is the module function itself, so routing through the class adds no call frame.
    """
    assert ULID_Factory.new_ulid is new_ulid
