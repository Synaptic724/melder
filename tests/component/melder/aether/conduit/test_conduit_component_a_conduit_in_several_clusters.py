"""
Component tests: a conduit can be in several clusters, at most one of them with a leader (GitHub #598).

A cluster without a leader shares as an overlay. Joining a cluster with a leader, and electing one, are refused when
they would give a conduit two clusters with leaders. A link knows who holds it: the program from `link()` until
`sever_link()`, each cluster while both ends are its members, and it is severed only when nothing is on it and nobody
holds it. Index links count as something on a link (GitHub #601).
"""
import threading
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable, List, Protocol, Tuple

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_cluster import ConduitCluster
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.conduit.creations.cluster_creations import ClusterCreations
from melder.aether.conduit.creations.creations import Creations
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether


class Role:
    """What a led cluster's leader owns, one for the cluster."""


class Crew:
    """What another led cluster's leader owns, one for the cluster."""


class Widget:
    """What an overlay's member owns, one for each cluster that uses it."""


class Tool:
    """What an overlay's member owns, one for everybody."""


class Skill:
    """What another overlay's member owns."""


class Spare:
    """Something lent by hand."""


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
    book = new_book("several", disposal=["close"])
    for thing, existence in binds:
        book.bind(spell=thing, existence=existence, permissions="create")
    return book.conjure(dynamic=True, name=name)


def led(cloud: ConduitCloud, name: str, leader: Conduit, *members: Conduit) -> None:
    """
    Make a cluster of the default kind with a leader.

    Args:
        cloud: The frame's cloud.
        name: The cluster's name.
        leader: Who leads. It joins too.
        *members: The others, linked to the leader before they join.
    """
    cloud.create_cluster(name)
    cloud.add_conduit_to_cluster(leader, name)
    for member in members:
        member.link(leader)
        cloud.add_conduit_to_cluster(member, name)
    cloud.get_cluster(name).elect_leader(leader.id)


def overlay(cloud: ConduitCloud, name: str, *members: Conduit) -> None:
    """
    Make a cluster that shares everything and has no leader.

    Args:
        cloud: The frame's cloud.
        name: The cluster's name.
        *members: Who joins, in this order.
    """
    cloud.create_cluster(name, share_everything=True)
    for member in members:
        cloud.add_conduit_to_cluster(member, name)


def links(conduit: Conduit) -> list[str]:
    """
    Name whom a root is linked to.

    Args:
        conduit: The root.

    Returns:
        list[str]: Their names, sorted.
    """
    return names_of_links(conduit)


