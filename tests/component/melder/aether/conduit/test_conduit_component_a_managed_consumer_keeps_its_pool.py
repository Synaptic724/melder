"""
Component: a managed spell that takes something through a SpellContract keeps its pool (wave 3 of #497; #404).

Until 0.2.8357, the very pull that it needs took the pool away, and so did every later change of a contract. Nothing
makes another one, so the spell couldn't be leased any more: "has no pool to lease from".
"""
import threading
import time
from typing import Any, Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.managed_spell_exhausted_error import ManagedSpellExhaustedError
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether, wait_until


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


MODES: Dict[str, Dict[str, Any]] = {
    "elastic": {"managed_spell_mode": "elastic", "managed_spell_limit": 4},
    "limited": {"managed_spell_mode": "limited_quantity", "managed_spell_limit": 1},
    "queue": {"managed_spell_mode": "queue", "managed_spell_limit": 1, "managed_spell_timeout_seconds": 10},
}


def linked(world: World, mode: str) -> Dict[str, Conduit]:
    """
    Make a lender of `Store`, and a borrower that has bound its managed `Consumer` before the pull.

    Args:
        world: The world to make them in.
        mode: One of `MODES`.

    Returns:
        Dict[str, Conduit]: "lender" and "borrower".
    """
    lender = world.lender("lender", "Store")
    borrower = world.root(
        "borrower",
        {"spell": world.make("Consumer", takes="Store"), "existence": "managed_spell_quantity", **MODES[mode]},
    )
    pull(borrower, lender, "Store")
    return {"lender": lender, "borrower": borrower}


def lend_anew(roots: Dict[str, Conduit]) -> None:
    """
    End the link, and lend `Store` over a new one.

    Args:
        roots: What `linked` made.
    """
    roots["borrower"].sever_link(roots["lender"])
    pull(roots["borrower"], roots["lender"], "Store")


@pytest.mark.parametrize("mode", list(MODES))
def test_a_managed_consumer_that_was_bound_before_the_pull_can_be_leased(mode: str) -> None:
    """The pull that brings what it takes leaves the pool there."""
    world = World(f"before-the-pull-{mode}")
    roots = linked(world, mode)

    with roots["borrower"].managed_spell_meld("Consumer") as consumer:
        assert type(consumer.got).__name__ == "Store"


@pytest.mark.parametrize("mode", list(MODES))
def test_the_next_lease_after_a_new_link_gets_a_new_object(mode: str) -> None:
    """The idle object was built over the old link: it goes, unclosed, and its place is free again."""
    world = World(f"after-a-new-link-{mode}")
    roots = linked(world, mode)
    with roots["borrower"].managed_spell_meld("Consumer") as before:
        pass

    lend_anew(roots)

    with roots["borrower"].managed_spell_meld("Consumer") as after:
        assert after is not before
    roots["borrower"].cleanup()
    assert (world.closings.times(after), world.closings.times(before)) == (1, 0)


def test_an_object_that_is_out_during_the_change_comes_back_as_usual() -> None:
    """The pool doesn't know who has it (D43). Given back before the next pull, it goes with that pull."""
    world = World("out")
    roots = linked(world, "limited")
    lease = roots["borrower"].managed_spell_meld("Consumer")
    before = lease.__enter__()

    roots["borrower"].sever_link(roots["lender"])
    lease.__exit__(None, None, None)
    pull(roots["borrower"], roots["lender"], "Store")

    with roots["borrower"].managed_spell_meld("Consumer") as after:
        assert after is not before
        with pytest.raises(ManagedSpellExhaustedError):
            roots["borrower"].managed_spell_meld("Consumer").__enter__()


def test_a_queue_that_waits_for_a_place_gets_it_when_the_idle_objects_go() -> None:
    """
    A lease waits because the only place is taken, and then the pool lets go of what is idle.

    The object is made idle without waking the lease, so only the letting go can wake it. Without that, the lease would
    sleep until its time is up, which is 10 seconds here.
    """
    world = World("queue-waits")
    roots = linked(world, "queue")
    borrower = roots["borrower"]
    pool = borrower._creations._managed_quantities[spell_id_of(borrower, "Consumer")]
    before = borrower.managed_spell_meld("Consumer").__enter__()
    got: List[object] = []

    def lease() -> None:
        """Wait for a place, and keep what comes."""
        got.append(pool.reserve())

    with Threads() as threads:
        threads.start(lease, "waiting")
        wait_until(lambda: len(pool._condition._waiters) == 1, "the lease waits")
        pool._idle.append(before)
        began = time.monotonic()
        pool.let_go_of_idle()

    assert time.monotonic() - began < 5, "the lease was woken"
    assert got == [None], "a free place to build into, and not the object that was let go of"
    assert (pool.count, pool.idle_count) == (1, 0)


def test_the_children_of_an_idle_object_that_goes_are_closed_with_the_pool() -> None:
    """They were built for the pool's object, so nobody but the pool can close them."""
    world = World("children")
    lender = world.lender("lender", "Store")
    borrower = world.root("borrower")
    pull(borrower, lender, "Store")
    borrower.bind(spell=world.make("Consumer", takes="Store"), existence="managed_spell_quantity", **MODES["elastic"])
    with borrower.managed_spell_meld("Consumer"):
        pass
    pool = borrower._creations._managed_quantities[spell_id_of(borrower, "Consumer")]
    closed: List[str] = []

    class Child:
        """Something that was built for a managed object."""

        def close(self) -> None:
            """Write down that it's closed."""
            closed.append("child")

    pool.adopt(pool._idle[0], [(Child(), ["close"])])

    pool.let_go_of_idle()
    assert (closed, pool.describe()["children_recorded"], pool.count) == ([], 1, 0)
    borrower.cleanup()

    assert closed == ["child"]


def test_a_pool_that_is_torn_down_lets_go_of_nothing() -> None:
    """A change on another thread can still reach a pool that has just ended."""
    world = World("torn-down")
    roots = linked(world, "elastic")
    with roots["borrower"].managed_spell_meld("Consumer") as consumer:
        pass
    pool = roots["borrower"]._creations._managed_quantities[spell_id_of(roots["borrower"], "Consumer")]
    roots["borrower"].cleanup()

    pool.let_go_of_idle()

    assert world.closings.times(consumer) == 1


def test_leases_and_changes_at_the_same_time_never_miss_the_pool() -> None:
    """Every lease gets an object while the link ends and comes back, or an error that says what is missing."""
    world = World("side-by-side")
    roots = linked(world, "elastic")
    borrower = roots["borrower"]
    pool = borrower._creations._managed_quantities[spell_id_of(borrower, "Consumer")]
    done = threading.Event()

    def let_go() -> None:
        """Let go again and again."""
        for _ in range(300):
            borrower._creations.let_go_of_spell_creations(pool.spell_id)
        done.set()

    def lease() -> None:
        """Lease until the other side is done."""
        while not done.is_set():
            with borrower.managed_spell_meld("Consumer") as consumer:
                assert consumer.got is not None

    with Threads() as threads:
        threads.start(let_go, "let go")
        threads.start(lease, "one")
        threads.start(lease, "two")

    assert borrower._creations._managed_quantities[pool.spell_id] is pool
    assert pool.count == pool.idle_count, "nothing is out any more, and every place is counted"
