"""
Component tests - a borrowed spell that waits for its check is checked against its own Book (#580).

A spell bound before its owner had a dependency is checked again at its first meld. That check read the Book of the
conduit that melds, so a borrower melding first rebuilt the one shared spell without the dependency: the borrower
failed, and the owner failed from then on as well.

Since #602 a borrower builds the spell only with a part it holds itself, and asking first without it breaks nothing.
"""
import threading
from typing import Dict, Iterator, List, Protocol

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import new_book, spell_id_of
from tests._threads_beside_changes_support import reset_aether


class Part:
    """What the owner gets after its spell is bound."""


class Press:
    """The owner's spell. It needs a `Part`."""

    def __init__(self, part: Part) -> None:
        """Keep the part, which is somebody else's to end."""
        self._cleaned = False
        self.part = part

    def cleanup(self) -> None:
        """Let go of the borrowed part. It can run twice."""
        if self._cleaned:
            return
        del self.part
        self._cleaned = True


class Gear(Protocol):
    """What `Saw` asks for."""

    def turn(self) -> str:
        """Say whose gear turns."""


class BorrowerGear:
    """A provider that only the borrower has."""

    def turn(self) -> str:
        """Say whose gear turns."""
        return "borrower"


class Saw:
    """The owner's spell that needs a `Gear` nobody but the borrower has, and a `Part`."""

    def __init__(self, gear: Gear, part: Part) -> None:
        """Keep both, which are somebody else's to end."""
        self._cleaned = False
        self.gear = gear
        self.part = part

    def cleanup(self) -> None:
        """Let go of both. It can run twice."""
        if self._cleaned:
            return
        del self.gear
        del self.part
        self._cleaned = True


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """One Aether for each test."""
    reset_aether()
    yield
    reset_aether()


def _roots(frame: str, parts_has_part: bool = True) -> Dict[str, Conduit]:
    """`parts`, `machines` and `borrower`; `machines` links `parts`, and `borrower` links `machines`."""
    books = {name: new_book(frame) for name in ("parts", "machines", "borrower")}
    if parts_has_part:
        books["parts"].bind(spell=Part, existence="unique", permissions="create")
    world = {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}
    world["machines"].link(world["parts"])
    world["borrower"].link(world["machines"])
    return world


def _borrow(world: Dict[str, Conduit], borrower: str, owner: str, name: str) -> None:
    """One plain borrow of a spell by its class name."""
    world[borrower].add_spell_to_contract(spell_id=spell_id_of(world[owner], name), conduit=world[owner])


def _lent_before_the_part(how: str, existence: str) -> Dict[str, Conduit]:
    """Bind `Press` while `machines` has no `Part`, lend it, then give `machines` a `Part` as `how` says."""
    world = _roots("first-meld", parts_has_part=how == "borrowed")
    world["machines"].bind(spell=Press, existence=existence, permissions="create")
    _borrow(world, "borrower", "machines", "Press")
    if how == "borrowed":
        _borrow(world, "machines", "parts", "Part")
    else:
        world["machines"].bind(spell=Part, existence="unique", permissions="create")
    return world


def _lend_the_part_too(world: Dict[str, Conduit], how: str) -> None:
    """Lend `Press`'s part to the borrower as well, from whoever holds it (#602)."""
    if how == "borrowed":
        world["borrower"].link(world["parts"])
        _borrow(world, "borrower", "parts", "Part")
    else:
        _borrow(world, "borrower", "machines", "Part")


def _meld_through(root: Conduit, door: str) -> object:
    """Meld `Press` through a lesser conduit or a spell space of `root`."""
    if door == "lesser conduit":
        return root.create_lesser_conduit().meld(spell=Press)
    with root.enter_spellspace() as space:
        return space.meld(spell=Press)


@pytest.mark.parametrize("first", ["borrower", "machines"], ids=["borrower first", "owner first"])
@pytest.mark.parametrize("existence", ["unique", "many", "unique_per_conduit"])
@pytest.mark.parametrize("how", ["borrowed", "late bound"])
def test_whoever_melds_first_both_get_the_owners_part(how: str, existence: str, first: str) -> None:
    """The one spell is checked against its owner's Book, so both can build it, in either order."""
    world = _lent_before_the_part(how, existence)
    if first == "borrower":
        # Asked first without the part, the borrower is refused, and the owner's spell stays whole.
        with pytest.raises(SpellbookValidationError, match="not visible"):
            world["borrower"].meld(spell=Press)
    _lend_the_part_too(world, how)
    second = "machines" if first == "borrower" else "borrower"

    one = world[first].meld(spell=Press)
    two = world[second].meld(spell=Press)

    assert type(one.part) is Part and type(two.part) is Part
    assert (one is two) is (existence == "unique")


