"""
Unit tests: the DevOps room commands on the room command systems (ticket #380, patch devops_room_commands_2026_12_17,
component_patch_riftspace_command_surface.md; melder 0.2.8338).

WHY THIS EXISTS. Agents reach DevOps through room commands, the flat verbs a harness hands them as tools. The base
`CommandSystem` carries `devops_list_incidents` and `devops_validate_pending`, and each room lists what fits it: the
capability and codegen rooms list both - notches happen in both, through a codegen room's code and through the live
conduits a capability room hands out - and the static room neither, each right before the help commands
`describe_commands` and `describe_command`, which stay last. A command resolves its conduit with the room's own lookup
(raw-runtime access, the frame's command enablement, the conduit command ACL) and then calls the room's attached
`RiftDevOpsSystem`; with none attached it raises RuntimeError. `run_command` refuses a name its room does not list.
`describe_commands()` and `tool_definitions()` show the listed commands, `status` as an enum of the four values and
`spell_ids` as an array of strings. In the same change `Conduit.list_incidents` and `Conduit.validate_pending` left
Conduit's public surface.

THE DOUBLES. Each command system is the real room class built over small doubles of its Rift (one command projection,
the room's default frame "ops", and the Nexus-frame lookup) and of its room (no Rift gate and no memory system, so a
command runs without admission or memory records). Its class-level Aether handle is patched to an Aether double that
answers `_RecordingConduit`, a stand-in conduit at the collaborator boundary, which the frame's ACL names
"ops-conduit". The capability and codegen command systems get a real `RiftDevOpsSystem` attached, as their rooms
attach one; the static one gets none, as its room builds none.
"""
import json
import threading
from collections.abc import Iterator
from typing import Callable, ClassVar, Dict, List, Optional, Sequence, Tuple, Type

import pytest

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.conduit.conduit import Conduit
from melder.nexus.rift.command_system.capability_command_system import CapabilityCommandSystem
from melder.nexus.rift.command_system.codegen_command_system import CodegenCommandSystem
from melder.nexus.rift.command_system.command_system import CommandSystem
from melder.nexus.rift.command_system.static_command_system import StaticCommandSystem
from melder.nexus.rift.rift_space.devops_system.rift_devops_system import RiftDevOpsSystem


def _incident_record(incident_id: str, *, status: str) -> IncidentRecord:
    """
    Build one detached `validation_required` record of the stand-in conduit's Book.

    Args:
        incident_id: The record's incident id; its lineage and spell ids are derived from it.
        status: Its status value.

    Returns:
        IncidentRecord: The record, pinned to Book "spellbook-1".
    """
    return IncidentRecord(
        incident_id=incident_id, kind="validation_required", severity="warning", status=status, summary="owed",
        spellbook_id="spellbook-1", spell_index_id=f"{incident_id}-lineage", root_ids=(f"{incident_id}-spell",),
        conduit_ids=("ops-conduit",), change_id="tx-1", found_by=None, root_cause_code=None, root_cause_details=None,
        root_incident_id=None, dependent_incident_ids=(), occurrence_count=1, opened_at=1.0, last_seen_at=1.0,
        resolved_at=None, resolved_by=None, details={},
    )


