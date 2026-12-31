"""
Component: a cluster that shares everything (#584, design `518_cluster_shares_all`).

Roots of one dynamic world, each with a Book of its own, join a cluster made with `share_everything=True`, without
anybody linking them. What each member can meld is asked through `meld`, as a program would.
"""
from collections.abc import Iterator
from typing import List, Protocol

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether

FRAME = "sharing"


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


class Bus:
    """One member's thing."""


class Clock:
    """Another member's thing."""


class Log:
    """A third one."""


class Cache:
    """A fourth one."""


class Mail:
    """A fifth one."""


class Late:
    """Bound after the joins."""


def next_bus() -> type:
    """Return an edited class of the bus: every version of an index keeps its class name."""

    class Bus:
        """A later version of the bus."""

    return Bus


class Needs:
    """Needs what two other members own."""

    def __init__(self, bus: Bus, clock: Clock) -> None:
        """Keep both."""
        self.bus = bus
        self.clock = clock


class Desk:
    """A member's own object that keeps what another member owns."""

    closed: bool = False

    def __init__(self, bus: Bus) -> None:
        """Keep the bus."""
        self.bus = bus

    def close(self) -> None:
        """Say that it was closed."""
        self.closed = True


class Shape(Protocol):
    """What two members' spells are filed under."""


class Circle(Shape):
    """One provider of a shape."""


class Square(Shape):
    """Another provider of a shape."""


class Painter:
    """Asks for a shape without naming one."""

    def __init__(self, shape: Shape) -> None:
        """Keep the shape."""
        self.shape = shape


class Namer:
    """Asks for the circle by its name."""

    def __init__(self, shape: Shape = SpellMap(spellframe=Shape, binding_name="circle")) -> None:
        """Keep the shape."""
        self.shape = shape


def root(name: str, *classes: type, existence: str = "unique", policy: Policies = Policies.default) -> Conduit:
    """
    Conjure a dynamic root of the shared world with a Book of its own.

    Args:
        name: The root's name.
        *classes: What its Book binds.
        existence: How each of them lives.
        policy: The root's link policy.

    Returns:
        Conduit: The root.
    """
    book = new_book(FRAME, disposal=["close"])
    for cls in classes:
        book.bind(spell=cls, existence=existence, permissions="create")
    return book.conjure(dynamic=True, name=name, policy=policy)


def shared(*members: Conduit, name: str = "team") -> ConduitCloud:
    """
    Make a cluster that shares everything, and let the roots join it in order.

    Args:
        *members: The roots.
        name: The cluster's name.

    Returns:
        ConduitCloud: The cloud that holds the cluster.
    """
    cloud = members[0].get_conduit_cloud()
    cloud.create_cluster(name, share_everything=True)
    for member in members:
        cloud.add_conduit_to_cluster(member, name)
    return cloud


def can(conduit: Conduit, cls: type) -> bool:
    """
    Tell whether a conduit can meld a class.

    Args:
        conduit: Where to meld.
        cls: The class.

    Returns:
        bool: False when its Book doesn't hold it.
    """
    try:
        conduit.meld(cls)
    except KeyError:
        return False
    return True


def test_a_join_gives_every_member_what_each_one_owns_without_links_of_their_own() -> None:
    """Row 2: five conduits join, none linked; needs across members are met, and a late bind reaches all."""
    a, b, c = root("a", Bus), root("b", Clock), root("c", Log, Needs)
    d, e = root("d", Cache), root("e", Mail)

    shared(a, b, c, d, e)

    needs = c.meld(Needs)
    assert needs.bus is a.meld(Bus) and needs.clock is b.meld(Clock)
    assert all(can(member, cls) for member in (a, b, c, d, e) for cls in (Bus, Clock, Log, Cache, Mail))
    d.bind(spell=Late, existence="unique", permissions="create")
    assert all(can(member, Late) for member in (a, b, c, d, e))


