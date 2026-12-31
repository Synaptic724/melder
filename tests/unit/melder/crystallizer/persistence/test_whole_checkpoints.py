"""
What a checkpoint holds, and what checkpoints share (0.2.8356, GitHub #512).

Each checkpoint holds the whole world. To keep that cheap, the profile makes the payload of a unit once, and
checkpoints share it until the unit is recorded anew. So nobody may change a payload, and ending one checkpoint must
leave the others whole.
"""
import gc
import json
import weakref
from typing import Dict, List, Optional

import pytest

from melder.crystallizer.crystals.conduit_crystal import ConduitCrystal
from melder.crystallizer.crystals.nexus_crystal import NexusCrystal
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal
from melder.crystallizer.persistence.persistence_crystal import PersistenceCrystal
from melder.crystallizer.persistence.persistence_profile import PersistenceProfile
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from melder.crystallizer.persistence.record_version import RecordVersion
from tests._older_checkpoints_support import as_an_older_version_wrote_them


class SpellStandIn:
    """Stand in for a spell's crystal. The real one needs a live spell and reads its module."""

    def __init__(self, spell_id: str) -> None:
        """Name the spell, which is its key in the record, too."""
        self.id: str = spell_id
        self.custody_key: str = spell_id
        self.spellbook_id: str = "book"
        self.cleaned: bool = False

    def cleanup(self) -> None:
        """Say that it was ended."""
        self.cleaned = True

    def describe(self) -> Dict[str, object]:
        """Describe it with a nested value, as a real one has them."""
        return {"id": self.id, "module_targets": ["a_module"]}


def _book(name: str = "book") -> SpellbookCrystal:
    """Record one Book."""
    return SpellbookCrystal(spellbook_id=name, frame_name="ops", bind_order=["first"])


# ----------------------------------------------------------------------------------------------------------------------
# The profile makes a payload once
# ----------------------------------------------------------------------------------------------------------------------


def test_what_has_not_changed_is_shared_by_two_captures() -> None:
    """The Book is the same object in both, and the Nexus, which was recorded anew, is another one."""
    profile = PersistenceProfile("p")
    profile.record(_book())
    profile.record(NexusCrystal(configured=True, enabled=False))
    first = profile.capture_whole()
    profile.record(NexusCrystal(configured=True, enabled=True))

    second = profile.capture_whole()

    assert second["spellbook"]["book"] is first["spellbook"]["book"]
    assert (first["nexus"]["root"]["enabled"], second["nexus"]["root"]["enabled"]) == (False, True)
    profile.cleanup()


def test_a_spell_that_moves_gets_a_payload_of_its_own_for_each_location() -> None:
    """Its crystal stays the same when it's parked. The checkpoint before still says that it was active."""
    profile = PersistenceProfile("p")
    profile.record_spell_crystal(SpellStandIn("sha"), active=True)
    active = profile.capture_whole()["spell_crystal"]["sha"]
    profile.record_spell_activity("sha", active=False)

    parked = profile.capture_whole()["spell_crystal"]["sha"]

    assert (active["custody_location"], parked["custody_location"]) == ("active", "inactive")
    profile.cleanup()


def test_whoever_recorded_a_unit_cannot_change_a_capture_afterward() -> None:
    """A twin can still share a nested value with the code that made it."""
    allowed = ["one"]
    profile = PersistenceProfile("p")
    profile.record(NexusCrystal(configured=True, enabled=True, configuration_payload={"allowed": allowed}))
    captured = profile.capture_whole()

    allowed.append("two")

    assert captured["nexus"]["root"]["configuration_payload"] == {"allowed": ["one"]}
    profile.cleanup()


@pytest.mark.parametrize("how", ["removed", "recorded anew", "cleared"])
def test_the_record_lets_go_of_a_crystal_that_is_gone(how: str) -> None:
    """It keeps what the last capture has read. If it kept more, it would grow for as long as the program runs."""
    profile = PersistenceProfile("p")
    spell = SpellStandIn("sha")
    profile.record_spell_crystal(spell, active=True)
    profile.capture_whole()
    held = weakref.ref(spell)
    del spell

    if how == "cleared":
        profile.clear()
    elif how == "removed":
        profile.remove_spell_crystal("sha")
        profile.capture_whole()
    else:
        profile.record_spell_crystal(SpellStandIn("sha"), active=True)
        profile.capture_whole()

    gc.collect()
    assert held() is None
    profile.cleanup()


