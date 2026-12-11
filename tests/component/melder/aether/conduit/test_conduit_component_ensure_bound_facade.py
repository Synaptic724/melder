"""
Component: the Conduit's `ensure_bound` and `check_if_bound` facades over the Spellbook's (0.2.8325, GitHub #358).

`Conduit.ensure_bound` refuses a cleaned conduit, a conduit that is not normal and a frame posture that refuses
binding, as `Conduit.bind` does, and otherwise returns what its Spellbook's `ensure_bound` returns: `(spell_id,
True)` when the call bound the target, `(spell_id, False)` when it was already registered. `Conduit.check_if_bound`
answers from any live conduit, a lesser included, since a lesser shares its root's Spellbook. Real Spellbooks and
conduits; nothing is mocked.
"""
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration


class _Service:
    """A target ensured through the root conduit."""


class _Prebound:
    """A target bound through the Spellbook before conjure, then ensured through the conduit."""


@pytest.fixture(autouse=True)
def isolated_aether() -> Iterator[None]:
    """
    Give each test a fresh Aether singleton, so frames and registries never leak between tests.

    Yields:
        None: Control returns to the test between the two resets.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _book() -> Spellbook:
    """
    A dynamic-posture Spellbook of the default frame with one phase worker, not yet conjured.

    Returns:
        Spellbook: The new Book.
    """
    configuration = SpellbookConfiguration("default")
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame="default", configuration=configuration)


def test_the_root_conduit_binds_once_and_then_reports_the_target_registered() -> None:
    """First call through the root: (spell_id, True) and its Book owns it; second call: (the same, False)."""
    book = _book()
    root = book.conjure(dynamic=True, name="root")
    spell_id = Bind.spell_id_inspector(_Service)
    assert root.ensure_bound(spell=_Service, existence=Existence.many, permissions="create") == (spell_id, True)
    assert book.find_spell_by_spell_id(spell_id) is not None
    assert root.ensure_bound(spell=_Service, existence=Existence.many, permissions="create") == (spell_id, False)
    assert root.check_if_bound(_Service) is True


def test_the_root_conduit_finds_a_target_its_spellbook_bound_before_conjure() -> None:
    """A target bound through the Spellbook is a hit through the conduit, with bind's spell_id."""
    book = _book()
    spell_id = book.bind(spell=_Prebound, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    assert root.ensure_bound(spell=_Prebound, existence=Existence.many, permissions="create") == (spell_id, False)


def test_a_lesser_conduit_refuses_ensure_bound_but_answers_check_if_bound() -> None:
    """Only normal conduits bind, as bind says; check_if_bound reads the Spellbook the lesser shares with its root."""
    book = _book()
    root = book.conjure(dynamic=True, name="root")
    lesser = root.create_lesser_conduit()
    assert lesser.check_if_bound(_Service) is False
    root.ensure_bound(spell=_Service, existence=Existence.many, permissions="create")
    assert lesser.check_if_bound(_Service) is True
    with pytest.raises(RuntimeError, match="Only normal conduits can bind spells."):
        lesser.ensure_bound(spell=_Service, existence=Existence.many, permissions="create")
    lesser.cleanup()


def test_the_conduit_refuses_ensure_bound_where_the_frame_posture_refuses_binding() -> None:
    """A frame that refuses transactions after conjure: the conduit facade refuses before delegating."""
    book = _book()
    book.bind(spell=_Prebound, existence=Existence.many, permissions="create")
    book._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(True)
    root = book.conjure(dynamic=True, name="root")
    with pytest.raises(RuntimeError, match="disabled"):
        root.ensure_bound(spell=_Prebound, existence=Existence.many, permissions="create")
    assert root.check_if_bound(_Prebound) is True


def test_a_cleaned_conduit_refuses_both_facades() -> None:
    """Like the conduit's other calls, both refuse a cleaned conduit with a RuntimeError."""
    book = _book()
    root = book.conjure(dynamic=True, name="root")
    root.cleanup()
    with pytest.raises(RuntimeError):
        root.ensure_bound(spell=_Service, existence=Existence.many, permissions="create")
    with pytest.raises(RuntimeError):
        root.check_if_bound(_Service)
