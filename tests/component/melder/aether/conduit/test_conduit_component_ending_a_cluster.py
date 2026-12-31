"""
Component tests: a cluster ends the same way through `cluster.cleanup()` and through `delete_cluster`, and an end that
is refused changes nothing (GitHub #494, melder 0.2.8367).

Until 0.2.8366, `cluster.cleanup()` ended the cluster's store and told nobody. Its members stayed tied to the ended
store, and the cloud went on listing the cluster, so that nobody could join it, and its name was taken. And
`delete_cluster`, when it was refused from inside a meld, had taken the cluster off the cloud by then, so nobody could
delete it any more.
"""
import threading
import time
from typing import Any, Callable, Dict, List, Optional

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_cluster import ConduitCluster
from tests._linked_roots_support import World
from tests._threads_beside_changes_support import Threads, reset_aether, wait_until

WAYS = pytest.mark.parametrize("way", ["cleanup", "delete_cluster"])


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Team:
    """
    One world with two roots in the cluster "team". The first one owns `Shared`, of which the cluster has one object.

    Contract:
        - `elect=False` leaves the cluster without a leader.
        - `world.closings` knows each object of `Shared` that was closed.
    """

    def __init__(self, frame: str, elect: bool = True, close: Optional[Callable[[object], None]] = None) -> None:
        """
        Make the roots, link them, and put them into the cluster.

        Args:
            frame: The world's name. Each test needs one of its own.
            elect: Whether the first root gets elected.
            close: What closing an object of `Shared` does. None writes it down.
        """
        self.world: World = World(frame)
        shared = self.world.make("Shared", **({} if close is None else {"close": close}))
        self.lead: Conduit = self.world.root(
            "lead", {"spell": shared, "existence": "unique_per_conduit_cluster", "permissions": "create"}
        )
        self.member: Conduit = self.world.root("member")
        self.lead.link(self.member)
        self.cloud: ConduitCloud = self.lead.get_conduit_cloud()
        self.cluster: ConduitCluster = self.gather("team", elect)

    def gather(self, name: str, elect: bool = True) -> ConduitCluster:
        """
        Make a cluster of the two roots.

        Args:
            name: The cluster's name.
            elect: Whether the first root gets elected.

        Returns:
            ConduitCluster: The new cluster.
        """
        self.cloud.create_cluster(name)
        for conduit in (self.lead, self.member):
            self.cloud.add_conduit_to_cluster(conduit, name)
        cluster = self.cloud.get_cluster(name)
        if elect:
            cluster.elect_leader(self.lead.id)
        return cluster

    def end(self, way: str) -> None:
        """
        End the cluster "team".

        Args:
            way: "cleanup" asks the cluster itself, "delete_cluster" asks its cloud.
        """
        if way == "cleanup":
            self.cluster.cleanup()
        else:
            self.cloud.delete_cluster("team")

    def make_class(self, name: str, build: Callable[[object], None]) -> Dict[str, Any]:
        """
        Make a class whose constructor does something, ready for `bind()`.

        Args:
            name: Its name.
            build: What its constructor does.

        Returns:
            Dict[str, Any]: What `bind()` takes.
        """
        body = {"__module__": __name__, "__qualname__": name, "__init__": build, "frame": self.world.frame}
        return {"spell": type(name, (), body), "existence": "many"}


@WAYS
@pytest.mark.parametrize("elect", [True, False], ids=["with a leader", "without a leader"])
def test_an_ended_cluster_lets_go_of_its_members_and_its_name(way: str, elect: bool) -> None:
    """
    Its object is closed, no member is tied to it any more, and the same roots can make a new "team" at once.

    Since 0.2.8370, `Shared` goes back with it, so the member doesn't find it any more (GitHub #527).
    """
    team = Team(f"let-go-{way}-{elect}", elect=elect)
    first = team.lead.meld("Shared") if elect else None
    assert first is None or team.member.meld("Shared") is first

    team.end(way)

    assert team.world.closings.objects == ([first] if elect else [])
    assert team.cloud.list_cluster_names() == ()
    for conduit in (team.lead, team.member):
        assert team.cloud.get_clusters_for_conduit(conduit.id) == []
    with pytest.raises(RuntimeError, match="no elected cluster leader"):
        team.lead.meld("Shared")
    with pytest.raises(KeyError, match="No spell found"):
        team.member.meld("Shared")
    team.gather("team")
    second = team.lead.meld("Shared")
    assert team.member.meld("Shared") is second
    assert second is not first