def test_what_a_member_blocks_stays_with_it() -> None:
    """Row 3: a member that blocks a spell shares it with nobody, before or after the join."""
    a, b = root("a", Bus, Log), root("b", Clock)
    a.block_spells(spell_ids=[spell_id_of(a, "Bus")])

    shared(a, b)

    assert not can(b, Bus) and can(b, Log)
    a.block_spells(spell_ids=[spell_id_of(a, "Log")])
    assert not can(b, Log) and can(a, Log)


def test_a_leave_takes_back_what_the_cluster_brought_and_cuts_its_links() -> None:
    """Row 5: the leaver can't meld what it got, the others can't meld what it gave, and their own work."""
    a, b, c = root("a", Bus), root("b", Clock), root("c", Log)
    cloud = shared(a, b, c)

    cloud.remove_conduit_from_cluster(b, "team")

    assert not can(b, Bus) and not can(b, Log) and not can(a, Clock) and not can(c, Clock)
    assert can(b, Clock) and can(a, Bus) and can(a, Log) and can(c, Bus)
    assert b.get_links() == [] and a.get_links() == [c]


def test_what_two_members_shared_by_hand_stays_after_a_leave() -> None:
    """Row 6: a link and a loan made by hand stay, and so does borrow all switched on by hand."""
    a, b = root("a", Bus, Log), root("b", Clock)
    b.link(a)
    with b.transaction("link", conduits=[a, b]):
        b.add_spell_to_contract(spell_id=spell_id_of(a, "Bus"), conduit=a, permissions="create")
    a.borrow_all_indexes(conduit=b)
    cloud = shared(a, b)

    cloud.remove_conduit_from_cluster(b, "team")

    assert can(b, Bus) and not can(b, Log)
    assert can(a, Clock)
    assert b.get_links() == [a]


@pytest.mark.parametrize("way", ["leave", "delete", "the lender ends"])
@pytest.mark.parametrize("existence", ["unique_per_conduit", "many"])
def test_what_was_built_with_a_spell_that_is_gone_stays_and_nothing_new_is_built(way: str, existence: str) -> None:
    """A member's stored object is handed out after the loan ends, unclosed; a new one is refused (#604)."""
    a, b = root("a", Bus), root("b", Desk, existence=existence)
    cloud = shared(a, b)
    first = b.meld(Desk)

    if way == "leave":
        cloud.remove_conduit_from_cluster(b, "team")
    elif way == "delete":
        cloud.delete_cluster("team")
    else:
        a.permanent_cleanup()

    if existence == "many":
        with pytest.raises(UnresolvedInputError):
            b.meld(Desk)
    else:
        assert b.meld(Desk) is first
    assert first.closed is False


@pytest.mark.parametrize("existence", ["unique_per_conduit", "unique"])
def test_a_member_that_ends_closes_what_it_built_with_a_shared_spell(existence: str) -> None:
    """An ending member's own objects stay in its store, so its teardown closes them (GitHub #403)."""
    a, b = root("a", Bus), root("b", Desk, existence=existence)
    shared(a, b)
    desk = b.meld(Desk)

    b.permanent_cleanup()

    assert desk.closed is True


@pytest.mark.parametrize("existence", ["many", "unique"])
def test_a_class_that_a_share_gives_two_providers_raises_at_its_next_meld(existence: str) -> None:
    """Rows 7 and 8: a class built before the share raises, naming both; one that names a provider melds."""
    b = root("b", Painter, Namer, existence=existence)
    b._spellbook.bind(
        spell=Circle, spellframe=Shape, binding_name="circle", existence="unique", permissions="create",
    )
    a = root("a")
    a._spellbook.bind(spell=Square, spellframe=Shape, existence="unique", permissions="create")
    assert isinstance(b.meld(Painter).shape, Circle)

    cloud = shared(b, a)

    with pytest.raises(SpellbookValidationError) as raised:
        b.meld(Painter)
    assert "AMBIGUOUS_PROVIDER" in str(raised.value)
    assert "Circle" in str(raised.value) and "Square" in str(raised.value)
    assert isinstance(b.meld(Namer).shape, Circle)

    cloud.remove_conduit_from_cluster(a, "team")

    assert isinstance(b.meld(Painter).shape, Circle)


