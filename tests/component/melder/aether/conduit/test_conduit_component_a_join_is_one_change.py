"""
Component tests: a join adds the conduit to its cluster inside its own change (GitHub #591, #611).

So an election or an unelection that meets a join ends right, a join that isn't admitted leaves the cluster as it was,
and a conduit that is cleaned up while its join waits never becomes a member.
"""
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from itertools import combinations
from typing import List, Optional, Tuple

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
    TransactionMediator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_cluster import ConduitCluster
from melder.aether.conduit.creations.cluster_creations import ClusterCreations
from tests._threads_beside_changes_support import Threads, ends_at, new_book, reset_aether, wait_until


class Shared:
    """What the leader of `team` binds, one for the cluster."""


class Own:
    """What `joiner` binds, one for the cluster."""


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def root(name: str, *binds: Tuple[type, str]) -> Conduit:
    """
    Conjure a dynamic root of one frame with a Book of its own.

    Args:
        name: The root's name.
        *binds: Each class with its existence, bound readable by everybody.

    Returns:
        Conduit: The root.
    """
    book = new_book("one_change", disposal=["close"])
    for thing, existence in binds:
        book.bind(spell=thing, existence=existence, permissions="create")
    return book.conjure(dynamic=True, name=name)


class Team:
    """
    Cluster "team" of `boss`, `member` and `third`, and `joiner`, which is linked to them and not in it.

    Contract:
        - Every pair of the four is linked by the program, so a default cluster can share between them.
        - `boss` binds `Shared` and `joiner` binds `Own`, both one for the cluster.
    """

    def __init__(self, kind: str = "default", *, elect: bool = True) -> None:
        """
        Make the cluster and, unless told not to, elect `boss`.

        Args:
            kind: "default", or "sharing" for a cluster that shares everything.
            elect: Whether `boss` leads from the start.
        """
        self.boss: Conduit = root("boss", (Shared, "unique_per_conduit_cluster"))
        self.member: Conduit = root("member")
        self.third: Conduit = root("third")
        self.joiner: Conduit = root("joiner", (Own, "unique_per_conduit_cluster"))
        for one, other in combinations((self.boss, self.member, self.third, self.joiner), 2):
            one.link(other)
        self.cloud: ConduitCloud = self.boss.get_conduit_cloud()
        self.cloud.create_cluster("team", share_everything=kind == "sharing")
        for conduit in (self.boss, self.member, self.third):
            self.cloud.add_conduit_to_cluster(conduit, "team")
        self.cluster: ConduitCluster = self.cloud.get_cluster("team")
        if elect:
            self.cluster.elect_leader(self.boss.id)

    def newcomer(self, name: str) -> Conduit:
        """
        Conjure another root that is linked to the three members and in no cluster.

        Args:
            name: The new root's name.

        Returns:
            Conduit: The root.
        """
        conduit = root(name)
        for member in (self.boss, self.member, self.third):
            member.link(conduit)
        return conduit

    def join(self, conduit: Optional[Conduit] = None) -> None:
        """
        Let a conduit join the cluster.

        Args:
            conduit: Who joins; `joiner` when None.
        """
        self.cloud.add_conduit_to_cluster(self.joiner if conduit is None else conduit, "team")

    def short_wait(self) -> None:
        """Let a change give up on a claim after 0.2 s, in the whole frame."""
        self.boss._get_required_transaction_mediator().configure(max_transaction_wait_time_in_seconds=0.2)

    @contextmanager
    def member_busy(self) -> Iterator[None]:
        """Keep `member` in a change of its own, on another thread, until the block ends."""
        held, done = threading.Event(), threading.Event()

        def hold() -> None:
            """Stay inside a link change over `member` and `third`."""
            with self.member.transaction("link", conduits=[self.member, self.third]):
                held.set()
                assert done.wait(15)

        with Threads() as threads:
            threads.start(hold, "the other change")
            assert held.wait(10)
            try:
                yield
            finally:
                done.set()


def hold_first_call(
        monkeypatch: pytest.MonkeyPatch, kind: type, method: str,
) -> Tuple[threading.Event, threading.Event]:
    """
    Hold the first call of one method until the test lets it go.

    Args:
        monkeypatch: Puts the real method back after the test.
        kind: The class that has the method.
        method: The method's name.

    Returns:
        Tuple[threading.Event, threading.Event]: Set when the call is reached; the test sets the second to go on.
    """
    reached, release = threading.Event(), threading.Event()
    original = getattr(kind, method)

    def held(*arguments: object, **options: object) -> object:
        """Wait at the first call, then run the real method."""
        if not reached.is_set():
            reached.set()
            assert release.wait(10)
        return original(*arguments, **options)

    monkeypatch.setattr(kind, method, held)
    return reached, release