@WAYS
def test_a_member_of_an_ended_cluster_can_join_another_one(way: str) -> None:
    """A root belongs to one cluster at most, so an ended one may not hold it."""
    team = Team(f"join-{way}")

    team.end(way)
    other = team.gather("other")

    assert team.cloud.get_clusters_for_conduit(team.member.id) == ["other"]
    assert team.member.meld("Shared") is team.lead.meld("Shared")
    assert not other.cleaned


@WAYS
def test_ending_a_cluster_again_does_nothing(way: str) -> None:
    """Its cleanup can run twice, and a new cluster with the same name isn't touched by the old one."""
    team = Team(f"twice-{way}")
    first = team.lead.meld("Shared")
    team.end(way)
    team.gather("team")
    second = team.member.meld("Shared")

    team.cluster.cleanup()

    assert team.world.closings.objects == [first]
    assert team.cloud.list_cluster_names() == ("team",)
    assert team.lead.meld("Shared") is second


@WAYS
def test_a_cluster_that_is_ended_from_inside_a_meld_goes_on(way: str) -> None:
    """The refusal changes nothing: the cluster is listed, has its leader and its object, and can be ended afterward."""
    team = Team(f"inside-{way}")
    shared = team.lead.meld("Shared")
    refusals: List[str] = []

    def build(self: object) -> None:
        """Try to end the cluster, and keep the refusal."""
        with pytest.raises(RuntimeError) as refused:
            team.end(way)
        refusals.append(str(refused.value))

    team.member.bind(**team.make_class("Ender", build))
    team.member.meld("Ender")

    assert len(refusals) == 1 and "can't be made from inside a meld" in refusals[0]
    assert team.cloud.list_cluster_names() == ("team",)
    assert team.cloud.get_cluster("team") is team.cluster
    assert team.cluster.master_conduit_id == team.lead.id
    assert team.lead.meld("Shared") is shared and team.member.meld("Shared") is shared
    assert team.world.closings.objects == []

    team.end(way)

    assert team.world.closings.objects == [shared]
    assert team.cloud.list_cluster_names() == ()


@WAYS
def test_a_disposal_that_fails_is_raised_once_the_cluster_has_ended(way: str) -> None:
    """The caller hears of the failure, and the name and the members are free all the same."""

    def close(self: object) -> None:
        """Fail to close."""
        raise OSError("the shared file is gone")

    team = Team(f"fails-{way}", close=close)
    team.lead.meld("Shared")

    with pytest.raises(ExceptionGroup, match="Conduit cluster cleaned with disposal failures") as failed:
        team.end(way)

    assert failed.group_contains(RuntimeError, match="the shared file is gone")
    assert team.cluster.cleaned
    assert team.cloud.list_cluster_names() == ()
    team.gather("team")
    assert team.member.meld("Shared") is team.lead.meld("Shared")


@WAYS
def test_ending_a_cluster_waits_for_the_meld_that_is_running(way: str) -> None:
    """A meld that is inside goes on with an open object. The cluster ends once it's out."""
    team = Team(f"waits-{way}")
    shared = team.lead.meld("Shared")
    inside, asked = threading.Event(), threading.Event()
    seen: List[object] = []

    def build(self: object) -> None:
        """Wait until the end was asked for, give it time to go wrong, and then use the shared object."""
        inside.set()
        assert asked.wait(10)
        time.sleep(0.05)
        seen.extend([team.cluster.cleaned, team.member.meld("Shared"), list(team.world.closings.objects)])

    team.member.bind(**team.make_class("Slow", build))

    def end() -> None:
        """Ask for the end while the meld is inside."""
        asked.set()
        team.end(way)

    with Threads() as threads:
        threads.start(lambda: team.member.meld("Slow"), "the meld")
        assert inside.wait(10)
        threads.start(end, "the end")

    assert seen == [False, shared, []]
    assert team.world.closings.objects == [shared]
    assert team.cloud.list_cluster_names() == ()


