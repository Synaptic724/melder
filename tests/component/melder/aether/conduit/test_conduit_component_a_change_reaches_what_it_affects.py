"""
Component tests: a change reaches everything that it affects, however far above, without a check being asked for.

The validate_resolution bundle (GitHub #531 and #533): a bind, a cleanup, a transfer or a borrow changes what a consumer
would be built with, and every consumer of it, and what is built on those, is judged again at its next meld. Each test
pins one ticket's symptom, seen on 0.2.8393, as a strict xfail until the repair lands:

    - #385: a provider that arrives reaches only the class that waits for it or collects it, not what is built on that.
    - #386: cleaning up one of two providers leaves the class refused over both refused for good.
    - #210: a transfer brings a provider into a Spellbook, and the classes there that wait for it aren't told.
    - #541: a borrower gets what a borrowed class lacked, and what stands on that class stays refused.

Each test first shows that its world can give the answer asserted: the class that takes the arrival directly, or a late
twin with the same annotation, is built with it. Preconditions raise RuntimeError, so a strict xfail
(raises=AssertionError) never hides a world that was not set up as the test says. Every DI class keeps only names, plain
values, so none needs a cleanup.
"""

from collections.abc import Iterator
from typing import List, Protocol, Union

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """The frame the greeters are bound under."""


class English:
    """The greeter bound before conjure."""


class Spanish:
    """The greeter bound after conjure."""


class Choir:
    """Collects every Greeter."""

    def __init__(self, greeters: list[Greeter]) -> None:
        """
        Keep the class names of the greeters it was built with.

        Args:
            greeters: Every provider bound under Greeter.
        """
        self.got = sorted(type(greeter).__name__ for greeter in greeters)


class Stage:
    """Stands on Choir, one class above the collection."""

    def __init__(self, choir: Choir) -> None:
        """
        Keep what its choir was built with.

        Args:
            choir: The collecting class.
        """
        self.got = list(choir.got)


class High:
    """The input that arrives after conjure."""


class Mine:
    """Waits for High."""

    def __init__(self, high: High) -> None:
        """
        Keep the input's class name.

        Args:
            high: The provider of High.
        """
        self.got = type(high).__name__


class Over:
    """Stands on Mine."""

    def __init__(self, mine: Mine) -> None:
        """
        Keep what Mine was built with.

        Args:
            mine: The waiting class.
        """
        self.got = mine.got


class Summit:
    """Stands two classes above the waiting one."""

    def __init__(self, over: Over) -> None:
        """
        Keep what Over was built with.

        Args:
            over: The class below.
        """
        self.got = over.got


class Gear(Protocol):
    """The frame the two gears are bound under."""


class SteelGear:
    """The gear that stays."""


class BrassGear:
    """The second gear, cleaned up again."""


class Wheel:
    """Takes one Gear, and is refused while there are two."""

    def __init__(self, gear: Gear) -> None:
        """
        Keep the gear's class name.

        Args:
            gear: The provider of Gear.
        """
        self.got = type(gear).__name__


class TwinWheel:
    """The late twin of Wheel: the same annotation, bound after the cleanup."""

    def __init__(self, gear: Gear) -> None:
        """
        Keep the gear's class name.

        Args:
            gear: The provider of Gear.
        """
        self.got = type(gear).__name__


class Car:
    """Stands on Wheel."""

    def __init__(self, wheel: Wheel) -> None:
        """
        Keep what Wheel was built with.

        Args:
            wheel: The class below.
        """
        self.got = wheel.got


class Rail(Protocol):
    """The frame the rail is bound under."""


class SteelRail:
    """The provider that a transfer brings."""


class Cart:
    """Waits for a Rail."""

    def __init__(self, rail: Rail) -> None:
        """
        Keep the rail's class name.

        Args:
            rail: The provider of Rail.
        """
        self.got = type(rail).__name__


class TwinCart:
    """The late twin of Cart, bound after the transfer."""

    def __init__(self, rail: Rail) -> None:
        """
        Keep the rail's class name.

        Args:
            rail: The provider of Rail.
        """
        self.got = type(rail).__name__


