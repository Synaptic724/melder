"""
Unit tests for `verify_checkpoint_chain`.

Since 0.2.8356 (GitHub #512), a checkpoint holds the whole world, so the newest one is all that a load needs. The parts
that an older version has saved still have to fit together: intact chains, empty-window markers, retention-truncated
prefixes, full-dropout restarts, damaged ledgers with break evidence, and the BUG-159 restorability gate (only an intact
chain folds back to the true world).

Runs only on 3.14t (melder package root import chain).
"""
from typing import Dict, List, Sequence

import pytest

from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from tests._older_checkpoints_support import as_an_older_version_wrote_them


def _older_parts(changes: Sequence[bool]) -> List[Dict[str, object]]:
    """
    Play one run of an older version that saves several times.

    Args:
        changes: One entry for each save. True when something was recorded before it.

    Returns:
        List[Dict[str, object]]: What it saved, oldest first.
    """
    record = PersistenceSystem()
    saved = []
    for number, something_new in enumerate(changes):
        if something_new:
            record.record(SpellbookCrystal(spellbook_id="book-{0}".format(number), frame_name="f"))
        saved.append(record.cached_item_form(record.create_checkpoint()))
    record.cleanup()
    return as_an_older_version_wrote_them(saved)


def _report_on(items: List[Dict[str, object]]) -> Dict[str, object]:
    """Read these checkpoints into an empty record, and ask it about them."""
    system = PersistenceSystem()
    system.insert_cached_items(items)
    report = system.verify_checkpoint_chain()
    system.cleanup()
    return report


# ----------------------------------------------------------------------------------------------------------------------
# Checkpoints that hold the whole world
# ----------------------------------------------------------------------------------------------------------------------


def test_the_newest_whole_checkpoint_is_all_that_a_load_needs() -> None:
    """The report is about that one alone. How many came before it, and where they are, doesn't matter."""
    system = PersistenceSystem()
    saved = [system.create_checkpoint() for _ in range(3)]

    report = system.verify_checkpoint_chain()

    assert (report["verdict"], report["restorable"]) == ("intact", True)
    assert report["last_checkpoint_id"] == saved[-1]
    assert (report["ledger_count"], report["first_checkpoint_number"], report["last_checkpoint_number"]) == (1, 3, 3)
    assert (report["dropped_prefix_count"], report["breaks"], report["empty_windows"]) == (0, [], [])
    system.cleanup()


def test_bug159_a_dropped_baseline_made_the_rest_unrestorable() -> None:
    """
    BUG-159 (Critical): with a limit of one, the Nexus state was sealed first, and an unrelated state of
    MutationResearch after it. The limit dropped the first one, and the second one didn't know the Nexus state any more.

    The check has refused such a rest since then. Since 0.2.8356 (GitHub #512), the second one holds both.
    """
    system = PersistenceSystem()
    system.set_checkpoint_retention(1)
    system.record_nexus_state(RecordedUnitState.enabled)
    system.create_checkpoint()
    system.record_mutation_research_state(RecordedUnitState.enabled)
    kept = system.create_checkpoint()
    assert system.list_checkpoint_ids() == [kept], "the first one has to be gone"

    report = system.verify_checkpoint_chain()

    assert (report["verdict"], report["restorable"]) == ("intact", True)
    held = system.checkpoint_replay_data(kept)["payloads"]
    assert set(held) == {"nexus_state", "mutation_research_state"}
    system.cleanup()


def test_a_profile_without_a_checkpoint_reports_empty() -> None:
    """There is nothing to load, so nothing is restorable."""
    system = PersistenceSystem()
    report = system.verify_checkpoint_chain()
    assert (report["verdict"], report["restorable"]) == ("empty", False)
    assert report["ledger_count"] == 0
    assert (report["first_checkpoint_number"], report["last_checkpoint_id"]) == (None, None)
    system.cleanup()


def test_unknown_profile_raises_and_cleaned_system_guards() -> None:
    """
    Contract: unknown profile names raise the standard self-correcting
    KeyError; a cleaned system refuses the verb.
    """
    system = PersistenceSystem()
    with pytest.raises(KeyError):
        system.verify_checkpoint_chain("no_such_profile")
    system.cleanup()
    with pytest.raises(RuntimeError):
        system.verify_checkpoint_chain()


# ----------------------------------------------------------------------------------------------------------------------
# The parts of an older version
# ----------------------------------------------------------------------------------------------------------------------


def test_a_complete_line_of_parts_is_intact() -> None:
    """The numbers go from 1 to the last one, and nothing is missing."""
    report = _report_on(_older_parts([True, True, True]))
    assert (report["verdict"], report["restorable"]) == ("intact", True)
    assert report["ledger_count"] == 3
    assert (report["first_checkpoint_number"], report["last_checkpoint_number"]) == (1, 3)
    assert (report["dropped_prefix_count"], report["breaks"]) == (0, [])


def test_empty_seal_windows_list_without_breaking_the_verdict() -> None:
    """A part that was saved when nothing had changed (first == last + 1) is listed, and the chain stays intact."""
    parts = _older_parts([True, False])
    report = _report_on(parts)
    assert (report["verdict"], report["restorable"]) == ("intact", True)
    assert report["empty_windows"] == [parts[1]["checkpoint_id"]]


def test_a_dropped_first_part_reports_a_truncated_prefix() -> None:
    """The limit had taken the first one. It may have held what no later one repeats, so the rest isn't restorable."""
    report = _report_on(_older_parts([True, True, True])[1:])
    assert (report["verdict"], report["restorable"]) == ("truncated_prefix", False)
    assert (report["ledger_count"], report["first_checkpoint_number"], report["dropped_prefix_count"]) == (2, 2, 1)
    assert report["breaks"] == []


def test_a_first_window_that_begins_late_betrays_a_lost_prefix() -> None:
    """Until 0.2.8353, a profile whose checkpoints had all dropped out numbered from 1 again. Only its window told."""
    rest = _older_parts([True, True])[1]
    rest["checkpoint_number"] = 1
    report = _report_on([rest])
    assert report["dropped_prefix_count"] == 0
    assert (report["verdict"], report["restorable"]) == ("truncated_prefix", False)


def test_missing_middle_part_reports_broken_with_evidence() -> None:
    """A gap in the line shows in the numbers and in the windows."""
    first, _missing, third = _older_parts([True, True, True])
    report = _report_on([first, third])
    assert (report["verdict"], report["restorable"]) == ("broken", False)
    assert sorted(row["kind"] for row in report["breaks"]) == ["checkpoint_number_gap", "window_discontinuity"]


def test_duplicate_checkpoint_number_reports_broken() -> None:
    """Two parts of one line with the same number contradict each other."""
    first, second = _older_parts([True, True])
    second["checkpoint_number"] = 1
    report = _report_on([first, second])
    assert (report["verdict"], report["restorable"]) == ("broken", False)
    assert [row["kind"] for row in report["breaks"]] == ["duplicate_checkpoint_number"]


def test_an_impossible_window_reports_broken() -> None:
    """A window that ends long before it begins is damage, and no marker for an empty one."""
    damaged = _older_parts([False])[0]
    damaged["sequence_range"] = [5, 1]
    report = _report_on([damaged])
    assert (report["verdict"], report["restorable"]) == ("broken", False)
    assert [row["kind"] for row in report["breaks"]] == ["inverted_window"]
