"""
Unit tests - the functions that wrappers of Python's library keep count in a spell_id (GitHub #561).

`partialmethod`, `singledispatchmethod`, `DynamicClassAttribute` and `enum.property` were read by their type alone,
so an edit inside one left the class's id, and the edited class was refused as already registered.
"""
import abc
import enum
import functools
import types
from typing import Any, ClassVar, Dict, Tuple

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


def _made(source: str) -> Any:
    """Run source as a module of the program would, and return its `T`."""
    space: Dict[str, Any] = {"__name__": "userworld", "abc": abc, "enum": enum, "functools": functools, "types": types}
    exec(source, space)
    return space["T"]


def _id(target: Any) -> str:
    """Return a target's spell_id from a fresh digest."""
    return SpellCodeDigest().spell_id(target)


class TestTheKeptFunctionsCount:
    """An edit inside a wrapper moves the id of the class that holds it."""

    CHANGES: ClassVar[Dict[str, Tuple[str, str, str]]] = {
        "a_partialmethods_function": (
            "def go(self, x, y=0):\n    return 1\nclass T:\n    one = functools.partialmethod(go, 1)\n",
            "return 1", "return 2"),
        "a_partialmethods_argument": (
            "def go(self, x, y=0):\n    return x\nclass T:\n    one = functools.partialmethod(go, 1)\n",
            "go, 1)", "go, 2)"),
        "a_partialmethods_keyword": (
            "def go(self, x, y=0):\n    return x\nclass T:\n    one = functools.partialmethod(go, 1, y=2)\n",
            "y=2)", "y=3)"),
        "a_dispatch_methods_default": (
            "class T:\n    @functools.singledispatchmethod\n    def show(self, x):\n        return 1\n",
            "return 1", "return 2"),
        "a_dispatch_methods_registered_function": (
            "def number(self, x):\n    return 1\nclass T:\n    @functools.singledispatchmethod\n"
            "    def show(self, x):\n        return 0\n    show.register(int, number)\n",
            "return 1", "return 2"),
        "a_dispatch_methods_registered_class": (
            "def number(self, x):\n    return 1\nclass T:\n    @functools.singledispatchmethod\n"
            "    def show(self, x):\n        return 0\n    show.register(int, number)\n",
            "register(int", "register(float"),
        "a_dynamic_attributes_getter": (
            "class T:\n    @types.DynamicClassAttribute\n    def size(self):\n        return 1\n",
            "return 1", "return 2"),
        "a_dynamic_attributes_setter": (
            "def put(self, value):\n    self.held = 1\n"
            "class T:\n    size = types.DynamicClassAttribute(None, put)\n",
            "held = 1", "held = 2"),
        "a_dynamic_attributes_deleter": (
            "def drop(self):\n    self.held = 1\n"
            "class T:\n    size = types.DynamicClassAttribute(None, None, drop)\n",
            "held = 1", "held = 2"),
        "an_enum_propertys_getter": (
            "class T(enum.Enum):\n    A = 1\n    @enum.property\n    def twice(self):\n        return 2\n",
            "return 2", "return 3"),
    }

    @pytest.mark.parametrize("change", sorted(CHANGES))
    def test_an_edit_inside_it_moves_the_id(self, change: str) -> None:
        """Two sources, two ids; one source built again gives the same one."""
        source, old, new = self.CHANGES[change]
        assert old in source

        assert _id(_made(source)) != _id(_made(source.replace(old, new)))
        assert _id(_made(source)) == _id(_made(source))


class TestWhatDoesNotCount:
    """The order of registrations, the registry's caches, and nothing of a program's own wrappers changes."""

    def test_the_order_of_registrations_leaves_the_id(self) -> None:
        """Modules can be imported in another order."""
        source = ("def number(self, x):\n    return 1\ndef text(self, x):\n    return 2\n"
                  "class T:\n    @functools.singledispatchmethod\n    def show(self, x):\n        return 0\n"
                  "    FIRST\n    SECOND\n")
        one = source.replace("FIRST", "show.register(int, number)").replace("SECOND", "show.register(str, text)")
        other = source.replace("FIRST", "show.register(str, text)").replace("SECOND", "show.register(int, number)")

        assert _id(_made(one)) == _id(_made(other))

    def test_a_registration_on_an_abstract_class_elsewhere_leaves_the_id(self) -> None:
        """The dispatcher keeps a counter of those; it is not part of the class."""
        made = _made("class Sized(abc.ABC):\n    pass\n"
                     "class T:\n    @functools.singledispatchmethod\n    def show(self, x):\n        return 0\n"
                     "    show.register(Sized, lambda self, x: 1)\n")
        before = _id(made)

        class Elsewhere(abc.ABC):
            """An abstract class that has nothing to do with T."""

        Elsewhere.register(int)
        made().show(3)

        assert _id(made) == before

    def test_a_programs_own_subclass_counts_with_its_data(self) -> None:
        """A subclass of one of these is an object of the program, read with what it holds."""
        source = ("class Labelled(functools.partialmethod):\n    pass\n"
                  "def go(self):\n    return 1\nclass T:\n    one = Labelled(go)\n    one.label = 'a'\n")

        assert _id(_made(source)) != _id(_made(source.replace("label = 'a'", "label = 'b'")))

    def test_the_property_enum_makes_for_a_member_called_name_reads_as_before(self) -> None:
        """`enum` puts one into the class for such a member; the member itself already counts."""
        made = _made("class T(str, enum.Enum):\n    name = 'n'\n    value = 'v'\n")

        redirect = made.__dict__["name"]

        assert SpellCodeDigest().target_encoding([redirect]) == "value builtins.list[ref:enum.property]"
        assert _id(made) != _id(_made("class T(str, enum.Enum):\n    name = 'other'\n    value = 'v'\n"))

    @pytest.mark.parametrize(
        "kept, part",
        [
            pytest.param("functools.partialmethod(go)", "func", id="a_partialmethod_without_its_function"),
            pytest.param("functools.singledispatchmethod(go)", "dispatcher", id="a_dispatch_method_without_registry"),
        ],
    )
    def test_a_wrapper_without_its_parts_still_gets_an_id(self, kept: str, part: str) -> None:
        """Somebody deleted an attribute; an id is made and nothing raises."""
        made = _made(f"def go(self):\n    return 1\nclass T:\n    one = {kept}\n")
        delattr(made.__dict__["one"], part)

        assert len(_id(made)) == 64
