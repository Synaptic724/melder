"""
Component tests: whoever leaves a cluster gives back everything that the cluster has lent it, and everybody does when
the cluster ends (GitHub #527, melder 0.2.8370).

Until 0.2.8369, a cluster that ended took nothing back. Its members went on melding what its shared spells need, and
got their own objects with a closed one inside. A leave took back the active versions only, and only from the link
between the two.

A link that the program made with `link()` stays through a leave and the end of a cluster, empty or not, until
`sever_link()`. A link that only a pull or a cluster made is severed once nothing is on it and no cluster has both its
ends (GitHub #598; until 0.2.8399 a leave cut every link that it emptied).
"""
import threading
from collections.abc import Iterator
from typing import Any, Callable, Dict, List, Optional

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_cluster import ConduitCluster
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import Threads, ends_at, reset_aether, wait_until


class Config:
    """What `Bus` needs."""


class Bus:
    """What the cluster shares."""

    def __init__(self, config: Config) -> None:
        """
        Start open.

        Args:
            config: Filled in by Melder.
        """
        self.config = config
        self.open: bool = True

    def close(self) -> None:
        """Write down that this object is closed."""
        self.open = False


class Desk:
    """An object of a conduit's own that is built with the shared one."""

    def __init__(self, bus: Any = SpellContract(spell=Bus)) -> None:
        """
        Keep the shared object.

        Args:
            bus: Filled in by Melder, once somebody lends it.
        """
        self.bus = bus
        self.open: bool = True

    def close(self) -> None:
        """Write down that this object is closed."""
        self.open = False


class Lamp:
    """Another thing that a member owns and shares."""


class Spare:
    """Something that is lent by hand."""


def lent(lender: Conduit, borrower: Conduit) -> List[str]:
    """
    Name what one root lends to another one.

    Args:
        lender: Who owns it.
        borrower: Who has it on loan.

    Returns:
        List[str]: The spell_ids, also those of parked versions. Empty when the two aren't linked.
    """
    if str(borrower.name) not in names_of_links(lender):
        return []
    return sorted(str(spell["spell_id"]) for spell in lender._describe_contract(borrower.id)["spells"])


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Team:
    """
    A world with a cluster "team" of three linked roots.

    Contract:
        - `lead` owns `Config`, and `Bus` for the cluster. `member` owns `Desk`, and `Lamp` for the cluster. `third`
          owns nothing.
        - `lead` leads, unless `elect` is off.
        - `depot=True` gives `Config` to a fourth root, which isn't in the cluster. `lead` borrows it.
    """

    def __init__(self, elect: bool = True, depot: bool = False) -> None:
        """
        Make the roots and link them. `gather()` makes the cluster.

        Args:
            elect: Whether `gather()` elects `lead`.
            depot: Whether a root outside of the cluster owns `Config`.
        """
        self.world: World = World("team-world")
        self.elect: bool = elect
        config = {"spell": Config, "existence": "unique", "permissions": "create"}
        bus = {"spell": Bus, "existence": "unique_per_conduit_cluster", "permissions": "create"}
        self.depot: Optional[Conduit] = self.world.root("depot", config) if depot else None
        self.lead: Conduit = self.world.root("lead", *([bus] if depot else [config, bus]))
        if self.depot is not None:
            pull(self.lead, self.depot, "Config")
            self.lead.validate_resolution()
        self.member: Conduit = self.world.root(
            "member",
            {"spell": Desk, "existence": "unique_per_conduit"},
            {"spell": Lamp, "existence": "unique_per_conduit_cluster", "permissions": "create"},
        )
        self.third: Conduit = self.world.root("third")
        self.lead.link(self.third)
        self.link_member()
        self.cloud: ConduitCloud = self.lead.get_conduit_cloud()

    def link_member(self) -> None:
        """Link `member` to the two others, as at the start. A leave keeps these links."""
        self.lead.link(self.member)
        self.member.link(self.third)

    def gather(self) -> ConduitCluster:
        """
        Make the cluster, and let everybody join.

        Returns:
            ConduitCluster: The new cluster.
        """
        self.cloud.create_cluster("team")
        for conduit in (self.lead, self.member, self.third):
            self.cloud.add_conduit_to_cluster(conduit, "team")
        cluster = self.cloud.get_cluster("team")
        if self.elect:
            cluster.elect_leader(self.lead.id)
        return cluster

    def part(self, way: str) -> None:
        """
        Take `member` out of the cluster.

        Args:
            way: "leave" lets it leave by itself. "cleanup" and "delete_cluster" end the cluster.
        """
        if way == "leave":
            self.cloud.remove_conduit_from_cluster(self.member, "team")
        elif way == "cleanup":
            self.cloud.get_cluster("team").cleanup()
        else:
            self.cloud.delete_cluster("team")

    def meet_again(self, way: str) -> None:
        """
        Bring `member` back into a cluster of that name.

        Args:
            way: How it had left: `part()` has the words. After a leave, the links it had are there still.
        """
        if way == "leave":
            self.cloud.add_conduit_to_cluster(self.member, "team")
        else:
            self.gather()