class Depot:
    """Stands on Cart."""

    def __init__(self, cart: Cart) -> None:
        """
        Keep what Cart was built with.

        Args:
            cart: The waiting class.
        """
        self.got = cart.got


class Rack:
    """Collects every Rail."""

    def __init__(self, rails: list[Rail]) -> None:
        """
        Keep the class names of the rails it was built with.

        Args:
            rails: Every provider bound under Rail.
        """
        self.got = [type(rail).__name__ for rail in rails]


class Part:
    """What the borrowed Mid lacks until it is lent too."""


class Mid:
    """The borrowed class that takes Part."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part's class name.

        Args:
            part: The provider of Part.
        """
        self.got = type(part).__name__


class App:
    """The borrower's own class on the borrowed Mid."""

    def __init__(self, mid: Mid) -> None:
        """
        Keep what Mid was built with.

        Args:
            mid: The borrowed class.
        """
        self.got = mid.got


class TwinApp:
    """The late twin of App, bound after Part is lent."""

    def __init__(self, mid: Mid) -> None:
        """
        Keep what Mid was built with.

        Args:
            mid: The borrowed class.
        """
        self.got = mid.got


def _reset_aether() -> None:
    """Install a fresh Aether singleton for Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether and reset it again afterwards."""
    _reset_aether()
    yield
    _reset_aether()