@pytest.mark.parametrize("way", ["borrow all", "a loan by hand", "borrow all, then the link is cut"])
def test_any_borrowed_copy_that_gives_a_second_provider_raises(way: str) -> None:
    """Row 13: borrow all and a loan by hand raise at the next meld too, and the class works once the copy is gone."""
    b = root("b", Painter, existence="many")
    b._spellbook.bind(spell=Circle, spellframe=Shape, existence="unique", permissions="create")
    a = root("a")
    a._spellbook.bind(
        spell=Square, spellframe=Shape, binding_name="square", existence="unique", permissions="create",
    )
    b.link(a)
    assert isinstance(b.meld(Painter).shape, Circle)

    if way == "a loan by hand":
        with b.transaction("link", conduits=[a, b]):
            b.add_spell_to_contract(spell_id=spell_id_of(a, "Square"), conduit=a, permissions="create")
    else:
        b.borrow_all_indexes(conduit=a)

    with pytest.raises(SpellbookValidationError) as raised:
        b.meld(Painter)
    assert "AMBIGUOUS_PROVIDER" in str(raised.value)

    if way == "borrow all":
        b.stop_borrowing_all(conduit=a)
    elif way == "borrow all, then the link is cut":
        b.sever_link(a)
    else:
        with b.transaction("link", conduits=[a, b]):
            b.remove_spell_from_contract(spell_id=spell_id_of(a, "Square"), conduit=a)

    assert isinstance(b.meld(Painter).shape, Circle)


def test_a_late_bind_of_its_own_refuses_a_class_that_had_picked_a_provider() -> None:
    """
    A second provider of a single need refuses the class at its next meld, a member's own late bind too, as in a world
    built fresh (GitHub #531). Until then only a borrowed copy re-checked a single need (D96).
    """
    b = root("b", Painter, existence="many")
    b._spellbook.bind(spell=Circle, spellframe=Shape, existence="unique", permissions="create")
    assert isinstance(b.meld(Painter).shape, Circle)

    b.bind(spell=Square, spellframe=Shape, binding_name="square", existence="unique", permissions="create")

    with pytest.raises(SpellbookValidationError) as raised:
        b.meld(Painter)
    assert "AMBIGUOUS_PROVIDER" in str(raised.value)


def test_a_block_all_member_gives_what_it_whitelists_and_gets_what_the_others_give() -> None:
    """Row 9: it may join; the others get only its whitelisted spell, and it gets theirs."""
    a = root("a", Bus, Log, policy=Policies.default)
    a.whitelist_spells(spell_ids=[spell_id_of(a, "Bus")])
    a.set_new_policy("block_all")
    b = root("b", Clock)

    shared(a, b)

    assert can(b, Bus) and not can(b, Log)
    assert can(a, Clock)


def test_two_members_that_cant_be_linked_get_nothing_of_each_other_and_the_join_names_them() -> None:
    """Row 10: two inbound_only members get the default one's spells, not each other's; both are members."""
    a = root("a", Bus, policy=Policies.inbound_only)
    b = root("b", Clock)
    c = root("c", Log, policy=Policies.inbound_only)
    cloud = a.get_conduit_cloud()
    cloud.create_cluster("team", share_everything=True)
    cloud.add_conduit_to_cluster(a, "team")
    cloud.add_conduit_to_cluster(b, "team")

    with pytest.raises(RuntimeError) as raised:
        cloud.add_conduit_to_cluster(c, "team")

    assert "'a'" in str(raised.value) and "'c'" in str(raised.value)
    assert c.id in cloud.get_cluster("team").get_members()
    assert can(a, Clock) and can(c, Clock) and can(b, Bus) and can(b, Log)
    assert not can(a, Log) and not can(c, Bus)
    assert a.policy is Policies.inbound_only and c.policy is Policies.inbound_only


