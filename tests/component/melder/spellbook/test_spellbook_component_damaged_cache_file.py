"""
Component: a cache file that is damaged inside stops nothing (wave 4 of #497; #484).

A program saves the plans of its spells, and starts faster with them. Until 0.2.8362 only a file that couldn't be read
at all counted as unreadable. With one changed bit inside, `conjure` or the first meld could raise. Now the file ends
with a checksum of the rest.
"""
import random
from pathlib import Path
from typing import Callable, Iterator, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._threads_beside_changes_support import new_book, reset_aether


class Item:
    """What a Part takes."""


class Part:
    """Takes an Item by its type."""

    def __init__(self, item: Item) -> None:
        """Keep the Item."""
        self.item = item


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def start(frame: str) -> Tuple[Conduit, Path]:
    """
    Start the program: a new Aether, the same two classes, and the same names.

    Args:
        frame: The frame's name. It also names the cache file.

    Returns:
        Tuple: The root, and where its plans are saved.
    """
    reset_aether()
    book = new_book(frame)
    book.bind(spell=Item, existence="unique")
    book.bind(spell=Part, existence="unique")
    root = book.conjure(name="root")
    return root, book._get_or_create_caching_system().bundle_path


def saved(frame: str) -> Tuple[Path, bytes]:
    """
    Run the program once, so that its plans are saved.

    Args:
        frame: The frame's name.

    Returns:
        Tuple: The cache file, and what is in it.
    """
    root, file = start(frame)
    assert isinstance(root.meld("Part").item, Item)
    root.cleanup()
    whole = file.read_bytes()
    assert len(whole) > 1000
    return file, whole


def test_a_file_with_one_changed_bit_is_built_anew() -> None:
    """At forty places all over the file, the checksum included. The program starts, melds, and saves a whole file."""
    file, whole = saved("bits")
    places = random.Random(484).sample(range(len(whole)), 39) + [len(whole) - 1]

    for place in places:
        damaged = bytearray(whole)
        damaged[place] ^= 1 << (place % 8)
        file.write_bytes(bytes(damaged))

        root, _ = start("bits")
        part = root.meld("Part")
        assert type(part) is Part and type(part.item) is Item, f"a changed bit in byte {place}"
        root.cleanup()
        assert len(file.read_bytes()) == len(whole), f"after a changed bit in byte {place}"


@pytest.mark.parametrize("damage", [
    pytest.param(lambda whole: b"", id="empty"),
    pytest.param(lambda whole: whole[:20], id="shorter-than-a-checksum"),
    pytest.param(lambda whole: whole[: len(whole) // 2], id="cut-in-half"),
    pytest.param(lambda whole: whole[:-32], id="without-its-checksum"),
    pytest.param(lambda whole: whole + b"more", id="longer"),
])
def test_a_file_of_another_length_is_built_anew(damage: Callable[[bytes], bytes]) -> None:
    """Somebody stopped a copy halfway, or something was added."""
    file, whole = saved("length")
    file.write_bytes(damage(whole))

    root, _ = start("length")

    assert isinstance(root.meld("Part").item, Item)
    root.cleanup()
    assert len(file.read_bytes()) == len(whole)


def test_a_whole_file_is_still_used() -> None:
    """The second start has every plan from the file, and doesn't write it again."""
    file, _ = saved("whole")
    before = file.stat().st_mtime_ns

    root, _ = start("whole")

    assert set(root._spellbook._get_or_create_caching_system().cached_spell_ids) == set(root._spellbook._spell_id_pool)
    assert isinstance(root.meld("Part").item, Item)
    assert file.stat().st_mtime_ns == before
