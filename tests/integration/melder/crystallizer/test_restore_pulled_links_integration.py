"""
Integration tests - a saved world keeps what a borrow with its dependencies linked and lent (#579).

A pull started a link and added loans, and recorded neither. A load then lost them, or failed as a whole with
"No contract found" once a later borrow had recorded the loan without its link. Every case runs through both load
drivers.
"""
from pathlib import Path
from typing import Dict, Iterable, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.spellbook.spell import Spell
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystal_loader_system.restore_engine import RestoreEngine
from melder.crystallizer.crystals.contract_crystal import ContractCrystal
from tests._linked_roots_support import spell_id_of
from tests.integration.melder.crystallizer.test_restore_link_policies_integration import (
    SavedWorld,
    _activate,
    _book,
    _checkpointed,
    _conduit,
    _reboot,
    _saved_and_loaded,
    _state,
    cache_root,
    parallel,
    reset_world_singletons,
)


class Part:
    """What a third conduit owns and a pull brings along."""


class Bolt:
    """Another spell of that conduit, borrowed by hand."""


class Machine:
    """The lender's spell. It needs a `Part`, which the lender borrows."""

    def __init__(self, part: Part) -> None:
        """Keep the part, which is somebody else's to end."""
        self._cleaned = False
        self.part = part

    def cleanup(self) -> None:
        """Let go of the borrowed part. It can run twice."""
        if self._cleaned:
            return
        del self.part
        self._cleaned = True


def _world(existence: str = "unique") -> Dict[str, Conduit]:
    """`parts` owns `Part` and `Bolt`; `machines` borrows `Part` and binds `Machine`; `borrower` links `machines`."""
    books = {"parts": _book(), "machines": _book(), "borrower": _book()}
    world = {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}
    world["parts"].bind(spell=Part, existence=existence, permissions="create")
    world["parts"].bind(spell=Bolt, existence="unique", permissions="create")
    world["machines"].link(world["parts"])
    world["machines"].add_spell_to_contract(spell_id=spell_id_of(world["parts"], "Part"), conduit=world["parts"])
    world["machines"].bind(spell=Machine, existence="unique_per_conduit_cluster", permissions="create")
    world["machines"].link(world["borrower"])
    return world


def _borrow(world: Dict[str, Conduit], owner: str, name: str, pull: bool = False) -> None:
    """The borrower takes one spell of `owner` by hand, with its dependencies when `pull` is set."""
    world["borrower"].add_spell_to_contract(
        spell_id=spell_id_of(world[owner], name), conduit=world[owner], link_dependencies=pull,
    )


def _clustered(parts_is_a_member: bool) -> Dict[str, Conduit]:
    """The world with `machines` and `borrower` in a cluster, whose share of `Machine` pulls `Part`."""
    world = _world("unique_per_conduit_cluster" if parts_is_a_member else "unique")
    cloud = Aether().get_conduit_cloud(SavedWorld.FRAME)
    cloud.create_cluster("team")
    members = ["parts", "machines", "borrower"] if parts_is_a_member else ["machines", "borrower"]
    for name in members:
        cloud.add_conduit_to_cluster(world[name], "team")
    assert "parts" in _links("borrower")
    return world


def _links(name: str) -> List[str]:
    """The names a conduit of the shared frame is linked to."""
    return sorted(peer.name for peer in _conduit(name).get_links())


def _delete_the_cluster() -> None:
    """End the cluster, which cuts a link that only a pull made once it is empty."""
    Aether().get_conduit_cloud(SavedWorld.FRAME).delete_cluster("team")


def _load(crystallizer: Crystallizer, parallel: bool, checkpoint_id: str) -> None:
    """Start afresh and load one checkpoint, which has to complete."""
    rebooted = _reboot(parallel)
    rebooted.reload_cached_checkpoint(checkpoint_id)
    assert rebooted.load_checkpoint(checkpoint_id)["status"] == "complete"


def _make_no_missing_link(
        engine: RestoreEngine, side_a: Conduit, side_b: Conduit, payload: Dict[str, object],
) -> bool:
    """Stand in for a load without the repair, as 0.2.8387's was: it makes no link for a saved loan."""
    return False


def _record_nothing(ward: ConduitWard, contracts: Iterable[Contract], started_a_link: bool) -> None:
    """Stand in for a pull that records nothing, as 0.2.8387's did."""