def test_a_conduit_joins_a_second_cluster_and_gets_what_each_shares() -> None:
    """Two overlays give their members' spells to one conduit."""
    smith, coach, w = root("smith", (Tool, "unique")), root("coach", (Skill, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)
    overlay(cloud, "skills", coach, w)

    assert sorted(cloud.get_clusters_for_conduit(w.id)) == ["skills", "tools"]
    assert w.meld(Tool) is smith.meld(Tool)
    assert w.meld(Skill) is coach.meld(Skill)


def test_joining_the_same_cluster_twice_is_refused() -> None:
    """A second join of one cluster changes nothing and names it."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)

    with pytest.raises(ValueError, match="already in cluster 'tools'"):
        cloud.add_conduit_to_cluster(w, "tools")

    assert cloud.get_clusters_for_conduit(w.id) == ["tools"]


def test_a_join_into_a_second_cluster_with_a_leader_is_refused() -> None:
    """The refusal names the cluster to leave, and nothing changes."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    led(cloud, "crew", chief)

    with pytest.raises(ValueError, match="Leave 'team' first"):
        cloud.add_conduit_to_cluster(w, "crew")

    assert cloud.get_clusters_for_conduit(w.id) == ["team"]
    assert cloud.get_cluster("crew").get_members() == {chief.id}


def test_an_election_is_refused_while_a_member_is_in_another_cluster_with_a_leader() -> None:
    """The refusal names the member and its cluster; the cluster stays without a leader."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    cloud.create_cluster("crew")
    for member in (chief, w):
        cloud.add_conduit_to_cluster(member, "crew")

    with pytest.raises(RuntimeError, match="'w' is in 'team'"):
        cloud.get_cluster("crew").elect_leader(chief.id)

    assert cloud.get_cluster("crew").master_conduit_id is None


def test_an_election_goes_through_after_the_member_left_the_other_cluster() -> None:
    """Once no member is in another led cluster, the cluster elects, and its spells are served."""
    boss = root("boss", (Role, "unique_per_conduit_cluster"))
    chief, w = root("chief", (Crew, "unique_per_conduit_cluster")), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    cloud.create_cluster("crew")
    w.link(chief)
    cloud.add_conduit_to_cluster(chief, "crew")
    cloud.add_conduit_to_cluster(w, "crew")
    cloud.remove_conduit_from_cluster(w, "team")

    cloud.get_cluster("crew").elect_leader(chief.id)

    assert w.meld(Crew) is chief.meld(Crew)


def test_a_join_under_way_counts_against_a_second_join(monkeypatch: pytest.MonkeyPatch) -> None:
    """A join that has been admitted but not finished already counts, so two joins at once give one."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss)
    led(cloud, "crew", chief)
    w.link(boss)
    w.link(chief)
    held, release = threading.Event(), threading.Event()
    add = ConduitCluster.add_member

    def held_add(cluster: ConduitCluster, conduit_id: str) -> None:
        """Hold the join of `crew` between its admission and its membership."""
        if cluster.name == "crew":
            held.set()
            assert release.wait(10)
        add(cluster, conduit_id)

    monkeypatch.setattr(ConduitCluster, "add_member", held_add)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first: Future[None] = pool.submit(cloud.add_conduit_to_cluster, w, "crew")
        assert held.wait(10)
        try:
            with pytest.raises(ValueError, match="'crew'"):
                cloud.add_conduit_to_cluster(w, "team")
        finally:
            release.set()
        first.result(10)

    assert cloud.get_clusters_for_conduit(w.id) == ["crew"]


def test_a_join_during_an_election_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A cluster that is electing counts as one with a leader for a join."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss)
    cloud.create_cluster("crew")
    for member in (chief, w):
        cloud.add_conduit_to_cluster(member, "crew")
    w.link(boss)
    held, release = threading.Event(), threading.Event()
    bind = ClusterCreations.bind

    def held_bind(window: ClusterCreations, store: Creations, leader_conduit_id: str) -> None:
        """Hold the election while it binds its members."""
        held.set()
        assert release.wait(10)
        bind(window, store, leader_conduit_id)

    monkeypatch.setattr(ClusterCreations, "bind", held_bind)
    with ThreadPoolExecutor(max_workers=1) as pool:
        election: Future[None] = pool.submit(cloud.get_cluster("crew").elect_leader, chief.id)
        assert held.wait(10)
        try:
            with pytest.raises(ValueError, match="'crew'"):
                cloud.add_conduit_to_cluster(w, "team")
        finally:
            release.set()
        election.result(10)

    assert cloud.get_cluster("crew").master_conduit_id == chief.id
    assert cloud.get_clusters_for_conduit(w.id) == ["crew"]


def test_an_election_during_a_join_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A join under way into a cluster with a leader refuses another election of the joiner's cluster."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss)
    cloud.create_cluster("crew")
    for member in (chief, w):
        cloud.add_conduit_to_cluster(member, "crew")
    w.link(boss)
    held, release = threading.Event(), threading.Event()
    join_of = ConduitCluster.handle_join

    def held_join(cluster: ConduitCluster, conduit: Conduit, *, link_members: bool = True) -> List[str]:
        """Hold the join of `team` before its change claims anything, so the election doesn't wait for it."""
        held.set()
        assert release.wait(10)
        return join_of(cluster, conduit, link_members=link_members)

    monkeypatch.setattr(ConduitCluster, "handle_join", held_join)
    with ThreadPoolExecutor(max_workers=1) as pool:
        join: Future[None] = pool.submit(cloud.add_conduit_to_cluster, w, "team")
        assert held.wait(10)
        try:
            with pytest.raises(RuntimeError, match="'w' is in 'team'"):
                cloud.get_cluster("crew").elect_leader(chief.id)
        finally:
            release.set()
        join.result(10)

    assert cloud.get_cluster("crew").master_conduit_id is None


@pytest.mark.parametrize("ending", ["leave", "delete"])
def test_an_overlay_that_goes_leaves_the_objects_of_the_led_cluster_served(ending: str) -> None:
    """Leaving or deleting an overlay shuts nothing of the led cluster."""
    boss, smith, w = root("boss", (Role, "unique_per_conduit_cluster")), root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    overlay(cloud, "tools", smith, w)
    role = w.meld(Role)

    if ending == "leave":
        cloud.remove_conduit_from_cluster(w, "tools")
    else:
        cloud.delete_cluster("tools")

    assert w.meld(Role) is role


def test_an_overlays_spell_per_cluster_is_built_in_the_led_store_and_stays_there() -> None:
    """The object is the led cluster's: the overlay's loan brings it back after a rejoin."""
    boss, w = root("boss", (Role, "unique_per_conduit_cluster")), root("w")
    smith = root("smith", (Widget, "unique_per_conduit_cluster"))
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    overlay(cloud, "tools", smith, w)
    widget = w.meld(Widget)

    cloud.remove_conduit_from_cluster(w, "tools")
    with pytest.raises(KeyError):
        w.meld(Widget)
    cloud.add_conduit_to_cluster(w, "tools")

    assert w.meld(Widget) is widget


def test_a_member_that_ends_leaves_every_cluster() -> None:
    """A torn-down root is in no cluster, and the clusters go on."""
    boss, smith, w = root("boss", (Role, "unique_per_conduit_cluster")), root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    overlay(cloud, "tools", smith, w)
    member_id = w.id

    w.cleanup()

    assert cloud.get_cluster("team").get_members() == {boss.id}
    assert member_id not in cloud.get_cluster("tools").get_members()
    assert boss.meld(Role) is not None


def test_a_leader_that_steps_down_lets_another_cluster_of_its_member_elect() -> None:
    """After a step-down the cluster has no leader, so the member's other cluster may have one."""
    boss = root("boss", (Role, "unique_per_conduit_cluster"))
    chief, w = root("chief", (Crew, "unique_per_conduit_cluster")), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)
    cloud.create_cluster("crew")
    w.link(chief)
    cloud.add_conduit_to_cluster(chief, "crew")
    cloud.add_conduit_to_cluster(w, "crew")

    cloud.get_cluster("team").unelect_leader()
    cloud.get_cluster("crew").elect_leader(chief.id)

    assert w.meld(Crew) is chief.meld(Crew)


