"""
Component: joins and leaves of a sharing cluster beside binds, notches, transfers, blocks and melds (#584).

Each test runs the change on one thread while another thread joins or leaves, and then asks every member what it can
meld. Every wait has a limit, so a test that would hang fails.
"""
import threading
from collections.abc import Iterator
from typing import List

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from tests._linked_roots_support import spell_id_of
from tests._threads_beside_changes_support import Threads, TwoVersions, make_class, new_book, reset_aether

FRAME = "sharing"
ROUNDS = 5


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


def _member(name: str, *class_names: str) -> Conduit:
    """Conjure a root of the shared world whose Book binds classes of these names."""
    book = new_book(FRAME)
    for class_name in class_names:
        book.bind(spell=make_class(class_name, owner=name), existence="unique", permissions="create")
    return book.conjure(dynamic=True, name=name)


def _cluster(*members: Conduit) -> ConduitCloud:
    """Make a sharing cluster with these members."""
    cloud = members[0].get_conduit_cloud()
    cloud.create_cluster("team", share_everything=True)
    for member in members:
        cloud.add_conduit_to_cluster(member, "team")
    return cloud


def _missing(members: List[Conduit], names: List[str]) -> List[str]:
    """Say which member can't meld which name."""
    missing: List[str] = []
    for member in members:
        for name in names:
            try:
                member.meld(name)
            except KeyError:
                missing.append(f"{member.name}:{name}")
    return missing


@pytest.mark.parametrize("round_", range(ROUNDS))
def test_every_bind_beside_the_joins_reaches_every_member(round_: int) -> None:
    """A member binds while others join: each member ends with every class, the late ones too."""
    lender = _member("lender", "Start")
    joiners = [_member(f"joiner{position}", f"Own{position}") for position in range(3)]
    cloud = _cluster(lender)
    bound: List[str] = []

    def binds() -> None:
        """Bind classes on the lender while the others join."""
        for position in range(10):
            name = f"Late{round_}x{position}"
            lender.bind(spell=make_class(name), existence="unique", permissions="create")
            bound.append(name)

    with Threads() as threads:
        threads.start(binds, "binds")
        for joiner in joiners:
            threads.start(lambda member=joiner: cloud.add_conduit_to_cluster(member, "team"), joiner.name)

    names = ["Start", "Own0", "Own1", "Own2", *bound]
    assert _missing([lender, *joiners], names) == []


@pytest.mark.parametrize("round_", range(ROUNDS))
def test_members_that_join_beside_a_notch_follow_it(round_: int) -> None:
    """A member notches while others join: each member ends on the version the owner has active."""
    world = TwoVersions(FRAME)
    joiners = [_member(f"joiner{position}") for position in range(3)]
    cloud = _cluster(world.root)

    with Threads() as threads:
        threads.start(world.notch, "notch")
        for joiner in joiners:
            threads.start(lambda member=joiner: cloud.add_conduit_to_cluster(member, "team"), joiner.name)

    assert [joiner.meld("Dep").version for joiner in joiners] == [2, 2, 2]
    assert all(joiner.meld("Dep") is world.root.meld("Dep") for joiner in joiners)


@pytest.mark.parametrize("round_", range(ROUNDS))
def test_a_spell_moved_beside_a_join_reaches_every_member(round_: int) -> None:
    """A spell is transferred between members while a third joins: all of them end with it."""
    source, target = _member("source", "Moved"), _member("target")
    joiner = _member("joiner")
    cloud = _cluster(source, target)
    moved = spell_id_of(source, "Moved")

    with Threads() as threads:
        threads.start(lambda: source.transfer_spell_ownership(spell=moved, target_conduit=target), "transfer")
        threads.start(lambda: cloud.add_conduit_to_cluster(joiner, "team"), "join")

    assert _missing([source, target, joiner], ["Moved"]) == []
    assert joiner.meld("Moved") is target.meld("Moved")


@pytest.mark.parametrize("round_", range(ROUNDS))
def test_a_block_beside_a_join_keeps_the_spell_with_its_owner(round_: int) -> None:
    """A member blocks while another joins: the joiner ends without it, and gets it when the block is off."""
    owner = _member("owner", "Kept", "Open")
    joiner = _member("joiner")
    cloud = _cluster(owner)
    kept = spell_id_of(owner, "Kept")

    with Threads() as threads:
        threads.start(lambda: owner.block_spells(spell_ids=[kept]), "block")
        threads.start(lambda: cloud.add_conduit_to_cluster(joiner, "team"), "join")

    assert _missing([joiner], ["Kept", "Open"]) == ["joiner:Kept"]
    owner.unblock_spells(spell_ids=[kept])
    assert _missing([joiner], ["Kept", "Open"]) == []


@pytest.mark.parametrize("round_", range(ROUNDS))
def test_melds_beside_joins_and_a_leave_see_only_what_is_shared(round_: int) -> None:
    """Members meld while another joins and one leaves: nothing fails but a meld of what is gone."""
    anchor, leaver = _member("anchor", "Anchored"), _member("leaver", "Leaving")
    joiner = _member("joiner", "Joining")
    cloud = _cluster(anchor, leaver)
    stop = threading.Event()

    def melds() -> None:
        """Meld what may come and go until told to stop."""
        while not stop.is_set():
            for name in ("Anchored", "Leaving", "Joining"):
                try:
                    anchor.meld(name)
                except KeyError:
                    pass

    with Threads() as threads:
        threads.start(melds, "melds")
        try:
            threads.start(lambda: cloud.add_conduit_to_cluster(joiner, "team"), "join").join(10)
            threads.start(lambda: cloud.remove_conduit_from_cluster(leaver, "team"), "leave").join(10)
        finally:
            stop.set()

    assert _missing([anchor], ["Anchored", "Joining", "Leaving"]) == ["anchor:Leaving"]
    assert _missing([leaver], ["Anchored", "Joining", "Leaving"]) == ["leaver:Anchored", "leaver:Joining"]
