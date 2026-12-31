"""
Component: what failed or moved while its spell_id was computed is bound (GitHub #562, #563, #566).

A class whose set a thread keeps changing raised `RuntimeError` at bind, a function from `create_autospec` raised
`TypeError`, and a `singledispatch` function got another id once any class was registered on an abstract class.
"""
import abc
import functools
from collections.abc import Iterator
from unittest.mock import create_autospec

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from tests.mocks.spellbook.changing_set import changing


class Busy:
    """Keeps a set that a test changes while it is bound."""

    tags = set(range(2_000))


def build_report() -> str:
    """The function that the autospec stands in for."""
    return "report"


class Shape(abc.ABC):
    """An abstract class that the dispatcher registers on."""


@functools.singledispatch
def describe(value: object) -> str:
    """The generic case."""
    return "object"


@describe.register(Shape)
def _describe_shape(value: Shape) -> str:
    """The case of a shape."""
    return "shape"


def _start_over() -> None:
    """Start the runtime over."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a runtime of its own."""
    _start_over()
    yield
    _start_over()


def test_a_class_whose_set_changes_is_bound_and_melded() -> None:
    """Ten binds in ten runtimes, each while the set changes, and the last one melds."""
    with changing(Busy.tags):
        for _ in range(10):
            _start_over()
            book = Spellbook()
            spell_id = book.bind(spell=Busy, existence="unique")

    assert len(spell_id) == 64
    assert isinstance(book.conjure().meld(Busy), Busy)


def test_a_function_from_create_autospec_is_bound_and_melded() -> None:
    """The meld calls the autospecced function, which answers as its mock does."""
    mocked = create_autospec(build_report, return_value="mocked report")
    book = Spellbook()
    spell_id = book.bind(spell=mocked, existence="unique")

    assert len(spell_id) == 64
    assert book.conjure().meld(mocked) == "mocked report"
    mocked.assert_called_once_with()


def test_a_singledispatch_function_binds_under_the_same_id_after_an_abc_register() -> None:
    """A second runtime, after a class was registered elsewhere, gives it the same id."""
    first = Spellbook().bind(spell=describe, existence="unique")

    abc.ABCMeta("Elsewhere", (), {}).register(int)
    describe(1)
    _start_over()

    assert Spellbook().bind(spell=describe, existence="unique") == first
