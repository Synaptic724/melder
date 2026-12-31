"""
Component: a meld doesn't fail while links change (#589, the fault of #547).

A meld that isn't answered by the Book's own maps walks the Book's per-peer maps without a lock, while a link or a
sever on another thread adds or removes a peer's map. Each test lets a link arrive in the middle of such a walk: a
peer's map that the walk reads asks another thread to link a third root first.
"""
import threading
from collections.abc import Callable, Iterator
from typing import Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._linked_roots_support import spell_id_of
from tests._threads_beside_changes_support import make_class, new_book, reset_aether

FRAME = "meld_links"


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


class _LinkArrives(dict):
    """A peer's map that lets a link arrive on another thread the first time a walk reads it."""

    def __init__(self, entries: dict, arrive: Callable[[], None]) -> None:
        """
        Take the peer's entries and what links.

        Args:
            entries: The map's entries.
            arrive: Links a third root; called once, before the first read answers.
        """
        super().__init__(entries)
        self._arrive: Optional[Callable[[], None]] = arrive

    def _link_once(self) -> None:
        """Run the link on a thread of its own, and wait for it."""
        arrive, self._arrive = self._arrive, None
        if arrive is None:
            return
        thread = threading.Thread(target=arrive)
        thread.start()
        thread.join(10)
        assert not thread.is_alive(), "the link did not finish while the meld walked"

    def get(self, key: object, default: object = None) -> object:
        """Answer as a dict does, after the link."""
        self._link_once()
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        """Answer as a dict does, after the link."""
        self._link_once()
        return super().__contains__(key)


def _root(name: str, class_name: str) -> Conduit:
    """Conjure a root of the shared world whose Book binds one class of this name."""
    book = new_book(FRAME)
    book.bind(spell=make_class(class_name), existence="unique", permissions="create")
    return book.conjure(dynamic=True, name=name)


def _world() -> tuple[Conduit, Conduit, Conduit]:
    """A borrower that borrows one spell from a lender, and a third root that isn't linked yet."""
    lender, borrower, third = _root("lender", "Lent"), _root("borrower", "Own"), _root("third", "Third")
    borrower.link(lender)
    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.add_spell_to_contract(spell_id=spell_id_of(lender, "Lent"), conduit=lender, permissions="create")
    return lender, borrower, third


def test_a_meld_by_name_meets_a_link_that_arrives_while_it_looks_through_the_links() -> None:
    """A name that the Book doesn't own is looked up link by link: a link arriving meanwhile isn't an error."""
    lender, borrower, third = _world()
    maps = borrower._spellbook._lookup_contracted_spells
    maps[lender.id] = _LinkArrives(maps[lender.id], lambda: borrower.link(third))

    with pytest.raises(KeyError):
        borrower.meld("Missing")

    assert len(borrower.get_links()) == 2


def test_a_meld_by_spell_id_meets_a_link_that_arrives_while_it_looks_through_the_links() -> None:
    """A spell_id that the Book doesn't own is looked up link by link: a link arriving meanwhile isn't an error."""
    lender, borrower, third = _world()
    maps = borrower._spellbook._contracted_spells_by_id
    maps[lender.id] = _LinkArrives(maps[lender.id], lambda: borrower.link(third))

    with pytest.raises(KeyError):
        borrower.meld(spell_id="f" * 64)

    assert len(borrower.get_links()) == 2
