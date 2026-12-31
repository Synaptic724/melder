from typing import TYPE_CHECKING, Dict, Optional

if TYPE_CHECKING:
    from melder.nexus.rift.command_system.command_system import (
        CommandSystem,
    )

from melder.nexus.rift.command_system.capability_command_system import (
    CapabilityCommandSystem,
)
from melder.nexus.rift.rift_space.devops_system.rift_devops_system import RiftDevOpsSystem
from melder.nexus.rift.rift_space.rift_space import RiftSpace
from melder.nexus.rift.rift_gate.rift_gate import RiftGate


class CapabilityRiftSpace(RiftSpace):
    """
    Internal

    Purpose:
        Represent the middle-ground concrete room type for broad manual runtime
        access without codegen.

    Contract:
        - Inherits all base room behavior.
        - Fixes `space_kind` to `capability`.
        - Exists as the non-codegen manual runtime posture between strict
          static and later codegen-oriented work.
        - Allows broad manual object/runtime work through the composed command
          surface.
        - Does not override underlying Melder frame/runtime truth.
        - Uses the generic viewer posture.
        - Workstation defaults strong when binds omit `weak_ref`.
        - Keeps deeper conduit APIs object-oriented once callers obtain the
          conduit object instead of mirroring every lower method into command.
        - Owns one `RiftDevOpsSystem`, attached to its command system during
          room init, behind the DevOps commands `devops_list_incidents` and
          `devops_validate_pending` (GitHub #380).

    Registration:
        MELDER KERNEL - guarded. Programmed by `Rift` from
        `RiftSpaceType.capability`; never constructed directly.

    Subsystem Context:
        The middle rung of the room ladder, between `StaticRiftSpace`
        (observation) and `CodegenRiftSpace` (generation). It composes
        `CapabilityCommandSystem` and keeps the generic `FrameViewer`.

    System Context:
        This room is broad manual access WITHOUT codegen, and the pairing is
        intentional rather than an unfinished step toward codegen. Manual work
        on live objects and generated-code execution are different risk
        surfaces, so widening one does not imply widening the other.
        Strong-by-default binds are the inverse of static's weak default: a
        room actively working on objects SHOULD hold them, because a binding
        that vanished mid-workflow would be a worse surprise than a retained
        reference.
        The last contract line records a real API-design boundary worth
        keeping: once a caller has obtained a conduit object, deeper work stays
        OBJECT-ORIENTED on that conduit rather than being mirrored method by
        method into the command surface. Mirroring would make the command layer
        an ever-growing duplicate of the runtime API and force every conduit
        change to be re-implemented here.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. CapabilityRiftSpace runtime object. Melder kernel machinery: read it
        to understand the runtime, do not drive it directly.
    """

    __slots__ = [
        "_devops_system",
    ]

    def __init__(
            self,
            owner_rift_id: str,
            *,
            rift: object,
            space_name: Optional[str] = None,
            metadata: Optional[Dict[str, object]] = None,
            rift_gate: Optional[RiftGate] = None,
            space_id: Optional[str] = None,
    ) -> None:
        """
        Internal

        Initialize a capability room.

        Purpose:
            Materialize one `RiftSpace` instance whose room kind is fixed to
            the capability posture.

        Args:
            owner_rift_id:
                Canonical owning Rift id.
            rift:
                Owning `Rift` that manages projection-driven asset updates.
            space_name:
                Optional stable room name.
            metadata:
                Extensible room metadata.
            rift_gate:
                Optional Rift-owned gate bound to this room.
            space_id:
                Optional explicit room id.

        Returns:
            None.

        Contract:
            - Delegates all storage and lifecycle behavior to `RiftSpace`.
            - Fixes the persisted room kind to `capability` so later room
              selection and serialization can distinguish it from `static` and
              `codegen` rooms.
            - Composes the broad manual capability command surface for this
              room, and builds and attaches the room's `RiftDevOpsSystem`.
        """
        super().__init__(
            owner_rift_id,
            rift=rift,
            space_name=space_name,
            space_kind="capability",
            metadata=metadata,
            rift_gate=rift_gate,
            space_id=space_id,
        )
        self._devops_system: RiftDevOpsSystem = RiftDevOpsSystem(
            rift_id=owner_rift_id,
            space_id=self.space_id,
        )
        self.command_system.attach_devops_system(self._devops_system)

    def cleanup(self) -> None:
        """
        Internal

        Idempotently clean the owned DevOps system, then the base room.

        Contract:
            - Cleans the room's `RiftDevOpsSystem` before the base teardown
              cleans the command system that references it, as the codegen
              room does with its `CodegenSystem`.
            - Safe to call more than once.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._devops_system.cleanup()
        del self._devops_system
        super().cleanup()

    def _create_command_system(self, rift: object) -> CommandSystem:
        """
        Build the capability room's command system.

        Returns:
            CommandSystem: Capability-room command surface.
        """
        return CapabilityCommandSystem(
            rift=rift,
            space=self,
            workstation=self._workstation,
        )

    @property
    def command_system(self) -> CapabilityCommandSystem:
        """
        Return the room-local capability command system.

        Returns:
            CapabilityCommandSystem: Capability-room command surface owned by
            this room.
        """
        self.check_cleaned()
        with self._lock:
            return self._command_system


