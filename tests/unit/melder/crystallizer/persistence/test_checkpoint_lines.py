"""
A load follows one line of saves (0.2.8354, GitHub #510).

Programs that share a profile save into one folder, and so do two runs of one program. Each of them counts its
checkpoints from 1. A load took every checkpoint of the profile whose number wasn't higher, so it mixed the worlds of
several runs. Now each checkpoint says which line of saves it belongs to.
"""
from typing import Dict, List

import pytest

from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.persistence.persistence_system import PersistenceSystem


def _run(count: int, profile_name: str = "default") -> List[Dict[str, object]]:
    """
    Play one program that saves several times and ends.

    Args:
        count: How many checkpoints it saves.
        profile_name: The profile that it saves under.

    Returns:
        List[Dict[str, object]]: What lies in the folder afterward, oldest first.
    """
    record = PersistenceSystem()
    if profile_name != "default":
        record.create_profile(profile_name)
    saved = []
    for _ in range(count):
        record.record_nexus_state(RecordedUnitState.enabled)
        saved.append(record.cached_item_form(record.create_checkpoint()))
    record.cleanup()
    return saved


def _ids(saved: List[Dict[str, object]]) -> List[str]:
    """Name the checkpoints."""
    return [str(item["checkpoint_id"]) for item in saved]


def test_a_load_mixed_the_worlds_of_two_programs() -> None:
    """Each program gets its own checkpoints back, whatever the other one has saved beside them."""
    first, second = _run(3), _run(2)
    reader = PersistenceSystem()
    reader.insert_cached_items(first + second)

    assert reader.detach_profile_chain(_ids(second)[-1])["checkpoint_ids"] == _ids(second)
    assert reader.detach_profile_chain(_ids(first)[-1])["checkpoint_ids"] == _ids(first)
    assert reader.detach_profile_chain(_ids(first)[1])["checkpoint_ids"] == _ids(first)[:2], "up to the one asked for"
    reader.cleanup()


def test_the_checkpoints_of_a_second_run_counted_as_broken() -> None:
    """The report is about the line of the newest checkpoint, and names that one. The other runs don't disturb it."""
    first, second = _run(3), _run(2)
    reader = PersistenceSystem()
    reader.insert_cached_items(second + first)

    report = reader.verify_checkpoint_chain()

    assert report["verdict"] == "intact"
    assert report["restorable"] is True
    assert report["ledger_count"] == 2
    assert report["last_checkpoint_id"] == _ids(second)[-1], "made last, although it came into memory first"
    reader.cleanup()


def test_a_program_that_goes_on_after_loading_begins_a_line_of_its_own() -> None:
    """It has the old checkpoints in memory, and records its world anew. Its first save is number 1 of a new line."""
    before = _run(3)
    record = PersistenceSystem()
    record.insert_cached_items(before)
    record.record_nexus_state(RecordedUnitState.enabled)

    own = record.create_checkpoint()

    assert record.describe_checkpoint(own)["checkpoint_number"] == 1
    assert record.detach_profile_chain(own)["checkpoint_ids"] == [own]
    assert record.verify_checkpoint_chain()["verdict"] == "intact"
    record.cleanup()


def test_a_cleared_profile_brought_its_old_world_back() -> None:
    """After `clear_profile`, the record begins empty. A load of what comes afterward doesn't reach behind that."""
    record = PersistenceSystem()
    record.record_nexus_state(RecordedUnitState.enabled)
    old = record.create_checkpoint()
    record.clear_profile("default")
    record.record_mutation_research_state(RecordedUnitState.enabled)

    new = record.create_checkpoint()

    assert record.detach_profile_chain(new)["checkpoint_ids"] == [new]
    assert record.detach_profile_chain(old)["checkpoint_ids"] == [old]
    record.cleanup()


def test_the_number_goes_on_when_older_checkpoints_have_left_the_memory() -> None:
    """A profile's number is its own. It doesn't start again because other profiles have filled the memory."""
    record = PersistenceSystem()
    record.set_checkpoint_retention(1)
    record.create_profile("other", activate=False)
    record.record_nexus_state(RecordedUnitState.enabled)
    record.create_checkpoint("default")
    record.create_checkpoint("other")
    record.record_nexus_state(RecordedUnitState.disabled)

    third = record.create_checkpoint("default")

    assert record.describe_checkpoint(third)["checkpoint_number"] == 2
    report = record.verify_checkpoint_chain("default")
    assert (report["verdict"], report["dropped_prefix_count"]) == ("truncated_prefix", 1)
    record.cleanup()


def test_an_older_checkpoint_without_a_line_loads_as_before() -> None:
    """A database can still hold checkpoints of Melder 0.2.8353. They count as one line, in the order of their numbers."""
    older = _run(3)
    for item in older:
        del item["line_id"]
        item["record_version"] = "5.1.0"
    newer = _run(1)
    reader = PersistenceSystem()
    reader.insert_cached_items(newer + older)

    assert reader.detach_profile_chain(_ids(older)[-1])["checkpoint_ids"] == _ids(older)
    assert reader.detach_profile_chain(_ids(newer)[-1])["checkpoint_ids"] == _ids(newer)
    reader.cleanup()


@pytest.mark.parametrize("missing", [0, 1])
def test_a_line_with_a_missing_checkpoint_says_so(missing: int) -> None:
    """What a line has lost still shows, at its beginning and in its middle."""
    saved = _run(3)
    del saved[missing]
    reader = PersistenceSystem()
    reader.insert_cached_items(saved)

    assert reader.verify_checkpoint_chain()["verdict"] == ("truncated_prefix" if missing == 0 else "broken")
    reader.cleanup()
