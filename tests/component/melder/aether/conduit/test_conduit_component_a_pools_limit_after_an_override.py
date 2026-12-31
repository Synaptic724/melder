"""
Component: a pool's limit after objects that were built with an `override` have come back (wave 4 of #497; #459, D75).

Such an object doesn't count while it's out. Once it's back, the pool can lend out more than its limit one time. When
those come back, the surplus is closed, and the limit holds again. Until 0.2.8362 it never held again: each surplus
object that was closed also took one off the count.
"""
from typing import Any, Dict, Iterator, List, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.creations.release_managed_spell import ReleaseManagedSpell
from melder.utilities.custom_exceptions.managed_spell_exhausted_error import ManagedSpellExhaustedError
from tests._threads_beside_changes_support import make_class, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def pooled(limit: int, mode: str) -> Tuple[Conduit, type, List[Any]]:
    """
    Conjure a root with a pool of `Item`.

    Args:
        limit: The pool's limit.
        mode: `limited_quantity` or `queue`, which waits a moment before it refuses.

    Returns:
        Tuple: The root, the class, and the list of its closed objects.
    """
    closed: List[Any] = []

    def __init__(self: Any, size: int = 1) -> None:
        """Keep the size, which an override can change."""
        self.size = size

    item = make_class("Item", __init__=__init__, close=lambda self: closed.append(self))
    book = new_book(f"{mode}-{limit}", disposal=["close"])
    options: Dict[str, Any] = {"managed_spell_timeout_seconds": 0.02} if mode == "queue" else {}
    book.bind(spell=item, existence="managed_spell_quantity", permissions="create", managed_spell_mode=mode,
              managed_spell_limit=limit, **options)
    return book.conjure(dynamic=True, name="root"), item, closed


def lend_as_many_as_possible(root: Conduit) -> int:
    """
    Lease until the pool refuses, and give everything back.

    Args:
        root: The pool's root.

    Returns:
        int: How many were out at once.
    """
    out: List[Any] = []
    with pytest.raises(ManagedSpellExhaustedError):
        while len(out) < 50:
            out.append(root.meld("Item"))
    ReleaseManagedSpell().release_all(out)
    return len(out)


@pytest.mark.parametrize("mode", ["limited_quantity", "queue"])
@pytest.mark.parametrize(("limit", "overrides"), [(1, 1), (2, 1), (2, 3), (5, 3)])
def test_the_limit_holds_again_once_the_surplus_has_come_back(mode: str, limit: int, overrides: int) -> None:
    """At most one time, it lends out as many more as there were overrides. Each surplus object is closed once."""
    root, item, closed = pooled(limit, mode)
    ordinary = root.meld("Item")
    special = [root.meld("Item", override={"size": 9}) for _ in range(overrides)]
    ReleaseManagedSpell().release_all([*special, ordinary])

    first = lend_as_many_as_possible(root)
    later = [lend_as_many_as_possible(root) for _ in range(3)]

    assert first <= limit + overrides
    assert later == [limit] * 3
    assert len(set(map(id, closed))) == len(closed), "nothing is closed twice"
    (pool,) = ReleaseManagedSpell().describe(item)
    assert (pool["count"], pool["idle_count"], pool["out_count"]) == (limit, limit, 0)


def test_an_object_with_an_override_doesnt_count_while_its_out() -> None:
    """The pool is at its limit, and such a meld still works. That stays as decided on 2026-10-16."""
    root, _, _ = pooled(1, "limited_quantity")
    ordinary = root.meld("Item")

    special = root.meld("Item", override={"size": 9})

    assert (ordinary.size, special.size) == (1, 9)
    with pytest.raises(ManagedSpellExhaustedError):
        root.meld("Item")
