"""
Component tests: the DevOps room commands in real Nexus rooms over a dynamic frame (ticket #380, patch
devops_room_commands_2026_12_17, architecture_patch.md Validation; melder 0.2.8338).

WHY THIS EXISTS. A notch or a late bind leaves a version owing its full check, recorded as a `validation_required`
incident in its Book. Agents reach that through room commands: `devops_list_incidents` lists the incidents of one
conduit's Book and `devops_validate_pending` runs the owed checks there. The codegen room serves both, the capability
room only the read, and each of those rooms owns the `RiftDevOpsSystem` the commands call; the static room owns none.
These tests drive the whole path in real rooms - the room's conduit lookup and ACL, its DevOps system, the conduit's
private reads and the frame's IncidentManager - including the notch's summary naming the room command that runs its
check.

THE WORLD. One dynamic `default` frame open to Rift rooms, AI-native when the room is a codegen room (which requires
it): one Book binds PricingV1 active under the string category "pricing", conjures its root conduit, and stages
PricingV2 on the same index with `bind_inactive`, which opens no incident. An enabled Nexus creates one Rift of the room
kind under test, linked to the frame. The tests that need an owed check notch the index to PricingV2 with
`validate=False`, which opens the Book's one open `validation_required` incident. Every world removes its Rift and
cleans its root conduit after the test, and the runtime singletons are reset around each test.
"""
from collections.abc import Iterator
from typing import Callable, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.configuration.rift_space_type import RiftSpaceType
from melder.nexus.nexus import Nexus
from melder.nexus.rift.command_system.command_system import CommandSystem
from melder.nexus.rift.rift import Rift
from melder.nexus.rift.rift_space.devops_system.rift_devops_system import RiftDevOpsSystem
from tests._frame_posture_test_support import configure_frame_posture_for_spellbook_configuration


class PricingV1:
    """Version 1 of the pricing spell: bound active."""

    def __init__(self) -> None:
        """
        Set the version's rate.

        Returns:
            None.
        """
        self.rate: int = 100


class PricingV2:
    """Version 2 of the pricing spell: staged parked, then notched in without a check."""

    def __init__(self) -> None:
        """
        Set the version's rate.

        Returns:
            None.
        """
        self.rate: int = 250


class DevOpsRoomWorld:
    """
    The frame, its Book and root conduit, and one Rift room of the kind under test.

    Contract:
        - `book`, `root`, `index` (the pricing SpellIndex), `v1_id` (active when built) and `v2_id` (parked when
          built); `nexus`, `rift` and the room's `command_system`.
        - `notch_unchecked()` notches the index to PricingV2 with `validate=False`, leaving its full check owed.
        - `remove_rift()` removes the Rift through the Nexus; `cleanup()` removes it unless that already happened,
          then cleans the root conduit.
    """

    def __init__(self, space_type: RiftSpaceType) -> None:
        """
        Build the frame and its Book, conjure the root, stage PricingV2, then create and link the Rift.

        Args:
            space_type: The room kind of the Rift.

        Returns:
            None.
        """
        configuration = SpellbookConfiguration(aether_frame="default")
        configuration.load_default_dictionary()
        configure_frame_posture_for_spellbook_configuration(
            configuration,
            dynamic=True,
            rift_enabled=True,
            ai_native_enabled=space_type == RiftSpaceType.codegen,
        )
        configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
        self.book: Spellbook = Spellbook(aetheric_frame="default", configuration=configuration)
        self.v1_id: str = self.book.bind(
            spell=PricingV1, existence=Existence.unique, permissions="create", spellframe="pricing",
        )
        self.root: Conduit = self.book.conjure(name="pricing_root", dynamic=True)
        self.index: SpellIndex = self.book.find_spell_by_spell_id(self.v1_id).spell_index
        self.v2_id: str = self.root.bind_inactive(
            spell=PricingV2, spell_index=self.index, existence=Existence.unique, permissions="create",
            spellframe="pricing",
        )
        self.nexus: Nexus = Nexus()
        nexus_configuration = self.nexus.create_configuration()
        nexus_configuration.with_rift_creation_enabled(True)
        nexus_configuration.with_direct_rift_access(True)
        nexus_configuration.with_target_frame_override(True)
        nexus_configuration.with_multiple_target_frames(True)
        nexus_configuration.with_max_target_frame_count(8)
        nexus_configuration.with_allowed_target_frame_names(("default",))
        nexus_configuration.with_nexus_frame_mode("indexed")
        nexus_configuration.with_max_nexus_frame_count(8)
        self.nexus.activate(nexus_configuration)
        self.rift: Rift = self.nexus.create_rift(
            configuration=self.nexus.create_rift_configuration().with_space_type(space_type),
            rift_name="pricing_rift",
        )
        self.rift.create_frame_link("default")
        self.command_system: CommandSystem = self.rift.space.command_system
        self._rift_removed: bool = False

    def notch_unchecked(self) -> None:
        """
        Notch the pricing index to PricingV2 with `validate=False`: its full check is owed, as an open incident.

        Returns:
            None.
        """
        self.root.notch_spell(spell_index=self.index, spell_id=self.v2_id, validate=False)

    def remove_rift(self) -> None:
        """
        Remove the Rift, and with it its room, through the Nexus.

        Returns:
            None.
        """
        self.nexus.remove_rift(self.rift.id)
        self._rift_removed = True

    def cleanup(self) -> None:
        """
        Remove the Rift unless a test already did, then clean the root conduit.

        Returns:
            None.
        """
        if not self._rift_removed:
            self.remove_rift()
        self.root.cleanup()


