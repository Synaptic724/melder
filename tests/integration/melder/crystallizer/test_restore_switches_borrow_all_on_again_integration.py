"""
Integration: a load switches borrow all on again (#565), and leaves out a loan that may no longer go (#568).

Borrow all is saved on the link. A load lends what the loaded lender owns, the loans borrowed by hand come back as
they were, and binds after the load are lent. A loan of a version that the lender's policy no longer lends, such as one
recorded while the lender was `whitelist_all`, is left out and named.
"""
import importlib
import sys
from pathlib import Path
from typing import Dict, Iterator, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests.integration.melder.crystallizer.test_restore_leaves_out_refused_links_integration import (
    _dynamic_book,
    _load,
    _recorder,
)


class AllOwned:
    """A spell that the lender has when borrow all is switched on."""


class AllHand:
    """A spell that the borrower asked for by hand."""


class AllLater:
    """A spell that the lender binds after the load."""


class AllOwn:
    """The borrower's own spell."""


_VERSION_MODULE = '''"""One version of Thing, in a module of its own, so that both versions keep the name Thing."""


class Thing:
    """Version {version}."""

    version = {version}
'''


def _versions(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Tuple[type, type]:
    """Write and import two modules, each with its own version of `Thing`."""
    monkeypatch.syspath_prepend(str(folder))
    for version in (1, 2):
        (folder / f"borrow_all_thing_{version}.py").write_text(
            _VERSION_MODULE.format(version=version), encoding="utf-8",
        )
    importlib.invalidate_caches()
    first = importlib.import_module("borrow_all_thing_1").Thing
    second = importlib.import_module("borrow_all_thing_2").Thing
    monkeypatch.delitem(sys.modules, "borrow_all_thing_1")
    monkeypatch.delitem(sys.modules, "borrow_all_thing_2")
    return first, second


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Give each test fresh runtime singletons, and leave fresh ones behind."""

    def reset() -> None:
        Aether._reset_singleton_for_tests()
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Crystallizer._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether

    reset()
    yield
    reset()


@pytest.fixture(autouse=True)
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Route the crystallizer cache into a folder of its own."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _saved(recorder: Crystallizer) -> str:
    """Save a checkpoint and return its id."""
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)
    return checkpoint


def _loaded(checkpoint: str) -> Tuple[Dict[str, object], Conduit, Conduit]:
    """Load the checkpoint as a new process would, and find the two conduits."""
    report = _load(checkpoint)
    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    return report, cloud.get_conduit("alpha"), cloud.get_conduit("beta")


@pytest.mark.parametrize("way", ["indexes", "spell_ids"])
def test_a_load_switches_borrow_all_on_again(way: str) -> None:
    """Everything is lent again, a later bind is lent, and the loan by hand stays after stopping."""
    recorder = _recorder()
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    owner_book.bind(spell=AllOwned, existence=Existence.unique, permissions="create")
    hand = owner_book.bind(spell=AllHand, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    borrower_book.bind(spell=AllOwn, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    beta.add_spell_to_contract(spell_id=hand, conduit=alpha)
    call = beta.borrow_all_indexes if way == "indexes" else beta.borrow_all_spell_ids
    call(conduit=alpha)

    _, alpha, beta = _loaded(_saved(recorder))

    assert beta.meld("AllOwned") is not None
    alpha.bind(spell=AllLater, existence=Existence.unique, permissions="create")
    assert beta.meld("AllLater") is not None
    beta.stop_borrowing_all(conduit=alpha)
    assert beta.meld("AllHand") is not None
    with pytest.raises(KeyError):
        beta.meld("AllOwned")


def test_a_load_leaves_out_a_loan_that_may_no_longer_go(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A version recorded on loan that the lender no longer lends is left out and named, and the load goes on."""
    thing, blocked_thing = _versions(tmp_path, monkeypatch)
    recorder = _recorder()
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    first = owner_book.bind(spell=thing, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    alpha.set_new_policy(Policies.whitelist_all)
    borrower_book.bind(spell=AllOwn, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    index = alpha.get_spell_by_spell_id(first).spell_index
    # Bound for `read`, so only `whitelist_all` lends it over a `create` link.
    blocked = alpha.bind_inactive(spell=blocked_thing, spell_index=index, existence=Existence.unique,
                                  permissions="read")
    beta.add_index_to_contract(index=index, conduit=alpha)
    alpha.set_new_policy(Policies.default)
    # A policy change alone isn't recorded: another link records the lender again, with its policy of now.
    third_book = _dynamic_book()
    third_book.bind(spell=AllHand, existence=Existence.unique, permissions="create")
    alpha.link(third_book.conjure(dynamic=True, name="gamma"))

    report, alpha, beta = _loaded(_saved(recorder))

    assert "loan_blocked_left_out" in str(report)
    assert beta.meld("Thing").version == 1
    assert beta.find_contracted_spell(blocked) is None


def test_a_load_names_a_borrow_all_it_cant_switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """A way that fails at a load is left out and named, and the load goes on."""
    recorder = _recorder()
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    owner_book.bind(spell=AllOwned, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    borrower_book.bind(spell=AllOwn, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    beta.borrow_all_indexes(conduit=alpha)
    checkpoint = _saved(recorder)

    def refusing(self: object, *args: object, **kwargs: object) -> bool:
        """Stand in for a lender that can't be borrowed all from."""
        raise RuntimeError("not today")

    monkeypatch.setattr(
        "melder.aether.conduit.conduit_ward.conduit_ward.ConduitWard._borrow_all", refusing,
    )
    report, _, beta = _loaded(checkpoint)

    assert "borrow_all_left_out" in str(report)
    with pytest.raises(KeyError):
        beta.meld("AllOwned")


def test_a_load_keeps_an_index_borrowed_by_hand_beside_borrow_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After a load and stopping, the hand-borrowed index stays and follows a notch; the rest goes."""
    thing, second_thing = _versions(tmp_path, monkeypatch)
    recorder = _recorder()
    owner_book, borrower_book = _dynamic_book(), _dynamic_book()
    first = owner_book.bind(spell=thing, existence=Existence.unique, permissions="create")
    owner_book.bind(spell=AllOwned, existence=Existence.unique, permissions="create")
    alpha = owner_book.conjure(dynamic=True, name="alpha")
    borrower_book.bind(spell=AllOwn, existence=Existence.unique, permissions="create")
    beta = borrower_book.conjure(dynamic=True, name="beta")
    alpha.link(beta)
    index = alpha.get_spell_by_spell_id(first).spell_index
    second = alpha.bind_inactive(spell=second_thing, spell_index=index, existence=Existence.unique,
                                 permissions="create")
    beta.add_index_to_contract(index=index, conduit=alpha)
    beta.borrow_all_indexes(conduit=alpha)

    _, alpha, beta = _loaded(_saved(recorder))
    beta.stop_borrowing_all(conduit=alpha)

    assert beta.meld("Thing").version == 1
    with pytest.raises(KeyError):
        beta.meld("AllOwned")
    alpha.notch_spell(spell_index=alpha.get_spell_by_spell_id(first).spell_index, spell_id=second)
    assert beta.meld("Thing").version == 2