@pytest.mark.parametrize("elect", [True, False], ids=["with a leader", "without a leader"])
@pytest.mark.parametrize("way", ["leave", "cleanup", "delete_cluster"])
def test_what_a_shared_spell_needs_goes_back_with_it(way: str, elect: bool) -> None:
    """Neither can be melded any more. Whoever owns them keeps them, and so does the other direction."""
    team = Team(elect=elect)
    team.gather()
    config = team.member.meld(Config)
    assert config is team.lead.meld(Config)

    team.part(way)

    for shared in (Config, Bus):
        with pytest.raises(KeyError, match="No spell found"):
            team.member.meld(shared)
    assert lent(team.lead, team.member) == lent(team.member, team.lead) == []
    assert team.lead.meld(Config) is config


@pytest.mark.parametrize("way", ["cleanup", "delete_cluster"])
def test_nobody_keeps_anything_of_an_ended_cluster(way: str) -> None:
    """It goes for every member, and for what each of them has shared."""
    team = Team()
    team.gather()

    team.part(way)

    roots = (team.lead, team.member, team.third)
    assert [lent(lender, borrower) for lender in roots for borrower in roots if lender is not borrower] == [[]] * 6


def test_the_others_keep_what_they_share_when_one_leaves() -> None:
    """Only what the leaver has lent, or was lent, goes back."""
    team = Team()
    team.gather()
    bus = team.third.meld(Bus)
    assert lent(team.member, team.third) == [spell_id_of(team.member, "Lamp")]

    team.part("leave")

    assert team.third.meld(Bus) is bus
    assert team.third.meld(Config) is team.lead.meld(Config)
    assert lent(team.member, team.third) == []


@pytest.mark.parametrize("way", ["leave", "cleanup", "delete_cluster"])
def test_an_object_that_was_built_with_the_shared_one_stays_and_nothing_new_is_built(way: str) -> None:
    """The stored desk is handed out again (#604); a new one names what is missing until the bus is lent again."""
    team = Team()
    team.gather()
    desk = team.member.meld(Desk)
    assert desk.bus is team.lead.meld(Bus)

    team.part(way)

    assert team.member.meld(Desk) is desk
    with pytest.raises(UnresolvedInputError, match="bus"):
        team.member.create_lesser_conduit(name="bench").meld(Desk)
    team.meet_again(way)
    another = team.member.meld(Desk)
    assert another is not desk
    assert another.bus is team.lead.meld(Bus)
    assert another.bus.open


@pytest.mark.parametrize("way", ["leave", "cleanup", "delete_cluster"])
def test_an_older_version_goes_back_as_well(way: str) -> None:
    """The cluster has lent the first version. After a notch, it's parked with the borrower, and still lent."""
    team = Team()
    team.gather()
    first = spell_id_of(team.lead, "Bus")
    index = team.lead.get_spell_by_spell_id(first).spell_index
    newer = type("Bus", (), {"__module__": __name__, "__qualname__": "Bus", "__init__": Bus.__init__, "version": 2})
    second = team.lead.bind_inactive(
        spell=newer, spell_index=index, existence="unique_per_conduit_cluster", permissions="create"
    )
    team.lead.notch_spell(spell_index=index, spell_id=second)
    assert first in lent(team.lead, team.member)

    team.part(way)
    team.lead.notch_spell(spell_index=index, spell_id=first)

    assert lent(team.lead, team.member) == []
    for shared in (Config, Bus):
        with pytest.raises(KeyError, match="No spell found"):
            team.member.meld(shared)