@pytest.mark.parametrize("second", ["cleanup", "delete_cluster"])
def test_a_second_thread_leaves_the_end_to_the_first_one(second: str) -> None:
    """While one end waits for a running meld, another one returns at once. The cluster ends once."""
    team = Team(f"second-{second}")
    shared = team.lead.meld("Shared")
    inside, leave = threading.Event(), threading.Event()

    def build(self: object) -> None:
        """Keep the first end waiting."""
        inside.set()
        assert leave.wait(10)

    team.member.bind(**team.make_class("Slow", build))
    with Threads() as threads:
        threads.start(lambda: team.member.meld("Slow"), "the meld")
        assert inside.wait(10)
        threads.start(team.cluster.cleanup, "the first end")
        wait_until(lambda: team.cluster._ending, "the first end has begun")

        team.end(second)

        assert team.world.closings.objects == []
        leave.set()

    assert team.world.closings.objects == [shared]
    assert team.cloud.list_cluster_names() == ()


def test_two_threads_can_end_a_cluster_at_the_same_moment() -> None:
    """Neither of them hears of an error, whoever comes first."""
    for turn in range(12):
        team = Team(f"at-once-{turn}")
        shared = team.lead.meld("Shared")
        start = threading.Barrier(2)

        def end() -> None:
            """Wait for the other thread, and end the cluster."""
            start.wait(10)
            team.cluster.cleanup()

        with Threads() as threads:
            threads.start(end, "one")
            threads.start(end, "two")

        assert team.world.closings.objects == [shared]
        assert team.cluster.cleaned


def test_an_election_that_comes_during_the_end_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """It would tie the members to a store that is about to go. They stay free for another cluster."""
    team = Team("elect-late")
    team.lead.meld("Shared")
    leave_register = team.cluster._leave_register

    def elect_first(cluster: ConduitCluster) -> bool:
        """Try an election between the two steps of the end."""
        with pytest.raises(RuntimeError, match="'team' is ending"):
            cluster.elect_leader(team.lead.id)
        return leave_register(cluster)

    monkeypatch.setattr(team.cluster, "_leave_register", elect_first)

    team.cluster.cleanup()

    with pytest.raises(RuntimeError, match="no elected cluster leader"):
        team.lead.meld("Shared")
    team.gather("team")
    assert team.member.meld("Shared") is team.lead.meld("Shared")


def test_the_end_of_the_frame_closes_a_clusters_objects_once() -> None:
    """A frame ends its clusters itself, after their members."""
    team = Team("frame-ends")
    shared = team.member.meld("Shared")

    team.world.frame_ends(team.lead)

    assert team.world.closings.objects == [shared]
    assert team.cluster.cleaned
    team.cluster.cleanup()
    assert team.world.closings.objects == [shared]


def test_the_frame_can_end_while_a_cluster_is_ending(monkeypatch: pytest.MonkeyPatch) -> None:
    """The frame's cloud ends the cluster then, and the first end finds nothing left to do."""
    team = Team("frame-first")
    shared = team.lead.meld("Shared")
    leave_register = team.cluster._leave_register

    def end_the_frame_first(cluster: ConduitCluster) -> bool:
        """End the frame between the two steps of the cluster's own end."""
        team.world.frame_ends(team.lead)
        return leave_register(cluster)

    monkeypatch.setattr(team.cluster, "_leave_register", end_the_frame_first)

    team.cluster.cleanup()

    assert team.world.closings.objects == [shared]
    assert team.cluster.cleaned


def test_a_cluster_can_end_after_its_leader_has_ended() -> None:
    """The leader's end takes the election with it. What is left ends like a cluster without a leader."""
    team = Team("leader-gone")
    shared = team.lead.meld("Shared")
    team.lead.cleanup()

    team.cluster.cleanup()

    assert team.world.closings.objects == [shared]
    assert team.cloud.list_cluster_names() == ()
    assert team.cloud.get_clusters_for_conduit(team.member.id) == []
