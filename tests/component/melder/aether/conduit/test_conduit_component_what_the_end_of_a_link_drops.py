"""
Component: what a borrower loses when it ends, or when a link of it ends (wave 3 of #497; #403, #405).

Until 0.2.8357, a root that ended let go of everything that takes something through a SpellContract before its store
could close it, so nobody ever closed those objects. And the end of one link dropped the consumers of every lender.

Since GitHub #604 a link's end lets go of nothing: the borrower keeps what it built, and closes it at its own end.
"""
from typing import Callable, Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.logger.safe_logger import SafeLogger
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def one_lender(world: World, existence: str = "unique") -> Dict[str, Conduit]:
    """
    Make a root that owns `Store`, and one that borrows it for its `Consumer`.

    Args:
        world: The world to make them in.
        existence: How long a `Consumer` lives.

    Returns:
        Dict[str, Conduit]: "lender" and "borrower", linked, with `Store` lent.
    """
    lender = world.lender("lender", "Store")
    borrower = world.root("borrower", {"spell": world.make("Consumer", takes="Store"), "existence": existence})
    pull(borrower, lender, "Store")
    return {"lender": lender, "borrower": borrower}


def two_lenders(world: World) -> Dict[str, Conduit]:
    """
    Make a root that borrows `Store` from one lender and `Clock` from another, with a consumer for each.

    Args:
        world: The world to make them in.

    Returns:
        Dict[str, Conduit]: "stores", "clocks" and "borrower".
    """
    stores, clocks = world.lender("stores", "Store"), world.lender("clocks", "Clock")
    borrower = world.root(
        "borrower",
        {"spell": world.make("Shop", takes="Store"), "existence": "unique"},
        {"spell": world.make("Alarm", takes="Clock"), "existence": "unique"},
    )
    pull(borrower, stores, "Store")
    pull(borrower, clocks, "Clock")
    return {"stores": stores, "clocks": clocks, "borrower": borrower}


# --- #403: the end of the borrower


@pytest.mark.parametrize("existence", ["unique", "many", "unique_per_conduit"])
def test_a_borrower_that_ends_closes_what_it_built_on_borrowed_things(existence: str) -> None:
    """The consumer is closed once, while what it had borrowed is still open."""
    world = World(f"ends-{existence}")
    roots = one_lender(world, existence)
    consumer = roots["borrower"].meld("Consumer")

    roots["borrower"].cleanup()

    assert world.closings.times(consumer) == 1
    assert world.closings.after_what_it_used == []
    assert world.closings.times(consumer.got) == 0, "the lender's own object belongs to the lender"


def test_a_borrower_that_ends_closes_its_managed_objects() -> None:
    """The idle object of a managed consumer is closed with its pool."""
    world = World("ends-managed")
    lender = world.lender("lender", "Store")
    borrower = world.root("borrower")
    pull(borrower, lender, "Store")
    borrower.bind(
        spell=world.make("Consumer", takes="Store"), existence="managed_spell_quantity", managed_spell_mode="elastic",
        managed_spell_limit=2,
    )
    with borrower.managed_spell_meld("Consumer") as consumer:
        pass

    borrower.cleanup()

    assert world.closings.times(consumer) == 1


def test_two_roots_that_borrow_from_each_other_each_close_their_own_consumer() -> None:
    """The end of the first closes its own consumer; the second one keeps its own until it ends (#604)."""
    world = World("each-other")
    left = world.root(
        "left",
        {"spell": world.make("Left"), "existence": "unique", "permissions": "create"},
        {"spell": world.make("NeedsRight", takes="Right"), "existence": "unique"},
    )
    right = world.root(
        "right",
        {"spell": world.make("Right"), "existence": "unique", "permissions": "create"},
        {"spell": world.make("NeedsLeft", takes="Left"), "existence": "unique"},
    )
    pull(left, right, "Right")
    pull(right, left, "Left")
    of_left, of_right = left.meld("NeedsRight"), right.meld("NeedsLeft")

    left.cleanup()

    assert world.closings.times(of_left) == 1
    assert world.closings.times(of_right) == 0
    right.cleanup()
    assert world.closings.times(of_right) == 1


