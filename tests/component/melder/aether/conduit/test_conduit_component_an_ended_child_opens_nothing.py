"""
Component: a child conduit that has ended can't open a child (wave 4 of #497; #480).

A child goes back to its root's pool when it ends, and is used again. Until 0.2.8362 it could still open a child then.
The pool handed it out to itself, and from then on its cleanup raised.
"""
from typing import Iterator, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._threads_beside_changes_support import make_class, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


@pytest.fixture
def root() -> Conduit:
    """A root that can build an `Item` in each of its children."""
    book = new_book("children")
    book.bind(spell=make_class("Item"), existence="unique_per_conduit", permissions="create")
    return book.conjure(dynamic=True, name="root")


@pytest.mark.parametrize("name", [None, "inner"])
def test_an_ended_child_is_refused_as_a_parent(root: Conduit, name: Optional[str]) -> None:
    """The error says why. A second end does nothing, as always, and no child was made."""
    child = root.create_lesser_conduit()
    child.cleanup()

    with pytest.raises(RuntimeError, match="ended|not a pooled conduit"):
        child.create_lesser_conduit(name=name)

    child.cleanup()
    assert root.create_lesser_conduit() is child, "it's still in the pool, once"


def test_its_with_block_is_refused_as_well(root: Conduit) -> None:
    """`enter_lesser_conduit` opens a child in the same way."""
    child = root.create_lesser_conduit()
    child.cleanup()

    with pytest.raises(RuntimeError, match="has ended"):
        with child.enter_lesser_conduit():
            raise AssertionError("it opened a child")


def test_after_the_refusal_the_pool_and_the_root_work_as_before(root: Conduit) -> None:
    """The child is handed out again, melds, opens a child of its own, and all of them end."""
    child = root.create_lesser_conduit()
    child.cleanup()
    with pytest.raises(RuntimeError):
        child.create_lesser_conduit()

    again = root.create_lesser_conduit()
    inner = again.create_lesser_conduit()

    assert inner is not again
    assert type(again.meld("Item")).__name__ == type(inner.meld("Item")).__name__ == "Item"
    assert again.meld("Item") is not inner.meld("Item")
    again.cleanup()
    root.cleanup()
