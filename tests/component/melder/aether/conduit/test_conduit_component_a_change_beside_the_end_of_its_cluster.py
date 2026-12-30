"""
Component: a change of a cluster beside its deletion either finishes first or is refused with a clear error (#549; the
owner's sentence of 2026-12-30).

Before this, the deletion ended the cluster's identity while another change was about to use it: a leave, election or
unelection could end in an internal error, and when that came after the change had claimed the member conduits, the
claims were never released, so every later change of those conduits waited 30 seconds and was refused.
"""
import threading
from typing import Any, Callable, Iterator, List, Tuple

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_cluster import ConduitCluster
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Team:
    """
    A lead that owns `Shared`, a member and a late conduit, all linked to the lead, and the cluster "team".

    Contract:
        - The lead and the member are in "team"; `late` is not.
        - `elect=True` elects the lead.
    """

    def __init__(self, frame: str, elect: bool) -> None:
        """
        Make the roots, the links and the cluster.

        Args:
            frame: The world's frame name.
            elect: Whether the lead gets elected.
        """
        self.world: World = World(frame)
        self.lead: Conduit = self.world.root(
            "lead",
            {"spell": self.world.make("Shared"), "existence": "unique_per_conduit_cluster", "permissions": "create"},
        )
        self.member: Conduit = self.world.root("member")
        self.late: Conduit = self.world.root("late")
        self.lead.link(self.member)
        self.lead.link(self.late)
        self.cloud: ConduitCloud = self.lead.get_conduit_cloud()
        self.cloud.create_cluster("team")
        self.cloud.add_conduit_to_cluster(self.lead, "team")
        self.cloud.add_conduit_to_cluster(self.member, "team")
        self.cluster: ConduitCluster = self.cloud.get_cluster("team")
        if elect:
            self.cluster.elect_leader(self.lead.id)

    def change(self, action: str) -> Tuple[Callable[[], object], str]:
        """
        Name one change of the cluster.

        Args:
            action: "leave", "join", "elect", "unelect" or "refresh".

        Returns:
            Tuple[Callable[[], object], str]: The call, and the surface of the change-control transaction that it
            starts ("" for a refresh, which starts one of the borrower's).
        """
        calls = {
            "leave": (lambda: self.cloud.remove_conduit_from_cluster(self.member, "team"),
                      "conduit_cluster.handle_leave"),
            "join": (lambda: self.cloud.add_conduit_to_cluster(self.late, "team"), "conduit_cluster.handle_join"),
            "elect": (lambda: self.cluster.elect_leader(self.lead.id), "conduit_cluster.elect_leader"),
            "unelect": (self.cluster.unelect_leader, "conduit_cluster.unelect_leader"),
            "refresh": (lambda: self.cloud.refresh_cluster_shares_for_conduit(self.member), ""),
        }
        return calls[action]

    def assert_gone(self) -> None:
        """The cluster has ended, and nothing of it is lent any more."""
        assert not self.cloud.has_cluster_name("team")
        assert self.cluster.cleaned
        shared = spell_id_of(self.lead, "Shared")
        assert self.member.find_contracted_spell(shared) is None
        assert self.late.find_contracted_spell(shared) is None

    def assert_members_can_change(self) -> None:
        """No claim is left behind: the lead and the member join a new cluster at once."""
        self.cloud.create_cluster("next")
        self.cloud.add_conduit_to_cluster(self.lead, "next")
        self.cloud.add_conduit_to_cluster(self.member, "next")


def hold_at(monkeypatch: pytest.MonkeyPatch, conduit: Conduit, surface: str) -> Tuple[threading.Event, threading.Event]:
    """
    Stop the first change-control transaction of one surface right before it starts.

    Args:
        monkeypatch: Puts the mediator's method back after the test.
        conduit: Any conduit of the frame, to find its mediator.
        surface: The `origin_surface` to stop.

    Returns:
        Tuple[threading.Event, threading.Event]: Set when the change has arrived, and what the test sets to let it go.
    """
    mediator = type(conduit._get_required_transaction_mediator())
    begin = mediator.start_transaction
    reached = threading.Event()
    go = threading.Event()

    def held(own: Any, **asked: Any) -> Any:
        """Wait at the first start of the surface, then start."""
        if (asked.get("metadata") or {}).get("origin_surface") == surface and not reached.is_set():
            reached.set()
            assert go.wait(20), "never let go"
        return begin(own, **asked)

    monkeypatch.setattr(mediator, "start_transaction", held)
    return reached, go


