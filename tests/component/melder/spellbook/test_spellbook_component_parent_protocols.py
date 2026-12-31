"""
Component: a bind under a Protocol checks what the Protocol inherits, too (wave 4 of #497; #461).

Until 0.2.8362 only the Protocol's own members counted. So a class that lacked what a parent Protocol asks for could be
bound, and the first call of that method failed far away from the bind. Decided on 2026-12-25.
"""
import io
import types
from collections.abc import Iterable
from typing import Any, Iterator, Protocol, TypeVar

import pytest

from tests._threads_beside_changes_support import make_class, new_book, reset_aether

ItemT = TypeVar("ItemT", covariant=True)


class Readable(Protocol):
    """Asks for `read`."""

    def read(self) -> str:
        """Return the text."""
        ...


class Sized(Protocol):
    """Asks for `size`, and has what isn't checked: data without a value, and a name with an underscore."""

    unit: str

    def size(self) -> int:
        """Return the size."""
        ...

    def _internal(self) -> None:
        """Not checked."""
        ...


class Stream(Readable, Sized, Protocol):
    """Asks for `close`, and inherits `read` and `size`."""

    def close(self) -> None:
        """Close it."""
        ...


class Stored(Stream, Protocol):
    """Asks for nothing of its own."""


class Measured(Sized, Protocol):
    """Asks for `size` as a value, where its parent asks for a method."""

    size = 0


class Source(Protocol[ItemT]):
    """A Protocol with a type parameter, which asks for `following`."""

    def following(self) -> ItemT:
        """Return the next one."""
        ...


class Rows(Source[int], Iterable[int], Protocol):
    """Built on a Protocol with a type parameter, and on one of Python's own."""


class Incoming(io.Reader[bytes], Protocol):
    """Built on one of Python's own abstract classes that has a method with an ordinary name."""

    def close(self) -> None:
        """Close it."""
        ...


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def kind(*methods: str, **values: Any) -> type:
    """
    Make a class with methods of these names.

    Args:
        *methods: The names.
        **values: Its other attributes.

    Returns:
        type: The class, which is called `File`.
    """
    return make_class("File", **{name: lambda self: name for name in methods}, **values)


@pytest.mark.parametrize("protocol", [Stream, Stored])
def test_a_class_without_what_a_parent_asks_for_is_refused(protocol: type) -> None:
    """The error names each missing member, and nothing is bound. One level further up counts as well."""
    book = new_book("class")

    with pytest.raises(TypeError, match=f"Class 'File'.*'{protocol.__name__}'.*Missing members: read, size"):
        book.bind(spell=kind("close"), spellframe=protocol, existence="unique")

    assert not book._spells


def test_an_object_without_what_a_parent_asks_for_is_refused() -> None:
    """An object that exists already is looked at itself, so an attribute of its own counts."""
    book = new_book("object")
    lacking, complete = kind("close", "size")(), kind("close", "size")()
    complete.read = lambda: "its own"

    with pytest.raises(TypeError, match="Existing object 'File'.*Missing members: read"):
        book.bind(spell=lacking, spellframe=Stream, existence="unique")

    assert book.bind(spell=complete, spellframe=Stream, existence="unique")


def test_a_staged_version_without_what_a_parent_asks_for_is_refused() -> None:
    """Otherwise, a notch would put it in the place of one that has everything."""
    book = new_book("staged")
    first = book.bind(spell=kind("close", "read", "size"), spellframe=Stream, existence="unique", permissions="create")
    root = book.conjure(dynamic=True, name="root")
    index = root.get_spell_by_spell_id(first).spell_index

    with pytest.raises(TypeError, match="Missing members: read"):
        root.bind_inactive(spell=kind("close", "size", version=2), spell_index=index, spellframe=Stream,
                           existence="unique", permissions="create")


def test_a_member_of_a_parent_that_cant_be_called_is_refused() -> None:
    """The same as for the Protocol's own members."""
    with pytest.raises(TypeError, match="Missing members: read"):
        new_book("value").bind(spell=kind("close", "size", read="text"), spellframe=Stream, existence="unique")


def test_where_two_protocols_ask_for_one_name_the_closest_counts() -> None:
    """`Measured` is content with a value. Its parent isn't."""
    measured = kind(size=3)
    book = new_book("closest")

    with pytest.raises(TypeError, match="Missing members: size"):
        book.bind(spell=measured, spellframe=Sized, existence="unique")

    assert book.bind(spell=measured, spellframe=Measured, existence="unique")


def test_one_of_pythons_own_that_counts_as_a_protocol_is_a_parent_like_any_other() -> None:
    """`io.Reader` isn't a Protocol by itself, and Python lets a Protocol build on it. It asks for `read`."""
    book = new_book("reader")

    with pytest.raises(TypeError, match="Missing members: read$"):
        book.bind(spell=kind("close"), spellframe=Incoming, existence="unique")

    assert book.bind(spell=kind("close", "read"), spellframe=Incoming, existence="unique")


def test_a_class_that_has_everything_is_bound_and_found_by_the_protocol() -> None:
    """What isn't checked for a Protocol's own members isn't checked for its parents either."""
    book = new_book("complete")
    complete = kind("close", "read", "size")
    book.bind(spell=complete, spellframe=Stream, existence="unique")

    assert isinstance(book.conjure(name="root").meld(spellframe=Stream), complete)


def test_parents_with_type_parameters_and_pythons_own_count_as_well() -> None:
    """`Rows` asks for `following`. Python's `Iterable` only asks for a name with underscores, which isn't checked."""
    book = new_book("generic")

    with pytest.raises(TypeError, match="Missing members: following$"):
        book.bind(spell=kind("close"), spellframe=Rows, existence="unique")

    assert book.bind(spell=kind("following"), spellframe=Rows, existence="unique")


def test_a_function_under_a_protocol_isnt_checked() -> None:
    """It says how the object is made, and nobody knows what it returns before it runs."""
    def make_a_file() -> object:
        """Return something."""
        return types.SimpleNamespace()

    assert new_book("function").bind(spell=make_a_file, spellframe=Stream, existence="unique")
