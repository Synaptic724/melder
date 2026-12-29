"""
A load takes the checkpoint that it's asked for, and nothing that another run saved beside it (0.2.8354, GitHub #510).

Programs that share a profile save into one folder, and so do two runs of one program. Each of them counts its
checkpoints from 1. A load took every checkpoint of the profile whose number wasn't higher, so it mixed the worlds of
several runs.

Since 0.2.8356 (GitHub #512), a checkpoint holds the whole world, so a load takes it alone. The parts of an older
version still say which line of saves they belong to, and a load follows that line.
"""
from typing import Dict, List, Optional

import pytest

from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from tests._older_checkpoints_support import as_an_older_version_wrote_them


def _run(count: int, name: str = "run") -> List[Dict[str, object]]:
    """
    Play one program that saves several times and ends.

    Args:
        count: How many checkpoints it saves. It records one more Book before each.
        name: What its Books are called.

    Returns:
        List[Dict[str, object]]: What lies in the folder afterward, oldest first.
    """
    record = PersistenceSystem()
    saved = []
    for number in range(count):
        record.record(SpellbookCrystal(spellbook_id="{0}-{1}".format(name, number), frame_name=name))
        saved.append(record.cached_item_form(record.create_checkpoint()))
    record.cleanup()
    return saved


def _older_run(count: int, line_id: Optional[str], version: str = "5.2.0") -> List[Dict[str, object]]:
    """Play the same with an older version, whose checkpoints hold only what has changed."""
    return as_an_older_version_wrote_them(_run(count, line_id or "older"), version, line_id)


def _ids(saved: List[Dict[str, object]]) -> List[str]:
    """Name the checkpoints."""
    return [str(item["checkpoint_id"]) for item in saved]


def test_a_load_takes_one_whole_checkpoint_and_nothing_beside_it() -> None:
    """Two programs have saved under one profile. Each checkpoint is enough by itself, also an older one."""
    first, second = _run(3, "first"), _run(2, "second")
    reader = PersistenceSystem()
    reader.insert_cached_items(first + second)

    for item in first + second:
        needed = reader.detach_profile_chain(item["checkpoint_id"])
        assert needed["checkpoint_ids"] == [item["checkpoint_id"]]
        assert needed["chain"][0]["payloads"] == item["captured_payloads"]
    assert reader.verify_checkpoint_chain()["last_checkpoint_id"] == _ids(second)[-1]
    reader.cleanup()


def test_a_load_mixed_the_worlds_of_two_programs() -> None:
    """Each program of an older version gets its own parts back, whatever the other one has saved beside them."""
    first, second = _older_run(3, "01FIRST"), _older_run(2, "01SECOND")
    reader = PersistenceSystem()
    reader.insert_cached_items(first + second)

    assert reader.detach_profile_chain(_ids(second)[-1])["checkpoint_ids"] == _ids(second)
    assert reader.detach_profile_chain(_ids(first)[-1])["checkpoint_ids"] == _ids(first)
    assert reader.detach_profile_chain(_ids(first)[1])["checkpoint_ids"] == _ids(first)[:2], "up to the one asked for"
    reader.cleanup()


def test_the_checkpoints_of_a_second_run_counted_as_broken() -> None:
    """The report is about the line of the newest part, and names that one. The other runs don't disturb it."""
    first, second = _older_run(3, "01FIRST"), _older_run(2, "01SECOND")
    reader = PersistenceSystem()
    reader.insert_cached_items(second + first)

    report = reader.verify_checkpoint_chain()

    assert report["verdict"] == "intact"
    assert report["restorable"] is True
    assert report["ledger_count"] == 2
    assert report["last_checkpoint_id"] == _ids(second)[-1], "made last, although it came into memory first"
    reader.cleanup()


@pytest.mark.parametrize("older_first", [True, False])
def test_the_parts_of_an_older_version_never_mix_with_a_whole_checkpoint(older_first: bool) -> None:
    """Neither the parts of 0.2.8353 nor whole checkpoints carry a line. The newest one still decides alone what a load
    needs, whichever of the two it is."""
    if older_first:
        older, whole = _older_run(3, None, "5.1.0"), _run(1)
    else:
        whole, older = _run(1), _older_run(3, None, "5.1.0")
    reader = PersistenceSystem()
    reader.insert_cached_items(whole + older)

    assert reader.detach_profile_chain(_ids(older)[-1])["checkpoint_ids"] == _ids(older)
    assert reader.detach_profile_chain(_ids(whole)[-1])["checkpoint_ids"] == _ids(whole)
    report = reader.verify_checkpoint_chain()
    assert report["last_checkpoint_id"] == (_ids(whole) if older_first else _ids(older))[-1]
    assert (report["verdict"], report["ledger_count"]) == ("intact", 1 if older_first else 3)
    reader.cleanup()


def test_a_program_that_goes_on_after_loading_counts_its_own_checkpoints() -> None:
    """It has an older checkpoint in memory, and records its world anew. Its first save is number 1 again."""
    record = PersistenceSystem()
    record.insert_cached_items(_run(3))
    record.record_nexus_state(RecordedUnitState.enabled)

    own = record.create_checkpoint()

    assert record.describe_checkpoint(own)["checkpoint_number"] == 1
    assert record.detach_profile_chain(own)["checkpoint_ids"] == [own]
    assert record.verify_checkpoint_chain()["last_checkpoint_id"] == own
    record.cleanup()


def test_a_cleared_profile_brought_its_old_world_back() -> None:
    """After `clear_profile`, the record begins empty. A load of what comes afterward doesn't reach behind that."""
    record = PersistenceSystem()
    record.record_nexus_state(RecordedUnitState.enabled)
    old = record.create_checkpoint()
    record.clear_profile("default")
    record.record_mutation_research_state(RecordedUnitState.enabled)

    new = record.create_checkpoint()

    assert set(record.detach_profile_chain(new)["chain"][0]["payloads"]) == {"mutation_research_state"}
    assert set(record.detach_profile_chain(old)["chain"][0]["payloads"]) == {"nexus_state"}
    record.cleanup()


def test_the_number_goes_on_when_older_checkpoints_have_left_the_memory() -> None:
    """A profile's number is its own. It doesn't start again because other profiles have filled the memory."""
    record = PersistenceSystem()
    record.set_checkpoint_retention(1)
    record.create_profile("other", activate=False)
    record.create_checkpoint("default")
    record.create_checkpoint("other")

    third = record.create_checkpoint("default")

    assert record.describe_checkpoint(third)["checkpoint_number"] == 2
    assert record.verify_checkpoint_chain("default")["verdict"] == "intact"
    record.cleanup()


@pytest.mark.parametrize("missing", [0, 1])
def test_a_line_with_a_missing_part_says_so(missing: int) -> None:
    """What a line has lost still shows, at its beginning and in its middle."""
    saved = _older_run(3, "01LINE")
    del saved[missing]
    reader = PersistenceSystem()
    reader.insert_cached_items(saved)

    assert reader.verify_checkpoint_chain()["verdict"] == ("truncated_prefix" if missing == 0 else "broken")
    reader.cleanup()
