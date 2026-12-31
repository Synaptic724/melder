"""
Component tests: `validate_resolution()` finds a broken class, and nothing that is built on it goes on with its old plan
(GitHub #535, melder 0.2.8367).

A notch marks everything that stands on the changed class, so its next meld looks again. Until 0.2.8366, a whole check
that found a broken class raised without doing that. The broken class was refused from then on, but the classes above
it were still built from the plan that they had before, with a provider that the check had just called ambiguous.
"""
from typing import Any, ClassVar, Dict, Protocol, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import pull, spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def shape_classes(label: str) -> Dict[str, type]:
    """
    Make two providers of one Protocol, three classes on top of each other that need one, and one that doesn't.

    Args:
        label: A value of each class, so that no two tests bind the same code.

    Returns:
        Dict[str, type]: The classes by their names, with the Protocol as "Shape".
    """

    class Shape(Protocol):
        """What One and Two are bound under."""

    class One:
        """The first provider."""

        world = label

    class Two:
        """The second provider, which makes the choice ambiguous."""

        world = label

    class ByShape:
        """Takes the one Shape that there is."""

        world = label

        def __init__(self, shape: Shape) -> None:
            """Keep it."""
            self.shape = shape

    class Above:
        """Takes ByShape."""

        world = label

        def __init__(self, below: ByShape) -> None:
            """Keep it."""
            self.below = below

    class Top:
        """Takes Above."""

        world = label

        def __init__(self, below: Above) -> None:
            """Keep it."""
            self.below = below

    class Beside:
        """Takes nothing of all that."""

        world = label

    return {thing.__name__: thing for thing in (Shape, One, Two, ByShape, Above, Top, Beside)}


class Shapes:
    """
    One dynamic root with a provider, the three classes above it, and one beside them. Each was melded once.

    Contract:
        - `ambiguous()` brings the second provider. The structure of ByShape is broken from then on, and only a whole
          check finds that.
        - A class lives as `many`, unless the test says something else.
    """

    CHAIN: ClassVar[Tuple[str, ...]] = ("ByShape", "Above", "Top")

    def __init__(self, frame: str, **lives: str) -> None:
        """
        Bind, conjure and meld.

        Args:
            frame: The frame's name. Each test needs one of its own.
            **lives: For a class by its name, how long its objects live.
        """
        self.frame: str = frame
        self.classes: Dict[str, type] = shape_classes(frame)
        self.lives: Dict[str, str] = lives
        book = new_book(frame)
        self.bind(book, "One", *self.CHAIN, "Beside")
        self.root: Conduit = book.conjure(dynamic=True, name="root")
        for name in (*self.CHAIN, "Beside"):
            self.root.meld(name)

    def bind(self, target: Any, *names: str) -> None:
        """
        Bind classes, the two providers under Shape.

        Args:
            target: The Book or the root to bind them in.
            *names: The classes.
        """
        for name in names:
            framed = {"spellframe": self.classes["Shape"], "binding_name": name} if name in ("One", "Two") else {}
            life = self.lives.get(name, "many")
            target.bind(spell=self.classes[name], existence=life, permissions="create", **framed)

    def ambiguous(self, by: str) -> Conduit:
        """
        Bring the second provider.

        Args:
            by: "bind" binds it late, and "pull" borrows it from a root of its own.

        Returns:
            Conduit: The root that owns it.
        """
        if by == "bind":
            with self.root._spellbook.transaction("bind"):
                self.bind(self.root._spellbook, "Two")
            return self.root
        book = new_book(self.frame)
        self.bind(book, "Two")
        lender = book.conjure(dynamic=True, name="second")
        pull(self.root, lender, "Two")
        return lender

    def refused(self, conduit: Conduit, name: str) -> str:
        """
        Meld, and return what the refusal says.

        Args:
            conduit: Where to meld.
            name: The class.

        Returns:
            str: The text of the error. The test fails when there is none.
        """
        with pytest.raises(SpellbookValidationError) as raised:
            conduit.meld(name)
        return str(raised.value)


BY = pytest.mark.parametrize("by", ["bind", "pull"])


@BY
def test_after_a_check_that_raises_nothing_above_the_broken_class_is_built(by: str) -> None:
    """Every class above it is refused, and the refusal names the class that is broken."""
    shapes = Shapes(f"refused-{by}")
    shapes.ambiguous(by)

    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()

    for name in reversed(Shapes.CHAIN):
        assert "ByShape" in shapes.refused(shapes.root, name)
    assert "AMBIGUOUS_PROVIDER" in shapes.refused(shapes.root, "ByShape")