class _RecordingConduit:
    """
    Stand-in conduit at the room's collaborator boundary: the two private reads the room's DevOps system calls.

    Contract:
        - `_list_incidents(status)` records ("_list_incidents", status) and returns `records`.
        - `_validate_pending(spell_ids)` records ("_validate_pending", spell_ids), runs `during_check` when one is
          set, and returns `passed`.
        - `calls` holds every call in order: empty when nothing reached the conduit.
    """

    def __init__(self) -> None:
        """
        Set the fixed answers, an empty call log and no step inside the check.

        Returns:
            None.
        """
        self.records: Tuple[IncidentRecord, ...] = (
            _incident_record("inc-1", status="open"),
            _incident_record("inc-2", status="acknowledged"),
        )
        self.passed: Tuple[str, ...] = ("spell-a",)
        self.calls: List[Tuple[str, object]] = []
        self.during_check: Optional[Callable[[], None]] = None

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
        Record the check, run the step inside it when one is set, and answer the fixed passed ids.

        Args:
            spell_ids: The spell ids the DevOps system passed, or None for every pending lineage.

        Returns:
            Tuple[str, ...]: `passed`.
        """
        self.calls.append(("_validate_pending", spell_ids))
        if self.during_check is not None:
            self.during_check()
        return self.passed


class _AccessSurfaceDouble:
    """
    The compiled command ACL of frame "ops" as a command system's checks read it.

    Contract:
        - `command_frame_enabled` gates every command on the frame; `enabled_conduit_ids` names the conduits a
          command may reach. Tests change both to move a conduit out of the room's reach.
    """

    def __init__(self) -> None:
        """
        Open the frame to commands and put "ops-conduit" in reach.

        Returns:
            None.
        """
        self.command_frame_enabled: bool = True
        self.enabled_conduit_ids: Tuple[str, ...] = ("ops-conduit",)
        self.enabled_spell_index_ids: Tuple[str, ...] = ()

    def allows_command_conduit(self, conduit_id: str) -> bool:
        """Answer as the compiled surface does: whether the conduit is among the enabled ones."""
        return conduit_id in self.enabled_conduit_ids

    def allows_command_spell_index(self, spell_index_id: str) -> bool:
        """Answer as the compiled surface does: whether the index is among the enabled ones."""
        return spell_index_id in self.enabled_spell_index_ids


class _CommandProjectionDouble:
    """
    One frame's command projection: the compiled ACL the command system's checks read.
    """

    def __init__(self, access_surface: _AccessSurfaceDouble) -> None:
        """
        Hold the frame's compiled ACL.

        Args:
            access_surface: The frame's compiled ACL.

        Returns:
            None.
        """
        self.compiled_access_surface: _AccessSurfaceDouble = access_surface


class _RiftDouble:
    """
    The Rift a command system is built over: its command projection, its default frame "ops" and its Nexus-frame
    lookup.

    Contract:
        - Every frame name answers the one projection; tests only name "ops".
        - `get_nexus_frame` answers "nexus-root", so the shared `get_nexus_frame` command - which holds the command
          lock - can run as another command of the room.
    """

    def __init__(self, access_surface: _AccessSurfaceDouble) -> None:
        """
        Build the one command projection over the given ACL.

        Args:
            access_surface: The compiled ACL its one projection carries.

        Returns:
            None.
        """
        self._projection: _CommandProjectionDouble = _CommandProjectionDouble(access_surface)

    def _get_required_command_projection(self, frame_name: str) -> _CommandProjectionDouble:
        """
Answer the one projection, whatever frame is named.

        Args:
            frame_name: The frame whose projection is asked for.

        Returns:
            _CommandProjectionDouble: The one projection.
        """
        return self._projection

    def _get_default_runtime_frame_name(self) -> str:
        """
Name the room's default frame.

        Returns:
            str: "ops", the room's default frame.
        """
        return "ops"

    def get_nexus_frame(self, frame_name: Optional[str] = None) -> str:
        """
Answer the stand-in root of a Nexus frame.

        Args:
            frame_name: The Nexus frame asked for; unused.

        Returns:
            str: "nexus-root".
        """
        return "nexus-root"


class _RoomDouble:
    """
    The room a command system belongs to: its id, and no Rift gate, memory system or action hooks.
    """

    def __init__(self) -> None:
        """
        Set the room id, with no Rift gate and no memory system.

        Returns:
            None.
        """
        self.space_id: str = "space-1"
        self.rift_gate: None = None
        self.memory_system: None = None


class _AetherDouble:
    """
    The Aether a command system's conduit lookup reads.

    Contract:
        - `get_conduit_by_id` answers the one stand-in conduit for whatever id the room's ACL lets through
          ("ops-conduit" is the only one it does).
    """

    def __init__(self, conduit: _RecordingConduit) -> None:
        """
Keep the one conduit the lookup answers.

        Args:
            conduit: The conduit it answers.

        Returns:
            None.
        """
        self._conduit: _RecordingConduit = conduit

    def get_conduit_by_id(self, conduit_id: str, frame_name: str) -> _RecordingConduit:
        """