@pytest.mark.parametrize("action", ["leave", "join", "elect", "unelect"])
def test_a_change_under_way_when_the_deletion_starts_finishes_first(
        action: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The deletion ran over a change under way, which then failed with an internal error."""
    team = Team(f"under-way-{action}", elect=action != "elect")
    change, surface = team.change(action)
    reached, go = hold_at(monkeypatch, team.lead, surface)

    with Threads() as threads:
        threads.start(change, name="change")
        assert reached.wait(10)
        deletion = threads.start(lambda: team.cloud.delete_cluster("team"), name="delete")
        deletion.join(0.5)
        waited = deletion.is_alive()
        go.set()

    assert waited, "the deletion didn't wait for the change under way"
    team.assert_gone()
    team.assert_members_can_change()


@pytest.mark.parametrize("action", ["leave", "join", "elect", "unelect", "refresh"])
def test_a_change_that_meets_a_deletion_is_refused_and_changes_nothing(
        action: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A change beside a deletion went ahead on a cluster that was going away."""
    team = Team(f"meets-{action}", elect=action != "elect")
    change, _surface = team.change(action)
    reached, go = hold_at(monkeypatch, team.lead, "conduit_cluster.cleanup")

    with Threads() as threads:
        threads.start(lambda: team.cloud.delete_cluster("team"), name="delete")
        assert reached.wait(10)
        members = team.cluster.get_members()
        try:
            with pytest.raises(RuntimeError, match="'team' is ending"):
                change()
            assert team.cluster.get_members() == members
        finally:
            go.set()

    team.assert_gone()
    team.assert_members_can_change()


def test_deleting_a_cluster_from_inside_one_of_its_changes_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deletion from inside a join ran at once, and the join then failed with an internal error."""
    team = Team("inside", elect=True)
    mediator = type(team.lead._get_required_transaction_mediator())
    begin = mediator.start_transaction
    refused: List[str] = []

    def delete_inside(own: Any, **asked: Any) -> Any:
        """Delete the cluster from inside its join, once, and write down what happens."""
        if (asked.get("metadata") or {}).get("origin_surface") == "conduit_cluster.handle_join" and not refused:
            try:
                team.cloud.delete_cluster("team")
                refused.append("deleted")
            except RuntimeError as error:
                refused.append(str(error))
        return begin(own, **asked)

    monkeypatch.setattr(mediator, "start_transaction", delete_inside)

    team.cloud.add_conduit_to_cluster(team.late, "team")

    assert "wait for that change" in refused[0]
    team.cloud.delete_cluster("team")
    team.assert_gone()


@pytest.mark.parametrize("first", ["the deletion", "the end of the root"])
def test_a_root_that_ends_while_its_cluster_is_deleted_leaves_without_an_error(
        first: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A member root ending beside a deletion logged an internal error, or left claims behind."""
    team = Team(f"root-{first.split()[1]}", elect=False)
    logged: List[str] = []
    logger = type(team.member._logger)
    error = logger.error

    def record(own: object, message: str, *args: object, **options: object) -> None:
        """Keep the errors that are about a cluster, and log as before."""
        if "cluster" in message:
            logged.append(message)
        error(own, message, *args, **options)

    monkeypatch.setattr(logger, "error", record)
    surface = "conduit_cluster.cleanup" if first == "the deletion" else "conduit_cluster.handle_leave"
    reached, go = hold_at(monkeypatch, team.lead, surface)

    with Threads() as threads:
        jobs = [("delete", lambda: team.cloud.delete_cluster("team")), ("end", team.member.cleanup)]
        if first != "the deletion":
            jobs.reverse()
        threads.start(jobs[0][1], name=jobs[0][0])
        assert reached.wait(10)
        second = threads.start(jobs[1][1], name=jobs[1][0])
        second.join(0.5)
        go.set()

    assert logged == []
    assert not team.cloud.has_cluster_name("team")
    team.cloud.create_cluster("next")
    team.cloud.add_conduit_to_cluster(team.lead, "next")


def test_deleting_from_inside_a_meld_while_the_cluster_is_changing_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deletion from inside a meld, waiting for a change that may wait for that meld, could hang."""
    team = Team("inside-meld", elect=False)
    refused: List[str] = []

    class Deleter:
        """Deletes the cluster while the meld builds it."""

        def __init__(self) -> None:
            """Try to delete the cluster, and keep the refusal."""
            try:
                team.cloud.delete_cluster("team")
            except RuntimeError as error:
                refused.append(str(error))

    team.member.bind(spell=Deleter, existence="unique", permissions="create")
    reached, go = hold_at(monkeypatch, team.lead, "conduit_cluster.handle_join")

    with Threads() as threads:
        threads.start(lambda: team.cloud.add_conduit_to_cluster(team.late, "team"), name="join")
        assert reached.wait(10)
        try:
            team.member.meld(Deleter)
        finally:
            go.set()

    assert "from inside a meld" in refused[0]
    team.cloud.delete_cluster("team")
    team.assert_gone()


def test_a_deletion_that_waits_returns_when_the_cluster_ends_under_it() -> None:
    """The end of the world ends the cluster without waiting; a deletion that was waiting then returns."""
    team = Team("ends-under", elect=False)
    entered = threading.Event()
    go = threading.Event()

    def change() -> None:
        """Stay inside a change until the test lets go."""
        with team.cluster._change("hold"):
            entered.set()
            assert go.wait(10)

    with Threads() as threads:
        threads.start(change, name="change")
        assert entered.wait(10)
        deletion = threads.start(lambda: team.cloud.delete_cluster("team"), name="delete")
        deletion.join(0.3)
        # What the cloud does at its own end: it ends each cluster without waiting for anything.
        team.cluster._end_owned_state()
        go.set()

    assert team.cluster.cleaned
    team.cluster._release_ending_root(team.member, 1.0)


def test_a_leaders_leave_under_way_when_the_deletion_starts_finishes_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """A leader's leave that started first has to unelect, and finish, while the deletion waits for it."""
    team = Team("leader-leaves", elect=True)
    reached = threading.Event()
    go = threading.Event()
    checked = ConduitCluster._assert_normal_conduit

    def held(conduit: Conduit) -> None:
        """Check as before, and stop the first caller until the deletion has started."""
        checked(conduit)
        if not reached.is_set():
            reached.set()
            assert go.wait(20), "never let go"

    monkeypatch.setattr(ConduitCluster, "_assert_normal_conduit", staticmethod(held))

    with Threads() as threads:
        threads.start(lambda: team.cloud.remove_conduit_from_cluster(team.lead, "team"), name="leave")
        assert reached.wait(10)
        deletion = threads.start(lambda: team.cloud.delete_cluster("team"), name="delete")
        deletion.join(0.5)
        go.set()

    team.assert_gone()