def test_the_units_come_in_the_order_in_which_the_record_holds_them() -> None:
    """A unit that is recorded anew keeps its place, and a new one goes to the end. A load builds them in this order."""
    record = PersistenceSystem()
    for name in ("b", "a", "c"):
        record.record(_book(name))
    record.record(_book("b"))
    record.record(ConduitCrystal("root", "b", "root", "default", True))

    held = record.checkpoint_replay_data(record.create_checkpoint())

    assert held["journal"] == [
        [1, "spellbook", "b"], [2, "spellbook", "a"], [3, "spellbook", "c"], [4, "conduit", "root"],
    ]
    record.cleanup()


def test_a_checkpoint_grew_with_every_change_before_it() -> None:
    """A journal named each emission, for as long as the program ran, and each checkpoint had its share of it. Now a
    world that has changed 500 times takes as much as one that has changed once."""
    record = PersistenceSystem()
    sizes = []
    for changes in (1, 500):
        for _ in range(changes):
            record.record(NexusCrystal(configured=True, enabled=True))
            record.record_nexus_state(RecordedUnitState.enabled)
            record.record_spell_crystal(SpellStandIn("sha"), active=True)
            record.remove_spell_crystal("sha")
        item = record.cached_item_form(record.create_checkpoint())
        sizes.append(len(json.dumps(item["captured_payloads"])) + len(item))

    assert sizes[0] == sizes[1]
    record.cleanup()


# ----------------------------------------------------------------------------------------------------------------------
# Checkpoints share the payloads
# ----------------------------------------------------------------------------------------------------------------------


def test_ending_one_checkpoint_or_the_profile_leaves_the_others_whole() -> None:
    """The limit ends the oldest one, and `delete_profile` the profile. What they shared stays with the others."""
    record = PersistenceSystem()
    record.set_checkpoint_retention(2)
    record.create_profile("shop")
    record.record(_book())
    dropped, kept, last = (record.create_checkpoint() for _ in range(3))
    before = record.checkpoint_replay_data(kept)
    assert dropped not in record.list_checkpoint_ids()

    record.delete_profile("shop")

    assert record.checkpoint_replay_data(kept) == before
    assert record.checkpoint_replay_data(last)["payloads"]["spellbook"]["book"]["bind_order"] == ["first"]
    record.cleanup()


@pytest.mark.parametrize("read", ["replay_data", "cached_item_form", "imported"])
def test_whoever_reads_a_checkpoint_gets_a_copy(read: str) -> None:
    """Two checkpoints share the Book. Somebody changes what they have read of the first one."""
    record = PersistenceSystem()
    record.record(_book())
    first, second = record.create_checkpoint(), record.create_checkpoint()
    if read == "replay_data":
        payloads = record.checkpoint_replay_data(first)["payloads"]
    else:
        item = record.cached_item_form(first)
        payloads = item["captured_payloads"]
        if read == "imported":
            other = PersistenceSystem()
            other.insert_cached_items([item])

    payloads["spellbook"]["book"]["bind_order"].append("intruder")

    for checkpoint_id in (first, second):
        held = record.checkpoint_replay_data(checkpoint_id)["payloads"]
        assert held["spellbook"]["book"]["bind_order"] == ["first"]
    if read == "imported":
        assert other.checkpoint_replay_data(first)["payloads"]["spellbook"]["book"]["bind_order"] == ["first"]
        other.cleanup()
    record.cleanup()


def test_the_items_for_writing_are_the_shared_ones() -> None:
    """Only the code that writes them gets them, one for each checkpoint, or the one that it asks for."""
    record = PersistenceSystem()
    record.record(_book())
    saved = [record.create_checkpoint(), record.create_checkpoint()]

    first, second = record.items_for_writing()

    assert [first["checkpoint_id"], second["checkpoint_id"]] == saved
    assert first["captured_payloads"]["spellbook"]["book"] is second["captured_payloads"]["spellbook"]["book"]
    assert record.items_for_writing(saved[1]) == [second]
    assert record.cached_item_form(saved[0]) == first
    with pytest.raises(KeyError, match="Known checkpoint ids"):
        record.items_for_writing("unknown")
    record.cleanup()
    assert first["captured_payloads"]["spellbook"]["book"]["bind_order"] == ["first"], "also after the record's end"


