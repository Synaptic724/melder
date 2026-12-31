"""
Component: a class that holds a weak proxy is bound and melded (GitHub #560).

Binding it raised `TypeError` while its spell_id was computed, because a weak proxy answers `isinstance` as the thing
it stands in for.
"""
import weakref
from collections.abc import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook


class Engine:
    """Held by proxy as a class value."""


class Numbers(list):
    """A list that takes a weak reference."""


NUMBERS = Numbers([1])


class HoldsAClassProxy:
    """Keeps a weak proxy of a class."""

    engine = weakref.proxy(Engine)


class HoldsAListProxy:
    """Keeps a weak proxy of a list."""

    values = weakref.proxy(NUMBERS)


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a runtime of its own."""

    def reset() -> None:
        """Start the runtime over."""
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether

    reset()
    yield
    reset()


@pytest.mark.parametrize("spell", [HoldsAClassProxy, HoldsAListProxy])
def test_a_class_that_holds_a_weak_proxy_is_bound_and_melded(spell: type) -> None:
    """The bind gives it a spell_id, and a meld builds it."""
    book = Spellbook()
    spell_id = book.bind(spell=spell, existence="unique")
    conduit = book.conjure()

    assert len(spell_id) == 64
    assert isinstance(conduit.meld(spell), spell)