@pytest.mark.parametrize("way", ["leave", "cleanup", "delete_cluster"])
def test_what_a_conduit_outside_of_the_cluster_lends_along_goes_back(way: str) -> None:
    """The join had linked the two for it. That link ends, because nobody else has asked for it."""
    team = Team(depot=True)
    team.gather()
    assert team.member.meld(Config) is team.depot.meld(Config)
    assert names_of_links(team.member) == ["depot", "lead", "third"]

    team.part(way)

    with pytest.raises(KeyError, match="No spell found"):
        team.member.meld(Config)
    assert "member" not in names_of_links(team.depot)
    assert "lead" in names_of_links(team.depot)


@pytest.mark.parametrize("linked", ["before", "afterward"])
@pytest.mark.parametrize("way", ["leave", "delete_cluster"])
def test_a_link_to_a_conduit_outside_of_the_cluster_stays_when_somebody_has_made_it(way: str, linked: str) -> None:
    """Also when the cluster has used it, or had made it first."""
    team = Team(depot=True)
    if linked == "before":
        team.member.link(team.depot)
    team.gather()
    if linked == "afterward":
        team.member.link(team.depot)

    team.part(way)

    assert "depot" in names_of_links(team.member)
    assert lent(team.depot, team.member) == []


def test_a_link_that_the_cluster_made_stays_while_something_else_is_lent_over_it() -> None:
    """Somebody has pulled a second spell over it."""
    team = Team(depot=True)
    team.gather()
    spare = team.depot.bind(spell=Spare, existence="unique", permissions="create")
    team.member.add_spell_to_contract(spell_id=spare, conduit=team.depot)

    team.part("delete_cluster")

    assert names_of_links(team.member) == ["depot", "lead", "third"]
    assert lent(team.depot, team.member) == [spare]


@pytest.mark.parametrize("way", ["cleanup", "delete_cluster"])
def test_the_same_conduits_can_make_another_cluster_at_once(way: str) -> None:
    """The links between them stay when a cluster ends, so nobody has to link them anew."""
    team = Team()
    team.gather()

    team.part(way)
    assert names_of_links(team.member) == ["lead", "third"]
    team.gather()

    assert team.member.meld(Bus) is team.lead.meld(Bus)
    assert team.member.meld(Config) is team.lead.meld(Config)


@pytest.mark.parametrize("leaver", ["lead", "member", "third"])
def test_a_leave_takes_back_what_is_lent_and_keeps_the_links_you_made(leaver: str) -> None:
    """Nothing is lent over the leaver's links any more, in either direction, and every link stays."""
    team = Team()
    team.gather()
    roots = {"lead": team.lead, "member": team.member, "third": team.third}

    team.cloud.remove_conduit_from_cluster(roots[leaver], "team")

    gone = roots.pop(leaver)
    one, other = roots.values()
    assert names_of_links(gone) == sorted([str(one.name), str(other.name)])
    assert [lent(gone, one), lent(one, gone), lent(gone, other), lent(other, gone)] == [[]] * 4
    assert names_of_links(one) == sorted([leaver, str(other.name)])
    assert names_of_links(other) == sorted([leaver, str(one.name)])


def test_a_conduit_that_comes_back_is_served_again_over_the_links_it_kept() -> None:
    """The leave has kept its links, so joining again is enough."""
    team = Team()
    team.gather()
    team.part("leave")

    team.meet_again("leave")

    assert team.member.meld(Bus) is team.lead.meld(Bus)
    assert team.member.meld(Config) is team.lead.meld(Config)


def test_a_leave_leaves_a_link_alone_while_something_else_is_lent_over_it() -> None:
    """Somebody has pulled `Spare` over it. The link to `third` has nothing left, and stays too: `link()` made it."""
    team = Team()
    spare = team.lead.bind(spell=Spare, existence="unique", permissions="create")
    team.member.add_spell_to_contract(spell_id=spare, conduit=team.lead)
    team.gather()

    team.part("leave")

    assert names_of_links(team.member) == ["lead", "third"]
    assert lent(team.lead, team.member) == [spare]


def test_a_leave_leaves_a_link_alone_that_the_cluster_has_never_used() -> None:
    """`other` and `third` share nothing with each other; the leave takes nothing off their link, and keeps both."""
    team = Team()
    other = team.world.root("other")
    other.link(team.third)
    other.link(team.lead)
    team.gather()
    team.cloud.add_conduit_to_cluster(other, "team")

    team.cloud.remove_conduit_from_cluster(other, "team")

    assert names_of_links(other) == ["lead", "third"]