def test_a_stored_object_above_the_broken_class_is_refused_too() -> None:
    """As after a notch: a `unique` that has a broken class below it isn't handed out until a check has passed."""
    shapes = Shapes("stored", Top="unique")
    made = shapes.root.meld("Top")
    shapes.ambiguous("bind")
    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()

    shapes.refused(shapes.root, "Top")
    shapes.root.cleanup_spell(spell_id=spell_id_of(shapes.root, "Two"))
    shapes.root.validate_resolution()

    assert shapes.root.meld("Top") is made


@BY
def test_a_check_that_passes_frees_all_of_them_again(by: str) -> None:
    """Once the second provider is gone, a whole check passes, and each class is built on the first one."""
    shapes = Shapes(f"freed-{by}")
    owner = shapes.ambiguous(by)
    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()
    if by == "bind":
        shapes.root.cleanup_spell(spell_id=spell_id_of(shapes.root, "Two"))
    else:
        shapes.root.sever_link(owner)

    shapes.root.validate_resolution()

    for name in Shapes.CHAIN:
        made = shapes.root.meld(name)
        while type(made).__name__ != "ByShape":
            made = made.below
        assert isinstance(made.shape, shapes.classes["One"])


def test_what_does_not_stand_on_the_broken_class_goes_on() -> None:
    """A class beside it keeps its verdict, and is built without another look."""
    shapes = Shapes("beside")
    shapes.ambiguous("bind")
    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()

    assert isinstance(shapes.root.meld("Beside"), shapes.classes["Beside"])
    names = {index.id: spell.spell_name for index, spell in shapes.root._spellbook._spells.items()}
    waiting = [names[record.spell_index_id] for record in shapes.root._list_incidents(None) if record.status == "open"]
    assert "Beside" not in waiting and {"ByShape", "Above", "Top"} <= set(waiting)


def test_a_repaired_class_frees_what_stands_on_it_although_another_one_still_fails() -> None:
    """Two classes are broken, and one is repaired. The next check raises for the other one, and holds up only that."""
    shapes = Shapes("two-broken")

    class Color(Protocol):
        """What the other broken class needs."""

    class ByColor:
        """The other class. Nobody provides a Color twice yet."""

        def __init__(self, color: Color) -> None:
            """Keep it."""
            self.color = color

    book = shapes.root._spellbook
    book.bind(spell=type("Red", (), {"__module__": __name__}), spellframe=Color, binding_name="red", existence="many")
    book.bind(spell=ByColor, existence="many")
    shapes.root.meld("ByColor")
    shapes.ambiguous("bind")
    book.bind(spell=type("Blue", (), {"__module__": __name__}), spellframe=Color, binding_name="blue", existence="many")
    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()
    shapes.refused(shapes.root, "Top")
    shapes.root.cleanup_spell(spell_id=spell_id_of(shapes.root, "Two"))

    with pytest.raises(SpellbookValidationError) as raised:
        shapes.root.validate_resolution()

    assert [spell.spell_name for spell in raised.value.broken_spells] == ["ByColor"]
    assert isinstance(shapes.root.meld("Top"), shapes.classes["Top"])
    shapes.refused(shapes.root, "ByColor")


@pytest.mark.parametrize("own_check", [False, True], ids=["it_only_melds", "it_checks_too"])
def test_a_borrowers_class_above_the_broken_one_is_refused_until_the_owners_check_passes(own_check: bool) -> None:
    """The borrower's own check refuses what it can't build; the owner's check frees all of them."""
    shapes = Shapes(f"borrower-{own_check}")

    class App:
        """The borrower's own class, above the owner's ByShape."""

        def __init__(self, below: shapes.classes["ByShape"]) -> None:
            """Keep it."""
            self.below = below

    borrower = new_book(shapes.frame).conjure(dynamic=True, name="borrower")
    for name in ("One", "ByShape"):
        pull(borrower, shapes.root, name)
    borrower.bind(spell=App, existence="many", permissions="create")
    assert isinstance(borrower.meld("App").below.shape, shapes.classes["One"])
    shapes.ambiguous("bind")

    with pytest.raises(SpellbookValidationError):
        shapes.root.validate_resolution()
    shapes.refused(borrower, "App")
    if own_check:
        with pytest.raises(SpellbookValidationError):
            borrower.validate_resolution()
        shapes.refused(borrower, "App")
    shapes.root.cleanup_spell(spell_id=spell_id_of(shapes.root, "Two"))
    shapes.root.validate_resolution()

    assert isinstance(borrower.meld("App").below.shape, shapes.classes["One"])
