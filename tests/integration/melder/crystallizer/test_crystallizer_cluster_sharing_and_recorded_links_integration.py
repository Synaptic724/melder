"""
Integration: a transfer records the links it makes (GitHub #582), and a saved world keeps how its cluster shares and
goes on following (GitHub #599).
"""
from collections.abc import Iterator
from pathlib import Path
from typing import Any, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._linked_roots_support import spell_id_of
from tests.integration.melder.crystallizer.test_restore_leaves_out_refused_links_integration import (
    _dynamic_book,
    _recorder,
)
from tests.integration.melder.crystallizer.test_restore_rejoins_a_sharing_cluster_integration import (
    _loaded,
    _reasons,
    _saved,
)


class Tool:
    """The first version of the tool."""


class Second:
    """A holder, so that a later version keeps the class name."""

    class Tool:
        """The second version of the tool."""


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


def _root(name: str, *things: type, existence: Existence = Existence.unique) -> Conduit:
    """Conjure a dynamic root of the default frame with a Book of its own that binds the things."""
    book = _dynamic_book()
    for thing in things:
        book.bind(spell=thing, existence=existence, permissions="create")
    return book.conjure(dynamic=True, name=name)


def _links_of(recorder: Crystallizer, conduit: Conduit) -> List[str]:
    """The link targets that the record holds for a conduit."""
    return recorder._persistence_system.active_profile.capture_whole()["conduit"][conduit._id]["link_targets"]


def _index_of(owner: Conduit) -> Any:
    """The owner's `Tool` index."""
    return owner.get_spell_by_spell_id(spell_id_of(owner, "Tool")).spell_index


def _three(way: str) -> dict:
    """An owner, an heir and a third that borrows `Tool` from the owner, by hand or through a cluster."""
    old, heir, third = _root("old", Tool), _root("heir"), _root("third")
    third.link(old)
    if way == "by hand":
        with third.transaction("link", conduits=[old, third]):
            third.add_spell_to_contract(spell_id=spell_id_of(old, "Tool"), conduit=old)
    else:
        cloud = old.get_conduit_cloud()
        cloud.create_cluster("team")
        for member in (old, heir, third):
            cloud.add_conduit_to_cluster(member, "team")
        cloud.get_cluster("team").add_and_share_spell(old, old.get_spell_by_spell_id(spell_id_of(old, "Tool")))
    return {"old": old, "heir": heir, "third": third}


@pytest.mark.parametrize("way", ["by hand", "through a cluster"])
def test_the_link_a_transfer_makes_is_recorded(way: str) -> None:
    """The third conduit's record lists the new owner, whom it linked."""
    recorder = _recorder()
    roots = _three(way)

    roots["old"].transfer_spell_ownership(
        spell=_index_of(roots["old"]), target_conduit=roots["heir"], force_unshare=False)

    assert roots["heir"]._id in _links_of(recorder, roots["third"])


def test_a_transfer_given_back_leaves_the_records_as_they_were(monkeypatch: pytest.MonkeyPatch) -> None:
    """After a failure the third conduit's record lists the old owner alone."""
    recorder = _recorder()
    roots = _three("by hand")

    def fails(transfer: TransferOfOwnership, *taken: Any) -> None:
        """Fail after the loans have moved."""
        raise RuntimeError("stopped after the move")

    monkeypatch.setattr(TransferOfOwnership, "_lend_cluster_shares", fails)
    with pytest.raises(RuntimeError, match="stopped after the move"):
        roots["old"].transfer_spell_ownership(
            spell=_index_of(roots["old"]), target_conduit=roots["heir"], force_unshare=False)

    assert _links_of(recorder, roots["third"]) == [roots["old"]._id]


def _cluster_world(share_by: str, *, cluster_spell: bool = False) -> None:
    """A `smith` and a member `w` in a cluster; the tool shared by hand, or by the cluster itself."""
    existence = Existence.unique_per_conduit_cluster if cluster_spell else Existence.unique
    smith, w = _root("smith", Tool, existence=existence), _root("w")
    w.link(smith)
    cloud = smith.get_conduit_cloud()
    cloud.create_cluster("team", share_by=share_by)
    for member in (smith, w):
        cloud.add_conduit_to_cluster(member, "team")
    if not cluster_spell:
        cloud.get_cluster("team").add_and_share_spell(
            smith, smith.get_spell_by_spell_id(spell_id_of(smith, "Tool")))