@pytest.mark.parametrize("made_by", ["pull", "link()"])
def test_a_leave_keeps_the_link_to_a_member_that_has_only_lent_a_dependency_when_you_made_it(made_by: str) -> None:
    """`depot` is in the cluster as well. It shares no spell of its own, only what `Bus` needs."""
    team = Team(depot=True)
    if made_by == "link()":
        team.member.link(team.depot)
    team.gather()
    team.cloud.add_conduit_to_cluster(team.depot, "team")
    assert lent(team.depot, team.member) == [spell_id_of(team.depot, "Config")]

    team.part("leave")

    kept = ["depot"] if made_by == "link()" else []
    assert names_of_links(team.member) == sorted(kept + ["lead", "third"])
    assert lent(team.depot, team.member) == []
    assert names_of_links(team.depot) == sorted(["lead", "third"] + (["member"] if made_by == "link()" else []))


@pytest.mark.parametrize("pulled", ["before", "afterward"])
@pytest.mark.parametrize("way", ["leave", "cleanup", "delete_cluster"])
def test_what_was_lent_by_hand_stays(way: str, pulled: str) -> None:
    """Also when the cluster has lent the same, whoever was first."""
    team = Team()
    if pulled == "before":
        pull(team.member, team.lead, "Config")
    team.gather()
    if pulled == "afterward":
        pull(team.member, team.lead, "Config")

    team.part(way)

    assert team.member.meld(Config) is team.lead.meld(Config)
    with pytest.raises(KeyError, match="No spell found"):
        team.member.meld(Bus)


@pytest.mark.parametrize("way", ["leave", "delete_cluster"])
def test_what_was_lent_for_both_goes_back_with_the_second_one(way: str) -> None:
    """Once the cluster has let go, only the pull by hand holds the shares. They end with it."""
    team = Team()
    team.gather()
    bus, config = spell_id_of(team.lead, "Bus"), spell_id_of(team.lead, "Config")
    pull(team.member, team.lead, "Bus", link_dependencies=True)

    team.part(way)
    assert lent(team.lead, team.member) == sorted([bus, config])
    with team.member.transaction("link", conduits=[team.member, team.lead]):
        team.member.remove_root_from_contracts(root_spell_id=bus, conduit=team.lead)

    assert lent(team.lead, team.member) == []


@pytest.mark.parametrize("way", ["leave", "delete_cluster"])
def test_a_conduit_that_borrows_nothing_any_more_isnt_kept_as_a_borrower(way: str) -> None:
    """A notch and a transfer look there for the conduits that they have to hold."""
    team = Team()
    team.gather()
    registry = Aether()._get_change_control_manager("team-world").devops_information_registry()
    assert set(registry.list_borrowers_for_provider(team.lead.id)) == {team.member.id, team.third.id}

    team.part(way)

    still = {team.third.id} if way == "leave" else set()
    assert set(registry.list_borrowers_for_provider(team.lead.id)) == still
    assert registry.list_borrowers_for_provider(team.member.id) == ()


def test_one_share_that_cant_be_dropped_doesnt_stop_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fault is logged. Its entry goes with the others, and so does the empty link that the cluster had made."""
    team = Team(depot=True)
    team.gather()
    bus = spell_id_of(team.lead, "Bus")
    drop = Spellbook._remove_contracted_spell
    refused: List[str] = []

    def refuse_the_bus(self: Spellbook, spell_id: str, conduit_id: str) -> None:
        """Fail for `Bus`, after it's gone, and drop everything else."""
        drop(self, spell_id, conduit_id)
        if spell_id == bus:
            refused.append(spell_id)
            raise RuntimeError("the mark failed")

    monkeypatch.setattr(Spellbook, "_remove_contracted_spell", refuse_the_bus)

    team.part("delete_cluster")

    assert refused == [bus, bus]
    assert lent(team.lead, team.member) == lent(team.lead, team.third) == lent(team.member, team.lead) == []
    assert names_of_links(team.member) == ["lead", "third"]
    assert team.cloud.list_cluster_names() == ()


