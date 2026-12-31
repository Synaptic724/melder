"""
Unit tests - a set that changes while its id is computed doesn't raise (GitHub #562).

The digest walked a set while it read it, so a set that a thread of the program changed meanwhile raised
`RuntimeError: Set changed size during iteration` at bind. It walks a copy now, made in one step.
"""
from collections.abc import Iterator
from typing import Any, Callable, Dict, Set

import pytest

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from tests.mocks.spellbook.changing_set import changing


class Tags(set):
    """A set of the program's own, whose `copy` and `__iter__` must never run while it is read."""

    def copy(self) -> set:
        """Refuse: reading must not run the program's code."""
        raise AssertionError("the digest ran the set's own copy")

    def __iter__(self) -> Iterator[Any]:
        """Refuse: reading must not run the program's code."""
        raise AssertionError("the digest ran the set's own __iter__")


class Keeper:
    """An object whose data is a set."""

    def __init__(self, values: Set[int]) -> None:
        """Keep the set."""
        self.values = values


def _holding(values: Set[int]) -> type:
    """Make a class of this module that holds the set as a class value."""
    return type("Holding", (), {"__module__": __name__, "values": values})


def _as_default(values: Set[int]) -> Callable[[], Any]:
    """Make a function whose default argument is the set."""

    def build(found: Set[int] = values) -> Set[int]:
        """Return what came."""
        return found

    return build


HOLDERS: Dict[str, Callable[[Set[int]], Any]] = {
    "a_class_value": _holding,
    "an_objects_data": Keeper,
    "a_default_argument": _as_default,
}


class TestASetThatChangesWhileItIsReadDoesNotRaise:
    """The id is of the set as one copy found it; no reading raises."""

    @pytest.mark.parametrize("holder", sorted(HOLDERS))
    @pytest.mark.parametrize("kind", [set, Tags])
    def test_a_set_that_another_thread_changes_raises_nothing(self, holder: str, kind: type) -> None:
        """Twenty-five readings of a set that is changing all the time give an id."""
        values = kind(range(2_000))
        target = HOLDERS[holder](values)
        digest = SpellCodeDigest()

        with changing(values):
            found = [digest.spell_id(target) for _ in range(25)]

        assert all(len(spell_id) == 64 for spell_id in found)


class TestASetReadsAsItDidBefore:
    """Reading a copy changes no id, and the set's own methods never run."""

    @pytest.mark.parametrize(
        "values, encoding",
        [
            ({3, 1, 2}, "builtins.set{builtins.int:1,builtins.int:2,builtins.int:3}"),
            (frozenset({"b", "a"}), "builtins.frozenset{builtins.str:'a',builtins.str:'b'}"),
            (Tags((2, 1)), __name__ + ".Tags{builtins.int:1,builtins.int:2}"),
        ],
        ids=["a_set", "a_frozenset", "a_set_of_your_own"],
    )
    def test_a_set_that_stands_still_reads_as_before(self, values: Any, encoding: str) -> None:
        """Items sorted by their text, behind the set's own type."""
        assert SpellCodeDigest().target_encoding([values]) == f"value builtins.list[{encoding}]"
