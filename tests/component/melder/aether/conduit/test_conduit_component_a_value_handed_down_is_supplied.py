"""
Component tests: what a class hands down with the `override` of its SpellMap or its SpellContract is supplied (GitHub
#536, melder 0.2.8367).

`SpellMap(Child, override={"value": 1})` builds a Child with that value. Until 0.2.8366, that failed when the value was
for an input whose type nobody has bound: the plan only looked at the `override` of the meld, and said that the value
was missing.
"""
from typing import Any, Dict, Optional, Union

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from tests._linked_roots_support import pull
from tests._open_contracts_support import Handed, refused
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Nowhere:
    """A type that nobody binds."""


def child_class(label: str, asks: str) -> type:
    """
    Make a class with two inputs that nothing registered provides.

    Args:
        label: A value of the class, so that no two tests bind the same code.
        asks: "type" for a type that nobody has bound, "contract" for a SpellContract that nobody fills.

    Returns:
        type: The class.
    """
    if asks == "type":

        class Child:
            """Asks by a type, twice."""

            world = label

            def __init__(self, value: Nowhere, second: Optional[Nowhere] = None) -> None:
                """Keep both."""
                self.value, self.second = value, second

        return Child

    class Child:
        """Asks by contract."""

        world = label

        def __init__(self, value: object = SpellContract(spell=Nowhere), second: object = None) -> None:
            """Keep both."""
            self.value, self.second = value, second

    return Child


def family(frame: str, asks: str, over: str, payload: Optional[Dict[str, Any]]) -> Conduit:
    """
    Make a root with a Parent that asks for its Child, and hands something down.

    Args:
        frame: The frame's name. Each test needs one of its own.
        asks: How the Child asks for its value (`child_class`).
        over: "map" for a SpellMap in one Book, "link" for a SpellContract over a link.
        payload: The `override` of the SpellMap or the SpellContract.

    Returns:
        Conduit: The root of the Parent.
    """
    child = child_class(frame, asks)
    descriptor: Union[SpellMap, SpellContract]
    if over == "map":
        descriptor = SpellMap(child, override=payload)
    else:
        descriptor = SpellContract(spell=child, override=payload)

    class Parent:
        """Hands something down to its Child."""

        world = frame

        def __init__(self, child: object = descriptor) -> None:
            """Keep it."""
            self.child = child

    book = new_book(frame)
    if over == "map":
        book.bind(spell=child, existence="many")
    book.bind(spell=Parent, existence="many")
    root = book.conjure(dynamic=True, name="root")
    if over == "link":
        lending = new_book(frame)
        lending.bind(spell=child, existence="many", permissions="create")
        pull(root, lending.conjure(dynamic=True, name="lender"), "Child")
    return root


WAYS = pytest.mark.parametrize("over", ["map", "link"])
ASKS = pytest.mark.parametrize("asks", ["type", "contract"])


@WAYS
@ASKS
@pytest.mark.parametrize("how", ["by_name", "by_position"])
def test_a_value_that_is_handed_down_arrives(asks: str, over: str, how: str) -> None:
    """By its name or by its place, in one Book or over a link."""
    value = Handed()
    payload: Dict[str, Any] = {"value": value} if how == "by_name" else {"__args__": [value]}
    root = family(f"arrives-{asks}-{over}-{how}", asks, over, payload)

    assert root.meld("Parent").child.value is value


@WAYS
@ASKS
def test_without_a_value_the_child_still_asks(asks: str, over: str) -> None:
    """A Parent that hands nothing down gets the error about its Child, and so does one that hands down another one."""
    for number, payload in enumerate((None, {"second": Handed()})):
        root = family(f"asks-{asks}-{over}-{number}", asks, over, payload)

        error = refused(lambda: root.meld("Parent"))

        assert (error.spell_name, error.unresolved_params) == ("Child", ("value",))


@WAYS
@ASKS
def test_the_override_of_the_meld_wins_over_what_is_handed_down(asks: str, over: str) -> None:
    """The caller has the last word, for one meld."""
    handed, mine = Handed(), Handed()
    root = family(f"wins-{asks}-{over}", asks, over, {"value": handed})

    assert root.meld("Parent", override={"child>value": mine}).child.value is mine
    assert root.meld("Parent").child.value is handed


@ASKS
def test_a_child_that_is_melded_by_itself_gets_nothing_handed_down(asks: str) -> None:
    """What the Parent hands down belongs to the Parent's Child."""
    root = family(f"alone-{asks}", asks, "map", {"value": Handed()})

    assert refused(lambda: root.meld("Child")).unresolved_params == ("value",)
