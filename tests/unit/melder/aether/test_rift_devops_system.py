"""
Unit tests: `RiftDevOpsSystem`, the DevOps object a capability or codegen room owns (ticket #380, patch
devops_room_commands_2026_12_17, component_patch_rift_devops_system.md "Before/after behavior"; melder
0.2.8338).

WHY THIS EXISTS. Agents reach DevOps through room commands: `devops_list_incidents` lists the incidents of one
conduit's Book and `devops_validate_pending` runs the full checks that notches and late binds left owed there. The
room's `RiftDevOpsSystem` holds those commands' argument contracts and calls the conduit. `list_incidents` takes
`status` as None, an `IncidentStatus` member or one of the four values as a str, and hands the conduit's
`_list_incidents` the member; `validate_pending` takes `spell_ids` as None or a list or tuple of non-empty str and hands
it to the conduit's `_validate_pending` as given. A bad argument is refused, in the command's own words, before the
conduit is touched; both return what the conduit returned. Until #380 these checks lived on the public
`Conduit.list_incidents` and `Conduit.validate_pending` (0.2.8335), whose argument tests moved here with the new
messages.

THE DOUBLES. The conduit is `_RecordingConduit`, a stand-in at the collaborator boundary: it answers the two private
reads with fixed values and records every call, so a test sees exactly what reached the conduit, or that nothing did.
The incident records it answers are real `IncidentRecord` values.
"""
from collections.abc import Iterator
from typing import List, Optional, Sequence, Tuple, Union

import pytest

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.nexus.rift.rift_space.devops_system.rift_devops_system import RiftDevOpsSystem


def _incident_record(incident_id: str, *, status: str) -> IncidentRecord:
    """
    Build one detached `validation_required` record of the stand-in conduit's Book.

    Args:
        incident_id: The record's incident id; its lineage and spell ids are derived from it.
        status: Its status value; a "resolved" record carries a resolution time and "validated".

    Returns:
        IncidentRecord: The record, pinned to Book "spellbook-1".
    """
    resolved = status == "resolved"
    return IncidentRecord(
        incident_id=incident_id, kind="validation_required", severity="warning", status=status, summary="owed",
        spellbook_id="spellbook-1", spell_index_id=f"{incident_id}-lineage", root_ids=(f"{incident_id}-spell",),
        conduit_ids=("conduit-1",), change_id="tx-1", found_by=None, root_cause_code=None, root_cause_details=None,
        root_incident_id=None, dependent_incident_ids=(), occurrence_count=1, opened_at=1.0, last_seen_at=1.0,
        resolved_at=2.0 if resolved else None, resolved_by="validated" if resolved else None, details={},
    )


class _RecordingConduit:
    """
    Stand-in conduit at the DevOps system's collaborator boundary.

    Contract:
        - `_list_incidents(status)` records ("_list_incidents", status) and returns `records`, the same tuple object
          every call.
        - `_validate_pending(spell_ids)` records ("_validate_pending", spell_ids) and returns `passed`, the same tuple
          object every call.
        - `calls` holds every call in order: empty when nothing reached the conduit.
    """

    def __init__(self) -> None:
        """
        Set the fixed answers and an empty call log.

        Returns:
            None.
        """
        self.records: Tuple[IncidentRecord, ...] = (
            _incident_record("inc-1", status="open"),
            _incident_record("inc-2", status="resolved"),
        )
        self.passed: Tuple[str, ...] = ("spell-a", "spell-b")
        self.calls: List[Tuple[str, object]] = []

    def _list_incidents(self, status: Optional[IncidentStatus]) -> Tuple[IncidentRecord, ...]:
        """
        Record the read and answer the fixed records.

        Args:
            status: The member the DevOps system passed, or None for every status.

        Returns:
            Tuple[IncidentRecord, ...]: `records`.
        """
        self.calls.append(("_list_incidents", status))
        return self.records

    def _validate_pending(self, spell_ids: Optional[Sequence[str]]) -> Tuple[str, ...]:
        """
        Record the check and answer the fixed passed spell ids.

        Args:
            spell_ids: The spell ids the DevOps system passed, or None for every pending lineage.

        Returns:
            Tuple[str, ...]: `passed`.
        """
        self.calls.append(("_validate_pending", spell_ids))
        return self.passed