def test_a_lender_that_ends_beside_its_borrower_takes_nothing_out_of_its_store(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The borrower has begun to end, and before it reaches its links, its lender ends completely on another thread.

    The lender ends the link then, and not the borrower. The consumer has to be closed all the same.
    """
    world = World("same-moment")
    roots = one_lender(world)
    consumer = roots["borrower"].meld("Consumer")
    borrower_ward = roots["borrower"]._conduit_ward
    sever_all: Callable[[ConduitWard], object] = ConduitWard._sever_all_linked_conduits

    def lender_first(ward: ConduitWard) -> object:
        """Let the lender end before the borrower gets to its own links."""
        if ward is borrower_ward:
            with Threads() as threads:
                threads.start(roots["lender"].cleanup, "lender")
        return sever_all(ward)

    monkeypatch.setattr(ConduitWard, "_sever_all_linked_conduits", lender_first)
    roots["borrower"].cleanup()

    assert world.closings.names().count("Store") == 1, "the lender has ended first"
    assert world.closings.times(consumer) == 1


def test_a_lender_that_ends_while_its_borrower_goes_on_leaves_the_consumer_to_the_borrower() -> None:
    """The consumer stays, handed out, and the borrower closes it at its own end (#604)."""
    world = World("lender-first")
    roots = one_lender(world)
    consumer = roots["borrower"].meld("Consumer")

    roots["lender"].cleanup()
    assert roots["borrower"].meld("Consumer") is consumer
    assert world.closings.times(consumer) == 0
    roots["borrower"].cleanup()

    assert world.closings.times(consumer) == 1


# --- #405: the end of one link


def sever_from_the_borrower(roots: Dict[str, Conduit]) -> None:
    """End the link to the lender of `Store`, from the borrower's side."""
    roots["borrower"].sever_link(roots["stores"])


def sever_from_the_lender(roots: Dict[str, Conduit]) -> None:
    """End the same link from the lender's side."""
    roots["stores"].sever_link(roots["borrower"])


def end_the_lender(roots: Dict[str, Conduit]) -> None:
    """End the lender of `Store`, and its link with it."""
    roots["stores"].cleanup()


def take_back_everything(roots: Dict[str, Conduit]) -> None:
    """Take everything back that is borrowed from the lender of `Store`, and leave the link."""
    roots["borrower"]._conduit_ward._remove_all_spells_from_contract(conduit=roots["stores"])


@pytest.mark.parametrize(
    "end", [sever_from_the_borrower, sever_from_the_lender, end_the_lender, take_back_everything],
)
def test_the_end_of_one_link_leaves_the_consumers_of_another_lender_alone(
        end: Callable[[Dict[str, Conduit]], None],
) -> None:
    """The consumer of the other lender stays the same object, and is closed when the borrower ends."""
    world = World(f"other-lender-{end.__name__}")
    roots = two_lenders(world)
    shop, alarm = roots["borrower"].meld("Shop"), roots["borrower"].meld("Alarm")

    end(roots)

    assert roots["borrower"].meld("Alarm") is alarm
    assert roots["borrower"].meld("Shop") is shop, "what was built on what went is kept (#604)"
    roots["borrower"].cleanup()
    assert world.closings.times(alarm) == 1
    assert world.closings.times(shop) == 1


def test_the_consumer_of_a_severed_link_is_built_anew_over_the_next_link() -> None:
    """What was built on the severed link isn't served any more, and isn't closed by the sever."""
    world = World("next-link")
    roots = two_lenders(world)
    before = roots["borrower"].meld("Shop")

    roots["borrower"].sever_link(roots["stores"])
    assert world.closings.objects == []
    pull(roots["borrower"], roots["stores"], "Store")

    after = roots["borrower"].meld("Shop")
    assert after is not before
    roots["borrower"].cleanup()
    assert (world.closings.times(after), world.closings.times(before)) == (1, 0)


def test_taking_back_a_parked_version_leaves_the_consumers_of_another_lender_alone() -> None:
    """The version isn't active any more, so its address has to come from the version itself."""
    world = World("parked")
    roots = two_lenders(world)
    first = spell_id_of(roots["stores"], "Store")
    alarm = roots["borrower"].meld("Alarm")
    index = roots["stores"].get_spell_by_spell_id(first).spell_index
    second = roots["stores"].bind_inactive(
        spell=world.make("Store", version=2), spell_index=index, existence="unique", permissions="create",
    )
    roots["stores"].notch_spell(spell_index=index, spell_id=second)

    with roots["borrower"].transaction("link", conduits=[roots["borrower"], roots["stores"]]):
        roots["borrower"].remove_spell_from_contract(spell_id=first, conduit=roots["stores"])

    assert roots["borrower"].meld("Alarm") is alarm
    roots["borrower"].cleanup()
    assert world.closings.times(alarm) == 1


def test_a_book_names_the_addresses_of_the_active_and_the_parked_copies_of_one_lender() -> None:
    """Only what comes from the lender that was asked for, and nothing when nothing is borrowed from it."""
    world = World("addresses")
    roots = two_lenders(world)
    book: Spellbook = roots["borrower"]._spellbook
    of_stores = book._keys_borrowed_from(roots["stores"].id)
    index = roots["stores"].get_spell_by_spell_id(spell_id_of(roots["stores"], "Store")).spell_index
    second = roots["stores"].bind_inactive(
        spell=world.make("Store", version=2), spell_index=index, existence="unique", permissions="create",
    )
    roots["stores"].notch_spell(spell_index=index, spell_id=second)

    assert [name for name, _ in of_stores] == ["store"]
    assert book._keys_borrowed_from(roots["stores"].id) == of_stores, "the copy is parked now"
    assert [name for name, _ in book._keys_borrowed_from(roots["clocks"].id)] == ["clock"]
    assert book._keys_borrowed_from("nobody") == set()


def test_a_failure_while_consumers_are_marked_is_logged_and_the_link_still_ends(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The contract has changed by then, so the sever has to go through."""
    world = World("failure")
    roots = one_lender(world)
    roots["borrower"].meld("Consumer")
    logged: List[str] = []

    def fails(store: object, **asked: object) -> None:
        """Stand in for states that can't mark."""
        raise RuntimeError("no marking")

    states = roots["borrower"]._spellbook._spell_system_states
    monkeypatch.setattr(type(states), "mark_contract_dependents_dirty", fails)
    monkeypatch.setattr(SafeLogger, "error", lambda logger, message, *place, **details: logged.append(message))

    assert roots["borrower"].sever_link(roots["lender"])
    assert roots["borrower"]._conduit_ward._find_contract(roots["lender"]) is None
    assert [message for message in logged if "no marking" in message]
