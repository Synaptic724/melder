"""
Integration: a load joins a conduit to each cluster it was in, and keeps which links the clusters made (#598).

The saved world has one conduit in a cluster with a leader and in an overlay that shares everything. A load joins it
to both again, with no leader (electing one is a runtime act), and a link the program made with `link()` stays when a
cluster goes. Both load drivers are run.
"""
from collections.abc import Iterator
from pathlib import Path
from typing import Dict

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._linked_roots_support import names_of_links
from tests.integration.melder.crystallizer.test_restore_leaves_out_refused_links_integration import (
    _dynamic_book,
    _recorder,
)
from tests.integration.melder.crystallizer.test_restore_rejoins_a_sharing_cluster_integration import _loaded, _saved


class Role:
    """What the led cluster has one of."""


class Tool:
    """What the overlay's member owns."""


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Give each test fresh runtime singletons, and leave fresh ones behind."""

    def reset() -> None:
        """Reset every singleton that a load touches, and point new Books and conduits at a fresh Aether."""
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


def _root(name: str, *binds: tuple[type, Existence]) -> Conduit:
    """Conjure a dynamic root of the default frame with a Book of its own."""
    book = _dynamic_book()
    for thing, existence in binds:
        book.bind(spell=thing, existence=existence, permissions="create")
    return book.conjure(dynamic=True, name=name)


def _world() -> None:
    """Put `w` in the led cluster `team`, over its own link to `boss`, and in the overlay `tools` with `smith`."""
    boss = _root("boss", (Role, Existence.unique_per_conduit_cluster))
    smith = _root("smith", (Tool, Existence.unique))
    w = _root("w")
    w.link(boss)
    cloud = w.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(boss, "team")
    cloud.add_conduit_to_cluster(w, "team")
    cloud.get_cluster("team").elect_leader(boss.id)
    cloud.create_cluster("tools", share_everything=True)
    cloud.add_conduit_to_cluster(smith, "tools")
    cloud.add_conduit_to_cluster(w, "tools")


def _roots() -> Dict[str, Conduit]:
    """Return the loaded roots by name."""
    cloud = Aether()._aetheric_frames["default"].conduit_cloud
    return {name: cloud.get_conduit(name) for name in ("boss", "smith", "w")}


@pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])
def test_a_load_puts_a_conduit_back_into_each_of_its_clusters(in_parallel: bool) -> None:
    """Memberships, links and shares come back; electing the leader again serves the led cluster's object."""
    recorder = _recorder()
    _world()

    report = _loaded(_saved(recorder), in_parallel)

    roots = _roots()
    w, boss, smith = roots["w"], roots["boss"], roots["smith"]
    cloud = w.get_conduit_cloud()
    assert report["status"] == "complete"
    assert sorted(cloud.get_clusters_for_conduit(w.id)) == ["team", "tools"]
    assert names_of_links(w) == ["boss", "smith"]
    assert w.meld(Tool) is smith.meld(Tool)
    cloud.get_cluster("team").elect_leader(boss.id)
    assert w.meld(Role) is boss.meld(Role)


@pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])
def test_a_leave_after_a_load_cuts_the_cluster_link_and_keeps_yours(in_parallel: bool) -> None:
    """The load keeps who made each link: leaving both clusters severs the overlay's and keeps the program's."""
    recorder = _recorder()
    _world()
    _loaded(_saved(recorder), in_parallel)
    roots = _roots()
    w = roots["w"]
    cloud = w.get_conduit_cloud()

    cloud.remove_conduit_from_cluster(w, "tools")

    assert names_of_links(w) == ["boss"]
    cloud.remove_conduit_from_cluster(w, "team")
    assert names_of_links(w) == ["boss"]