def _record_pulls_as_before(monkeypatch: pytest.MonkeyPatch) -> None:
    """Save as 0.2.8387 did: a pull records nothing and a saved contract has no pull mark."""
    original = ContractCrystal.describe

    def without_the_mark(crystal: ContractCrystal) -> Dict[str, object]:
        """The record without the key that older versions don't write."""
        data = original(crystal)
        data.pop("made_by_a_pull", None)
        return data

    monkeypatch.setattr(ContractCrystal, "describe", without_the_mark)
    monkeypatch.setattr(ConduitWard, "_record_a_pull", _record_nothing)


@pytest.mark.parametrize("by_hand_first", [False, True], ids=["new link", "linked by hand before"])
def test_a_pulled_loan_and_its_link_come_back(cache_root: Path, parallel: bool, by_hand_first: bool) -> None:
    """The load has the link the pull started, or used, and the loan it added."""
    crystallizer = _activate(parallel)
    world = _world()
    if by_hand_first:
        world["borrower"].link(world["parts"])
    _borrow(world, "machines", "Machine", pull=True)
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Part).__class__ is Part


def test_a_save_made_now_holds_every_link_itself(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A load that makes no missing link, as an older version's, gets the pulled link from the save."""
    monkeypatch.setattr(RestoreEngine, "_link_for_saved_loans", _make_no_missing_link)
    crystallizer = _activate(parallel)
    world = _world()
    _borrow(world, "machines", "Machine", pull=True)
    _borrow(world, "parts", "Bolt")
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved


def test_one_more_borrow_from_the_pulled_lender_does_not_fail_the_load(cache_root: Path, parallel: bool) -> None:
    """The later borrow records the loan with the third conduit, whose link the load needs."""
    crystallizer = _activate(parallel)
    world = _world()
    _borrow(world, "machines", "Machine", pull=True)
    _borrow(world, "parts", "Bolt")
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Part).__class__ is Part
    assert loaded["borrower"].meld(spell=Bolt).__class__ is Bolt


def test_a_borrow_of_several_with_their_dependencies_is_saved(cache_root: Path, parallel: bool) -> None:
    """The bulk call pulls the same way."""
    crystallizer = _activate(parallel)
    world = _world()
    machine = spell_id_of(world["machines"], "Machine")
    with world["borrower"].transaction("link", conduits=list(world.values())):
        report = world["borrower"].add_spells_to_contract([machine], conduit=world["machines"], link_dependencies=True)
    assert report == {machine: True}
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Part).__class__ is Part


@pytest.mark.parametrize("parts_is_a_member", [False, True], ids=["owner outside", "owner in the cluster"])
def test_a_cluster_share_that_pulled_comes_back(cache_root: Path, parallel: bool, parts_is_a_member: bool) -> None:
    """The links are the saved ones, whichever member the cluster served first."""
    crystallizer = _activate(parallel)
    world = _clustered(parts_is_a_member)
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved


def test_deleting_the_cluster_after_a_load_cuts_the_pulled_link(cache_root: Path, parallel: bool) -> None:
    """A link that only a pull made still counts as one after a load."""
    crystallizer = _activate(parallel)
    _clustered(parts_is_a_member=False)
    checkpoint_id = _checkpointed(crystallizer)
    _delete_the_cluster()
    live = _links("borrower")

    _load(crystallizer, parallel, checkpoint_id)
    _delete_the_cluster()

    assert live == ["machines"]
    assert _links("borrower") == live


def test_a_link_made_by_hand_after_the_pull_stays_when_the_cluster_goes(cache_root: Path, parallel: bool) -> None:
    """Asking for the link by hand makes it the borrower's own, in the saved world too."""
    crystallizer = _activate(parallel)
    world = _clustered(parts_is_a_member=False)
    world["borrower"].link(world["parts"])
    checkpoint_id = _checkpointed(crystallizer)
    _delete_the_cluster()
    live = _links("borrower")

    _load(crystallizer, parallel, checkpoint_id)
    _delete_the_cluster()

    assert live == ["machines", "parts"]
    assert _links("borrower") == live


def test_a_world_loaded_twice_keeps_its_pulled_link_and_its_mark(cache_root: Path, parallel: bool) -> None:
    """What a loaded world records holds the pull again."""
    crystallizer = _activate(parallel)
    world = _clustered(parts_is_a_member=False)
    saved = _state(world)
    first = _state(_saved_and_loaded(crystallizer, parallel, names=tuple(world)))

    again = _saved_and_loaded(Crystallizer(), parallel, names=tuple(world))
    _delete_the_cluster()

    assert first == saved
    assert _state(again)["borrower"][1] == ["machines"]


