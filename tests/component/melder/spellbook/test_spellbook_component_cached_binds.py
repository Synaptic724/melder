"""
Component tests - two cached functions are two spells, through a Spellbook (GitHub #561).

A function decorated with `functools.cache` had the id of every other one, so only the first could be bound.
"""
import functools
from typing import Any, Dict, Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


def _reset_world() -> None:
    """Replace the process singletons with a fresh Aether and Nexus."""
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_worlds() -> Iterator[None]:
    """Give each case a fresh world and leave a fresh one behind."""
    _reset_world()
    yield
    _reset_world()


def _book() -> Spellbook:
    """A Spellbook with one phase worker."""
    configuration = SpellbookConfiguration("default").with_defaults()
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame="default", configuration=configuration)


@functools.cache
def settings() -> Dict[str, bool]:
    """A cached provider."""
    return {"debug": False}


@functools.cache
def database() -> List[str]:
    """Another cached provider."""
    return ["connection"]


def test_two_cached_functions_are_bound_and_each_melds_its_own_result() -> None:
    """The second bind was refused as already registered."""
    book = _book()
    first = book.bind(spell=settings, existence=Existence.unique, binding_name="settings")
    second = book.bind(spell=database, existence=Existence.unique, binding_name="database")

    conduit = book.conjure(name="root")

    assert first != second
    assert conduit.meld(spell_id=first) is settings()
    assert conduit.meld(spell_id=second) is database()


def test_the_same_cached_function_is_still_one_spell() -> None:
    """One object is one spell, and the second cached one is bound by `ensure_bound`."""
    book = _book()
    spell_id = book.bind(spell=settings, existence=Existence.unique)

    with pytest.raises(RuntimeError, match="already registered as spell_id " + spell_id):
        book.bind(spell=settings, existence=Existence.unique, binding_name="again")

    assert book.check_if_bound(settings)
    assert not book.check_if_bound(database)
    assert book.ensure_bound(spell=database, existence=Existence.unique, binding_name="database")[1]


def _report(size: int) -> type:
    """A class of its own whose partialmethod asks for `size`, the same in all else."""
    source = ("class Report:\n    def page(self, size):\n        return size\n"
              f"    first = functools.partialmethod(page, {size})\n")
    space: Dict[str, Any] = {"__name__": __name__, "functools": functools}
    exec(source, space)
    return space["Report"]


def test_classes_that_differ_only_inside_a_wrapper_are_both_bound() -> None:
    """The edited class was refused as already registered."""
    book = _book()
    one, other = _report(1), _report(2)
    first = book.bind(spell=one, existence=Existence.unique, binding_name="one")
    second = book.bind(spell=other, existence=Existence.unique, binding_name="other")

    conduit = book.conjure(name="root")

    assert first != second
    assert (conduit.meld(spell_id=first).first(), conduit.meld(spell_id=second).first()) == (1, 2)
