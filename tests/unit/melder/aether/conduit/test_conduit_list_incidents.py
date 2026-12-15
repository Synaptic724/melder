"""
Unit tests: `Conduit.list_incidents(*, status=None)` (patch incidents_and_change_records_2026_12_15,
component_patch_conduit_runtime.md section A; Settled Choice 1; story #372, melder 0.2.8335).

WHY THIS EXISTS. Agents read the incidents melder records for a Book through its conduit: detached, read-only
`IncidentRecord`s of the incidents pinned to the conduit's Book, open first. `status` takes None, an `IncidentStatus`
member, or the member's value as a plain str ("open", "acknowledged", "resolved", "suppressed"); another string raises
ValueError naming the four and another type TypeError, both before anything is read. A cleaned conduit raises
RuntimeError first. The read has no dynamic check: an automatic frame has no incident and returns what its manager
holds, nothing.

The conduits are the conftest's, over a stub Book (`_id` "spellbook-1") and a stub frame whose DevOps plane is a
MagicMock, so each test sees exactly the call `list_records` received.
"""
from typing import Tuple, Union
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

    result = conduit_dynamic_normal.list_incidents()

    assert result == ("record-1", "record-2")
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=None)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("open", IncidentStatus.open),
        ("acknowledged", IncidentStatus.acknowledged),
        ("resolved", IncidentStatus.resolved),
        ("suppressed", IncidentStatus.suppressed),
        (IncidentStatus.open, IncidentStatus.open),
        (IncidentStatus.acknowledged, IncidentStatus.acknowledged),
        (IncidentStatus.resolved, IncidentStatus.resolved),
        (IncidentStatus.suppressed, IncidentStatus.suppressed),
    ],
)
def test_list_incidents_filters_by_a_status_given_as_a_member_or_as_its_string(
        conduit_dynamic_normal: Conduit,
        given: Union[str, IncidentStatus],
        expected: IncidentStatus,
) -> None:
    """The four strings and the four members filter alike: the manager receives the member."""
    reader = _records_reader(conduit_dynamic_normal)

    conduit_dynamic_normal.list_incidents(status=given)

    reader.assert_called_once_with(spellbook_id="spellbook-1", status=expected)
    assert reader.call_args.kwargs["status"] is expected


@pytest.mark.parametrize("given", ["OPEN", "closed", "", "open "])
def test_list_incidents_refuses_another_string_before_anything_is_read(
        conduit_dynamic_normal: Conduit,
        given: str,
) -> None:
    """A string that is not one of the four raises ValueError naming them; the manager is never asked."""
    reader = _records_reader(conduit_dynamic_normal)

    with pytest.raises(ValueError) as raised:
        conduit_dynamic_normal.list_incidents(status=given)

    message = str(raised.value)
    for value in ("'open'", "'acknowledged'", "'resolved'", "'suppressed'"):
        assert value in message
    reader.assert_not_called()


@pytest.mark.parametrize("given", [1, 3.0, True, b"open", ("open",)])
def test_list_incidents_refuses_a_status_of_another_type_before_anything_is_read(
        conduit_dynamic_normal: Conduit,
        given: object,
) -> None:
    """A status that is neither None, a member nor a str raises TypeError naming its type; nothing is read."""
    reader = _records_reader(conduit_dynamic_normal)

    with pytest.raises(TypeError, match=type(given).__name__):
        conduit_dynamic_normal.list_incidents(status=given)

    reader.assert_not_called()


def test_list_incidents_on_a_cleaned_conduit_raises_before_anything_is_read(
        conduit_dynamic_normal: Conduit,
) -> None:
    """A cleaned conduit raises RuntimeError at once, even for a bad status; the manager is never asked."""
    reader = _records_reader(conduit_dynamic_normal)
    conduit_dynamic_normal._cleaned = True
    try:
        with pytest.raises(RuntimeError):
            conduit_dynamic_normal.list_incidents(status="bogus")
    finally:
        conduit_dynamic_normal._cleaned = False

    reader.assert_not_called()


def test_list_incidents_reads_in_an_automatic_frame_too(conduit_normal: Conduit) -> None:
    """No dynamic check: an automatic conduit reads its Book's records the same way (its manager holds none)."""
    reader = conduit_normal._aetheric_frame.dev_ops_manager.incident_manager.list_records
    empty: Tuple[object, ...] = ()
    reader.return_value = empty

    assert conduit_normal.list_incidents() == ()
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=None)


def test_a_lesser_conduit_lists_its_roots_book(conduit_lesser: Conduit) -> None:
    """A lesser conduit shares its root's Book, so it lists that Book's records."""
    reader = _records_reader(conduit_lesser)

    assert conduit_lesser.list_incidents(status="open") == ("record-1", "record-2")
    reader.assert_called_once_with(spellbook_id="spellbook-1", status=IncidentStatus.open)
