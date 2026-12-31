"""
Component tests: what a conduit already made stays usable after a loan ends (GitHub #604).

A loan that ends takes the means to make new objects, not the ones already made. A conduit's `Car` that was built with a
borrowed `Gear` is still handed out after the loan of `Gear` ends, and something new that takes the `Car` is built with
it. A new object that needs the `Gear` is refused. The `Car` is closed when its conduit ends.
"""
from collections.abc import Iterator
from typing import Any, Callable, Dict

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


class Built:
    """
    A lender with a `Gear`, and a borrower whose own `Car` takes it, plus a `Garage` that takes the `Car`.

    Contract:
        - With `by_contract` the `Car` takes the `Gear` through a `SpellContract`, else by its type.
        - `Truck` takes the `Gear` the same way and is never built before the loan ends.
    """

    def __init__(self, frame: str, *, by_contract: bool) -> None:
        """
        Make the two roots and bind the borrower's classes.

        Args:
            frame: The world's frame name.
            by_contract: Whether `Car` and `Truck` take the `Gear` through a `SpellContract`.
        """
        self.world: World = World(frame)
        self.gear: type = self.world.make("Gear")
        takes = "Gear" if by_contract else None
        self.car: type = self._taking("Car", takes)
        self.truck: type = self._taking("Truck", takes)
        car = self.car

        def __init__(made: Any, car: car) -> None:
            """Take the car by its type."""
            made.car = car

        self.garage: type = type("Garage", (), {"__module__": __name__, "__qualname__": "Garage", "frame": frame,
                                                "__init__": __init__})
        self.owner: Conduit = self.world.root("owner", {"spell": self.gear, "existence": "unique",
                                                        "permissions": "create"})
        self.borrower: Conduit = self.world.root(
            "borrower",
            {"spell": self.car, "existence": "unique", "permissions": "create"},
            {"spell": self.truck, "existence": "unique", "permissions": "create"},
            {"spell": self.garage, "existence": "unique", "permissions": "create"},
        )

    def _taking(self, name: str, takes: str) -> type:
        """
        Make a class that takes the `Gear`, through a `SpellContract` when `takes` names it, else by its type.

        Args:
            name: The class's name.
            takes: The name it takes through a `SpellContract`, or None to take it by type.

        Returns:
            type: The class.
        """
        if takes is not None:
            return self.world.make(name, takes=takes)
        gear = self.gear

        def __init__(made: Any, gear: gear) -> None:
            """Take the part by its type."""
            made.got = gear

        closings = self.world.closings

        def close(made: Any) -> None:
            """Write down that this object is closed."""
            closings.objects.append(made)

        return type(name, (), {"__module__": __name__, "__qualname__": name, "frame": self.world.frame,
                               "__init__": __init__, "close": close})


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def join_all(built: Built) -> None:
    """Put both roots in a cluster that shares everything."""
    cloud = built.borrower.get_conduit_cloud()
    cloud.create_cluster("kit", share_everything=True)
    for member in (built.owner, built.borrower):
        cloud.add_conduit_to_cluster(member, "kit")


def by_hand(built: Built) -> None:
    """Borrow the `Gear` by hand."""
    pull(built.borrower, built.owner, "Gear")


def by_borrow_all(built: Built) -> None:
    """Borrow all of the owner's versions."""
    built.borrower.link(built.owner)
    built.borrower.borrow_all_spell_ids(conduit=built.owner)


def by_cluster_share(built: Built) -> None:
    """Get the `Gear` as a plain cluster's share."""
    built.borrower.link(built.owner)
    cloud = built.borrower.get_conduit_cloud()
    cloud.create_cluster("kit")
    for member in (built.owner, built.borrower):
        cloud.add_conduit_to_cluster(member, "kit")
    spell = built.owner.get_spell_by_spell_id(spell_id_of(built.owner, "Gear"))
    cloud.get_cluster("kit").add_and_share_spell(built.owner, spell)


def give_back(built: Built) -> None:
    """Give the hand loan of `Gear` back."""
    with built.borrower.transaction("link", conduits=[built.borrower, built.owner]):
        built.borrower.remove_spell_from_contract(spell_id=spell_id_of(built.owner, "Gear"), conduit=built.owner)


def release(built: Built) -> None:
    """Release the root of the hand loan of `Gear`."""
    with built.borrower.transaction("link", conduits=[built.borrower, built.owner]):
        built.borrower.remove_root_from_contracts(root_spell_id=spell_id_of(built.owner, "Gear"))


def sever(built: Built) -> None:
    """Sever the link."""
    built.borrower.sever_link(built.owner)


def stop(built: Built) -> None:
    """Stop borrowing all."""
    built.borrower.stop_borrowing_all(conduit=built.owner)


def leave(built: Built) -> None:
    """Leave the cluster."""
    built.borrower.get_conduit_cloud().remove_conduit_from_cluster(built.borrower, "kit")


def delete(built: Built) -> None:
    """Delete the cluster."""
    built.borrower.get_conduit_cloud().delete_cluster("kit")


Step = Callable[[Built], None]

ENDINGS: Dict[str, tuple] = {
    "shared everything, left": (False, join_all, leave),
    "shared everything, deleted": (False, join_all, delete),
    "contract, given back": (True, by_hand, give_back),
    "contract, released": (True, by_hand, release),
    "contract, link severed": (True, by_hand, sever),
    "contract, borrow all stopped": (True, by_borrow_all, stop),
    "contract, cluster left": (True, by_cluster_share, leave),
    "contract, cluster deleted": (True, by_cluster_share, delete),
}


def a_car_whose_loan_ended(ending: str) -> tuple:
    """
    Borrow the `Gear`, build the borrower's car and end the loan.

    Args:
        ending: A key of `ENDINGS`.

    Returns:
        tuple: The `Built` world and the car built before the loan ended.
    """
    by_contract, borrow, end = ENDINGS[ending]
    built = Built(f"kept-{ending}".replace(" ", "-").replace(",", ""), by_contract=by_contract)
    borrow(built)
    car = built.borrower.meld(built.car)
    end(built)
    return built, car


@pytest.mark.parametrize("ending", sorted(ENDINGS))
def test_the_object_made_before_the_loan_ended_is_still_handed_out(ending: str) -> None:
    """The stored car is handed out again, and a garage made after the loan ended takes it."""
    built, car = a_car_whose_loan_ended(ending)

    assert built.borrower.meld(built.car) is car
    assert built.borrower.meld(built.garage).car is car


@pytest.mark.parametrize("ending", sorted(ENDINGS))
def test_nothing_new_is_made_from_the_loan_that_ended(ending: str) -> None:
    """A truck that needs the gear, never built before, is refused."""
    built, _ = a_car_whose_loan_ended(ending)

    with pytest.raises((SpellbookValidationError, UnresolvedInputError)):
        built.borrower.meld(built.truck)


@pytest.mark.parametrize("ending", ["shared everything, left", "contract, given back"])
def test_the_kept_object_is_closed_once_when_its_conduit_ends(ending: str) -> None:
    """The car that outlived its loan is closed by its conduit's end."""
    built, car = a_car_whose_loan_ended(ending)

    built.borrower.cleanup()

    assert built.world.closings.times(car) == 1


def test_a_new_loan_builds_the_consumer_again_with_what_is_new() -> None:
    """A `SpellContract` consumer is built anew once the `Gear` is lent again."""
    built, car = a_car_whose_loan_ended("contract, given back")

    by_hand(built)

    again = built.borrower.meld(built.car)
    assert again is not car
    assert again.got is built.owner.meld(built.gear)
