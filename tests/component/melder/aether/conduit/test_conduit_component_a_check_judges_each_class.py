"""
Component tests: a check judges each class by itself and writes down what it finds.

The validate_resolution bundle (GitHub #531 and #533). Today a check that fails writes its verdict for every class it
looked at, keeps one list of reasons for each conduit, and leaves older verdicts standing. Each test pins one ticket's
symptom, seen on 0.2.8393, as a strict xfail until the repair lands:

    - #522: a healthy class is refused together with a faulty one, and a refused class names its reason only once.
    - #528: a late-bound faulty class passes `validate_resolution()` without a raise and without its incident.
    - #544: a class refused once stays refused after its fault is repaired and the check passes.

The faulty class is a unique that needs a unique_per_conduit, which only the full check finds. Preconditions raise
RuntimeError, so a strict xfail (raises=AssertionError) never hides a world that was not set up as the test says.
"""

import re
from collections.abc import Iterator
from typing import List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Seed:
    """Bound before conjure, so the root has a class at all."""


class Narrow:
    """A unique_per_conduit part, which a unique may not hold."""


class Wide:
    """A unique that takes Narrow, so the full check refuses it."""

    def __init__(self, narrow: Narrow) -> None:
        """
        Keep the part's class name.

        Args:
            narrow: The part.
        """
        self.got = type(narrow).__name__


class Shelf:
    """A healthy class beside the faulty one."""


class Both:
    """Takes the faulty Wide and the healthy Shelf."""

    def __init__(self, wide: Wide, shelf: Shelf) -> None:
        """
        Keep what both were.

        Args:
            wide: The faulty class.
            shelf: The healthy one.
        """
        self.got = [wide.got, type(shelf).__name__]


class Top:
    """Takes Wide, one class above it."""

    def __init__(self, wide: Wide) -> None:
        """
        Keep what Wide was built with.

        Args:
            wide: The class below.
        """
        self.got = wide.got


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


def _root(frame: str) -> Conduit:
    """
    Return a dynamic root conjured over Seed, creation caching off.

    Args:
        frame: The frame name; each test uses its own.

    Returns:
        Conduit: The conjured root, ready for late binds.
    """
    book = Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(system_state="dynamic", system_caching_enabled=False,
                                disposal=None, disposal_method_names=None)
    book.bind(spell=Seed, existence=Existence.many)
    return book.conjure(name=frame)


def _late(root: Conduit, spell: type, existence: Existence) -> str:
    """
    Bind a class after conjure.

    Args:
        root: The conduit that binds.
        spell: The class.
        existence: Its existence.

    Returns:
        str: Its spell_id.
    """
    return root.bind(spell=spell, existence=existence, permissions="create")


def _refusal(action: str, root: Conduit, consumer: type) -> str:
    """
    Meld a class and return the refusal's text.

    Args:
        action: What the meld is, for a precondition's message.
        root: The conduit to meld on.
        consumer: The class to meld.

    Returns:
        str: The text of the SpellbookValidationError; "built" when the meld built the class.
    """
    try:
        root.meld(consumer)
    except SpellbookValidationError as error:
        return str(error)
    except RuntimeError as error:
        raise RuntimeError(f"precondition failed - {action} raised {type(error).__name__}: {error}") from error
    return "built"


def _codes(text: str) -> List[str]:
    """
    Return the reason codes that a refusal names.

    Args:
        text: The refusal.

    Returns:
        List[str]: Each code that ends a line as `[CODE]`.
    """
    return re.findall(r"\[(\w+)\]\s*$", text, re.MULTILINE)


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


def _faulty_world(frame: str) -> Conduit:
    """
    Build a root with Shelf, Narrow, the faulty Wide and Both bound late, none of them judged yet.

    Args:
        frame: The frame name.

    Returns:
        Conduit: The root.
    """
    root = _root(frame)
    _late(root, Shelf, Existence.many)
    _late(root, Narrow, Existence.unique_per_conduit)
    _late(root, Wide, Existence.unique)
    _late(root, Both, Existence.many)
    return root


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #522: a failed full check writes its verdict for every class it looked at")
def test_522_a_healthy_class_melds_after_the_faulty_one_beside_it_is_refused() -> None:
    """Shelf, taken by Both beside the faulty Wide, is built after Both is refused."""
    root = _faulty_world("judge-522-meld")
    _given(_refusal("meld Both", root, Both) != "built", True, "Both is refused over Wide")

    assert _refusal("meld Shelf", root, Shelf) == "built", "Shelf is refused with the class beside it"


def test_522_a_healthy_class_melds_after_a_check_of_a_faulty_book() -> None:
    """
    Shelf is built after `validate_resolution()` has checked the Book with the faulty Wide in it.

    Passes on 0.2.8393, where the check writes this fault down without raising. A repair that raises over Wide must
    keep it passing.
    """
    root = _faulty_world("judge-522-check")
    try:
        root.validate_resolution()
    except SpellbookValidationError:
        pass

    assert _refusal("meld Shelf", root, Shelf) == "built", "the check refused a healthy class"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #522: a refused class's reasons are kept once for each conduit, not with its verdict")
def test_522_a_refused_class_names_its_reason_at_every_meld() -> None:
    """The second refusal of Wide names the reason the first one named."""
    root = _faulty_world("judge-522-reason")
    first = _refusal("the first meld of Wide", root, Wide)
    _given(bool(_codes(first)), True, "the first refusal names a reason")

    second = _refusal("the second meld of Wide", root, Wide)

    assert set(_codes(first)) <= set(_codes(second)), f"the second refusal gives no reason: {second[:200]}"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #528: the check writes a fault's verdict without raising or recording its incident")
def test_528_the_check_raises_for_a_late_bound_faulty_class_and_records_its_incident() -> None:
    """`validate_resolution()` raises over Wide, bound after conjure, and Wide gets its broken-spell incident."""
    root = _root("judge-528")
    _late(root, Narrow, Existence.unique_per_conduit)
    wide = _late(root, Wide, Existence.unique)
    raised = False
    try:
        root.validate_resolution()
    except SpellbookValidationError:
        raised = True

    lineage = root._spellbook.find_spell_by_spell_id(wide).spell_index.id
    kinds = [record.kind for record in root._list_incidents(None) if record.spell_index_id == lineage]
    assert (raised, "spell_broken" in kinds) == (True, True), f"raised={raised}, incidents of Wide={kinds}"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #544: a check writes no new verdict for a refused class that others stand on")
def test_544_a_class_refused_at_a_meld_works_after_its_fault_is_repaired_and_checked() -> None:
    """Wide, refused over a unique_per_conduit part, and Top on it are built once the part is bound as a unique."""
    root = _root("judge-544")
    narrow = _late(root, Narrow, Existence.unique_per_conduit)
    _late(root, Wide, Existence.unique)
    _late(root, Top, Existence.unique)
    _given(_refusal("meld Wide", root, Wide) != "built", True, "Wide is refused over the per-conduit part")
    root.cleanup_spell(spell_id=narrow)
    _late(root, Narrow, Existence.unique)
    root.validate_resolution()

    built = (_refusal("meld Wide", root, Wide), _refusal("meld Top", root, Top))
    assert built == ("built", "built"), "the refusal outlives the repair and the check that passed"