@pytest.mark.parametrize("door", ["lesser conduit", "spell space"])
def test_a_borrowers_child_or_space_melding_first_breaks_nothing(door: str) -> None:
    """They meld through the borrower's Book, which is refused while it lacks the part and leaves the owner's spell."""
    world = _lent_before_the_part("borrowed", "unique")
    with pytest.raises(SpellbookValidationError, match="not visible"):
        _meld_through(world["borrower"], door)
    _lend_the_part_too(world, "borrowed")

    made = _meld_through(world["borrower"], door)

    assert world["machines"].meld(spell=Press) is made


def test_a_spell_its_owner_cannot_build_yet_says_so_to_both_and_is_not_broken() -> None:
    """A provider that only the borrower has is no provider for the owner's spell."""
    world = _roots("borrower-only-provider")
    world["borrower"].bind(spell=BorrowerGear, spellframe=Gear, existence="unique", permissions="create")
    world["machines"].bind(spell=Saw, existence="unique", permissions="create")
    _borrow(world, "borrower", "machines", "Saw")
    _borrow(world, "machines", "parts", "Part")
    _lend_the_part_too(world, "borrowed")

    for name in ("borrower", "machines", "borrower"):
        with pytest.raises(UnresolvedInputError, match="gear"):
            world[name].meld(spell=Saw)


def test_a_part_the_owner_never_gets_is_missing_for_both() -> None:
    """Nothing changes where the owner has nothing to check against."""
    world = _roots("never-a-part")
    world["machines"].bind(spell=Press, existence="unique", permissions="create")
    _borrow(world, "borrower", "machines", "Press")

    for name in ("borrower", "machines"):
        with pytest.raises(UnresolvedInputError, match="part"):
            world[name].meld(spell=Press)


def test_a_borrower_melds_while_the_owner_changes_its_book() -> None:
    """The check reads the owner's Book from the borrower's thread while the owner binds and borrows."""
    world = _roots("beside-changes", parts_has_part=True)
    machines, borrower, parts = world["machines"], world["borrower"], world["parts"]
    consumers: List[type] = []
    for index in range(40):

        def __init__(self: object, part: Part) -> None:
            """Keep the part."""
            self.part = part

        consumer = type("Consumer{0}".format(index), (), {"__module__": __name__, "__init__": __init__})
        consumers.append(consumer)
        machines.bind(spell=consumer, existence="many", permissions="create")
        _borrow(world, "borrower", "machines", consumer.__name__)
    spares = [type("Spare{0}".format(index), (), {"__module__": __name__}) for index in range(40)]
    others = []
    for index in range(40):
        others.append(type("Other{0}".format(index), (), {"__module__": __name__}))
        parts.bind(spell=others[index], existence="unique", permissions="create")
    _borrow(world, "machines", "parts", "Part")
    _lend_the_part_too(world, "borrowed")
    started = threading.Barrier(2)
    melded = threading.Event()
    failures: List[BaseException] = []

    def meld_all() -> None:
        """The borrower builds every borrowed spell, each for the first time."""
        started.wait(timeout=30)
        try:
            for consumer in consumers:
                assert type(borrower.meld(spell=consumer).part) is Part
        except BaseException as error:
            failures.append(error)
        finally:
            melded.set()

    def change_the_owner() -> None:
        """The owner binds and borrows until the melds are done."""
        started.wait(timeout=30)
        try:
            for spare, other in zip(spares, others):
                machines.bind(spell=spare, existence="unique", permissions="create")
                _borrow(world, "machines", "parts", other.__name__)
                if melded.is_set():
                    break
        except BaseException as error:
            failures.append(error)

    threads = [threading.Thread(target=meld_all), threading.Thread(target=change_the_owner)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=90)

    assert not [thread for thread in threads if thread.is_alive()]
    assert failures == []