def _reset_runtime_singletons() -> None:
    """
    Reset the singletons the rooms touch and rebind the class-level Aether handles.

    Returns:
        None.
    """
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    CommandSystem._aether = aether


def _owed_summary(v2_id: str) -> str:
    """
    Return the summary of the incident the unchecked notch opens, naming the room command that runs its check.

    Args:
        v2_id: PricingV2's spell id.

    Returns:
        str: The summary.
    """
    return (
        f"'PricingV2' (spell_id {v2_id}) is the index's active version and was not checked: no structural check ran "
        "(notch_spell(validate=False)); it still owes its full check, which its next direct meld or "
        "devops_validate_pending in a Nexus codegen room runs."
    )


@pytest.fixture(autouse=True)
def _isolated_runtime() -> Iterator[None]:
    """
    Reset the runtime singletons around each test.

    Yields:
        None.
    """
    _reset_runtime_singletons()
    yield
    _reset_runtime_singletons()


@pytest.fixture()
def build_world() -> Iterator[Callable[[RiftSpaceType], DevOpsRoomWorld]]:
    """
    Build worlds; each is cleaned after the test, before the singletons are reset.

    Yields:
        Callable[[RiftSpaceType], DevOpsRoomWorld]: The builder, taking the room kind.
    """
    built: List[DevOpsRoomWorld] = []

    def _build(space_type: RiftSpaceType) -> DevOpsRoomWorld:
        """
Build one world of the given room kind and keep it for cleanup.

        Args:
            space_type: The room kind.

        Returns:
            DevOpsRoomWorld: The world.
        """
        world = DevOpsRoomWorld(space_type)
        built.append(world)
        return world

    yield _build
    for world in built:
        world.cleanup()


def test_a_codegen_room_lists_runs_and_settles_a_notchs_owed_check(
        build_world: Callable[[RiftSpaceType], DevOpsRoomWorld],
) -> None:
    """
    In a codegen room, after an unchecked notch: `devops_list_incidents` shows the Book's one open
    `validation_required` incident for the index, its summary naming the command that runs the check;
    `devops_validate_pending` checks PricingV2 and returns its spell id; the incident is then resolved "validated",
    `status="resolved"` lists it and nothing stays open.

    Args:
        build_world: The world builder.

    Returns:
        None.
    """
    world = build_world(RiftSpaceType.codegen)
    world.notch_unchecked()
    command = world.command_system

    [owed] = command.devops_list_incidents(world.root.id)

    assert (owed.kind, owed.status) == ("validation_required", "open")
    assert (owed.spellbook_id, owed.spell_index_id) == (world.book.id, world.index.id)
    assert owed.summary == _owed_summary(world.v2_id)
    assert command.devops_list_incidents(world.root.id, status="resolved") == ()

    passed = command.devops_validate_pending(world.root.id)

    assert passed == (world.v2_id,)
    [settled] = command.devops_list_incidents(world.root.id, status="resolved")
    assert (settled.incident_id, settled.kind) == (owed.incident_id, "validation_required")
    assert settled.resolved_by == RiskManager.LINEAGE_SETTLED_VALIDATED
    assert command.devops_list_incidents(world.root.id, status="open") == ()


def test_a_codegen_room_serves_both_commands_through_run_command(
        build_world: Callable[[RiftSpaceType], DevOpsRoomWorld],
) -> None:
    """
    A harness relays the agent's tool calls through `run_command`: `devops_list_incidents` with `status="open"`
    answers what the direct call answers; `devops_validate_pending` with the parked PricingV1's id checks nothing and
    leaves the incident open; with PricingV2's id it checks PricingV2 and the incident resolves.

    Args:
        build_world: The world builder.

    Returns:
        None.
    """
    world = build_world(RiftSpaceType.codegen)
    world.notch_unchecked()
    command = world.command_system

    listed = command.run_command("devops_list_incidents", {"conduit_id": world.root.id, "status": "open"})
    nothing_checked = command.run_command(
        "devops_validate_pending", {"conduit_id": world.root.id, "spell_ids": [world.v1_id]},
    )

    assert listed == command.devops_list_incidents(world.root.id)
    assert len(listed) == 1
    assert nothing_checked == ()
    assert [record.status for record in command.devops_list_incidents(world.root.id)] == ["open"]

    passed = command.run_command(
        "devops_validate_pending", {"conduit_id": world.root.id, "spell_ids": [world.v2_id]},
    )

    assert passed == (world.v2_id,)
    assert [record.status for record in command.devops_list_incidents(world.root.id)] == ["resolved"]


