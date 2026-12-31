"""
Component: a meld beside a loan that is taken back, or beside the cleanup of a conduit's own spell (GitHub #618).

A meld finds a spell in two reads of the Book's maps, name to SpellIndex and SpellIndex to spell, and takes no lock.
A writer takes the spell out before the name, so a meld between the two found the name and no spell, and raised
`RuntimeError`. It reads both again with the writers held off now. These tests run the writer between the two reads.
"""
from collections.abc import Iterator, Mapping
from typing import Any, Callable, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def on_a_thread_of_its_own(change: Callable[[], None]) -> None:
    """
    Run a change on another thread, and wait until it's done.

    Args:
        change: The change.
    """
    with Threads() as threads:
        threads.start(change, "the change")


class InterruptedMap(dict):
    """A spell map of a Book that lets a change run before its first read answers, and another one after it."""

    def __init__(
            self, spells: dict, change: Callable[[], None], after: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Copy the map that this one takes the place of.

        Args:
            spells: The Book's map for one lender.
            change: Runs before the first read.
            after: Runs once the first read has its answer.
        """
        super().__init__(spells)
        self._change: Callable[[], None] = change
        self._after: Optional[Callable[[], None]] = after
        self.interrupted: bool = False

    def get(self, key: Any, default: Any = None) -> Any:
        """
        Answer, with the changes run around the first read.

        Args:
            key: The SpellIndex.
            default: What to answer when it isn't there.

        Returns:
            Any: The spell, or the default.
        """
        if self.interrupted:
            return super().get(key, default)
        self.interrupted = True
        on_a_thread_of_its_own(self._change)
        found = super().get(key, default)
        if self._after is not None:
            on_a_thread_of_its_own(self._after)
        return found


class InterruptedView(Mapping):
    """A meld's view of a Book's map that lets a change run before its first read answers."""

    def __init__(self, spells: dict, change: Callable[[], None]) -> None:
        """
        Look through to the Book's map, which the writers go on changing.

        Args:
            spells: The Book's map.
            change: Runs before the first read.
        """
        self._spells: dict = spells
        self._change: Callable[[], None] = change
        self.interrupted: bool = False

    def __getitem__(self, key: Any) -> Any:
        """Read the Book's map."""
        return self._spells[key]

    def __iter__(self) -> Iterator[Any]:
        """Walk the Book's map."""
        return iter(self._spells)

    def __len__(self) -> int:
        """Count the Book's map."""
        return len(self._spells)

    def get(self, key: Any, default: Any = None) -> Any:
        """
        Answer, with the change run before the first read.

        Args:
            key: The SpellIndex.
            default: What to answer when it isn't there.

        Returns:
            Any: The spell, or the default.
        """
        if not self.interrupted:
            self.interrupted = True
            on_a_thread_of_its_own(self._change)
        return self._spells.get(key, default)


class Borrowing:
    """An owner of `Thing` and a root that borrows it over a link of its own."""

    def __init__(self, frame: str) -> None:
        """
        Make the two roots, link them and lend `Thing`.

        Args:
            frame: The world's frame name.
        """
        self.world: World = World(frame)
        self.thing_class: type = self.world.make("Thing")
        self.owner: Conduit = self.world.root(
            "owner", {"spell": self.thing_class, "existence": "many", "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.owner)
        self.thing: str = spell_id_of(self.owner, "Thing")
        self.lend()

    def lend(self) -> None:
        """Lend `Thing` to the borrower."""
        self.borrower.add_spell_to_contract(spell_id=self.thing, conduit=self.owner)

    def take_back(self) -> None:
        """Give `Thing` back, in a link change."""
        with self.borrower.transaction("link", conduits=[self.borrower, self.owner]):
            self.borrower.remove_spell_from_contract(spell_id=self.thing, conduit=self.owner)

    def interrupt(self, change: Callable[[], None], after: Optional[Callable[[], None]] = None) -> InterruptedMap:
        """
        Run changes around the next read of the borrower's spells of the owner.

        Args:
            change: Runs before the read.
            after: Runs after it.

        Returns:
            InterruptedMap: The map in place, which says whether it was read.
        """
        book = self.borrower._spellbook
        interrupted = InterruptedMap(book._contracted_spells[self.owner.id], change, after)
        book._contracted_spells[self.owner.id] = interrupted
        return interrupted


def test_a_meld_whose_loan_is_taken_back_between_its_reads_finds_nothing() -> None:
    """The meld says that the spell isn't there."""
    borrowing = Borrowing("meld-taken-back")
    read = borrowing.interrupt(borrowing.take_back)

    with pytest.raises(KeyError, match="No spell found"):
        borrowing.borrower.meld("Thing")

    assert read.interrupted


def test_a_meld_whose_loan_is_taken_back_and_lent_again_between_its_reads_builds_it() -> None:
    """The read with the writers held off finds the spell that is lent again."""
    borrowing = Borrowing("meld-lent-again")
    read = borrowing.interrupt(borrowing.take_back, after=borrowing.lend)

    assert isinstance(borrowing.borrower.meld("Thing"), borrowing.thing_class)

    assert read.interrupted


def test_a_meld_whose_own_spell_is_cleaned_up_between_its_reads_finds_nothing() -> None:
    """The lookup of the conduit's own spells reads again the same way."""
    world = World("meld-cleaned-up")
    owner = world.root("owner", {"spell": world.make("Thing"), "existence": "many", "permissions": "create"})
    thing = spell_id_of(owner, "Thing")
    meld = owner._meld
    read = InterruptedView(meld._owned_spells, lambda: owner.cleanup_spell(spell_id=thing))
    meld._owned_spells = read

    with pytest.raises(KeyError, match="No spell found"):
        owner.meld("Thing")

    assert read.interrupted


def test_a_borrowed_name_with_no_spell_and_no_writer_is_still_an_error() -> None:
    """Maps that are wrong stay an error: nothing is changing them, so reading again doesn't help."""
    borrowing = Borrowing("meld-broken-maps")
    book = borrowing.borrower._spellbook
    index = borrowing.owner.get_spell_by_spell_id(borrowing.thing).spell_index
    del book._contracted_spells[borrowing.owner.id][index]

    with pytest.raises(RuntimeError, match="no spell object found"):
        borrowing.borrower.meld("Thing")