def test_a_link_you_made_stays_after_you_give_back_what_you_borrowed() -> None:
    """`link()` holds the link until `sever_link()`."""
    smith, w = root("smith", (Spare, "unique")), root("w")
    w.link(smith)
    pull(w, smith, "Spare")

    with w.transaction("link", conduits=[w, smith]):
        w.remove_spell_from_contract(spell=smith.get_spell_by_spell_id(spell_id_of(smith, "Spare")), conduit=smith)

    assert links(w) == ["smith"]
    w.sever_link(smith)
    assert links(w) == []


@pytest.mark.parametrize("ending", ["leave", "delete"])
def test_a_link_you_made_stays_after_a_plain_cluster_that_lent_over_it_goes(ending: str) -> None:
    """A plain cluster's leave or deletion gives its loans back and leaves your link."""
    boss, w = root("boss", (Role, "unique_per_conduit_cluster")), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss, w)

    if ending == "leave":
        cloud.remove_conduit_from_cluster(w, "team")
    else:
        cloud.delete_cluster("team")

    assert links(w) == ["boss"]
    with pytest.raises(KeyError):
        w.meld(Role)


def test_a_link_you_made_stays_after_a_share_everything_cluster() -> None:
    """Joining over your link and leaving again leaves it."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    w.link(smith)
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)

    cloud.remove_conduit_from_cluster(w, "tools")

    assert links(w) == ["smith"]


@pytest.mark.parametrize("ending", ["leave", "delete"])
def test_a_link_that_a_cluster_made_goes_with_the_cluster(ending: str) -> None:
    """Nobody else holds it, so it is severed once empty."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)

    if ending == "leave":
        cloud.remove_conduit_from_cluster(w, "tools")
    else:
        cloud.delete_cluster("tools")

    assert links(w) == []


