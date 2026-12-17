"""
Unit tests: `Conduit._list_incidents(status)` (patch incidents_and_change_records_2026_12_15,
component_patch_conduit_runtime.md section A; Settled Choice 1; story #372, melder 0.2.8335). Until ticket #380 (patch
devops_room_commands_2026_12_17, melder 0.2.8338) it was the public `Conduit.list_incidents(*, status=None)`; agents
now reach it as the `devops_list_incidents` command of a Nexus capability or codegen room.

WHY THIS EXISTS. Agents read the incidents melder records for a Book through a room command that reads its conduit:
detached, read-only `IncidentRecord`s of the incidents pinned to the conduit's Book, open first. `status` reaches the
conduit as None or an `IncidentStatus` member: the room's `RiftDevOpsSystem` takes the member's value as a plain str
("open", "acknowledged", "resolved", "suppressed") and refuses another string or another type before the conduit is
touched, and those refusals are tested in tests/unit/melder/aether/test_rift_devops_system.py. A cleaned conduit
raises RuntimeError first. The read has no dynamic check: an automatic frame has no incident and returns what its
manager holds, nothing.

The conduits are the conftest's, over a stub Book (`_id` "spellbook-1") and a stub frame whose DevOps plane is a
MagicMock, so each test sees exactly the call `list_records` received.
"""
from typing import Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.conduit.conduit import Conduit


def _records_reader(conduit: Conduit) -> MagicMock:
    """
    Return the stub frame's `list_records` after giving it a fixed answer.

    Args:
        conduit: A conftest conduit over the stub frame.

    Returns:
        MagicMock: `conduit._aetheric_frame.dev_ops_manager.incident_manager.list_records`.
    """
    reader: MagicMock = conduit._aetheric_frame.dev_ops_manager.incident_manager.list_records
    reader.return_value = ("record-1", "record-2")
    return reader


def test_list_incidents_returns_the_books_records_from_the_frames_incident_manager(
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    With no status, the records of the incidents pinned to the conduit's Book are returned as the manager hands them
    out (open first, detached); the Book is the one the conduit holds at the call.
    """
    reader = _records_reader(conduit_dynamic_normal)

    result = conduit_dynamic_normal._list_incidents(None)

    assert result == ("record-1", "record-2")
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=None)


@pytest.mark.parametrize(
    "status",
    [IncidentStatus.open, IncidentStatus.acknowledged, IncidentStatus.resolved, IncidentStatus.suppressed],
)
def test_list_incidents_filters_by_a_status_member(
        conduit_dynamic_normal: Conduit,
        status: IncidentStatus,
) -> None:
    """
    Each of the four members filters: the manager receives that member. (A status given as its str value is taken as
    the member by the room's DevOps system, before the conduit: tests/unit/melder/aether/test_rift_devops_system.py.)
    """
    reader = _records_reader(conduit_dynamic_normal)

    conduit_dynamic_normal._list_incidents(status)

    reader.assert_called_once_with(spellbook_id="spellbook-1", status=status)
    assert reader.call_args.kwargs["status"] is status


def test_list_incidents_on_a_cleaned_conduit_raises_before_anything_is_read(
        conduit_dynamic_normal: Conduit,
) -> None:
    """A cleaned conduit raises RuntimeError at once; the manager is never asked."""
    reader = _records_reader(conduit_dynamic_normal)
    conduit_dynamic_normal._cleaned = True
    try:
        with pytest.raises(RuntimeError):
            conduit_dynamic_normal._list_incidents(IncidentStatus.open)
    finally:
        conduit_dynamic_normal._cleaned = False

    reader.assert_not_called()


def test_list_incidents_reads_in_an_automatic_frame_too(conduit_normal: Conduit) -> None:
    """No dynamic check: an automatic conduit reads its Book's records the same way (its manager holds none)."""
    reader = conduit_normal._aetheric_frame.dev_ops_manager.incident_manager.list_records
    empty: Tuple[object, ...] = ()
    reader.return_value = empty

    assert conduit_normal._list_incidents(None) == ()
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=None)


def test_a_lesser_conduit_lists_its_roots_book(conduit_lesser: Conduit) -> None:
    """A lesser conduit shares its root's Book, so it lists that Book's records."""
    reader = _records_reader(conduit_lesser)

    assert conduit_lesser._list_incidents(IncidentStatus.open) == ("record-1", "record-2")
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=IncidentStatus.open)
