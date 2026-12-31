import threading
from collections.abc import Sequence
from typing import TYPE_CHECKING, Optional, Tuple

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder

if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
    from melder.aether.conduit.conduit import Conduit


class RiftDevOpsSystem(Cleanable):
    """
    Internal

    The room-local DevOps system a capability or codegen `RiftSpace` owns: what DevOps offers the agents of one room.

    Purpose:
        Give agents DevOps in the rooms they work in rather than on Conduit (GitHub #380, patch
        devops_room_commands_2026_12_17). The room's `devops_` commands resolve a conduit through the room's own
        access checks and hand it here; this system reads the incidents of the conduit's Spellbook or runs the full
        checks that notches, late binds and cleanups left owed there. A later DevOps feature is a method here and a thin
        command.

    Contract:
        - Holds the commands' argument contracts: `list_incidents` takes a status as None, an `IncidentStatus` member
          or that member's str value; `validate_pending` takes spell ids as None or a sequence of non-empty str.
          A bad argument is refused before the conduit is touched, and the refusal names the room command.
        - Reads and checks through the conduit's private DevOps door (`Conduit._list_incidents`,
          `Conduit._validate_pending`), so the incident read and the check stay beside the conduit's Meld and
          creation gate. Returns what they return: detached `IncidentRecord` values and spell-id tuples.
        - Checks no access itself: the command that calls it has already resolved the conduit through the room's
          lookup (raw-runtime access, the frame's command enablement, the conduit's command ACL).
        - Cleanup is idempotent; every method refuses after it.

    Threading / Concurrency:
        Holds no lock across a read or a check. The incident read takes the IncidentManager's lock, and the check
        holds one creation-gate ticket per spell, as at the conduit. Its own `RLock` guards only cleanup.

    Lifecycle:
        Owned by one capability or codegen `RiftSpace`: built after the room's base initialization, attached to the
        room's command system (`CommandSystem.attach_devops_system`), and cleaned before the room's base teardown.
        The static room builds none.

    Registration:
        MELDER KERNEL - guarded. Created by its room; no user injection seam.

    Subsystem Context:
        The room-local DevOps door, beside the room's command system - which resolves the conduit and gates the
        command - and its event and memory systems. It mirrors the codegen room's `CodegenSystem`: a room-owned
        engine the room's commands delegate to.

    System Context:
        Incidents and owed checks exist only in dynamic frames, where agents change structure, so DevOps reaches
        agents in their rooms, scoped by what each room may reach, instead of on Conduit, which every user meets. The
        codegen room and the capability room serve both commands: notches happen in both, through room code in a
        codegen room and through the live conduits a capability room hands out. The static room changes nothing and
        serves neither.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The room-owned DevOps system behind the room commands `devops_list_incidents` and
        `devops_validate_pending`. Agents reach it through those commands; do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_lock",
        "_rift_id",
        "_space_id",
    ]

    def __init__(
            self,
            *,
            rift_id: str,
            space_id: str,
    ) -> None:
        """
        Initialize one room-local DevOps system.

        Contract:
            - Records the owning Rift and room ids and creates a stable system id; owns no child object.

        Args:
            rift_id:
                Owning Rift id; non-empty.
            space_id:
                Owning room id; non-empty.

        Returns:
            None.

        Raises:
            ValueError: If `rift_id` or `space_id` is empty.
        """
        super().__init__()
        if not rift_id:
            raise ValueError("rift_id cannot be empty.")
        if not space_id:
            raise ValueError("space_id cannot be empty.")
        self._id: str = IDBuilder.create_id()
        self._lock: threading.RLock = threading.RLock()
        self._rift_id: str = rift_id
        self._space_id: str = space_id

    def cleanup(self) -> None:
        """
        Idempotently clear the DevOps system's identity.

        Contract:
            - Safe to call more than once; every method refuses afterwards (`check_cleaned`).
            - Owns no child object: the conduits it serves belong to their Spellbooks, and the room cleans itself.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            del self._space_id
            del self._rift_id
            del self._id
        del self._lock

    @property
    def devops_system_id(self) -> str:
        """
        Return the stable DevOps-system identifier.

        Returns:
            str: The id created at construction.

        Raises:
            RuntimeError: If the system has been cleaned.
        """
        self.check_cleaned()
        return self._id

    @property
    def rift_id(self) -> str:
        """
        Return the owning Rift id.

        Returns:
            str: The Rift id given at construction.

        Raises:
            RuntimeError: If the system has been cleaned.
        """
        self.check_cleaned()
        return self._rift_id

    @property
    def space_id(self) -> str:
        """
        Return the owning room id.

        Returns:
            str: The room id given at construction.

        Raises:
            RuntimeError: If the system has been cleaned.
        """
        self.check_cleaned()
        return self._space_id

    def list_incidents(
            self,
            conduit: Conduit,
            *,
            status: Optional[str] = None,
    ) -> Tuple[IncidentRecord, ...]:
        """
        Return the incidents melder recorded for one conduit's Spellbook, as detached, read-only records.

        Purpose:
            The read behind the room command `devops_list_incidents`: what melder found broken or still owed in the
            conduit's Book - `spell_broken`, `impacted_by_dependency`, `validation_required`, and a failed ownership
            transfer's incidents - which melder opens and resolves itself.

        Contract:
            - Refuses a bad `status` before the conduit is touched, then returns `conduit._list_incidents(member)`:
              the records pinned to the conduit's Book, open first, then acknowledged, suppressed and resolved, in
              opening order within each; each a frozen `IncidentRecord` copy that a later change does not reach.
            - `status`: None for every status, an `IncidentStatus` member, or a str equal to a member's value -
              "open", "acknowledged", "resolved" or "suppressed" - taken as that member.
            - An automatic frame records no incident, so it lists none.

        Args:
            conduit:
                The conduit whose Book to read, already resolved through the room's access checks.
            status:
                The one status to list, as a member or its value; None (the default) for all.

        Returns:
            Tuple[IncidentRecord, ...]: The Book's incident records, in the order above; empty when it has none.

        Raises:
            RuntimeError: If this system, the conduit or its frame has been cleaned.
            ValueError: If `status` is a str other than the four values; the message names them.
            TypeError: If `status` is neither None, an `IncidentStatus` member nor a str.
        """
        self.check_cleaned()
        member = self._incident_status_of(status)
        return conduit._list_incidents(member)

    def validate_pending(
            self,
            conduit: Conduit,
            *,
            spell_ids: Optional[Sequence[str]] = None,
    ) -> Tuple[str, ...]:
        """
        Run, in one call, the full checks that notches, late binds and cleanups left owed in one conduit's Spellbook.

        Purpose:
            The check behind `devops_validate_pending` in the capability and codegen rooms. A notch or a late bind
            makes a version active that still owes its full check - every phase, as a meld runs them - and records
            it as a `validation_required` incident, as `cleanup_spell` does for each class that takes what it removed
            (#387); this runs the owed checks of a whole batch at once and settles what passes.

        Contract:
            - Refuses a bad `spell_ids` before the conduit is touched, then returns
              `conduit._validate_pending(spell_ids)`: the active version of each lineage with an unresolved
              `validation_required` incident in the conduit's Book, narrowed to the lineages `spell_ids` names; one
              check at a time, each holding one ticket of the conduit's creation gate; nothing built. A passing check
              resolves its incident "validated"; a failing one converts it into `spell_broken` and the batch goes on.
            - Returns the passed spell ids in check order; raises one SpellbookValidationError after the batch when
              any check failed. An automatic frame returns `()`.
            - `spell_ids`: None for every pending lineage, or a sequence (a list or tuple) of non-empty spell ids.

        Args:
            conduit:
                The conduit whose Book to check, already resolved through the room's access checks.
            spell_ids:
                The spell ids whose lineages to check, or None (the default) for every pending lineage.

        Returns:
            Tuple[str, ...]: The spell ids of the versions whose full check passed, in check order.

        Raises:
            RuntimeError: If this system or the conduit has been cleaned, or the conduit's creation gate is closed.
            TypeError: If `spell_ids` is a str, not a sequence, or holds a value that is not a str.
            ValueError: If `spell_ids` holds an empty id.
            SpellbookValidationError: After the whole batch, when at least one full check failed.
            MeldExecutionError: At once, when a check meets a late bind of another thread or a dirty root.
        """
        self.check_cleaned()
        self._check_pending_spell_ids(spell_ids)
        return conduit._validate_pending(spell_ids)

    @staticmethod
    def _incident_status_of(status: object) -> Optional[IncidentStatus]:
        """
        Take `list_incidents`' `status` argument as an `IncidentStatus` member, or refuse it.

        Contract:
            - None and a member are returned as they are - the member test first, because a StrEnum member is also a
              str.
            - A str equal to a member's value is that member; another str raises ValueError naming the four values.
            - Anything else raises TypeError naming its type. Reads the argument only.

        Args:
            status: The value the caller passed, read as `object`: the public annotation states the contract, this
                enforces it.

        Returns:
            Optional[IncidentStatus]: The member, or None for every status.

        Raises:
            ValueError: A str that is not one of the four values.
            TypeError: A value that is neither None, a member nor a str.
        """
        if status is None or isinstance(status, IncidentStatus):
            return status
        if isinstance(status, str):
            for member in IncidentStatus:
                if member.value == status:
                    return member
            raise ValueError(
                "devops_list_incidents(status=...) takes None, an IncidentStatus member or one of 'open', "
                f"'acknowledged', 'resolved', 'suppressed'; got {status!r}."
            )
        raise TypeError(
            "devops_list_incidents(status=...) takes None, an IncidentStatus member or its value as a str; got "
            f"{type(status).__name__}."
        )

    @staticmethod
    def _check_pending_spell_ids(spell_ids: object) -> None:
        """
        Refuse a `validate_pending` `spell_ids` argument that is not None or a sequence of non-empty str.

        Contract:
            - None passes. A str (a single id is a common slip), and anything that is not a
              `collections.abc.Sequence`, raise TypeError; an entry that is not a str raises TypeError and an empty
              one ValueError. Reads the argument only, before anything else is read.

        Args:
            spell_ids: The value the caller passed, read as `object`: the public annotation states the contract,
                this enforces it.

        Returns:
            None.

        Raises:
            TypeError: A str, a non-sequence, or a non-str entry.
            ValueError: An empty entry.
        """
        if spell_ids is None:
            return
        if isinstance(spell_ids, str) or not isinstance(spell_ids, Sequence):
            raise TypeError(
                "devops_validate_pending(spell_ids=...) takes None or a sequence of spell ids (a list or tuple of "
                f"str); got {type(spell_ids).__name__}."
            )
        for spell_id in spell_ids:
            if not isinstance(spell_id, str):
                raise TypeError(
                    f"devops_validate_pending(spell_ids=...) takes spell ids as str; got {type(spell_id).__name__} "
                    f"({spell_id!r})."
                )
            if not spell_id:
                raise ValueError(
                    "devops_validate_pending(spell_ids=...) got an empty spell id; pass the spell_id bind, "
                    "bind_inactive or notch_spell named."
                )
