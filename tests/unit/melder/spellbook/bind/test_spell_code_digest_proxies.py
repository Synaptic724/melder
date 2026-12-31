"""
Unit tests - a value behind a weak proxy gets an id (GitHub #560).

`isinstance` asks `__class__`, and a weak proxy answers with its target's. The rows for numbers and text, for
containers and for classes took the proxy for the thing itself, and the builtin methods that they read through refused
it with a `TypeError`, so a class that held one couldn't be bound.
"""
import functools
import weakref
from typing import Any, Callable, ClassVar, Dict, Tuple

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


class Engine:
    """A class that a proxy stands in for."""


class Numbers(list):
    """A list that takes a weak reference, which a plain list doesn't."""


class Names(dict):
    """A dict that takes a weak reference."""


class Tags(set):
    """A set that takes a weak reference."""


class Ratio(float):
    """A number that takes a weak reference."""


class Label(str):
    """A text that takes a weak reference."""


class Buffer(bytearray):
    """A byte array that takes a weak reference."""


class Holder:
    """An object whose data holds whatever it's given."""

    def __init__(self, value: Any) -> None:
        """Keep the value."""
        self.value = value


def helper() -> int:
    """A function that a proxy stands in for."""
    return 1


def _encoding(target: Any) -> str:
    """Return a target's encoding from a fresh digest."""
    return SpellCodeDigest().target_encoding(target)


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


def _holding(value: Any) -> type:
    """Make a class of the same name and module that holds `value` as a class value."""
    return type("Holding", (), {"__module__": __name__, "value": value})


TARGETS: Dict[str, Tuple[Callable[[], Any], str]] = {
    "a_class": (lambda: Engine, "weakref.CallableProxyType"),
    "a_list": (lambda: Numbers([1]), "weakref.ProxyType"),
    "a_dict": (lambda: Names(one=1), "weakref.ProxyType"),
    "a_set": (lambda: Tags({1}), "weakref.ProxyType"),
    "a_number": (lambda: Ratio(1.5), "weakref.ProxyType"),
    "a_text": (lambda: Label("one"), "weakref.ProxyType"),
    "a_byte_array": (lambda: Buffer(b"one"), "weakref.ProxyType"),
}


class TestAValueBehindAWeakProxyGetsAnId:
    """A proxy counts as a weak reference does: by its type, never by what it stands in for."""

    @pytest.mark.parametrize("kind", sorted(TARGETS))
    def test_a_proxy_reads_as_a_weak_reference(self, kind: str) -> None:
        """Held in a container, the proxy is written as its own type."""
        make, proxy_type = TARGETS[kind]
        target = make()

        assert _encoding([weakref.proxy(target)]) == f"value builtins.list[weakref:{proxy_type}]"

    @pytest.mark.parametrize("kind", sorted(TARGETS))
    def test_a_class_that_holds_a_weak_proxy_gets_a_spell_id(self, kind: str) -> None:
        """The holder's id doesn't depend on what the proxy stands in for, and differs from holding it."""
        make, _ = TARGETS[kind]
        first, second = make(), make()

        assert _id(_holding(weakref.proxy(first))) == _id(_holding(weakref.proxy(second)))
        assert _id(_holding(weakref.proxy(first))) != _id(_holding(first))

    def test_a_proxy_of_a_class_as_a_default_argument_gets_a_spell_id(self) -> None:
        """A function's default goes through the same rows."""

        def build(engine: Any = weakref.proxy(Engine)) -> Any:
            """Return what came."""
            return engine

        assert len(_id(build)) == 64

    def test_an_object_that_holds_a_weak_proxy_gets_a_spell_id(self) -> None:
        """An existing object's data goes through the same rows."""
        target = Numbers([1])

        assert len(_id(Holder(weakref.proxy(target)))) == 64


class TestWhatGotAnIdBeforeReadsAsBefore:
    """The rows that already read through a proxy are left alone, so their ids stay."""

    KEPT: ClassVar[Dict[str, Tuple[Callable[[], Any], str]]] = {
        "a_function": (lambda: helper, "value builtins.list[fn:"),
        "a_partial": (lambda: functools.partial(helper), "value builtins.list[partial("),
    }

    @pytest.mark.parametrize("kind", sorted(KEPT))
    def test_a_proxy_is_still_read_as_what_it_stands_in_for(self, kind: str) -> None:
        """A function or a partial behind a proxy is still read by its code."""
        make, start = self.KEPT[kind]
        target = make()

        assert _encoding([weakref.proxy(target)]).startswith(start)
