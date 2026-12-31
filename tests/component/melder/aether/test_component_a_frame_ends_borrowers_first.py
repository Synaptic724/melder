"""
Component: the order in which a frame ends its roots (wave 3 of #497; #403).

Until 0.2.8357, they ended in the order in which they were conjured. A lender was often the first, and what its borrowers
had built on its things was never closed.
"""
from typing import Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from tests._linked_roots_support import World, pull
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def link_in_a_row(world: World, order: List[int], ring: bool) -> Dict[int, Conduit]:
    """
    Make roots in which number n owns `Thing<n>`, and has a `User<n>` that takes the next root's thing.

    Args:
        world: The world to make them in.
        order: Their numbers, in the order of conjuring.
        ring: Whether the last one borrows from the first one. Otherwise, it only lends.

    Returns:
        Dict[int, Conduit]: The roots by their numbers. Each user is melded.
    """
    last = max(order)
    borrowers = [number for number in order if ring or number != last]
    roots: Dict[int, Conduit] = {}
    for number in order:
        spells = [{"spell": world.make(f"Thing{number}"), "existence": "unique", "permissions": "create"}]
        if number in borrowers:
            user = world.make(f"User{number}", takes=f"Thing{(number + 1) % len(order)}")
            spells.append({"spell": user, "existence": "unique"})
        roots[number] = world.root(f"root{number}", *spells)
    for number in borrowers:
        following = (number + 1) % len(order)
        pull(roots[number], roots[following], f"Thing{following}")
    for number in borrowers:
        roots[number].meld(f"User{number}")
    return roots


@pytest.mark.parametrize("order", [[0, 1], [1, 0], [0, 1, 2], [2, 1, 0], [1, 2, 0]])
def test_a_frame_that_ends_closes_each_consumer_before_what_it_uses(order: List[int]) -> None:
    """Whoever was conjured first, every object is closed once, and none after what it uses."""
    world = World("row-" + "-".join(map(str, order)))
    roots = link_in_a_row(world, order, ring=False)

    world.frame_ends(roots[0])

    users = [f"User{number}" for number in range(len(order) - 1)]
    things = [f"Thing{number}" for number in range(1, len(order))]
    assert sorted(world.closings.names()) == sorted(users + things)
    assert world.closings.after_what_it_used == []


@pytest.mark.parametrize("size", [2, 3])
def test_a_ring_that_ends_with_its_frame_closes_every_object_once(size: int) -> None:
    """One of them has to go after what it uses, and it's closed, too."""
    world = World(f"ring-{size}")
    roots = link_in_a_row(world, list(range(size)), ring=True)

    world.frame_ends(roots[0])

    assert sorted(world.closings.names()) == sorted(
        [f"User{number}" for number in range(size)] + [f"Thing{number}" for number in range(size)]
    )
    assert len(world.closings.after_what_it_used) == 1


def test_roots_without_links_end_in_the_order_of_conjuring() -> None:
    """As before."""
    world = World("no-links")
    roots = [world.lender(f"root{number}", f"Thing{number}") for number in range(4)]
    for number, root in enumerate(roots):
        root.meld(f"Thing{number}")

    world.frame_ends(roots[0])

    assert world.closings.names() == ["Thing0", "Thing1", "Thing2", "Thing3"]


def test_an_empty_link_changes_nothing_about_the_order() -> None:
    """Nobody borrows over it."""
    world = World("empty-link")
    roots = [world.lender(f"root{number}", f"Thing{number}") for number in range(2)]
    roots[1].link(roots[0])
    for number, root in enumerate(roots):
        root.meld(f"Thing{number}")

    world.frame_ends(roots[0])

    assert world.closings.names() == ["Thing0", "Thing1"]


def test_a_root_whose_links_cannot_be_read_doesnt_stop_the_end_of_the_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    """Another thread can be ending it at that moment. Everything is still closed."""
    world = World("unreadable")
    roots = link_in_a_row(world, [0, 1], ring=False)

    def fails(ward: ConduitWard) -> List[Conduit]:
        """Stand in for a ward that is going away."""
        raise AttributeError("no contracts any more")

    monkeypatch.setattr(ConduitWard, "_get_borrowing_conduits", fails, raising=False)
    world.frame_ends(roots[0])

    assert sorted(world.closings.names()) == ["Thing1", "User0"]