Answer the stand-in conduit for the id the room resolved.

        Args:
            conduit_id: The id the room resolved.
            frame_name: The frame the room resolved.

        Returns:
            _RecordingConduit: The stand-in conduit.
        """
        return self._conduit


class _Room:
    """
    One room command system of a given kind over the doubles, with its DevOps system attached as its room would.

    Contract:
        - `kind` is "capability", "codegen" or "static"; `command_system` is that room's command-system class.
        - With `attach`, a real `RiftDevOpsSystem` of the room is attached and kept as `devops_system`; without it
          `devops_system` is None.
        - `cleanup()` cleans the DevOps system, then the command system, in the order the room's own teardown does.
    """

    JOIN_TIMEOUT_SECONDS: ClassVar[float] = 5.0

    def __init__(self, kind: str, *, attach: bool) -> None:
        """
        Build the doubles, the command system and, with `attach`, the DevOps system.

        Args:
            kind: The room kind.
            attach: Whether to attach a DevOps system, as the capability and codegen rooms do.

        Returns:
            None.
        """
        self.kind: str = kind
        self.conduit: _RecordingConduit = _RecordingConduit()
        self.access_surface: _AccessSurfaceDouble = _AccessSurfaceDouble()
        self.command_system: CommandSystem = _command_system_class(kind)(
            rift=_RiftDouble(self.access_surface),
            space=_RoomDouble(),
            workstation=object(),
        )
        self.devops_system: Optional[RiftDevOpsSystem] = None
        if attach:
            self.devops_system = RiftDevOpsSystem(rift_id="rift-1", space_id="space-1")
            self.command_system.attach_devops_system(self.devops_system)

    def cleanup(self) -> None:
        """
        Clean the DevOps system, when there is one, then the command system.

        Returns:
            None.
        """
        if self.devops_system is not None:
            self.devops_system.cleanup()
        self.command_system.cleanup()


def _command_system_class(kind: str) -> Type[CommandSystem]:
    """
Map a room kind to its command-system class.

    Args:
        kind: "capability", "codegen" or "static".

    Returns:
        Type[CommandSystem]: The command-system class of that room kind.
    """
    classes: Dict[str, Type[CommandSystem]] = {
        "capability": CapabilityCommandSystem,
        "codegen": CodegenCommandSystem,
        "static": StaticCommandSystem,
    }
    return classes[kind]


def _no_devops_system_refusal() -> str:
    """
Return the refusal a DevOps command gives in a room with no DevOps system.

    Returns:
        str: The RuntimeError message of a DevOps command in a room with no DevOps system.
    """
    return "This room has no DevOps system: DevOps commands are served by capability and codegen rooms."


def _signature_heads() -> Dict[str, str]:
    """
Return each DevOps command's signature as `describe_commands` renders it, up to the return annotation.

    Returns:
        Dict[str, str]: Each DevOps command's signature text up to its return annotation, as `describe_commands`
        renders it (annotations as the source spells them).
    """
    return {
        "devops_list_incidents": (
            "devops_list_incidents(conduit_id: str, *, status: Optional[Literal['open', 'acknowledged', 'resolved', "
            "'suppressed']] = None, frame_name: Optional[str] = None)"
        ),
        "devops_validate_pending": (
            "devops_validate_pending(conduit_id: str, *, spell_ids: Optional[List[str]] = None, frame_name: "
            "Optional[str] = None)"
        ),
    }


def _expected_properties() -> Dict[str, Dict[str, Dict[str, object]]]:
    """
Return each DevOps command's expected tool-schema properties.

    Returns:
        Dict[str, Dict[str, Dict[str, object]]]: Each DevOps command's tool-schema properties in signature order,
        without their descriptions.
    """
    return {
        "devops_list_incidents": {
            "conduit_id": {"type": "string"},
            "status": {"enum": ["open", "acknowledged", "resolved", "suppressed"], "default": None},
            "frame_name": {"type": "string", "default": None},
        },
        "devops_validate_pending": {
            "conduit_id": {"type": "string"},
            "spell_ids": {"type": "array", "items": {"type": "string"}, "default": None},
            "frame_name": {"type": "string", "default": None},
        },
    }


def _without_descriptions(properties: Dict[str, Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    """
Strip the descriptions from a tool schema's properties.

    Args:
        properties: A tool schema's properties.

    Returns:
        Dict[str, Dict[str, object]]: The same properties, in order, each without its `description`.
    """
    return {
        name: {key: value for key, value in schema.items() if key != "description"}
        for name, schema in properties.items()
    }


@pytest.fixture()
def build_room(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., _Room]]:
    """
    Build rooms over the doubles; each is cleaned after the test.

    Contract:
        - `build_room(kind)` attaches a DevOps system to a capability or codegen room and none to a static one, as
          the rooms do; `build_room(kind, attach=False)` attaches none.
        - The room's command-system class gets the Aether double for this test only. Build one room per kind in a
          test: a command system's construction resets its class's Aether handle.

    Args:
        monkeypatch: Patches the command-system class's Aether handle.

    Yields:
        Callable[..., _Room]: The builder.
    """
    built: List[_Room] = []

    def _build(kind: str, *, attach: Optional[bool] = None) -> _Room:
        """