def _after_load(recorder: Crystallizer, in_parallel: bool) -> tuple:
    """Load the world as a new process would, and give the cloud and its report."""
    report = _loaded(_saved(recorder), in_parallel)
    return Aether()._aetheric_frames["default"].conduit_cloud, report


def _notch_to_second(smith: Conduit, existence: Existence = Existence.unique) -> None:
    """Have `smith` notch to a second version of the tool."""
    index = _index_of(smith)
    second = smith.bind_inactive(spell=Second.Tool, spell_index=index, existence=existence, permissions="create")
    smith.notch_spell(spell_index=index, spell_id=second)


def _latecomer(cloud: Any) -> Conduit:
    """Link a new root to `smith` and have it join."""
    late = _root("late")
    late.link(cloud.get_conduit("smith"))
    cloud.add_conduit_to_cluster(late, "team")
    return late


@pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])
def test_a_loaded_cluster_goes_on_following_by_index(in_parallel: bool) -> None:
    """The member and a latecomer follow a notch made after the load."""
    recorder = _recorder()
    _cluster_world("indexes")

    cloud, report = _after_load(recorder, in_parallel)
    _notch_to_second(cloud.get_conduit("smith"))
    late = _latecomer(cloud)

    assert cloud.get_cluster("team").share_by is BorrowAllWay.indexes
    assert type(cloud.get_conduit("w").meld("Tool")) is Second.Tool
    assert type(late.meld("Tool")) is Second.Tool
    assert not [reason for reason in _reasons(report) if "index_subscription" in reason or "shared_entries" in reason]


def test_a_loaded_cluster_by_id_keeps_its_setting_and_its_share() -> None:
    """A latecomer after the load gets the version that was shared, not the one active by then."""
    recorder = _recorder()
    _cluster_world("spell_ids")

    cloud, _report = _after_load(recorder, False)
    _notch_to_second(cloud.get_conduit("smith"))
    late = _latecomer(cloud)

    assert cloud.get_cluster("team").share_by is BorrowAllWay.spell_ids
    with pytest.raises(KeyError):
        late.meld("Tool")
    listing = late.get_all_spells_in_contracts(validate=False) or {}
    assert [entry.spell for _, entry in listing[cloud.get_conduit("smith").id]] == [Tool]


@pytest.mark.parametrize("share_by", ["indexes", "spell_ids"])
def test_a_loaded_cluster_still_carries_what_it_shares_by_itself(share_by: str) -> None:
    """A cluster spell follows a notch made after the load, in either setting."""
    recorder = _recorder()
    _cluster_world(share_by, cluster_spell=True)

    cloud, _report = _after_load(recorder, False)
    cloud.get_cluster("team").elect_leader(cloud.get_conduit("smith").id)
    _notch_to_second(cloud.get_conduit("smith"), Existence.unique_per_conduit_cluster)

    assert type(cloud.get_conduit("w").meld("Tool")) is Second.Tool


def test_the_record_holds_how_the_cluster_shares() -> None:
    """The cluster's saved record names the way."""
    recorder = _recorder()
    _cluster_world("spell_ids")

    clusters = recorder._persistence_system.active_profile.capture_whole()["cluster"]

    assert [payload["share_by"] for payload in clusters.values()] == ["spell_ids"]


def test_a_cluster_spell_bound_after_a_join_is_in_the_saved_record() -> None:
    """The record lists it under its owner, as the running cluster does (#619)."""
    recorder = _recorder()
    owner, member = _root("owner"), _root("member")
    member.link(owner)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    for conduit in (owner, member):
        cloud.add_conduit_to_cluster(conduit, "team")

    late = owner.bind(spell=Tool, existence=Existence.unique_per_conduit_cluster, permissions="create")

    index = owner.get_spell_by_spell_id(late).spell_index
    cluster_id = cloud.get_cluster("team").id
    record = recorder._persistence_system.active_profile.capture_whole()["cluster"][cluster_id]
    assert [(entry["owner_conduit_id"], entry["index_id"]) for entry in record["shared_spells"]] == [
        (owner.id, index.id),
    ]