def _book(frame: str, *, first: bool = True) -> Spellbook:
    """
    Return a Book on `frame`, not conjured.

    Args:
        frame: The frame name; each test uses its own.
        first: True for the frame's first Book, which settles the frame dynamic with creation caching off.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame)
    if first:
        book.configure_aether_frame(system_state="dynamic", system_caching_enabled=False,
                                    disposal=None, disposal_method_names=None)
    return book


def _melded(root: Conduit, consumer: type) -> Union[str, List[str]]:
    """
    Meld a consumer and say what it was built with.

    Args:
        root: The conduit to meld on.
        consumer: A class whose instances keep `got`.

    Returns:
        Union[str, List[str]]: The instance's `got`, or "raises <Type>" for a RuntimeError or TypeError.
    """
    try:
        return root.meld(consumer).got
    except (RuntimeError, TypeError) as error:
        return f"raises {type(error).__name__}"


def _given(observed: object, expected: object, what: str) -> None:
    """
    Check a precondition of the world under test.

    Args:
        observed: What the world gave.
        expected: What it must give for the test to say anything.
        what: The precondition, for the message.

    Raises:
        RuntimeError: When `observed` is not `expected` - never AssertionError, so a strict xfail cannot absorb it.
    """
    if observed != expected:
        raise RuntimeError(f"precondition failed - {what}: expected {expected!r}, got {observed!r}")


def _bind_refused(root: Conduit, consumer: type) -> None:
    """
    Late-bind a consumer that is refused: a late bind of a broken class raises and leaves it bound.

    Args:
        root: The conduit that binds.
        consumer: The class to bind.
    """
    try:
        root.bind(spell=consumer, existence=Existence.many, permissions="create")
    except SpellbookValidationError:
        return


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #385: the arrival marks Choir, not Stage above it, so Stage keeps its old plan")
def test_385_a_class_above_a_collection_gets_the_provider_bound_after_it() -> None:
    """A greeter bound after conjure reaches Stage, above the collecting Choir, as it reaches Choir."""
    book = _book("change-385-list")
    book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many)
    book.bind(spell=Choir, existence=Existence.many)
    book.bind(spell=Stage, existence=Existence.many)
    root = book.conjure(name="change-385-list")
    _given(_melded(root, Stage), ["English"], "Stage before the second greeter")
    root.bind(spell=Spanish, spellframe=Greeter, binding_name="spanish", existence=Existence.many,
              permissions="create")
    _given(_melded(root, Choir), ["English", "Spanish"], "Choir takes both greeters")

    assert _melded(root, Stage) == ["English", "Spanish"], "Stage keeps the plan it compiled with one greeter"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #385: the arrival marks Mine, not Over and Summit above it")
def test_385_classes_above_a_waiting_class_are_built_once_its_input_arrives() -> None:
    """Summit, two classes above Mine that waits for High, is built once High is bound."""
    book = _book("change-385-wait")
    book.bind(spell=Mine, existence=Existence.many)
    book.bind(spell=Over, existence=Existence.many)
    book.bind(spell=Summit, existence=Existence.many)
    root = book.conjure(name="change-385-wait")
    _given(str(_melded(root, Summit)).startswith("raises"), True, "Summit before High is bound")
    root.bind(spell=High, existence=Existence.many, permissions="create")
    _given(_melded(root, Mine), "High", "Mine takes High once it is bound")

    assert _melded(root, Summit) == "High", "Summit keeps the plan it compiled without High"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #386: the cleanup announces nothing, so the refused class is never judged again")
def test_386_a_class_refused_over_two_providers_works_once_one_is_cleaned_up() -> None:
    """Wheel, refused while two gears fit, is built with the gear that stays, and so is Car on it."""
    book = _book("change-386")
    book.bind(spell=SteelGear, spellframe=Gear, binding_name="steel", existence=Existence.many)
    brass = book.bind(spell=BrassGear, spellframe=Gear, binding_name="brass", existence=Existence.many)
    root = book.conjure(name="change-386")
    _bind_refused(root, Wheel)
    _bind_refused(root, Car)
    _given(str(_melded(root, Wheel)).startswith("raises"), True, "Wheel while two gears fit")
    root.cleanup_spell(spell_id=brass)
    root.bind(spell=TwinWheel, existence=Existence.many, permissions="create")
    _given(_melded(root, TwinWheel), "SteelGear", "a late twin of Wheel takes the gear that stays")

    built = (_melded(root, Wheel), _melded(root, Car))
    assert built == ("SteelGear", "SteelGear"), "the refusal outlives the provider that caused it"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #210: a transfer tells no class of the target Book that a provider arrived")
def test_210_classes_waiting_in_the_target_are_built_with_what_a_transfer_brings() -> None:
    """Cart and Rack wait in the target Book; a transfer brings a Rail, and they, and Depot above, get it."""
    lender = _book("change-210")
    rail = lender.bind(spell=SteelRail, spellframe=Rail, binding_name="steel", existence=Existence.many)
    target = _book("change-210", first=False)
    target.bind(spell=Cart, existence=Existence.many)
    target.bind(spell=Depot, existence=Existence.many)
    target.bind(spell=Rack, existence=Existence.many)
    lender_root = lender.conjure(name="change-210-lender")
    root = target.conjure(name="change-210-target")
    _given(str(_melded(root, Cart)).startswith("raises"), True, "Cart before the transfer")
    _given(_melded(root, Rack), [], "Rack before the transfer")
    lender_root.transfer_spell_ownership(spell=rail, target_conduit=root)
    root.bind(spell=TwinCart, existence=Existence.many, permissions="create")
    _given(_melded(root, TwinCart), "SteelRail", "a late twin of Cart takes the transferred rail")

    built = (_melded(root, Cart), _melded(root, Depot), _melded(root, Rack))
    assert built == ("SteelRail", "SteelRail", ["SteelRail"]), "the transfer's arrival reaches no waiting class"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #541: the borrowed Part marks nothing that stands on the borrowed Mid")
def test_541_a_borrower_class_works_once_what_the_borrowed_class_lacked_is_lent() -> None:
    """App, on a borrowed Mid without Part, is built once Part is lent too."""
    lender = _book("change-541")
    part = lender.bind(spell=Part, existence=Existence.many)
    mid = lender.bind(spell=Mid, existence=Existence.many)
    borrower = _book("change-541", first=False)
    lender_root = lender.conjure(name="change-541-lender")
    root = borrower.conjure(name="change-541-borrower")
    root.link(lender_root)
    root.add_spell_to_contract(spell_id=mid, conduit=lender_root)
    _bind_refused(root, App)
    _given(str(_melded(root, App)).startswith("raises"), True, "App before Part is lent")
    root.add_spell_to_contract(spell_id=part, conduit=lender_root)
    root.bind(spell=TwinApp, existence=Existence.many, permissions="create")
    _given(_melded(root, TwinApp), "Part", "a late twin of App takes the borrowed Mid with its Part")

    assert _melded(root, App) == "Part", "App stays refused although its borrowed Mid can be built now"