def test_a_capability_room_lists_incidents_and_refuses_to_run_owed_checks(
        build_world: Callable[[RiftSpaceType], DevOpsRoomWorld],
) -> None:
    """
    In a capability room `devops_list_incidents` reads the reachable root's Book - the open `validation_required`
    incident the unchecked notch left - while `run_command("devops_validate_pending", ...)` is refused as a command
    the room does not list, and nothing runs: the incident's record is unchanged and still open.

    Args:
        build_world: The world builder.

    Returns:
        None.
    """
    world = build_world(RiftSpaceType.capability)
    world.notch_unchecked()
    command = world.command_system

    [owed] = command.devops_list_incidents(world.root.id, status="open")

    assert (owed.kind, owed.spell_index_id) == ("validation_required", world.index.id)

    refusal = command.run_command("devops_validate_pending", {"conduit_id": world.root.id})
    supported = command.list_supported_command_methods()

    assert refusal == {
        "accepted": False,
        "command": "devops_validate_pending",
        "reason": "command_not_supported",
        "message": (
            "Command 'devops_validate_pending' is not in this room's command list. Supported commands: {0}.".format(
                ", ".join(supported),
            )
        ),
        "supported_commands": supported,
    }
    assert command.devops_list_incidents(world.root.id) == (owed,)


@pytest.mark.parametrize(
    "space_type",
    [
        pytest.param(RiftSpaceType.codegen, id="codegen"),
        pytest.param(RiftSpaceType.capability, id="capability"),
    ],
)
def test_a_conduit_outside_the_rooms_reach_is_refused(
        build_world: Callable[[RiftSpaceType], DevOpsRoomWorld],
        space_type: RiftSpaceType,
) -> None:
    """
    A conduit id the frame's command ACL does not enable is refused by the room's lookup, with its ValueError.

    Args:
        build_world: The world builder.
        space_type: A room kind that lists `devops_list_incidents`.

    Returns:
        None.
    """
    world = build_world(space_type)

    with pytest.raises(ValueError) as raised:
        world.command_system.devops_list_incidents("missing-conduit")

    assert str(raised.value) == "Command access to conduit 'missing-conduit' is disabled in frame 'default'."


@pytest.mark.parametrize(
    ("space_type", "owns_one"),
    [
        pytest.param(RiftSpaceType.codegen, True, id="codegen"),
        pytest.param(RiftSpaceType.capability, True, id="capability"),
        pytest.param(RiftSpaceType.static, False, id="static"),
    ],
)
def test_each_room_kind_owns_its_devops_system_and_its_removal_cleans_it(
        build_world: Callable[[RiftSpaceType], DevOpsRoomWorld],
        monkeypatch: pytest.MonkeyPatch,
        space_type: RiftSpaceType,
        owns_one: bool,
) -> None:
    """
    A capability or codegen room builds one `RiftDevOpsSystem` of its own - for its Rift and its room id - and keeps
    it live; removing the Rift cleans it with the room. A static room builds none. Construction is observed by
    wrapping `RiftDevOpsSystem.__init__` for this test only.

    Args:
        build_world: The world builder.
        monkeypatch: Wraps `RiftDevOpsSystem.__init__` for this test only.
        space_type: The room kind.
        owns_one: Whether the room kind owns a DevOps system.

    Returns:
        None.
    """
    built: List[Tuple[RiftDevOpsSystem, str, str]] = []
    original_init = RiftDevOpsSystem.__init__

    def recording_init(self: RiftDevOpsSystem, *, rift_id: str, space_id: str) -> None:
        """
        Build the DevOps system as usual, then record it with the ids it was built for.

        Args:
            self: The DevOps system being built.
            rift_id: The owning Rift's id.
            space_id: The owning room's id.

        Returns:
            None.
        """
        original_init(self, rift_id=rift_id, space_id=space_id)
        built.append((self, rift_id, space_id))

    monkeypatch.setattr(RiftDevOpsSystem, "__init__", recording_init)
    world = build_world(space_type)
    room_ids = (world.rift.id, world.rift.space.space_id)

    expected_ids = [room_ids] if owns_one else []
    assert [(rift_id, space_id) for _system, rift_id, space_id in built] == expected_ids
    assert [system.cleaned for system, _rift_id, _space_id in built] == [False] * len(expected_ids)

    world.remove_rift()

    assert [system.cleaned for system, _rift_id, _space_id in built] == [True] * len(expected_ids)
