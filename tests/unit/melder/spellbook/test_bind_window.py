"""
Unit tests: `BindWindow`, the record of one Spellbook bind window.

WHY THIS EXISTS. Story #372 (patch incidents_and_change_records_2026_12_15, melder 0.2.8335; closes C16 of GitHub
#209). A Spellbook's late-bind window kept its state in three Book-level lists that every window's start reset and
every window's end read, so a second thread's window emptied a first window's lists while that window was still
finishing, and the first window's late-bind mark was never cleared. Each window now keeps its own record, filed under
its request id. These tests pin the record's own contract: it holds what it is given, in order, hands out detached
reads, never cleans the spells it borrows, and cleans up idempotently, after which every method but `cleanup` raises.
"""
from typing import Callable, List

import pytest

from melder.aether.spellbook.bind_window import BindWindow


class _BorrowedSpell:
    """
    A stand-in for a Spell the window stages: it only counts `cleanup()` calls.

    Contract:
        - `cleanup_calls` starts at 0 and counts every `cleanup()`; the record must never call it (it borrows the spells
          it stages).
    """

    def __init__(self, name: str) -> None:
        """
        Name the stand-in.

        Args:
            name (str): A label for assertion messages.
        """
        self.name: str = name
        self.cleanup_calls: int = 0

    def cleanup(self) -> None:
        """
        Count one cleanup.

        Returns:
            None.
        """
        self.cleanup_calls += 1


def test_a_new_window_holds_its_id_and_nothing_else() -> None:
    """
    Purpose:
        A record opens with the request id it was given, no late-bound spell id and no staged spell.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")

    assert window.window_id == "tx-window-a"
    assert window.late_bind_spell_ids == ()
    assert window.staged_spells == ()
    assert window.cleaned is False


def test_late_binds_and_staged_spells_are_kept_in_bind_order() -> None:
    """
    Purpose:
        `record_late_bind` and `stage` append; the reads return what was recorded, in the order it was recorded.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")
    first = _BorrowedSpell("first")
    second = _BorrowedSpell("second")

    window.stage(first)
    window.record_late_bind("spell-1")
    window.stage(second)
    window.record_late_bind("spell-2")

    assert window.late_bind_spell_ids == ("spell-1", "spell-2")
    assert window.staged_spells == (first, second)


def test_the_reads_are_detached_tuples_a_later_append_does_not_reach() -> None:
    """
    Purpose:
        A read is a snapshot: a tuple taken before an append does not change, and a caller cannot mutate the record
        through it.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")
    window.record_late_bind("spell-1")
    window.stage(_BorrowedSpell("first"))
    ids_before = window.late_bind_spell_ids
    staged_before = window.staged_spells

    window.record_late_bind("spell-2")
    window.stage(_BorrowedSpell("second"))

    assert isinstance(ids_before, tuple) and ids_before == ("spell-1",)
    assert isinstance(staged_before, tuple) and len(staged_before) == 1
    assert len(window.late_bind_spell_ids) == 2 and len(window.staged_spells) == 2


def test_cleanup_never_cleans_the_borrowed_spells() -> None:
    """
    Purpose:
        The staged spells are the Book's: the record drops its references at cleanup and never cleans them.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")
    spells: List[_BorrowedSpell] = [_BorrowedSpell("first"), _BorrowedSpell("second")]
    for spell in spells:
        window.stage(spell)

    window.cleanup()

    assert [spell.cleanup_calls for spell in spells] == [0, 0]


def test_cleanup_is_idempotent_and_deletes_the_fields() -> None:
    """
    Purpose:
        `cleanup()` marks the record cleaned and deletes its three fields; a second call returns without error.

    Contract:
        - The post-cleanup field contract: no field is kept as a tombstone.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")
    window.record_late_bind("spell-1")
    window.stage(_BorrowedSpell("first"))

    window.cleanup()
    window.cleanup()

    assert window.cleaned is True
    with pytest.raises(AttributeError):
        _ = window._window_id
    with pytest.raises(AttributeError):
        _ = window._late_bind_spell_ids
    with pytest.raises(AttributeError):
        _ = window._staged_spells


@pytest.mark.parametrize(
    "call",
    [
        lambda window: window.window_id,
        lambda window: window.late_bind_spell_ids,
        lambda window: window.staged_spells,
        lambda window: window.record_late_bind("spell-2"),
        lambda window: window.stage(_BorrowedSpell("late")),
    ],
    ids=["window_id", "late_bind_spell_ids", "staged_spells", "record_late_bind", "stage"],
)
def test_every_method_but_cleanup_raises_after_cleanup(call: Callable[[BindWindow], object]) -> None:
    """
    Purpose:
        A cleaned record refuses every read and write through `check_cleaned()`.

    Args:
        call (Callable[[BindWindow], object]): One read or write of the record.

    Returns:
        None.
    """
    window = BindWindow("tx-window-a")
    window.cleanup()

    with pytest.raises(RuntimeError, match="BindWindow has already been cleaned"):
        call(window)
