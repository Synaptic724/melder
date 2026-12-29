"""
Component tests: the end of the Aether also ends the caches that serve the whole process (GitHub #492, melder 0.2.8367).

Until 0.2.8366, nobody released them. Two hold compiled plans, at most 4,096 each. The third one holds the names of
frames, and with them up to 64 classes of the program, which could never be collected.
"""
import gc
import weakref
from typing import Any, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.spellbook.spell_compiler.executor_code_cache import executor_code_cache_stats
from melder.aether.spellbook.spell_compiler.executor_factory_cache import (
    build_executor_factory_source,
    executor_factory_cache_size,
    get_or_build_executor_factory,
)
from melder.utilities.helpers.general_helpers import SpellInputUtils
from tests._threads_beside_changes_support import make_class, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def one_world(frame: str) -> weakref.ref:
    """
    Bind, conjure and meld in a frame, with a class of the program as a `spellframe`.

    Args:
        frame: The frame's name.

    Returns:
        weakref.ref: A weak reference to that class.
    """

    class Greeter(Protocol):
        """What the provider is bound under."""

        def greet(self) -> str:
            """
            Greet.

            Returns:
                str: The words.
            """
            ...

    book = new_book(frame)
    book.bind(
        spell=make_class("Polite", greet=lambda self: "hello", frame=frame), spellframe=Greeter, existence="many",
    )
    root = book.conjure(dynamic=True, name="root")
    assert root.meld(spellframe=Greeter).greet() == "hello"
    # Melder only makes a factory for a plan that has got warm after a restart, so this one is made by hand.
    get_or_build_executor_factory(
        factory_source=build_executor_factory_source(
            inner_source="def answer():\n    return number\n", binding_names=("number",), executor_name="answer",
        ),
        source_name="<test>",
        static_namespace={},
    )
    return weakref.ref(Greeter)


def sizes() -> list:
    """
    Return how much each of the three caches holds.

    Returns:
        list: The compiled code, the factories, and the names of frames.
    """
    return [
        executor_code_cache_stats()["entries"],
        executor_factory_cache_size(),
        SpellInputUtils.normalize_frame_key.cache_info().currsize,
    ]


def test_the_end_of_the_aether_empties_the_three_caches() -> None:
    """A world fills them, and the end of its Aether takes everything with it."""
    one_world("filled")
    assert all(size > 0 for size in sizes())

    Aether().cleanup()

    assert sizes() == [0, 0, 0]


def test_a_class_of_the_program_can_be_collected_once_the_aether_has_ended() -> None:
    """Nothing of Melder's holds a Protocol that was used as a `spellframe`."""
    greeter = one_world("collected")

    Aether().cleanup()
    gc.collect()

    assert greeter() is None


def test_the_caches_end_when_something_else_fails_to(monkeypatch: pytest.MonkeyPatch) -> None:
    """The error goes on to the caller, and the caches are empty all the same."""
    one_world("failing")
    aether = Aether()

    def fail(self: object) -> None:
        """Fail in the middle of the end."""
        raise OSError("the utility system can't end")

    monkeypatch.setattr(type(aether._aether_utility_system), "cleanup", fail)

    with pytest.raises(OSError, match="can't end"):
        aether.cleanup()

    assert sizes() == [0, 0, 0]


def test_the_next_aether_fills_them_again() -> None:
    """A start after the end works as the first one did."""
    one_world("first")
    Aether().cleanup()
    reset_aether()

    one_world("second")

    assert all(size > 0 for size in sizes())