# ----------------------------------------------------------------------------------------------------------------------
# A whole checkpoint, and a part of an older version
# ----------------------------------------------------------------------------------------------------------------------


def _saved(changes: int) -> List[Dict[str, object]]:
    """Save as many times, and record one more Book before each."""
    record = PersistenceSystem()
    saved = []
    for number in range(changes):
        record.record(_book("book-{0}".format(number)))
        saved.append(record.cached_item_form(record.create_checkpoint(description="note")))
    record.cleanup()
    return saved


def test_a_whole_checkpoint_says_so_and_names_no_window() -> None:
    """Until 0.2.8355, its description had `sequence_range` and `journal_entry_count`."""
    item = _saved(2)[1]
    checkpoint = PersistenceCrystal.from_cached_item(item)

    assert checkpoint.whole is True
    assert checkpoint.line_id is None
    assert checkpoint.describe() == {
        "checkpoint_id": item["checkpoint_id"], "profile_name": "default", "checkpoint_number": 2,
        "created_at": item["created_at"], "description": "note", "whole": True,
        "captured_counts": {"spellbook": 2}, "twin_custody": "captured",
    }
    with pytest.raises(RuntimeError, match="no journal window"):
        checkpoint.sequence_range
    checkpoint.cleanup()


@pytest.mark.parametrize(("version", "line_id"), [("5.1.0", None), ("5.2.0", "01LINE")])
def test_a_part_is_stored_again_as_it_was(version: str, line_id: Optional[str]) -> None:
    """
    A start reads the parts of an older version from a database and writes them into the folder.

    They keep their version, so the older version can still read them, and nobody takes one for a whole world.
    """
    _first, second = as_an_older_version_wrote_them(_saved(2), version, line_id)
    checkpoint = PersistenceCrystal.from_cached_item(second)

    assert checkpoint.whole is False
    assert checkpoint.to_cached_item() == second
    assert checkpoint.describe()["captured_counts"] == {"spellbook": 1}
    assert checkpoint.describe()["line_id"] == line_id
    checkpoint.cleanup()


@pytest.mark.parametrize("missing", ["journal_segment", "sequence_range"])
def test_a_damaged_part_does_not_pass_for_a_whole_world(missing: str) -> None:
    """Without its window, a part of an older version would look like a whole checkpoint. Loaded alone, it would build
    half a world."""
    part, = as_an_older_version_wrote_them(_saved(1))
    del part[missing]

    with pytest.raises(KeyError, match=missing):
        PersistenceCrystal.from_cached_item(part)


@pytest.mark.parametrize(
    ("window", "version", "reason"),
    [
        ({"journal_segment": []}, "5.2.0", "only one of them"),
        ({"sequence_range": (1, 0)}, "5.2.0", "only one of them"),
        ({}, "5.2.0", "5.2.0 came without a journal_segment"),
        ({"journal_segment": [], "sequence_range": (1, 0)}, None, "came with a journal_segment"),
    ],
)
def test_the_version_and_the_content_have_to_agree(
        window: Dict[str, object],
        version: Optional[str],
        reason: str,
) -> None:
    """Whoever reads a checkpoint later goes by its version, so none is made that says something else than it holds."""
    with pytest.raises(ValueError, match=reason):
        PersistenceCrystal(
            checkpoint_id="01CHECKPOINT", profile_name="default", checkpoint_number=1, description=None,
            captured_payloads={}, record_version=version, **window,
        )


def test_an_older_version_refuses_a_whole_checkpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """It would take two of them for parts of one world, and bring back what was removed in between."""
    item, = _saved(1)
    monkeypatch.setattr(RecordVersion, "CURRENT", "5.2.0")

    with pytest.raises(ValueError, match="newer than this code's 5.2.0.*upgrade melder"):
        PersistenceCrystal.from_cached_item(item)