def test_a_sharing_cluster_refuses_sharing_and_stripping_one_spell() -> None:
    """Row 14: everything is shared, so the call says to block instead."""
    a, b = root("a", Bus), root("b", Clock)
    cloud = shared(a, b)
    cluster = cloud.get_cluster("team")
    bus = a.get_spell_by_spell_id(spell_id_of(a, "Bus"))

    for call in (cluster.add_and_share_spell, cluster.remove_and_strip_spell):
        with pytest.raises(RuntimeError, match="[Bb]lock"):
            call(a, bus)
    assert can(b, Bus)


def test_a_single_spell_that_the_cluster_shares_cant_be_given_back() -> None:
    """Row 15: giving one back is refused, and stopping your own borrow all leaves the cluster's."""
    a, b = root("a", Bus), root("b", Clock)
    shared(a, b)

    with b.transaction("link", conduits=[a, b]):
        with pytest.raises(RuntimeError, match="cluster"):
            b.remove_spell_from_contract(spell_id=spell_id_of(a, "Bus"), conduit=a)
    b.borrow_all_indexes(conduit=a)
    b.stop_borrowing_all(conduit=a)

    assert can(b, Bus)


def test_members_follow_a_notch_and_a_transfer() -> None:
    """Row 4: the index is shared, so a notched version and a moved one reach the members."""
    Second = next_bus()
    a, b, c = root("a", Bus), root("b", Clock), root("c", Log)
    shared(a, b, c)
    index = a.get_spell_by_spell_id(spell_id_of(a, "Bus")).spell_index
    second = a.bind_inactive(spell=Second, spell_index=index, existence="unique")

    a.notch_spell(spell_index=index, spell_id=second)

    assert isinstance(b.meld(spell_id=second), Second)
    a.transfer_spell_ownership(spell=second, target_conduit=c)
    assert isinstance(b.meld(spell_id=second), Second) and isinstance(a.meld(spell_id=second), Second)


def test_a_cluster_with_a_leader_shares_one_object_per_cluster() -> None:
    """A unique per cluster is one for the cluster, served by its leader, as today."""
    a, b = root("a"), root("b")
    a._spellbook.bind(spell=Bus, existence="unique_per_conduit_cluster", permissions="create")
    cloud = shared(a, b)
    cloud.get_cluster("team").elect_leader(b.id)

    assert a.meld(Bus) is b.meld(Bus)


def test_a_deletion_cuts_the_links_the_cluster_made_and_keeps_those_made_by_hand() -> None:
    """Row 5: deleting the cluster takes it all back; only the hand link stays, with what was borrowed over it."""
    a, b, c = root("a", Bus, Log), root("b", Clock), root("c", Cache)
    b.link(a)
    with b.transaction("link", conduits=[a, b]):
        b.add_spell_to_contract(spell_id=spell_id_of(a, "Log"), conduit=a, permissions="create")
    cloud = shared(a, b, c)

    cloud.delete_cluster("team")

    assert a.get_links() == [b] and b.get_links() == [a] and c.get_links() == []
    assert can(b, Log) and not can(b, Bus) and not can(a, Clock) and not can(c, Bus)


def test_a_default_cluster_links_nobody_and_shares_nothing_of_its_own() -> None:
    """Row 1: without `share_everything` a join makes no link."""
    a, b = root("a", Bus), root("b", Clock)
    cloud = a.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(a, "team")
    cloud.add_conduit_to_cluster(b, "team")

    assert a.get_links() == [] and not can(b, Bus)


def test_a_root_that_ends_leaves_the_others_without_what_it_gave() -> None:
    """A member torn down takes what it gave with it; the others' own spells work."""
    a, b = root("a", Bus), root("b", Clock)
    shared(a, b)

    a.permanent_cleanup()

    assert not can(b, Bus) and can(b, Clock)
    assert b.get_links() == []