def test_releasing_the_root_after_a_load_ends_what_it_ended_before(cache_root: Path, parallel: bool) -> None:
    """The loaded loans carry the root they were pulled for."""
    crystallizer = _activate(parallel)
    world = _world()
    _borrow(world, "machines", "Machine", pull=True)
    root = spell_id_of(world["machines"], "Machine")
    checkpoint_id = _checkpointed(crystallizer)
    with world["borrower"].transaction("link", conduits=list(world.values())):
        world["borrower"].remove_root_from_contracts(root_spell_id=root)
    live = _links("borrower")

    _load(crystallizer, parallel, checkpoint_id)
    loaded = {name: _conduit(name) for name in ("parts", "machines", "borrower")}
    with loaded["borrower"].transaction("link", conduits=list(loaded.values())):
        loaded["borrower"].remove_root_from_contracts(root_spell_id=spell_id_of(loaded["machines"], "Machine"))

    assert _links("borrower") == live


def test_a_pull_that_fails_leaves_nothing_in_the_saved_world(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What was taken back was never recorded."""
    crystallizer = _activate(parallel)
    world = _world()
    part = spell_id_of(world["parts"], "Part")
    add = Spellbook._add_contracted_spell

    def refuse_part(book: Spellbook, spell: Spell, conduit_id: str) -> None:
        """Take every copy but the dependency."""
        if spell.spell_id == part:
            raise RuntimeError("no parts today")
        add(book, spell, conduit_id)

    # Only while the pull runs: the load lends `Part` to `machines` again, which has to work.
    with monkeypatch.context() as refusing:
        refusing.setattr(Spellbook, "_add_contracted_spell", refuse_part)
        with pytest.raises(RuntimeError, match="no parts today"):
            _borrow(world, "machines", "Machine", pull=True)
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert saved["borrower"][1] == ["machines"]
    assert _state(loaded) == saved
    with pytest.raises(KeyError):
        loaded["borrower"].meld(spell=Part)


def test_a_transfer_that_lends_a_cluster_share_again_is_saved(cache_root: Path, parallel: bool) -> None:
    """The new owner lends to the cluster with the dependencies, as the old one did."""
    crystallizer = _activate(parallel)
    world = _world()
    heir = _book()
    cloud = Aether().get_conduit_cloud(SavedWorld.FRAME)
    world["heir"] = heir.conjure(dynamic=True, name="heir")
    world["heir"].link(world["parts"])
    world["heir"].add_spell_to_contract(spell_id=spell_id_of(world["parts"], "Part"), conduit=world["parts"])
    world["machines"].link(world["heir"])
    cloud.create_cluster("team")
    for name in ("machines", "heir", "borrower"):
        cloud.add_conduit_to_cluster(world[name], "team")
    machine = spell_id_of(world["machines"], "Machine")
    world["machines"].transfer_spell_ownership(spell=machine, target_conduit=world["heir"])
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved


def test_a_save_made_before_this_change_loads_with_the_link_it_lacks(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The saved loan says who was linked to whom, so the load makes the link and goes on."""
    _record_pulls_as_before(monkeypatch)
    crystallizer = _activate(parallel)
    world = _world()
    _borrow(world, "machines", "Machine", pull=True)
    _borrow(world, "parts", "Bolt")
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Part).__class__ is Part
    assert loaded["borrower"].meld(spell=Bolt).__class__ is Bolt


def test_a_link_the_load_has_to_make_counts_as_a_pull_s(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a pull could have left a loan without its link, so deleting the cluster still cuts it."""
    _record_pulls_as_before(monkeypatch)
    crystallizer = _activate(parallel)
    world = _clustered(parts_is_a_member=False)
    _borrow(world, "parts", "Bolt")
    with world["borrower"].transaction("link", conduits=[world["borrower"], world["parts"]]):
        world["borrower"].remove_spell_from_contract(
            spell_id=spell_id_of(world["parts"], "Bolt"), conduit=world["parts"],
        )
    assert _links("borrower") == ["machines", "parts"]
    checkpoint_id = _checkpointed(crystallizer)

    _load(crystallizer, parallel, checkpoint_id)
    before = _links("borrower")
    _delete_the_cluster()

    assert before == ["machines", "parts"]
    assert _links("borrower") == ["machines"]


def test_a_loan_that_was_never_saved_stays_lost(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The load invents nothing: a save made before this change, with no later borrow, has no trace of the pull."""
    _record_pulls_as_before(monkeypatch)
    crystallizer = _activate(parallel)
    world = _world()
    _borrow(world, "machines", "Machine", pull=True)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded)["borrower"][1] == ["machines"]
    with pytest.raises(KeyError):
        loaded["borrower"].meld(spell=Part)
