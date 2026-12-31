"""
Integration: a load joins a cluster that shares everything again (#584, design `518_cluster_shares_all` row 12).

The saved world keeps the cluster's kind, its members and the links it made. A load replays the links, joins the
members again, and makes no link that the saved world didn't have. Both load drivers are run.
"""
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Dict, List, Tuple, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.restore_engine import RestoreEngine
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._linked_roots_support import spell_id_of
from tests.integration.melder.crystallizer.test_restore_leaves_out_refused_links_integration import (
    _dynamic_book,
    _recorder,
)


class Bus:
    """Alpha's thing."""


class Log:
    """Alpha's thing that it blocks."""


class Clock:
    """Beta's thing."""


class Cache:
    """What the block_all member whitelists."""


class Mail:
    """What the block_all member keeps."""


class North:
    """An inbound_only member's thing."""


class South:
    """The other inbound_only member's thing."""


class Late:
    """Bound after the load."""


THINGS = (Bus, Log, Clock, Cache, Mail, North, South)
NAMES = ("alpha", "beta", "gate", "north", "south")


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


def _root(name: str, *things: type, policy: Policies = Policies.default) -> Conduit:
    """Conjure a dynamic root of the default frame with a Book of its own that binds the things."""
    book = _dynamic_book()
    for thing in things:
        book.bind(spell=thing, existence=Existence.unique, permissions="create")
    return book.conjure(dynamic=True, name=name, policy=policy)


def _world() -> Dict[str, Conduit]:
    """
    Build the sharing cluster's world: a block, a block_all member, two that can't link, a hand loan and a cut link.

    Returns:
        Dict[str, Conduit]: The roots by name.
    """
    alpha, beta = _root("alpha", Bus, Log), _root("beta", Clock)
    gate = _root("gate", Cache, Mail)
    north, south = _root("north", North, policy=Policies.inbound_only), _root(
        "south", South, policy=Policies.inbound_only,
    )
    alpha.block_spells(spell_ids=[spell_id_of(alpha, "Log")])
    gate.whitelist_spells(spell_ids=[spell_id_of(gate, "Cache")])
    gate.set_new_policy("block_all")
    cloud = alpha.get_conduit_cloud()
    cloud.create_cluster("team", share_everything=True)
    for member in (alpha, beta, gate, north):
        cloud.add_conduit_to_cluster(member, "team")
    with pytest.raises(RuntimeError, match="can't be linked"):
        cloud.add_conduit_to_cluster(south, "team")
    with beta.transaction("link", conduits=[alpha, beta]):
        beta.add_spell_to_contract(spell_id=spell_id_of(alpha, "Bus"), conduit=alpha, permissions="create")
    beta.sever_link(north)
    return {"alpha": alpha, "beta": beta, "gate": gate, "north": north, "south": south}


def _can(conduit: Conduit, thing: type) -> bool:
    """Tell whether a conduit can meld a class."""
    try:
        conduit.meld(thing)
    except KeyError:
        return False
    return True


def _picture(roots: Dict[str, Conduit]) -> Dict[str, List[str]]:
    """Per root: what it can meld, and whom it is linked to."""
    return {
        name: sorted(thing.__name__ for thing in THINGS if _can(conduit, thing))
        + sorted("-> " + peer.name for peer in conduit.get_links())
        for name, conduit in roots.items()
    }


def _saved(recorder: Crystallizer) -> str:
    """Save a checkpoint and return its id."""
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)
    return checkpoint


def _loaded(checkpoint: str, in_parallel: bool) -> Dict[str, object]:
    """Load the checkpoint as a new process would, with the driver asked for."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.set_property("restore_parallel_enabled", in_parallel)
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    crystallizer.reload_cached_checkpoint(checkpoint)
    return crystallizer.load_checkpoint(checkpoint)


def _reasons(report: Dict[str, object]) -> List[str]:
    """The shortfall reasons of a load report."""
    return [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]


@pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])
def test_a_load_gives_every_member_what_it_had_and_no_other_link(in_parallel: bool) -> None:
    """Row 12: each member melds what it could before over the same links, and a later bind reaches them."""
    recorder = _recorder()
    before = _picture(_world())

    report = _loaded(_saved(recorder), in_parallel)

    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    roots = {name: cloud.get_conduit(name) for name in NAMES}
    assert report["status"] == "complete"
    # Every load says that the recorder's own policy is set at boot; nothing about the cluster or its links.
    assert _reasons(report) == ["crystallizer_policy_recorded_reload_is_boot_time_act"]
    cluster = cloud.get_cluster("team")
    assert cluster.share_everything
    assert cluster.get_members() == {conduit.id for conduit in roots.values()}
    assert roots["gate"].policy is Policies.block_all
    assert roots["north"].policy is Policies.inbound_only
    assert _picture(roots) == before

    roots["beta"].bind(spell=Late, existence=Existence.unique, permissions="create")
    assert _can(roots["alpha"], Late) and _can(roots["gate"], Late)


@pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])
def test_a_leave_after_a_load_takes_back_the_shares_and_cuts_the_cluster_links(in_parallel: bool) -> None:
    """Row 12 with row 5: the load keeps which links the cluster made, so a leave cuts them."""
    recorder = _recorder()
    _world()
    _loaded(_saved(recorder), in_parallel)
    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    alpha, beta, gate = (cloud.get_conduit(name) for name in ("alpha", "beta", "gate"))

    cloud.remove_conduit_from_cluster(gate, "team")

    assert gate.get_links() == []
    assert not _can(gate, Bus) and not _can(alpha, Cache) and not _can(beta, Cache)
    assert _can(gate, Cache) and _can(gate, Mail) and _can(beta, Bus)


def test_a_parallel_load_joins_a_sharing_cluster_after_its_links_are_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cluster waits for its members' links, so slow links can't leave a member without the shares."""
    recorder = _recorder()
    before = _picture(_world())
    checkpoint = _saved(recorder)
    replay = RestoreEngine._replay_one_link

    def slow_link(
            engine: RestoreEngine, conduit_id: str, target_id: str, recorded: Dict[Tuple[str, str], str],
    ) -> None:
        """Replay one link late."""
        time.sleep(0.2)
        replay(engine, conduit_id, target_id, recorded)

    monkeypatch.setattr(RestoreEngine, "_replay_one_link", slow_link)

    _loaded(checkpoint, True)

    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    assert _picture({name: cloud.get_conduit(name) for name in NAMES}) == before


def test_a_load_of_a_default_cluster_stays_a_default_cluster() -> None:
    """A cluster made without `share_everything` loads without it, and links nobody."""
    recorder = _recorder()
    alpha, beta = _root("alpha", Bus), _root("beta", Clock)
    cloud = alpha.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(alpha, "team")
    cloud.add_conduit_to_cluster(beta, "team")

    report = _loaded(_saved(recorder), True)

    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    assert report["status"] == "complete"
    assert not cloud.get_cluster("team").share_everything
    assert cloud.get_conduit("alpha").get_links() == []