@pytest.mark.parametrize("first_left", ["tools", "more"])
def test_a_link_that_two_clusters_hold_goes_only_with_the_last(first_left: str) -> None:
    """In either order, the link stays while one cluster has both ends."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)
    overlay(cloud, "more", smith, w)
    last = "more" if first_left == "tools" else "tools"

    cloud.remove_conduit_from_cluster(w, first_left)

    assert links(w) == ["smith"]
    assert w.meld(Tool) is smith.meld(Tool)
    cloud.remove_conduit_from_cluster(w, last)
    assert links(w) == []


def test_a_plain_cluster_holds_a_link_before_it_has_lent_anything() -> None:
    """The link another cluster made stays for the plain one, whose later share arrives over it."""
    smith, w = root("smith", (Tool, "unique"), (Spare, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)
    cloud.create_cluster("squad")
    cloud.add_conduit_to_cluster(smith, "squad")
    cloud.add_conduit_to_cluster(w, "squad")

    cloud.remove_conduit_from_cluster(w, "tools")
    assert links(w) == ["smith"]

    cloud.get_cluster("squad").add_and_share_spell(smith, smith.get_spell_by_spell_id(spell_id_of(smith, "Spare")))
    assert w.meld(Spare) is smith.meld(Spare)
    cloud.remove_conduit_from_cluster(w, "squad")
    assert links(w) == []


def test_a_link_that_a_pull_made_goes_once_it_is_empty_and_your_own_stays() -> None:
    """Releasing the pulled root empties both links: the pull's is severed, the one from `link()` stays."""
    world = World("pulled")
    part = world.make("Part")
    parts = world.root("parts", {"spell": part, "existence": "unique", "permissions": "create"})
    machines = world.root("machines")
    pull(machines, parts, "Part")

    def __init__(self: object, part: part) -> None:
        """Take a part by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": "pulled"})
    machines.bind(spell=machine, existence="unique", permissions="create")
    machines.meld("Machine")
    borrower = world.root("borrower")
    pull(borrower, machines, "Machine", link_dependencies=True)
    assert links(borrower) == ["machines", "parts"]

    with borrower.transaction("link", conduits=[borrower, machines, parts]):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(machines, "Machine"))

    assert links(borrower) == ["machines"]


def test_borrow_all_ending_severs_a_link_that_nobody_holds() -> None:
    """A link that only the cluster made is severed when its last loan goes, however it goes."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)
    w.borrow_all_spell_ids(conduit=smith)
    cloud.remove_conduit_from_cluster(w, "tools")
    assert links(w) == ["smith"]

    w.stop_borrowing_all(conduit=smith)

    assert links(w) == []


def test_block_all_is_refused_while_your_link_is_there() -> None:
    """A link you made stays when empty, so `block_all` asks for `sever_link()` first."""
    smith, w = root("smith", (Spare, "unique")), root("w")
    w.link(smith)

    with pytest.raises(RuntimeError, match="block_all"):
        w.set_new_policy("block_all")

    w.sever_link(smith)
    w.set_new_policy("block_all")
    assert w.policy is Policies.block_all