def asked_to_join(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """
    Write down each join that asks for its change, before it can wait for a claim.

    Args:
        monkeypatch: Puts the real method back after the test.

    Returns:
        List[str]: The name of the thread of each such ask, in order.
    """
    asked: List[str] = []
    start = TransactionMediator.start_transaction

    def noted(mediator: TransactionMediator, **values: object) -> object:
        """Note a join, then ask for real."""
        if values["transaction_type"] is ChangeTransactionType.CLUSTER_JOIN:
            asked.append(threading.current_thread().name)
        return start(mediator, **values)

    monkeypatch.setattr(TransactionMediator, "start_transaction", noted)
    return asked


@pytest.mark.parametrize("joining", [1, 3], ids=["one join", "three joins"])
def test_an_election_beside_a_join_ends_with_everybody_on_the_store(
        monkeypatch: pytest.MonkeyPatch, joining: int,
) -> None:
    """A join that comes while the election walks waits for it, instead of breaking the walk (GitHub #591)."""
    team = Team(elect=False)
    joiners = [team.joiner, *(team.newcomer(f"joiner-{number}") for number in range(joining - 1))]
    walking, go = hold_first_call(monkeypatch, ClusterCreations, "bind")
    asked = asked_to_join(monkeypatch)

    with Threads() as threads:
        threads.start(partial(team.cluster.elect_leader, team.boss.id), "the election")
        assert walking.wait(10)
        for joiner in joiners:
            threads.start(partial(team.join, joiner), f"join of {joiner.name}")
        wait_until(lambda: len(asked) == joining, "every join asked for its change")
        go.set()

    shared = team.boss.meld(Shared)
    assert all(conduit.meld(Shared) is shared for conduit in (team.member, team.third, *joiners))
    assert team.cluster.master_conduit_id == team.boss.id


@pytest.mark.parametrize("joining", [1, 3], ids=["one join", "three joins"])
def test_an_unelection_beside_a_join_leaves_nobody_on_the_store(
        monkeypatch: pytest.MonkeyPatch, joining: int,
) -> None:
    """A join that comes while the unelection walks waits for it, and nobody stays on the store (GitHub #591)."""
    team = Team()
    joiners = [team.joiner, *(team.newcomer(f"joiner-{number}") for number in range(joining - 1))]
    walking, go = hold_first_call(monkeypatch, ClusterCreations, "unbind_from")
    asked = asked_to_join(monkeypatch)

    with Threads() as threads:
        threads.start(team.cluster.unelect_leader, "the unelection")
        assert walking.wait(10)
        for joiner in joiners:
            threads.start(partial(team.join, joiner), f"join of {joiner.name}")
        wait_until(lambda: len(asked) == joining, "every join asked for its change")
        go.set()

    assert team.cluster.master_conduit_id is None
    for conduit in (team.boss, team.member, team.third, *joiners):
        assert conduit.id in team.cluster.get_members()
        with pytest.raises(RuntimeError, match="no elected cluster leader"):
            conduit.meld(Shared)


@pytest.mark.parametrize("kind", ["default", "sharing"])
def test_a_join_that_is_not_admitted_leaves_the_cluster_as_it_was(kind: str) -> None:
    """A busy member makes the join give up. The conduit is in no cluster and can join again (GitHub #611)."""
    team = Team(kind)
    team.short_wait()

    with team.member_busy():
        with pytest.raises(RuntimeError, match="Timed out waiting for blocked scopes"):
            team.join()

    assert team.joiner.id not in team.cluster.get_members()
    assert team.cloud.get_clusters_for_conduit(team.joiner.id) == []
    with pytest.raises(KeyError, match="No spell found"):
        team.joiner.meld(Shared)
    team.join()
    assert team.joiner.meld(Shared) is team.boss.meld(Shared)


def test_a_refused_join_gets_no_store_from_a_later_election() -> None:
    """A conduit whose join was refused is not bound when the cluster elects again (GitHub #611)."""
    team = Team()
    team.short_wait()
    with team.member_busy():
        with pytest.raises(RuntimeError, match="Timed out waiting for blocked scopes"):
            team.join()

    team.cluster.unelect_leader()
    team.cluster.elect_leader(team.boss.id)

    with pytest.raises(RuntimeError, match="no elected cluster leader"):
        team.joiner.meld(Own)


@pytest.mark.parametrize("kind", ["default", "sharing"])
def test_a_join_that_waits_is_no_member_until_it_is_admitted(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    """The newcomer shows as a member once its change is admitted, and a second join is refused meanwhile."""
    team = Team(kind)
    asked = asked_to_join(monkeypatch)

    with Threads() as threads:
        with team.member_busy():
            threads.start(team.join, "the join")
            wait_until(lambda: len(asked) == 1, "the join asked for its change")
            assert team.joiner.id not in team.cluster.get_members()
            assert team.cloud.get_clusters_for_conduit(team.joiner.id) == []
            with pytest.raises(ValueError, match="already in cluster 'team'"):
                team.join()

    assert team.joiner.id in team.cluster.get_members()
    assert team.joiner.meld(Shared) is team.boss.meld(Shared)


def test_a_switch_to_block_all_is_refused_while_a_sharing_join_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """The join counts as a membership while it waits, so the policy can't be switched under it (GitHub #422)."""
    team = Team("sharing")
    unlinked = root("unlinked")
    asked = asked_to_join(monkeypatch)

    with Threads() as threads:
        with team.member_busy():
            threads.start(partial(team.join, unlinked), "the join")
            wait_until(lambda: len(asked) == 1, "the join asked for its change")
            with pytest.raises(RuntimeError, match="is in a cluster"):
                unlinked.set_new_policy("block_all")

    assert unlinked.id in team.cluster.get_members()


@pytest.mark.parametrize("kind", ["default", "sharing"])
def test_a_conduit_cleaned_up_while_its_join_waits_never_joins(
        monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    """The cluster never lists it, so later elections and unelections still work (GitHub #591, #611)."""
    team = Team(kind)
    joiner_id = team.joiner.id
    ended = ends_at(monkeypatch, TransactionMediator, "start_transaction", "handle_join", team.joiner)

    with pytest.raises(RuntimeError, match="already been cleaned"):
        team.join()

    assert ended == ["joiner"]
    assert joiner_id not in team.cluster.get_members()
    team.cluster.unelect_leader()
    team.cluster.elect_leader(team.boss.id)
    assert team.member.meld(Shared) is team.boss.meld(Shared)