Build one room of the given kind and patch its class's Aether handle for this test.

        Args:
            kind: The room kind.
            attach: Whether to attach a DevOps system; None for what the room kind does.

        Returns:
            _Room: The room.
        """
        room = _Room(kind, attach=kind != "static" if attach is None else attach)
        built.append(room)
        monkeypatch.setattr(type(room.command_system), "_aether", _AetherDouble(room.conduit))
        return room

    yield _build
    for room in built:
        room.cleanup()


@pytest.mark.parametrize(
    ("kind", "devops_commands"),
    [
        pytest.param("capability", ("devops_list_incidents", "devops_validate_pending"), id="capability-both"),
        pytest.param("codegen", ("devops_list_incidents", "devops_validate_pending"), id="codegen-both"),
        pytest.param("static", (), id="static-neither"),
    ],
)
def test_each_room_lists_its_devops_commands_right_before_the_help_commands(
        build_room: Callable[..., _Room],
        kind: str,
        devops_commands: Tuple[str, ...],
) -> None:
    """
    Contract: the capability and codegen rooms list both commands, `devops_list_incidents` then
    `devops_validate_pending`, and the static room neither; the listed ones come right before `describe_commands` and
    `describe_command`, which stay last.

    Args:
        build_room: The room builder.
        kind: The room kind.
        devops_commands: The DevOps commands the room lists, in order.

    Returns:
        None.
    """
    room = build_room(kind)

    supported = room.command_system.list_supported_command_methods()

    assert tuple(name for name in supported if name.startswith("devops_")) == devops_commands
    assert supported[-(len(devops_commands) + 2):] == devops_commands + ("describe_commands", "describe_command")


@pytest.mark.parametrize(
    ("kind", "devops_commands"),
    [
        pytest.param("capability", ("devops_list_incidents", "devops_validate_pending"), id="capability"),
        pytest.param("codegen", ("devops_list_incidents", "devops_validate_pending"), id="codegen"),
    ],
)
def test_describe_commands_shows_each_listed_devops_command_with_its_signature(
        build_room: Callable[..., _Room],
        kind: str,
        devops_commands: Tuple[str, ...],
) -> None:
    """
    Contract: `describe_commands()` has one row per listed DevOps command, in the list's order - `command`, its
    signature with the parameters the agent passes (`status` an optional Literal of the four values, `spell_ids` an
    optional list of str, `frame_name` optional) and a non-empty summary.

    Args:
        build_room: The room builder.
        kind: The room kind.
        devops_commands: The DevOps commands the room lists, in order.

    Returns:
        None.
    """
    room = build_room(kind)

    rows = [row for row in room.command_system.describe_commands() if str(row["command"]).startswith("devops_")]

    assert [row["command"] for row in rows] == list(devops_commands)
    for row in rows:
        assert set(row) == {"command", "signature", "summary"}
        assert str(row["signature"]).partition(" -> ")[0] == _signature_heads()[str(row["command"])]
        assert isinstance(row["summary"], str) and row["summary"] != ""


@pytest.mark.parametrize(
    ("kind", "devops_commands"),
    [
        pytest.param("capability", ("devops_list_incidents", "devops_validate_pending"), id="capability"),
        pytest.param("codegen", ("devops_list_incidents", "devops_validate_pending"), id="codegen"),
    ],
)
def test_tool_definitions_give_status_an_enum_and_spell_ids_an_array_of_strings(
        build_room: Callable[..., _Room],
        kind: str,
        devops_commands: Tuple[str, ...],
) -> None:
    """
    Contract: `tool_definitions()` has one definition per listed DevOps command, in the list's order; each requires
    only `conduit_id`, takes no other property, describes itself and every property, and is JSON-serializable.
    `status` is an enum of "open", "acknowledged", "resolved" and "suppressed" and `spell_ids` an array of strings,
    both defaulting to None, as `frame_name` does.

    Args:
        build_room: The room builder.
        kind: The room kind.
        devops_commands: The DevOps commands the room lists, in order.

    Returns:
        None.
    """
    room = build_room(kind)

    definitions = [
        definition
        for definition in room.command_system.tool_definitions()
        if str(definition["name"]).startswith("devops_")
    ]

    assert [definition["name"] for definition in definitions] == list(devops_commands)
    for definition in definitions:
        expected = _expected_properties()[str(definition["name"])]
        schema = definition["input_schema"]
        assert set(definition) == {"name", "description", "input_schema"}
        assert isinstance(definition["description"], str) and definition["description"] != ""
        assert isinstance(schema, dict)
        assert schema["type"] == "object"
        assert schema["required"] == ["conduit_id"]
        assert schema["additionalProperties"] is False
        assert list(schema["properties"]) == list(expected)
        assert _without_descriptions(schema["properties"]) == expected
        assert all(property_schema["description"] for property_schema in schema["properties"].values())
        assert json.loads(json.dumps(definition)) == definition


def test_attaching_no_devops_system_is_refused_and_leaves_the_room_without_one(
        build_room: Callable[..., _Room],
) -> None:
    """
    Contract: `attach_devops_system(None)` raises TypeError and attaches nothing: the room's DevOps command still
    refuses as a room without a DevOps system does, and the conduit is not touched.

    Args:
        build_room: The room builder.

    Returns:
        None.
    """
    room = build_room("capability", attach=False)

    with pytest.raises(TypeError):
        room.command_system.attach_devops_system(None)
    with pytest.raises(RuntimeError) as raised:
        room.command_system.devops_list_incidents("ops-conduit")

    assert str(raised.value) == _no_devops_system_refusal()
    assert room.conduit.calls == []


def test_a_static_rooms_command_system_has_no_devops_system_so_a_direct_call_raises(
        build_room: Callable[..., _Room],
) -> None:
    """
    Contract: the static room builds no DevOps system, so either DevOps command, called directly on its command system
    with a conduit in reach, raises the RuntimeError naming the rooms that serve them; the conduit is not touched.

    Args:
        build_room: The room builder.

    Returns:
        None.
    """
    room = build_room("static")

    with pytest.raises(RuntimeError) as listed:
        room.command_system.devops_list_incidents("ops-conduit")
    with pytest.raises(RuntimeError) as validated:
        room.command_system.devops_validate_pending("ops-conduit")

    assert str(listed.value) == _no_devops_system_refusal()
    assert str(validated.value) == _no_devops_system_refusal()
    assert room.conduit.calls == []


@pytest.mark.parametrize(
    ("kind", "command_name"),
    [
        pytest.param("static", "devops_list_incidents", id="static-list"),
        pytest.param("static", "devops_validate_pending", id="static-validate"),
    ],
)
def test_run_command_refuses_a_devops_command_the_room_does_not_list(
        build_room: Callable[..., _Room],
        kind: str,
        command_name: str,
) -> None:
    """
    Contract: `run_command` answers a DevOps command its room does not list with its usual refusal payload - not
    accepted, `command_not_supported`, the room's supported commands - and nothing runs: the conduit is not touched.

    Args:
        build_room: The room builder.
        kind: The room kind.
        command_name: The unlisted DevOps command.

    Returns:
        None.
    """
    room = build_room(kind)
    supported = room.command_system.list_supported_command_methods()

    refusal = room.command_system.run_command(command_name, {"conduit_id": "ops-conduit"})

    assert refusal == {
        "accepted": False,
        "command": command_name,
        "reason": "command_not_supported",
        "message": "Command '{0}' is not in this room's command list. Supported commands: {1}.".format(
            command_name,
            ", ".join(supported),
        ),
        "supported_commands": supported,
    }
    assert room.conduit.calls == []


@pytest.mark.parametrize(
    ("kind", "command_name"),
    [
        pytest.param("capability", "devops_list_incidents", id="capability-list"),
        pytest.param("capability", "devops_validate_pending", id="capability-validate"),
        pytest.param("codegen", "devops_list_incidents", id="codegen-list"),
        pytest.param("codegen", "devops_validate_pending", id="codegen-validate"),
    ],
)
def test_a_conduit_the_frames_command_acl_leaves_out_is_refused_before_the_devops_system_runs(
        build_room: Callable[..., _Room],
        kind: str,
        command_name: str,
) -> None:
    """
    Contract: a DevOps command reaches only a conduit its room may reach - the room's conduit lookup refuses an id the
    frame's command ACL does not enable with its ValueError, before the DevOps system or the conduit is asked.

    Args:
        build_room: The room builder.
        kind: The room kind.
        command_name: A DevOps command the room lists.

    Returns:
        None.
    """
    room = build_room(kind)

    with pytest.raises(ValueError) as raised:
        room.command_system.run_command(command_name, {"conduit_id": "hidden-conduit"})

    assert str(raised.value) == "Command access to conduit 'hidden-conduit' is disabled in frame 'ops'."
    assert room.conduit.calls == []


@pytest.mark.parametrize(
    ("kind", "command_name"),
    [
        pytest.param("capability", "devops_list_incidents", id="capability-list"),
        pytest.param("capability", "devops_validate_pending", id="capability-validate"),
        pytest.param("codegen", "devops_list_incidents", id="codegen-list"),
        pytest.param("codegen", "devops_validate_pending", id="codegen-validate"),
    ],
)
def test_a_frame_closed_to_commands_refuses_the_devops_commands(
        build_room: Callable[..., _Room],
        kind: str,
        command_name: str,
) -> None:
    """
    Contract: a frame whose command access is disabled refuses a DevOps command for any of its conduits, with the
    lookup's ValueError, before the DevOps system or the conduit is asked.

    Args:
        build_room: The room builder.
        kind: The room kind.
        command_name: A DevOps command the room lists.

    Returns:
        None.
    """
    room = build_room(kind)
    room.access_surface.command_frame_enabled = False

    with pytest.raises(ValueError) as raised:
        room.command_system.run_command(command_name, {"conduit_id": "ops-conduit"})

    assert str(raised.value) == "Command access is disabled for frame 'ops'."
    assert room.conduit.calls == []


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_devops_list_incidents_returns_what_the_conduit_listed_for_the_status_asked(
        build_room: Callable[..., _Room],
        kind: str,
) -> None:
    """
    Contract: `devops_list_incidents` resolves the conduit on the room's default frame or the frame named, has the
    room's DevOps system read it - None for every status, the member for a status value - and returns the records the
    conduit listed.

    Args:
        build_room: The room builder.
        kind: A room kind that lists the command.

    Returns:
        None.
    """
    room = build_room(kind)

    every_status = room.command_system.devops_list_incidents("ops-conduit")
    acknowledged = room.command_system.devops_list_incidents("ops-conduit", status="acknowledged", frame_name="ops")

    assert room.conduit.calls == [("_list_incidents", None), ("_list_incidents", IncidentStatus.acknowledged)]
    assert room.conduit.calls[1][1] is IncidentStatus.acknowledged
    assert every_status == room.conduit.records
    assert acknowledged == room.conduit.records


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_devops_validate_pending_returns_the_spell_ids_the_conduits_check_passed(
        build_room: Callable[..., _Room],
        kind: str,
) -> None:
    """
    Contract: in a capability or codegen room `devops_validate_pending` resolves the conduit on the room's default
    frame or the frame named, has the room's DevOps system run its owed checks - every pending lineage with no
    `spell_ids`, the lineages of the given ids otherwise - and returns the spell ids that passed.

    Args:
        build_room: The room builder.
        kind: A room kind that lists the command.

    Returns:
        None.
    """
    room = build_room(kind)

    every_pending = room.command_system.devops_validate_pending("ops-conduit")
    narrowed = room.command_system.devops_validate_pending("ops-conduit", spell_ids=["spell-a"], frame_name="ops")

    assert room.conduit.calls == [("_validate_pending", None), ("_validate_pending", ["spell-a"])]
    assert every_pending == room.conduit.passed
    assert narrowed == room.conduit.passed


def test_run_command_dispatches_the_devops_commands_a_room_lists(build_room: Callable[..., _Room]) -> None:
    """
    Contract: `run_command` runs a listed DevOps command by name with keyword arguments and returns what it returns
    unwrapped - the codegen room's `devops_list_incidents` with a status value and `devops_validate_pending` with
    spell ids.

    Args:
        build_room: The room builder.

    Returns:
        None.
    """
    room = build_room("codegen")

    listed = room.command_system.run_command(
        "devops_list_incidents", {"conduit_id": "ops-conduit", "status": "suppressed"},
    )
    passed = room.command_system.run_command(
        "devops_validate_pending", {"conduit_id": "ops-conduit", "spell_ids": ["spell-a"]},
    )

    assert listed == room.conduit.records
    assert passed == room.conduit.passed
    assert room.conduit.calls == [("_list_incidents", IncidentStatus.suppressed), ("_validate_pending", ["spell-a"])]


def test_a_capability_room_dispatches_both_devops_commands_through_run_command(
        build_room: Callable[..., _Room],
) -> None:
    """
    Contract: the capability room's two DevOps commands run through `run_command` as direct calls do - the read with
    a status value, the check with spell ids.

    Args:
        build_room: The room builder.

    Returns:
        None.
    """
    room = build_room("capability")

    listed = room.command_system.run_command("devops_list_incidents", {"conduit_id": "ops-conduit", "status": "open"})
    passed = room.command_system.run_command(
        "devops_validate_pending", {"conduit_id": "ops-conduit", "spell_ids": ["spell-a"]},
    )

    assert listed == room.conduit.records
    assert passed == room.conduit.passed
    assert room.conduit.calls == [("_list_incidents", IncidentStatus.open), ("_validate_pending", ["spell-a"])]


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_a_cleaned_devops_system_refuses_the_rooms_command(build_room: Callable[..., _Room], kind: str) -> None:
    """
    Contract: once the room's DevOps system is cleaned, its command raises the system's RuntimeError and the conduit
    is not touched.

    Args:
        build_room: The room builder.
        kind: A room kind that lists `devops_list_incidents`.

    Returns:
        None.
    """
    room = build_room(kind)
    devops_system = room.devops_system
    assert devops_system is not None
    devops_system.cleanup()

    with pytest.raises(RuntimeError, match="RiftDevOpsSystem has already been cleaned"):
        room.command_system.devops_list_incidents("ops-conduit")

    assert room.conduit.calls == []


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_devops_validate_pending_runs_the_check_with_the_command_lock_released(
        build_room: Callable[..., _Room],
        kind: str,
) -> None:
    """
    Contract (the code description patch): `devops_validate_pending` holds the command lock only for the conduit
    lookup and runs the owed checks after releasing it, so another command of the room runs while a batch is
    checked. Inside the check, another agent's `get_nexus_frame` - which takes the command lock - runs on its own
    thread and must finish within the bound.

    Args:
        build_room: The room builder.
        kind: A room kind that lists the command.

    Returns:
        None.
    """
    room = build_room(kind)
    other_command_results: List[object] = []
    finished_inside_the_check: List[bool] = []

    def run_another_command() -> None:
        """Another agent's command of the same room, on its own thread."""
        other_command_results.append(room.command_system.get_nexus_frame())

    def run_another_command_to_completion() -> None:
        """Start the other agent's command and wait for it within the bound, from inside the check."""
        agent = threading.Thread(target=run_another_command, name="another-command", daemon=True)
        agent.start()
        agent.join(timeout=_Room.JOIN_TIMEOUT_SECONDS)
        finished_inside_the_check.append(not agent.is_alive())

    room.conduit.during_check = run_another_command_to_completion

    passed = room.command_system.devops_validate_pending("ops-conduit")

    assert finished_inside_the_check == [True], (
        "Another command of the room did not finish within {0} s while devops_validate_pending ran its check: the "
        "check ran under the command lock.".format(_Room.JOIN_TIMEOUT_SECONDS)
    )
    assert other_command_results == ["nexus-root"]
    assert passed == room.conduit.passed


def test_conduit_no_longer_offers_list_incidents_or_validate_pending() -> None:
    """
    Contract: `Conduit.list_incidents` and `Conduit.validate_pending` (0.2.8335, never released) left Conduit's public
    surface: agents reach them as the room commands, and the conduit keeps their logic as `_list_incidents` and
    `_validate_pending`. The removal is the public contract this ticket changes, so the test reads the attributes
    directly.

    Returns:
        None.
    """
    assert not hasattr(Conduit, "list_incidents")
    assert not hasattr(Conduit, "validate_pending")