def test_a_transfer_gives_the_new_link_the_marks_of_the_one_it_replaces() -> None:
    """A link the transfer makes for a cluster's loan is the cluster's, and goes when the member leaves."""
    old, new, w = root("old", (Tool, "unique")), root("new"), root("w")
    w.link(old)
    cloud = w.get_conduit_cloud()
    cloud.create_cluster("kit")
    for member in (old, new, w):
        cloud.add_conduit_to_cluster(member, "kit")
    spell = old.get_spell_by_spell_id(spell_id_of(old, "Tool"))
    cloud.get_cluster("kit").add_and_share_spell(old, spell)

    old.transfer_spell_ownership(spell=spell, target_conduit=new)

    assert links(w) == ["new", "old"]
    assert w.meld(Tool) is new.meld(Tool)
    cloud.remove_conduit_from_cluster(w, "kit")
    assert links(w) == ["old"]


@pytest.mark.parametrize("how", ["give-back", "released root", "cluster leave"])
def test_an_index_link_keeps_a_link_that_would_end_while_no_version_can_be_lent(how: str) -> None:
    """Nothing lendable in the borrowed index, and the rest comes off: the link and the index stay (#601)."""
    if how == "cluster leave":
        owner, borrower = root("smith", (Tool, "unique")), root("w")
        cloud = borrower.get_conduit_cloud()
        overlay(cloud, "tools", owner, borrower)
        index = index_of(owner, "Tool")
        borrower.add_index_to_contract(index=index, conduit=owner)
        leave_nothing_to_lend(owner, index)
        cloud.remove_conduit_from_cluster(borrower, "tools")
        peers = ["smith"]
    elif how == "released root":
        borrower, owner, index = a_pulled_link_with_an_index("kept-root", release=False)
        leave_nothing_to_lend(owner, index)
        release_machine(borrower)
        peers = ["machines", "parts"]
    else:
        borrower, owner, index = a_pulled_link_with_an_index("kept-back")
        lent_by_hand = owner.bind(spell=type("Spare", (), {"__module__": __name__, "__qualname__": "Spare"}),
                                  existence="unique", permissions="create")
        borrower.add_spell_to_contract(spell_id=lent_by_hand, conduit=owner)
        leave_nothing_to_lend(owner, index)
        with borrower.transaction("link", conduits=[borrower, owner]):
            borrower.remove_spell_from_contract(spell_id=lent_by_hand, conduit=owner)
        peers = ["machines", "parts"]

    assert links(borrower) == peers
    another_version(owner, index, "newer", "create")
    assert type(borrower.meld(spell_index_id=index.id)).version == "newer"


def index_of(conduit: Conduit, name: str) -> SpellIndex:
    """
    Return the SpellIndex of a root's spell.

    Args:
        conduit: The owner.
        name: The class's name.

    Returns:
        SpellIndex: The index of its active version.
    """
    return conduit.get_spell_by_spell_id(spell_id_of(conduit, name)).spell_index


def left_with_an_index(smith: Conduit, w: Conduit) -> SpellIndex:
    """
    Leave w linked to smith by a cluster's link that carries only an index link of w's own.

    Args:
        smith: Owns `Tool`.
        w: The borrower.

    Returns:
        SpellIndex: The borrowed index.
    """
    cloud = w.get_conduit_cloud()
    overlay(cloud, "tools", smith, w)
    index = index_of(smith, "Tool")
    w.add_index_to_contract(index=index, conduit=smith)
    cloud.remove_conduit_from_cluster(w, "tools")
    assert links(w) == ["smith"]
    return index


def test_unlinking_an_index_severs_a_link_that_nobody_holds() -> None:
    """The cluster made the link and the member left, so it goes with its last thing."""
    smith, w = root("smith", (Tool, "unique")), root("w")
    index = left_with_an_index(smith, w)

    w.remove_index_from_contract(index_id=index.id, conduit=smith)

    assert links(w) == []


def release_machine(borrower: Conduit) -> None:
    """
    Release `Machine`, and with it the `Part` that was pulled for it.

    Args:
        borrower: Who pulled them.
    """
    peers = list(borrower.get_links())
    machines = next(peer for peer in peers if peer.name == "machines")
    with borrower.transaction("link", conduits=[borrower, *peers]):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(machines, "Machine"))