def _status_value_refusal(status: str) -> str:
    """
    Return the ValueError message `list_incidents` gives a str that is not one of the four status values.

    Args:
        status: The refused str.

    Returns:
        str: The message, in the `devops_list_incidents` command's words.
    """
    return (
        "devops_list_incidents(status=...) takes None, an IncidentStatus member or one of 'open', 'acknowledged', "
        f"'resolved', 'suppressed'; got {status!r}."
    )


def _status_type_refusal(status: object) -> str:
    """
    Return the TypeError message `list_incidents` gives a status that is neither None, a member nor a str.

    Args:
        status: The refused value.

    Returns:
        str: The message, naming the value's type.
    """
    return (
        "devops_list_incidents(status=...) takes None, an IncidentStatus member or its value as a str; got "
        f"{type(status).__name__}."
    )


@pytest.fixture()
def devops_system() -> Iterator[RiftDevOpsSystem]:
    """
    A live DevOps system of room "space-1" in Rift "rift-1", cleaned after the test.

    Yields:
        RiftDevOpsSystem: The system under test; a test that cleans it itself leaves the teardown a second, no-op
        cleanup.
    """
    system = RiftDevOpsSystem(rift_id="rift-1", space_id="space-1")
    yield system
    system.cleanup()


@pytest.fixture()
def conduit() -> _RecordingConduit:
    """
    A fresh stand-in conduit.

    Returns:
        _RecordingConduit: The conduit, with an empty call log.
    """
    return _RecordingConduit()


@pytest.mark.parametrize(
    ("rift_id", "space_id"),
    [
        pytest.param("", "space-1", id="empty-rift-id"),
        pytest.param("rift-1", "", id="empty-space-id"),
    ],
)
def test_an_empty_rift_or_room_id_is_refused(rift_id: str, space_id: str) -> None:
    """
    Contract: a DevOps system belongs to one room of one Rift, so an empty Rift id or an empty room id raises
    ValueError at construction.

    Args:
        rift_id: The owning Rift's id.
        space_id: The owning room's id.

    Returns:
        None.
    """
    with pytest.raises(ValueError):
        RiftDevOpsSystem(rift_id=rift_id, space_id=space_id)


def test_the_devops_system_id_is_a_stable_non_empty_str_of_its_own(devops_system: RiftDevOpsSystem) -> None:
    """
    Contract: `devops_system_id` is a non-empty str, the same on every read, and another room's DevOps system has
    another one.

    Args:
        devops_system: The system of room "space-1".

    Returns:
        None.
    """
    other_system = RiftDevOpsSystem(rift_id="rift-2", space_id="space-2")
    try:
        first_read = devops_system.devops_system_id
        other_id = other_system.devops_system_id
    finally:
        other_system.cleanup()

    assert isinstance(first_read, str) and first_read != ""
    assert devops_system.devops_system_id == first_read
    assert other_id != first_read


def test_the_rift_and_room_ids_are_the_ones_given_and_refused_after_cleanup(
        devops_system: RiftDevOpsSystem,
) -> None:
    """
    Contract: `rift_id` and `space_id` answer the ids the system was built with, and raise RuntimeError once the
    system is cleaned.

    Args:
        devops_system: The system of room "space-1" in Rift "rift-1".

    Returns:
        None.
    """
    assert (devops_system.rift_id, devops_system.space_id) == ("rift-1", "space-1")

    devops_system.cleanup()

    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        devops_system.rift_id
    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        devops_system.space_id


