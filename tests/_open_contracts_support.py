"""
Shared worlds for tests about a class whose SpellContract nobody fills (GitHub #532).

`ByContract` takes `Thing` through a SpellContract, `Above` takes `ByContract` by its type, and `Top` takes `Above`. So
the hole is right in the class that is melded, one step below it, or two.
"""
from typing import Any, Callable, ClassVar, Dict, List, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import pull, spell_id_of
from tests._threads_beside_changes_support import new_book


class Handed:
    """A value that a test hands over. Nobody binds it."""


def chain_classes(label: str, built: List[str]) -> Dict[str, type]:
    """
    Make the four classes of one world.

    Args:
        label: A value of each class, so that no two tests bind the same code.
        built: Where each of the three writes its name when it's built.

    Returns:
        Dict[str, type]: The classes by their names.
    """

    class Thing:
        """What ByContract asks for."""

        world = label

    class ByContract:
        """Takes Thing through a SpellContract."""

        world = label

        def __init__(self, thing: object = SpellContract(spell=Thing)) -> None:
            """Keep it."""
            built.append("ByContract")
            self.thing = thing

    class Above:
        """Takes ByContract."""

        world = label

        def __init__(self, below: ByContract) -> None:
            """Keep it."""
            built.append("Above")
            self.below = below

    class Top:
        """Takes Above."""

        world = label

        def __init__(self, below: Above) -> None:
            """Keep it."""
            built.append("Top")
            self.below = below

    return {thing.__name__: thing for thing in (Thing, ByContract, Above, Top)}


class Chain:
    """
    One dynamic frame, whose roots own some of the four classes and lend them to each other.

    Contract:
        - `built` names each object of ByContract, Above and Top that was built, in its order.
        - A class lives as `many`, unless the test says something else.
    """

    CLASSES: ClassVar[Tuple[str, ...]] = ("ByContract", "Above", "Top")

    def __init__(self, frame: str, **binds: Dict[str, Any]) -> None:
        """
        Name the frame. It comes into being with its first Book.

        Args:
            frame: The frame's name. Each test needs one of its own.
            **binds: For a class by its name, what `bind()` takes beside the class, such as its existence.
        """
        self.frame: str = frame
        self.built: List[str] = []
        self.classes: Dict[str, type] = chain_classes(frame, self.built)
        self.binds: Dict[str, Dict[str, Any]] = binds

    def bind(self, target: Any, *names: str) -> None:
        """
        Bind classes, before or after conjure.

        Args:
            target: The Book or the root to bind them in.
            *names: The classes. None means all that are above Thing.
        """
        for name in names or self.CLASSES:
            options = {"existence": "many", "permissions": "create", **self.binds.get(name, {})}
            target.bind(spell=self.classes[name], **options)

    def root(self, name: str, *names: str) -> Conduit:
        """
        Conjure a dynamic root.

        Args:
            name: The root's name.
            *names: The classes that it owns.

        Returns:
            Conduit: The root.
        """
        book = new_book(self.frame)
        if names:
            self.bind(book, *names)
        return book.conjure(dynamic=True, name=name)

    def fill(self, borrower: Conduit, name: str = "lender") -> Conduit:
        """
        Conjure a root that owns Thing, and lend it.

        Args:
            borrower: Whose contracts it fills.
            name: The new root's name.

        Returns:
            Conduit: The lender.
        """
        lender = self.root(name, "Thing")
        pull(borrower, lender, "Thing")
        return lender

    @staticmethod
    def open_again(borrower: Conduit, lender: Conduit) -> None:
        """
        Give Thing back to its lender.

        Args:
            borrower: Who has it.
            lender: Whose it is.
        """
        with borrower.transaction("link", conduits=[borrower, lender]):
            borrower.remove_spell_from_contract(spell_id=spell_id_of(lender, "Thing"), conduit=lender)


def thing_of(made: Any) -> object:
    """
    Go down to ByContract, and return what it got for its contract.

    Args:
        made: An object of ByContract, Above or Top.

    Returns:
        object: What is in its place.
    """
    while type(made).__name__ != "ByContract":
        made = made.below
    return made.thing


def refused(meld: Callable[[], object]) -> UnresolvedInputError:
    """
    Meld, and return the error that says what is missing.

    Args:
        meld: The call.

    Returns:
        UnresolvedInputError: The error. The test fails when there is none, or another one.
    """
    with pytest.raises(UnresolvedInputError) as raised:
        meld()
    return raised.value