def another_version(owner: Conduit, index: SpellIndex, version: str, permissions: str) -> str:
    """
    Bind one more version of an index's spell, parked, and notch to it.

    Args:
        owner: Who owns the index.
        index: The index.
        version: What tells this version from the others.
        permissions: Its lending rule.

    Returns:
        str: Its spell_id.
    """
    name = owner.get_spell_by_spell_id(index.selected_spell_id).spell_name
    newer = type(name, (), {"__module__": __name__, "__qualname__": name, "version": version})
    spell_id = owner.bind_inactive(spell=newer, spell_index=index, existence="unique", permissions=permissions)
    owner.notch_spell(spell_index=index, spell_id=spell_id)
    return spell_id


def leave_nothing_to_lend(owner: Conduit, index: SpellIndex) -> None:
    """
    Make the index's active version one that nobody may borrow, and clean the old one up.

    Args:
        owner: Who owns the index.
        index: The index.
    """
    old = index.selected_spell_id
    another_version(owner, index, "blocked", "block")
    owner.cleanup_spell(spell_id=old)


def a_pulled_link_with_an_index(frame: str, release: bool = True) -> Tuple[Conduit, Conduit, SpellIndex]:
    """
    Leave a borrower linked to `parts` by a pull's link that carries only an index link of its own.

    The borrower pulls `Machine` with its dependency `Part`, which makes the link to `parts`, borrows the index of
    `parts`' `Gear`, and then releases `Machine`.

    Args:
        frame: A frame name of this test's own.
        release: Whether `Machine` is released at the end; `release_machine` does it later otherwise.

    Returns:
        Tuple[Conduit, Conduit, SpellIndex]: The borrower, `parts` and the borrowed index of `Gear`.
    """
    world = World(frame)
    part, gear = world.make("Part"), world.make("Gear")
    parts = world.root(
        "parts",
        {"spell": part, "existence": "unique", "permissions": "create"},
        {"spell": gear, "existence": "unique", "permissions": "create"},
    )
    machines = world.root("machines")
    pull(machines, parts, "Part")

    def __init__(self: object, part: part) -> None:
        """Take a part by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": frame})
    machines.bind(spell=machine, existence="unique", permissions="create")
    machines.meld("Machine")
    borrower = world.root("borrower")
    pull(borrower, machines, "Machine", link_dependencies=True)
    index = index_of(parts, "Gear")
    borrower.add_index_to_contract(index=index, conduit=parts)
    if release:
        release_machine(borrower)
    assert links(borrower) == ["machines", "parts"]
    assert borrower.meld(spell_index_id=index.id) is parts.meld("Gear")
    return borrower, parts, index


def test_a_lender_cleaning_up_a_borrowed_index_severs_a_pulled_link() -> None:
    """The index dies with its only version, and nothing and nobody is left on the link."""
    borrower, parts, _ = a_pulled_link_with_an_index("cleaned-index")

    parts.cleanup_spell(spell_id=spell_id_of(parts, "Gear"))

    assert links(borrower) == ["machines"]


@pytest.mark.parametrize("force_unshare", [False, True], ids=["moved", "ended"])
def test_a_transfer_of_an_index_that_is_alone_on_its_link(force_unshare: bool) -> None:
    """The old link ends with the index loan; a moved loan arrives from the new owner, held as before."""
    borrower, parts, index = a_pulled_link_with_an_index(f"moved-{force_unshare}")
    spares = World(f"moved-{force_unshare}").root("spares")

    parts.transfer_spell_ownership(
        spell=parts.get_spell_by_spell_id(spell_id_of(parts, "Gear")), target_conduit=spares,
        force_unshare=force_unshare,
    )

    if force_unshare:
        assert links(borrower) == ["machines"]
        return
    assert links(borrower) == ["machines", "spares"]
    assert borrower.meld(spell_index_id=index.id) is spares.meld("Gear")
    borrower.remove_index_from_contract(index_id=index.id, conduit=spares)
    assert links(borrower) == ["machines"]


def test_a_lender_cleaning_up_the_only_loan_severs_a_pulled_link() -> None:
    """A pull made the link to the dependency's owner; the cleanup takes its only loan, so it is severed."""
    world = World("cleaned")
    part = world.make("Part")
    parts = world.root("parts", {"spell": part, "existence": "unique", "permissions": "create"})
    machines = world.root("machines")
    pull(machines, parts, "Part")

    def __init__(self: object, part: part) -> None:
        """Take a part by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": "cleaned"})
    machines.bind(spell=machine, existence="unique", permissions="create")
    machines.meld("Machine")
    borrower = world.root("borrower")
    pull(borrower, machines, "Machine", link_dependencies=True)
    assert links(borrower) == ["machines", "parts"]

    parts.cleanup_spell(spell_id=spell_id_of(parts, "Part"))

    assert links(borrower) == ["machines"]
    assert links(machines) == ["borrower", "parts"]


def test_two_joins_at_once_into_clusters_with_leaders_let_one_in() -> None:
    """Forced at once again and again: exactly one join gets in, never both."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss)
    led(cloud, "crew", chief)

    for _ in range(50):
        barrier = threading.Barrier(2)

        def join(name: str) -> str:
            """Join one cluster as the other thread joins the other."""
            barrier.wait(10)
            try:
                cloud.add_conduit_to_cluster(w, name)
            except ValueError:
                return "refused"
            return "joined"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = sorted(pool.map(join, ["team", "crew"]))

        assert outcomes == ["joined", "refused"]
        assert len(cloud.get_clusters_for_conduit(w.id)) == 1
        cloud.remove_conduit_from_cluster(w, cloud.get_clusters_for_conduit(w.id)[0])