def test_list_incidents_with_no_status_lists_every_status(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
) -> None:
    """
    Contract: with no status the conduit is asked once, with None, and what it listed comes back unchanged.

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.

    Returns:
        None.
    """
    result = devops_system.list_incidents(conduit)

    assert conduit.calls == [("_list_incidents", None)]
    assert result is conduit.records


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        pytest.param("open", IncidentStatus.open, id="str-open"),
        pytest.param("acknowledged", IncidentStatus.acknowledged, id="str-acknowledged"),
        pytest.param("resolved", IncidentStatus.resolved, id="str-resolved"),
        pytest.param("suppressed", IncidentStatus.suppressed, id="str-suppressed"),
        pytest.param(IncidentStatus.open, IncidentStatus.open, id="member-open"),
        pytest.param(IncidentStatus.acknowledged, IncidentStatus.acknowledged, id="member-acknowledged"),
        pytest.param(IncidentStatus.resolved, IncidentStatus.resolved, id="member-resolved"),
        pytest.param(IncidentStatus.suppressed, IncidentStatus.suppressed, id="member-suppressed"),
    ],
)
def test_list_incidents_hands_the_conduit_the_member_for_a_status_value_or_member(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: Union[str, IncidentStatus],
        expected: IncidentStatus,
) -> None:
    """
    Contract: the four values and the four members filter alike - the conduit's `_list_incidents` receives the member
    itself, never the str - and its records come back unchanged. (Moved from the tests of `Conduit.list_incidents`,
    #380.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The status as the command's caller gave it.
        expected: The member the conduit must receive.

    Returns:
        None.
    """
    result = devops_system.list_incidents(conduit, status=given)

    assert conduit.calls == [("_list_incidents", expected)]
    assert conduit.calls[0][1] is expected
    assert result is conduit.records


@pytest.mark.parametrize("given", ["OPEN", "closed", "", "open "])
def test_list_incidents_refuses_another_string_before_touching_the_conduit(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: str,
) -> None:
    """
    Contract: a str that is not one of the four values - case and spacing count - raises ValueError naming the four
    and the value given; the conduit is never asked. (Moved from the tests of `Conduit.list_incidents`, #380, with
    the command's wording.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The refused str.

    Returns:
        None.
    """
    with pytest.raises(ValueError) as raised:
        devops_system.list_incidents(conduit, status=given)

    assert str(raised.value) == _status_value_refusal(given)
    assert conduit.calls == []


@pytest.mark.parametrize(
    "given",
    [
        pytest.param(1, id="int"),
        pytest.param(3.0, id="float"),
        pytest.param(True, id="bool"),
        pytest.param(b"open", id="bytes"),
        pytest.param(("open",), id="tuple"),
    ],
)
def test_list_incidents_refuses_a_status_of_another_type_before_touching_the_conduit(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: object,
) -> None:
    """
    Contract: a status that is neither None, a member nor a str raises TypeError naming its type; the conduit is never
    asked. (Moved from the tests of `Conduit.list_incidents`, #380, with the command's wording.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The refused value.

    Returns:
        None.
    """
    with pytest.raises(TypeError) as raised:
        devops_system.list_incidents(conduit, status=given)

    assert str(raised.value) == _status_type_refusal(given)
    assert conduit.calls == []


@pytest.mark.parametrize(
    "given",
    [
        pytest.param(None, id="none"),
        pytest.param([], id="empty-list"),
        pytest.param(["spell-a"], id="list"),
        pytest.param(("spell-a", "spell-b"), id="tuple"),
    ],
)
def test_validate_pending_hands_the_conduit_its_spell_ids_as_given(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: Optional[Sequence[str]],
) -> None:
    """
    Contract: None, an empty list, a list and a tuple of spell ids pass the check and reach the conduit's
    `_validate_pending` as the very object given, once; the spell ids its check passed come back unchanged.

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The accepted `spell_ids`.

    Returns:
        None.
    """
    result = devops_system.validate_pending(conduit, spell_ids=given)

    assert conduit.calls == [("_validate_pending", given)]
    assert conduit.calls[0][1] is given
    assert result is conduit.passed