def test_an_empty_link_that_cant_be_ended_doesnt_stop_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cluster ends all the same, and the link stays with nothing lent over it."""
    team = Team(depot=True)
    team.gather()

    def refuse(self: ConduitWard, target_conduit: Conduit) -> bool:
        """Fail to end any link."""
        raise RuntimeError("the link can't be ended")

    monkeypatch.setattr(ConduitWard, "_remove_contract", refuse)

    team.part("delete_cluster")

    assert names_of_links(team.member) == ["depot", "lead", "third"]
    assert names_of_links(team.third) == ["depot", "lead", "member"]
    assert lent(team.depot, team.member) == lent(team.depot, team.third) == lent(team.lead, team.member) == []
    assert team.cloud.list_cluster_names() == ()


def test_a_conduit_outside_of_the_cluster_can_end_meanwhile(monkeypatch: pytest.MonkeyPatch) -> None:
    """It takes its links along. The members give back the rest, and the cluster ends."""
    team = Team(depot=True)
    team.gather()
    ended = ends_at(monkeypatch, ConduitWard, "_give_back_over_link", "_give_back_shares", team.depot)

    team.part("delete_cluster")

    assert ended == ["depot"]
    assert team.cloud.list_cluster_names() == ()
    assert names_of_links(team.member) == ["lead", "third"]
    assert lent(team.lead, team.member) == lent(team.lead, team.third) == lent(team.member, team.lead) == []


def test_an_end_that_isnt_admitted_changes_nothing() -> None:
    """Another change holds a member for too long. The cluster goes on, and can be ended once that one is through."""
    team = Team(elect=False)
    cluster = team.gather()
    team.lead._get_required_transaction_mediator().configure(max_transaction_wait_time_in_seconds=0.2)
    held, tried = threading.Event(), threading.Event()

    def hold() -> None:
        """Keep `member` in a change until the end was tried."""
        with team.member.transaction("link", conduits=[team.member, team.third]):
            held.set()
            assert tried.wait(10)

    with Threads() as threads:
        threads.start(hold, "the other change")
        assert held.wait(10)
        try:
            with pytest.raises(RuntimeError, match="Timed out waiting for blocked scopes"):
                cluster.cleanup()
        finally:
            tried.set()

    assert team.cloud.list_cluster_names() == ("team",)
    assert cluster.get_members() == {team.lead.id, team.member.id, team.third.id}
    assert team.member.meld(Config) is team.lead.meld(Config)

    cluster.cleanup()

    assert team.cloud.list_cluster_names() == ()
    assert lent(team.lead, team.member) == []


def test_a_cluster_without_a_leader_can_be_ended_from_inside_a_meld() -> None:
    """No meld has to be waited for then, so the one that is running doesn't hold it up."""
    team = Team(elect=False)
    cluster = team.gather()

    class Caretaker:
        """Ends the cluster while it's being built."""

        def __init__(self) -> None:
            """End it."""
            cluster.cleanup()

    team.member.bind(spell=Caretaker, existence="many")

    team.member.meld(Caretaker)

    assert cluster.cleaned
    assert lent(team.lead, team.member) == lent(team.member, team.lead) == []


def test_a_root_that_ends_still_closes_its_own_objects() -> None:
    """It leaves its cluster first. What it had built with the shared object is closed with it, as before."""
    team = Team()
    team.gather()
    desk = team.member.meld(Desk)

    team.member.cleanup()

    assert not desk.open
    assert desk.bus.open


def test_a_share_that_was_on_its_way_doesnt_reach_a_conduit_that_has_left(monkeypatch: pytest.MonkeyPatch) -> None:
    """A refresh has looked up what to share. Before it lends it, the conduit leaves on another thread."""
    team = Team()
    cluster = team.gather()
    transaction = Conduit.transaction
    left: List[str] = []

    def leave_first(self: Conduit, kind: Any, **options: Any) -> Any:
        """Let `member` leave, before the first change in which something is lent to it."""
        if not left and kind is ChangeTransactionType.CLUSTER_LINK and self is team.member:
            left.append("member")
            with Threads() as threads:
                threads.start(lambda: team.part("leave"), "the leave")
        return transaction(self, kind, **options)

    monkeypatch.setattr(Conduit, "transaction", leave_first)

    cluster.refresh_member_shares(team.member)

    assert left == ["member"]
    assert lent(team.lead, team.member) == lent(team.member, team.lead) == []