def test_a_join_and_an_election_at_once_leave_one_cluster_with_a_leader() -> None:
    """Forced at once again and again: the join or the election is refused, never neither."""
    boss, chief, w = root("boss", (Role, "unique_per_conduit_cluster")), root("chief"), root("w")
    cloud = w.get_conduit_cloud()
    led(cloud, "team", boss)
    cloud.create_cluster("crew")
    cloud.add_conduit_to_cluster(chief, "crew")
    cloud.add_conduit_to_cluster(w, "crew")

    for _ in range(50):
        barrier = threading.Barrier(2)

        def join() -> str:
            """Join the led cluster as the other thread elects."""
            barrier.wait(10)
            try:
                cloud.add_conduit_to_cluster(w, "team")
            except ValueError:
                return "join refused"
            return "joined"

        def elect() -> str:
            """Elect the overlay's leader as the other thread joins."""
            barrier.wait(10)
            try:
                cloud.get_cluster("crew").elect_leader(chief.id)
            except RuntimeError:
                return "election refused"
            return "elected"

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(join), pool.submit(elect)
            outcomes = (first.result(10), second.result(10))

        assert outcomes in (("joined", "election refused"), ("join refused", "elected"))
        if outcomes[0] == "joined":
            cloud.remove_conduit_from_cluster(w, "team")
        else:
            cloud.get_cluster("crew").unelect_leader()


class Cutter(Protocol):
    """What two overlays each offer a provider of."""


class Saw:
    """One provider."""


class Knife:
    """The other."""


class Bench:
    """Takes a Cutter and names no provider."""

    def __init__(self, cutter: Cutter) -> None:
        """
        Keep the cutter.

        Args:
            cutter: Filled in by Melder.
        """
        self.cutter: Cutter = cutter


def test_two_overlays_offering_one_interface_raise_for_a_class_that_names_none() -> None:
    """Neither overlay wins: the next meld of the class raises instead of picking one (design row 9, D96)."""
    providers = []
    for name, thing in (("smith", Saw), ("coach", Knife)):
        book = new_book("several", disposal=["close"])
        book.bind(spell=thing, spellframe=Cutter, binding_name=name, existence="unique", permissions="create")
        providers.append(book.conjure(dynamic=True, name=name))
    w = root("w", (Bench, "unique"))
    cloud = w.get_conduit_cloud()
    for cluster_name, lender in zip(("tools", "more"), providers):
        overlay(cloud, cluster_name, lender, w)

    with pytest.raises(SpellbookValidationError):
        w.meld(Bench)