@pytest.mark.parametrize(
    ("given", "type_name"),
    [
        pytest.param("lin-a-1", "str", id="a-single-id-as-str"),
        pytest.param({"lin-a-1"}, "set", id="set"),
        pytest.param({"lin-a-1": True}, "dict", id="dict"),
        pytest.param(7, "int", id="int"),
    ],
)
def test_validate_pending_refuses_spell_ids_that_are_not_a_sequence_of_ids_before_touching_the_conduit(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: object,
        type_name: str,
) -> None:
    """
    Contract: a str - a single id is a common slip - and anything that is not a sequence raise TypeError naming the
    type given; the conduit is never asked. (Moved from the tests of `Conduit.validate_pending`, #380, with the
    command's wording.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The refused `spell_ids`.
        type_name: The type name the message ends with.

    Returns:
        None.
    """
    with pytest.raises(TypeError) as raised:
        devops_system.validate_pending(conduit, spell_ids=given)

    assert str(raised.value) == (
        "devops_validate_pending(spell_ids=...) takes None or a sequence of spell ids (a list or tuple of str); got "
        f"{type_name}."
    )
    assert conduit.calls == []


@pytest.mark.parametrize(
    ("given", "entry_text"),
    [
        pytest.param(["lin-a-1", 7], "int (7)", id="int-entry"),
        pytest.param(("lin-a-1", None), "NoneType (None)", id="none-entry"),
        pytest.param([b"lin-a-1"], "bytes (b'lin-a-1')", id="bytes-entry"),
    ],
)
def test_validate_pending_refuses_an_entry_that_is_not_a_str_before_touching_the_conduit(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: Sequence[object],
        entry_text: str,
) -> None:
    """
    Contract: an entry that is not a str raises TypeError naming its type and its value; the conduit is never asked.
    (Moved from the tests of `Conduit.validate_pending`, #380, with the command's wording.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The refused `spell_ids`.
        entry_text: The "<type> (<repr>)" text the message ends with.

    Returns:
        None.
    """
    with pytest.raises(TypeError) as raised:
        devops_system.validate_pending(conduit, spell_ids=given)

    assert str(raised.value) == f"devops_validate_pending(spell_ids=...) takes spell ids as str; got {entry_text}."
    assert conduit.calls == []


@pytest.mark.parametrize(
    "given",
    [
        pytest.param(["lin-a-1", ""], id="list"),
        pytest.param(("",), id="tuple"),
    ],
)
def test_validate_pending_refuses_an_empty_spell_id_before_touching_the_conduit(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
        given: Sequence[str],
) -> None:
    """
    Contract: an empty spell id raises ValueError saying which ids to pass; the conduit is never asked. (Moved from the
    tests of `Conduit.validate_pending`, #380, with the command's wording.)

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.
        given: The refused `spell_ids`.

    Returns:
        None.
    """
    with pytest.raises(ValueError) as raised:
        devops_system.validate_pending(conduit, spell_ids=given)

    assert str(raised.value) == (
        "devops_validate_pending(spell_ids=...) got an empty spell id; pass the spell_id bind, bind_inactive or "
        "notch_spell named."
    )
    assert conduit.calls == []


def test_cleanup_is_idempotent(devops_system: RiftDevOpsSystem) -> None:
    """
    Contract: cleanup marks the system cleaned, and a second cleanup returns quietly.

    Args:
        devops_system: The system under test.

    Returns:
        None.
    """
    devops_system.cleanup()
    devops_system.cleanup()

    assert devops_system.cleaned is True


def test_after_cleanup_every_method_raises_and_the_conduit_is_not_touched(
        devops_system: RiftDevOpsSystem,
        conduit: _RecordingConduit,
) -> None:
    """
    Contract: a cleaned system refuses use (`check_cleaned`): its id, `list_incidents` and `validate_pending` raise
    RuntimeError, and neither call reaches the conduit - even with arguments the live system accepts.

    Args:
        devops_system: The system under test.
        conduit: The stand-in conduit.

    Returns:
        None.
    """
    devops_system.cleanup()

    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        devops_system.devops_system_id
    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        devops_system.list_incidents(conduit, status=None)
    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        devops_system.validate_pending(conduit, spell_ids=None)

    assert conduit.calls == []