def test_a_share_that_was_on_its_way_doesnt_outlive_the_cluster(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    The cluster is deleted on another thread while a refresh is under way. The end waits for the refresh (#549), then
    takes back all of it.
    """
    team = Team(elect=False)
    cluster = team.gather()
    registry = cluster._devops_information_registry
    transaction, end = Conduit.transaction, ConduitCluster._end_owned_state
    started: List[str] = []
    members: List[Any] = []

    def note_the_end(self: ConduitCluster) -> None:
        """Write down who is left, once everything has been taken back."""
        members.extend([self.get_members(), registry.get_conduits_for_cluster(self.id)])
        end(self)

    with Threads() as threads:

        def end_first(self: Conduit, kind: Any, **options: Any) -> Any:
            """Start the end on another thread, before the first change in which something is lent."""
            # The end opens windows of its own, on its own thread; only the refresh starts it.
            refreshing = threading.current_thread() is threading.main_thread()
            if refreshing and kind is ChangeTransactionType.CLUSTER_LINK and not started:
                started.append("end")
                threads.start(cluster.cleanup, "the end")
                wait_until(lambda: cluster._ending, "the end refuses new changes")
            return transaction(self, kind, **options)

        monkeypatch.setattr(Conduit, "transaction", end_first)
        monkeypatch.setattr(ConduitCluster, "_end_owned_state", note_the_end)
        cluster.refresh_member_shares(team.lead)

    assert started == ["end"]
    assert members == [set(), ()]
    assert cluster.cleaned
    assert lent(team.lead, team.member) == lent(team.lead, team.third) == lent(team.member, team.lead) == []


def test_a_conduit_that_joins_once_the_end_has_begun_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A join beside a cluster's end is refused, and lends nothing (GitHub #549). Until then it joined, and gave
    everything back at once.
    """
    team = Team(elect=False)
    cluster = team.gather()
    late = team.world.root("late")
    late.link(team.lead)
    mediator = type(team.lead._get_required_transaction_mediator())
    begin = mediator.start_transaction
    refused: List[str] = []

    def join_first(self: Any, **asked: Any) -> Any:
        """Try to join `late` once the end has begun."""
        if not refused and (asked.get("metadata") or {}).get("origin_surface") == "conduit_cluster.cleanup":
            with pytest.raises(RuntimeError, match="'team' is ending"):
                team.cloud.add_conduit_to_cluster(late, "team")
            refused.append("late")
        return begin(self, **asked)

    monkeypatch.setattr(mediator, "start_transaction", join_first)

    cluster.cleanup()

    assert refused == ["late"]
    assert lent(team.lead, late) == lent(team.member, late) == []
    with pytest.raises(KeyError, match="No spell found"):
        late.meld(Config)


@pytest.mark.parametrize("beside", ["a leave", "a join", "a refresh", "a meld", "the end of a member"])
def test_nothing_stays_lent_when_a_cluster_ends_beside_another_change(beside: str) -> None:
    """
    The end goes through, whatever happens on the other thread at that moment, and nothing of the cluster is left.

    The other thread's change may be refused, or find its cluster gone; it never gets an internal error (GitHub #549).
    """
    for _ in range(12):
        reset_aether()
        team = Team()
        cluster = team.gather()
        if beside == "a join":
            team.part("leave")
            team.link_member()
        others: Dict[str, Callable[[], Any]] = {
            "a leave": lambda: team.part("leave"),
            "a join": lambda: team.cloud.add_conduit_to_cluster(team.member, "team"),
            "a refresh": lambda: team.cloud.refresh_cluster_shares_for_conduit(team.lead),
            "a meld": lambda: team.third.meld(Config),
            "the end of a member": team.third.cleanup,
        }
        start = threading.Barrier(2)

        def change() -> None:
            """Wait for the end to begin, and make the other change."""
            start.wait(10)
            try:
                others[beside]()
            except (KeyError, RuntimeError, ValueError):
                return

        def end() -> None:
            """Wait for the other thread, and end the cluster."""
            start.wait(10)
            cluster.cleanup()

        with Threads() as threads:
            threads.start(change, beside)
            threads.start(end, "the end")

        assert cluster.cleaned
        assert team.cloud.list_cluster_names() == ()
        still_there = [root for root in (team.lead, team.member, team.third) if not root.cleaned]
        pairs = [(lender, borrower) for lender in still_there for borrower in still_there if lender is not borrower]
        assert not any(lent(lender, borrower) for lender, borrower in pairs)
