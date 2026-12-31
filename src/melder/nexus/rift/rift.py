from contextlib import contextmanager
import threading
from typing import Any, Dict, Iterator, Optional, Sequence, Tuple, TYPE_CHECKING

from melder.nexus.configuration.rift_space_type import RiftSpaceType
from melder.nexus.rift.rift_gate.rift_gate import RiftGate
from melder.nexus.rift.frame_link.frame_link_contract import FrameLinkContract
from melder.nexus.rift.rift_space.capability_rift_space import CapabilityRiftSpace
from melder.nexus.rift.rift_space.codegen_rift_space import CodegenRiftSpace
from melder.nexus.rift.rift_space.static_rift_space import StaticRiftSpace
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder
from melder.utilities.helpers.init_helpers import InitHelpers
if TYPE_CHECKING:
    from melder.aether.conduit.conduit import Conduit
    from melder.nexus.nexus import Nexus
    from melder.nexus.configuration.rift_configuration import RiftConfiguration
    from melder.nexus.rift.frame_viewer.frame_viewer import FrameViewer
    from melder.nexus.rift.projection.codegen_projection import CodegenProjection
    from melder.nexus.rift.projection.command_projection import CommandProjection
    from melder.nexus.rift.projection.frame_projection_set import FrameProjectionSet
    from melder.nexus.rift.projection.view_projection import ViewProjection
    from melder.nexus.rift.rift_space.rift_space import RiftSpace
    from melder.utilities.logger.safe_logger import SafeLogger


class Rift(Cleanable):
    """
    Internal

    Live Rift runtime object created and registered by `Nexus`.

    Purpose:
        Represent one live Rift that owns its own immediate runtime state,
        explicit frame-link contracts and one owned room without requiring a
        separate public state object.

    Contract:
        - Owns a per-Rift configuration snapshot, explicit frame-link
          contracts, and one primary room.
        - Owns only live Rift runtime state, not global registry or Nexus-wide
          configuration.
        - Programs one primary concrete space from the chosen Rift
          `space_type` during creation.
        - Does not eagerly realize Nexus frames during creation.
        - Defers target-frame selection to later explicit linking.
        - Treats `Aether` as hidden substrate reached later by lower runtime
          layers such as workstation/workspace logic.

    Room Mode Matrix:
        - `static`
          - Programs `StaticRiftSpace`.
          - Uses the static viewer/command posture.
          - Defaults workstation binds to weak when callers omit `weak_ref`.
          - Denies topology mutation and direct create-path spell activation.
        - `capability`
          - Programs `CapabilityRiftSpace`.
          - Broad manual runtime/object access without codegen.
          - Defaults workstation binds to strong.
          - Lower Melder frame/runtime truth still decides what actually works.
        - `codegen`
          - Programs `CodegenRiftSpace`.
          - Keeps a selected slim runtime-helper subset rather than capability
            parity.
          - Owns one internal `CodegenSystem`; `CodegenCommandSystem`
            delegates `validate_codegen(...)` / `execute_codegen(...)` into
            that engine and emits full-source codegen room-memory records.

    Lifecycle:
        Created by `Nexus`, then registered into the Nexus registry. Cleanup
        clears the owned room and owned live-state references.

    TODO:
        When Rift-owned Melder frames are introduced for local conduit hosting,
        bind them in the most permissive AR posture by default:
        `rift_enabled=True`, `ai_native_enabled=True`, and
        `system_state=dynamic`.

    Threading:
        Refresh orchestration is the concurrency-sensitive path: on an ACL
        change the Rift is asked for fresh projections and applies them to its
        hosted assets. The config-backed refresh barrier
        (`projection_refresh_gate_enabled` and its timeout/poll settings) blocks
        new entrants at the Rift gate, drains in-flight tickets, refreshes once,
        then reopens.
        Agent doors hold the calling thread's ticket on this Rift's gate while
        they run (GitHub #274, step 3), so a removal waits for them and refuses
        new ones and an ACL refresh drains them. The Rift's own doors are the
        methods an agent calls: `get_frame_link_contract`, `create_frame_link`,
        `get_frame_viewer`, `get_nexus_frame`, `create_nexus_frame`,
        `list_accessible_nexus_frame_names` and
        `list_accessible_non_nexus_frame_names` (the room's workstation, viewer
        and commands are doors through their own objects). A call nested in
        another call of the same Rift passes by re-entry.
        The rest take no ticket because Nexus calls them while it refreshes,
        registers or removes this Rift - with the gate disabled or closed, where
        a ticket would park or be refused: `list_assigned_frame_names`,
        `get_selected_contract_names` (Nexus builds the Rift's projection sets
        with it during a refresh), `refresh_runtime_projections`,
        `mark_registered` / `mark_active` / `mark_inactive`,
        `on_nexus_frame_disposed`, and every property. No untagged path calls a
        door of its own Rift: they go through the untagged private
        implementations (`_get_frame_link_contract`, `_create_frame_link`).
        The Rift keeps `_lock` after cleanup, the documented exception to
        `Cleanable`'s lock rule: `create_frame_link` publishes its contract and
        `_apply_projection_sets` installs a refresh under it, each checking
        `_cleaned` there. A removal landing after an attach reserved its
        budget slot, or after a refresh's sets were built, makes it give the
        slot back or clean those sets and raise the cleaned error (GitHub
        #274); one landing earlier on an untagged path can hit the unlocked reads.
        Cleanup marks the Rift cleaned under the lock and cleans the room after
        releasing it, so an agent attaching through the room's command system,
        which holds the command lock while it takes the Rift lock, cannot freeze
        against a removal (GitHub #274, C3). Nexus marks a registered Rift in
        the registry phase of its end (`Nexus._end_rift`, for `remove_rift` and
        `cleanup()` alike) and decrements the target-frame budget for exactly
        the frames attached at that moment, so an attach that publishes later
        gives its own reservation back (the R4 residual).

    Lifecycle / Cleanup:
        Cleanup cleans the one owned space, the owned config snapshot, the owned
        `RiftGate`, and every engaged `FrameLinkContract`, then clears Rift-local
        metadata and cleans the logger LAST. It keeps `_lock` (see Threading).
        The mark and the teardown are separate steps (`_mark_cleaned` or
        `_mark_cleaned_for_removal`, then `_clean_owned_state`), and whoever
        marks the Rift runs the teardown.
        `cleanup()` of a registered Rift is the same end as `Nexus.remove_rift`:
        Nexus drains its gate, takes it off its registries and then has it
        cleaned (0.2.8367, GitHub #495). Until then a direct cleanup left the Rift
        registered, and the next change of the access rules failed on it.

    Registration:
        MELDER KERNEL - guarded. Rifts are created and registered by `Nexus`
        (`Nexus.create_rift`), never constructed directly.

    Subsystem Context:
        The live AR runtime object: `Nexus` is the process-wide root, `Rift` is
        one live connection into Melder's object world, and `RiftSpace` is the
        room a user actually works in. A Rift owns exactly ONE primary room,
        programmed from `space_type` at creation - there is no room registry and
        no active-space switching.

    System Context:
        Rift creation and frame attachment are deliberately SEPARATE STEPS, and
        that staging is the important design fact. `create_rift` builds a bare
        live Rift with a programmed room and no target frame;
        `create_frame_link(frame_name)` is the later explicit attachment that
        validates target-frame policy, REQUIRES descriptor truth to already
        exist, delegates Nexus-managed authorization back through `Nexus`,
        checks the frame's rule set `default` against that truth, and refreshes
        the viewer.
        Splitting them means a Rift can exist and be configured before any frame
        is chosen, and that attachment failures never leave a half-built Rift.
        Rift does NOT own Melder's object world - it is where an agent gains
        mediated access to it. Lower Melder frame and runtime truth always wins:
        a room may advertise a capability the underlying frame refuses, and the
        frame's answer is final.
        Known limitation, stated honestly: `on_nexus_frame_disposed(...)` is
        still only a logging seam. Rooms have a real room-local event system,
        but there is no Rift-level event orchestration layer yet.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. One live AR connection. Created bare by Nexus with a single primary room
        from space_type; attach targets afterwards with create_frame_link(frame_name), which
        REQUIRES descriptor truth to exist. Reach the room via .space.
    """

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_rift_name",
        "_lock",
        "_logger",
        "_nexus",
        "_configuration",
        "_rift_gate",
        "_frame_link_contracts_by_frame_name",
        "_projection_sets_by_frame_name",
        "_space",
        "_is_registered",
        "_is_active",
        "_metadata",
    ]

    def __init__(
            self,
            nexus: "Nexus",
            *,
            configuration: RiftConfiguration,
            rift_gate: Optional[RiftGate] = None,
            rift_name: Optional[str] = None,
            rift_id: Optional[str] = None,
            space_id: Optional[str] = None,
            metadata: Optional[Dict[str, object]] = None,
            logger: Optional[Any] = None,
    ) -> None:
        """
        Internal

        Initialize one live Rift object.

        Args:
            nexus:
                Owning Nexus singleton.
            configuration:
                Finalized per-Rift configuration snapshot.
            rift_gate:
                Optional pre-created Rift gate. When omitted, one standalone
                gate is created for this Rift instance.
            rift_name:
                Optional stable Rift name.
            rift_id:
                Optional explicit Rift id.
            space_id:
                Optional explicit primary-space id.
            metadata:
                Optional Rift-level metadata.
            logger:
                Optional explicit logger override used instead of the default
                provider-backed logger.

        Returns:
            None.

        Contract:
            - Copies incoming metadata into a Rift-owned mutable dict.
            - Owns exactly one `RiftGate`.
            - Starts with no engaged target-frame contracts.
            - Programs one primary concrete space from the configuration's
              `space_type` and room/event settings.
            - Defers logger resolution to `_initialize_logging(...)`.
        """
        if nexus is None:
            raise TypeError("nexus cannot be None.")
        from melder.nexus.nexus import Nexus
        if not isinstance(nexus, Nexus):
            raise TypeError("nexus must satisfy Nexus.")
        if not nexus.is_configured:
            raise RuntimeError("Rift requires a configured Nexus.")
        if not nexus.is_activated:
            raise RuntimeError("Rift requires an enabled Nexus.")
        if not configuration.frozen:
            raise RuntimeError("Rift requires a finalized RiftConfiguration.")

        super().__init__()
        self._id: str = rift_id or IDBuilder.create_id()
        self._rift_name: Optional[str] = rift_name
        self._lock: threading.RLock = threading.RLock()
        self._logger: SafeLogger = InitHelpers.resolve_safe_logger(None)
        self._nexus: "Nexus" = nexus
        self._configuration: RiftConfiguration = configuration
        self._rift_gate: RiftGate = rift_gate if rift_gate is not None else RiftGate()
        self._frame_link_contracts_by_frame_name: Dict[str, FrameLinkContract] = {}
        self._projection_sets_by_frame_name: Dict[str, FrameProjectionSet] = {}
        self._space: Optional[RiftSpace] = None
        self._is_registered: bool = False
        self._is_active: bool = False
        self._metadata: Dict[str, object] = dict(metadata) if metadata else {}
        self._initialize_logging(logger)
        self._space = self._create_primary_space_from_configuration(space_id=space_id)

    def _initialize_logging(self, logger: Optional[Any]) -> None:
        """
        Internal

        Establish the Rift logger through the hosted utility system.

        Priority:
            1) Explicit logger arg
            2) AetherUtilitySystem channel logger
            3) Silent no-op logger

        Args:
            logger:
                Optional explicit logger override.

        Returns:
            None.
        """
        try:
            if logger is not None:
                self._logger = InitHelpers.resolve_safe_logger(logger)
            else:
                self._logger = InitHelpers.resolve_channel_logger(
                    self,
                    groups=["rift", "lifecycle"],
                    system_groups=["nexus", "aether"],
                    props={
                        "rift_id": self._id,
                        "rift_name": self._rift_name,
                    },
                    channels="system",
                )
        except Exception as e:
            self._logger = InitHelpers.resolve_safe_logger(None)
            self._logger.error(
                f"Failed to initialize Rift logger: {e}",
                "_initialize_logging",
                exc_info=True,
            )

    def cleanup(self) -> None:
        """
        Internal

        End this Rift: take it off Nexus, then clean its room and the rest.

        Contract:
            - A registered Rift ends as `Nexus.remove_rift` ends it, through the
              same step (`Nexus._end_rift`; 0.2.8367, GitHub #495): its gate
              closes, the threads inside finish their calls, it leaves every
              Nexus registry with its name, its gate and its frame counts, a
              frame that Nexus made ends with its last room, and then the Rift's
              own state is cleaned. Works while Nexus is deactivated, too.
            - Never waits for the calling thread's own ticket, so an agent may
              end the Rift that it is inside.
            - Cleans every owned room before clearing the room registries.
            - Cleans the owned per-Rift configuration snapshot before dropping
              the reference.
            - Clears room registries and live state references only after owned
              teardown completes.
            - Does not attempt to clean Nexus or Aether-owned global state.
            - Leaves the Rift unusable after cleanup.
            - Keeps `_lock`: an attach's publish and a refresh's apply check
              `_cleaned` under it (GitHub #274).
            - A second cleanup does nothing. One that overlaps a running one ends
              once the other has taken the Rift off Nexus, which can be before
              that teardown finishes.

        Returns:
            None.

        Raises:
            RuntimeError: If threads other than the caller are still inside when
                Nexus's drain times out
                (`projection_refresh_gate_timeout_seconds`). The Rift then stays
                registered with its gate closed to new work, and the cleanup can
                be repeated once they have left.
            Exception: What ending a frame raised that Nexus made for its rooms.
                The Rift itself has ended and is cleaned by then.

        Threading:
            Reads the registration under the Rift lock, and calls Nexus with no
            lock held: the drain waits for agents that may need this one. The
            room and the rest are cleaned with no Rift lock held
            (`_clean_owned_state`). Agent paths take the room's command lock
            and then the Rift's - `CommandSystem.link_frame` attaches through
            `create_frame_link` - so cleaning the room under the Rift lock could
            freeze against them (GitHub #274, C3). `_cleaned`, set under the
            lock, already makes an attach's publish and a refresh's apply back
            out.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            nexus = self._nexus if self._is_registered else None
        if nexus is None:
            self._end_outside_nexus()
            return
        nexus._end_rift(self)

    def _end_outside_nexus(self) -> None:
        """
        Internal

        Mark this Rift cleaned and clean its state, leaving Nexus's registries alone.

        Contract:
            - For the two cases in which no registry has to hear of it: a Rift
              that was never registered, such as one whose creation failed, and
              `Nexus.cleanup`, which has drained every gate already and clears
              its registries itself.
            - Drains nothing, and leaves a Rift alone that is cleaned already.

        Returns:
            None.

        Raises:
            Exception: What cleaning the room raises.

        Threading:
            Marks the Rift under the Rift lock (`_mark_cleaned`), and cleans
            after releasing it (`_clean_owned_state`).
        """
        if self._mark_cleaned():
            self._clean_owned_state()

    def _mark_cleaned(self) -> bool:
        """
        Internal

        Mark this Rift cleaned under its lock, once.

        Contract:
            - Returns True to the one caller that marked it, which then owns
              the teardown (`_clean_owned_state`); False when it was already
              marked.
            - Every check of `_cleaned` refuses new Rift work from here on; an
              attach's publish and a refresh's apply read it under the same
              lock (GitHub #274).

        Returns:
            bool: True when this call marked the Rift cleaned.

        Threading:
            Takes only the Rift lock, briefly.
        """
        if self.is_cleaned:
            return False
        with self._lock:
            if self.is_cleaned:
                return False
            self._cleaned = True
            return True

    def _mark_cleaned_for_removal(self) -> Tuple[str, ...]:
        """
        Internal

        Mark this Rift cleaned under its lock for `Nexus._end_rift` and return
        the frames attached at that moment.

        Contract:
            - The caller owns the teardown and must call `_clean_owned_state`
              next; a later `cleanup()` returns at once.
            - An attach publishes its contract under the same lock, so it lands
              either before this mark - its frame is in the returned names - or
              after it, finds the Rift cleaned and gives its own reservation
              back (GitHub #274, the R4 residual).

        Returns:
            Tuple[str, ...]: The frame names attached when the Rift was marked,
            in attach order.

        Raises:
            RuntimeError: If the Rift is already cleaned.

        Threading:
            Takes only the Rift lock, briefly; `Nexus._end_rift` calls it
            under the Nexus lock (Nexus, then Rift - the order `Nexus.cleanup`
            takes; nothing under the Rift lock takes the Nexus lock).
        """
        with self._lock:
            self.check_cleaned()
            self._cleaned = True
            return tuple(self._frame_link_contracts_by_frame_name.keys())

    def _clean_owned_state(self) -> None:
        """
        Internal

        Clean the room and every other owned object after the Rift was marked
        cleaned, with no Rift lock held.

        Contract:
            - Called once, by the caller that marked the Rift
              (`_end_outside_nexus`, or `Nexus._end_rift` after
              `_mark_cleaned_for_removal`).
            - Cleans the room, the configuration snapshot, the gate, the
              projection sets and the frame-link contracts, then the logger
              last, and deletes every field but `_lock`. No attach or refresh
              changes the registries after the mark, so they are read here
              without the lock.

        Returns:
            None.

        Threading:
            Runs without the Rift lock: cleaning the room takes the room's
            child locks, which agent paths hold while they take the Rift lock
            (GitHub #274, C3).
        """
        self._logger.info("Cleaning Rift runtime state.", "cleanup")
        if self._space is not None:
            self._space.cleanup()
        if self._configuration is not None:
            self._configuration.cleanup()
        if self._rift_gate is not None:
            self._rift_gate.cleanup()
        self._metadata.clear()
        for projection_set in self._projection_sets_by_frame_name.values():
            projection_set.cleanup()
        self._projection_sets_by_frame_name.clear()
        for frame_link_contract in self._frame_link_contracts_by_frame_name.values():
            frame_link_contract.cleanup()
        self._frame_link_contracts_by_frame_name.clear()
        self._logger.cleanup()

        del self._projection_sets_by_frame_name
        del self._nexus
        del self._configuration
        del self._rift_gate
        del self._frame_link_contracts_by_frame_name
        del self._space
        del self._is_registered
        del self._is_active
        del self._metadata
        del self._rift_name
        del self._id
        del self._logger

    @property
    def id(self) -> str:
        """
        Purpose:
            Return the canonical Rift id.

        Returns:
            str: Stable Rift id.
        """
        self.check_cleaned()
        return self._id

    @property
    def rift_name(self) -> Optional[str]:
        """
        Purpose:
            Return the optional stable Rift name.

        Returns:
            Optional[str]: Rift name when one is assigned.
        """
        self.check_cleaned()
        return self._rift_name

    @property
    def configuration(self) -> RiftConfiguration:
        """
        Purpose:
            Return the finalized per-Rift configuration snapshot.

        Returns:
            RiftConfiguration: Owned configuration snapshot.
        """
        self.check_cleaned()
        return self._configuration

    @property
    def rift_gate(self) -> RiftGate:
        """
        Purpose:
            Return the Rift-owned gate for this runtime instance.

        Returns:
            RiftGate: Rift-scoped gate.
        """
        self.check_cleaned()
        return self._rift_gate

    def list_assigned_frame_names(self) -> Tuple[str, ...]:
        """
        Internal

        Return the frame names assigned to this Rift.

        Contract:
            - Returns a TUPLE SNAPSHOT of the frames this rift is contracted to. This
              is the rift's REACHABILITY BOUNDARY: every viewer query is scoped to
              these frames, and a frame absent here is invisible to the rift entirely.
            - Order follows the contract map's insertion order, not sorted order.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            Tuple[str, ...]: Assigned frame names.
        """
        self.check_cleaned()
        return tuple(self._frame_link_contracts_by_frame_name.keys())

    def get_frame_link_contract(self, frame_name: str) -> FrameLinkContract:
        """
        Return the per-frame contract for one engaged frame.

        Contract:
            - Returns the live contract object, not a copy.

        Args:
            frame_name:
                Engaged target frame name.

        Returns:
            FrameLinkContract: Per-frame contract object.

        Raises:
            ValueError:
                If `frame_name` is empty or not engaged on this Rift.
            RuntimeError:
                If the Rift is cleaned, or its gate refuses the call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3). Paths Nexus drives use the
            untagged `_get_frame_link_contract`.
        """
        self.check_cleaned()
        with self._entered_door():
            return self._get_frame_link_contract(frame_name)

    def _get_frame_link_contract(self, frame_name: str) -> FrameLinkContract:
        """
        Return the per-frame contract for one engaged frame, without the gate.

        Purpose:
            The untagged implementation of `get_frame_link_contract`, for the
            paths that must not take a ticket on their own Rift - the refresh
            Nexus drives through `get_selected_contract_names`, the viewer
            metadata snapshot.

        Args:
            frame_name:
                Engaged target frame name.

        Returns:
            FrameLinkContract: Per-frame contract object.

        Raises:
            ValueError:
                If `frame_name` is empty or not engaged on this Rift.
            RuntimeError:
                If the Rift is cleaned.
        """
        self.check_cleaned()
        if not frame_name:
            raise ValueError("frame_name cannot be empty.")
        try:
            return self._frame_link_contracts_by_frame_name[frame_name]
        except KeyError as exc:
            raise ValueError(
                "Rift '{0}' is not engaged with frame '{1}'.".format(
                    self._id,
                    frame_name,
                )
            ) from exc

    def get_selected_contract_names(self, frame_name: str) -> Dict[str, str]:
        """
        Return the selected ACL contract names for one engaged frame.

        Args:
            frame_name:
                Engaged target frame name.

        Contract:
            - Reports the contracts CURRENTLY SELECTED for one frame, which is narrower
              than the contracts available - selection is what actually shapes the
              projection.
            - Requires the frame to be assigned to this rift; an unassigned frame
              raises rather than returning an empty tuple.

        Threading:
            Unsynchronized read; a snapshot only. Takes no gate ticket: Nexus
            calls it while it builds this Rift's projection sets during a
            refresh, with the gate disabled (GitHub #274, step 3).

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            Dict[str, str]: Selected view/command/codegen contract names.
        """
        self.check_cleaned()
        return self._get_frame_link_contract(frame_name).get_selected_contract_names()

    def create_frame_link(self, frame_name: str) -> None:
        """
        Validate and engage one target frame on this Rift's frame contract.

        Public: agents attach targets with it directly, or through their room's
        `CommandSystem.link_frame`, and may call it in parallel (GitHub #274;
        the owner, 2026-11-08). (Corrected 2026-11-08: this was marked
        Internal while the class docstring pointed agents at it.)

        Args:
            frame_name:
                Target frame name to engage.

        Contract:
            - Validates target-frame policy and runtime posture through Nexus.
            - Delegates Nexus-managed frame attachment authorization back
              through Nexus before the frame link is created.
            - The room reads the frame's rule set `default` (D45), and the
              attach makes no set of its own. So a later change of `default`
              reaches this room (0.2.8367, GitHub #423). Until then the first
              attach copied it into a set with the frame's name, and no room
              read `default` any more.
            - Validates that set against descriptor truth.
            - Registers the frame on the Rift-local frame contract.
            - Refreshes the owned-space viewer when descriptor truth is
              available for the currently assigned frame set.
            - Attaches a frame once: another attach of the same frame,
              concurrent or later, keeps the published contract and the
              frame's single budget count; a reservation that published
              nothing is given back to Nexus.

        Returns:
            None.

        Raises:
            ValueError: If `frame_name` is empty, the frame has no descriptor,
                or it fails Nexus's target-frame policy or budget.
            RuntimeError: If the Rift is cleaned - also when a removal
                overtakes the attach after its budget reservation, which is
                given back first.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the whole attach (GitHub #274, step 3), so a removal started
            meanwhile waits until the attach has published its contract and
            refreshed - it then gives the frame's budget count back with the
            others - and a removal already closing the gate refuses the attach
            at once. `CommandSystem.link_frame` reaches it by re-entry.
            Validation and the budget reservation run without the Rift lock,
            which Nexus forbids holding across the reservation. The contract is
            published under the Rift lock with a re-check, so concurrent
            attaches of one frame publish one contract and keep one budget
            count (GitHub #274, R4).
        """
        self.check_cleaned()
        with self._entered_door():
            self._create_frame_link(frame_name)

    def _create_frame_link(self, frame_name: str) -> None:
        """
        Validate and engage one target frame, without the gate.

        Purpose:
            The untagged implementation of `create_frame_link`. Only the public
            door holds a ticket; this body keeps the attach's own guards - the
            budget reservation given back when a removal overtakes the attach
            (GitHub #274, the R4 residual) - for any path that runs it without
            one.

        Args:
            frame_name:
                Target frame name to engage.

        Returns:
            None.

        Raises:
            ValueError: If `frame_name` is empty, the frame has no descriptor,
                or it fails Nexus's target-frame policy or budget.
            RuntimeError: If the Rift is cleaned - also when a removal
                overtakes the attach after its budget reservation, which is
                given back first.

        Threading:
            As `create_frame_link`, minus the gate: validation and the
            reservation run without the Rift lock, the contract is published
            under it with a re-check.
        """
        self.check_cleaned()
        if not frame_name:
            raise ValueError("frame_name cannot be empty.")
        is_nexus_managed_frame = self._authorize_nexus_managed_frame_link(
            frame_name
        )
        if not is_nexus_managed_frame:
            self._nexus._validate_target_frame_names((frame_name,))
        requested_space_type = self._configuration.space_type
        self._nexus._validate_target_frame_runtime_requirements(
            frame_name,
            requested_space_type,
        )
        try:
            descriptor = self._nexus._get_required_frame_descriptor(frame_name)
        except KeyError as exc:
            raise ValueError(
                "Target frame '{0}' has no descriptor and cannot be targeted yet.".format(
                    frame_name
                )
            ) from exc
        configuration = self._nexus.get_current_frame_acl_configuration(frame_name)
        try:
            self._nexus._validate_frame_acl_configuration_against_descriptor(
                frame_name,
                configuration,
                descriptor,
            )
        finally:
            configuration.cleanup()
        is_new_frame = frame_name not in self._frame_link_contracts_by_frame_name
        if is_new_frame:
            # Atomic check-and-increment on the shared Nexus target-frame budget
            # BEFORE creating the Rift-local contract: the validate and the
            # ref-count increment must be one critical section so two Rifts
            # attaching distinct frames cannot both pass the same empty budget
            # under the free-threaded runtime (BUG-055). Reserving first means a
            # cap refusal raises before any Rift-local state is created.
            # `nexus` is held in a local on purpose: a removal that cleans this
            # Rift during the attach deletes `_nexus`, and the reservation must
            # still go back to the Nexus that holds it (GitHub #274, R4).
            nexus = self._nexus
            nexus._reserve_target_frame(frame_name)
            with self._lock:
                # Publish under the Rift lock, which cleanup keeps, checking again:
                # two attaches of one frame both pass the unlocked check above, so
                # the second to arrive gives its reservation back instead of
                # replacing the first contract, and a Rift cleaned meanwhile
                # publishes nothing (GitHub #274, R4).
                published = (
                    not self.is_cleaned
                    and frame_name not in self._frame_link_contracts_by_frame_name
                )
                if published:
                    from melder.nexus.rift.frame_link.frame_link_contract import (
                        FrameLinkContract,
                    )
                    self._frame_link_contracts_by_frame_name[frame_name] = FrameLinkContract(
                        rift_id=self._id,
                        frame_name=frame_name,
                        metadata={
                            "rift_name": self._rift_name,
                        },
                    )
            if not published:
                nexus._release_target_frame(frame_name)
                self.check_cleaned()
        self.refresh_runtime_projections()

    def _authorize_nexus_managed_frame_link(self, frame_name: str) -> bool:
        """
        Authorize one frame-link request against Nexus-managed frame policy.

        Purpose:
            Keep `Rift` out of the business of re-implementing Nexus-managed
            frame topology rules when the target frame belongs to the
            Nexus-managed frame registry.

        Args:
            frame_name:
                Target frame name being attached through the frame-link API.

        Returns:
            bool: True when the target frame is Nexus-managed and authorized.
        """
        return self._nexus.authorize_frame_link_for_rift(
            self._id,
            frame_name,
        )

    def refresh_runtime_projections(
            self,
            *,
            frame_names: Optional[Sequence[str]] = None,
    ) -> Dict[str, FrameProjectionSet]:
        """
        Build fresh runtime projections and sync the hosted room assets.

        Purpose:
            Refresh the owned room's projection sets and synchronize the
            existing durable viewer asset in place.

        Args:
            frame_names:
                Optional explicit multi-frame refresh scope.

        Returns:
            Dict[str, IFrameProjectionSet]: Fresh projection sets keyed by
            frame name.
        """
        self.check_cleaned()
        assigned_frame_names = self.list_assigned_frame_names()
        selected_frame_names = assigned_frame_names
        if frame_names is not None:
            selected_frame_names = self._normalize_refresh_frame_names(
                frame_names
            )
            for frame_name in selected_frame_names:
                if frame_name not in assigned_frame_names:
                    raise ValueError(
                        "Frame '{0}' is not assigned to Rift '{1}'.".format(
                            frame_name,
                            self._id,
                        )
                    )
        projection_sets_by_frame_name = self._nexus.create_frame_projection_sets_for_rift(
            self._id,
            frame_names=selected_frame_names if frame_names is not None else None,
        )
        merge = frame_names is not None
        self._apply_projection_sets(
            projection_sets_by_frame_name,
            merge=merge,
        )
        return projection_sets_by_frame_name

    def _apply_projection_sets(
            self,
            projection_sets_by_frame_name: Dict[str, FrameProjectionSet],
            *,
            merge: bool = False,
    ) -> None:
        """
        Apply fresh projection sets to this Rift's internal projection registry.

        Purpose:
            Keep projection ownership on the Rift so room assets can consume the
            current compiled state without the room managing projection
            lifecycles directly.

        Args:
            projection_sets_by_frame_name:
                Fresh projection sets keyed by frame name.
            merge:
                When True, replace only the named incoming projection sets and
                preserve unaffected installed sets.

        Contract:
            - Takes ownership of the incoming sets: they are installed, or -
              when the Rift is cleaned - cleaned here, since no one else holds
              them.

        Returns:
            None.

        Raises:
            RuntimeError: If the Rift is cleaned, including by a removal that
                overtook the refresh after Nexus built its sets; the incoming
                sets are cleaned first (GitHub #274, R5).

        Threading:
            Checks `_cleaned` under the Rift lock, which cleanup keeps, and only
            there: a check before the lock would raise with the incoming sets
            left uncleaned.
        """
        with self._lock:
            if self.is_cleaned:
                # A removal cleaned this Rift after the refresh built these sets -
                # before this call or while it waited on the lock. Nothing else
                # will clean them, so clean them, then raise the cleaned error
                # (GitHub #274, R5).
                for projection_set in projection_sets_by_frame_name.values():
                    projection_set.cleanup()
                self.check_cleaned()
            if merge:
                merged_projection_sets_by_frame_name = dict(
                    self._projection_sets_by_frame_name
                )
                for frame_name, projection_set in projection_sets_by_frame_name.items():
                    current_projection_set = merged_projection_sets_by_frame_name.get(
                        frame_name
                    )
                    if (
                            current_projection_set is not None
                            and current_projection_set is not projection_set
                    ):
                        current_projection_set.cleanup()
                    merged_projection_sets_by_frame_name[frame_name] = projection_set
                self._projection_sets_by_frame_name = (
                    merged_projection_sets_by_frame_name
                )
                return
            for projection_set in self._projection_sets_by_frame_name.values():
                projection_set.cleanup()
            self._projection_sets_by_frame_name = dict(projection_sets_by_frame_name)

    def _get_required_frame_projection_set(self, frame_name: str) -> FrameProjectionSet:
        """
        Return one required projection set by frame name.

        Args:
            frame_name:
                Target frame name.

        Returns:
            FrameProjectionSet: Required projection set.
        """
        self.check_cleaned()
        try:
            return self._projection_sets_by_frame_name[frame_name]
        except KeyError as exc:
            raise ValueError(
                "Projection set for frame '{0}' was not found.".format(frame_name)
            ) from exc

    def _build_selected_contract_names_by_frame_name(self) -> Dict[str, Dict[str, str]]:
        """
        Return the current selected ACL contract names keyed by frame.

        Returns:
            Dict[str, Dict[str, str]]: Selected contract names by frame.
        """
        return {
            frame_name: self.get_selected_contract_names(frame_name)
            for frame_name in self.list_assigned_frame_names()
        }

    def _build_frame_viewer_metadata(self) -> Dict[str, object]:
        """
        Build one Rift-owned frame-assignment and ACL-selection snapshot.

        Purpose:
            Expose the current frame-link-contract and ACL-family selection
            state directly from `Rift` without treating `FrameViewer` as a
            passthrough metadata shell.

        Returns:
            Dict[str, object]: Rift-side frame-assignment metadata derived from
            current contracts.
        """
        refreshed_assigned_frame_names = self.list_assigned_frame_names()
        selected_contract_names_by_frame_name = (
            self._build_selected_contract_names_by_frame_name()
        )
        return {
            "frame_count": len(refreshed_assigned_frame_names),
            "available_view_count": len(refreshed_assigned_frame_names),
            "rift_id": self._id,
            "frame_link_contract_ids_by_frame_name": {
                # The untagged lookup: this snapshot is internal and must not take a ticket on its own Rift.
                current_frame_name: self._get_frame_link_contract(
                    current_frame_name
                ).contract_id
                for current_frame_name in refreshed_assigned_frame_names
            },
            "assigned_frame_names": refreshed_assigned_frame_names,
            "selected_contract_names_by_frame_name": (
                selected_contract_names_by_frame_name
            ),
            "acl_selection_by_frame_name": selected_contract_names_by_frame_name,
            "contract_names_by_frame_name": selected_contract_names_by_frame_name,
        }

    def _get_required_view_projection(self, frame_name: str) -> ViewProjection:
        """
        Return one required view projection.

        Args:
            frame_name:
                Target frame name.

        Returns:
            ViewProjection: Required view projection.
        """
        return self._get_required_frame_projection_set(frame_name).view_projection

    def _get_required_command_projection(self, frame_name: str) -> CommandProjection:
        """
        Return one required command projection.

        Args:
            frame_name:
                Target frame name.

        Returns:
            CommandProjection: Required command projection.
        """
        return self._get_required_frame_projection_set(frame_name).command_projection

    def _get_required_codegen_projection(self, frame_name: str) -> CodegenProjection:
        """
        Return one required codegen projection.

        Args:
            frame_name:
                Target frame name.

        Returns:
            CodegenProjection: Required codegen projection.
        """
        return self._get_required_frame_projection_set(frame_name).codegen_projection

    def _get_default_runtime_frame_name(self) -> Optional[str]:
        """
        Return the default runtime frame name for internal asset consumers.

        Returns:
            Optional[str]: Default frame name, or None when no hosted frame is
            available.
        """
        self.check_cleaned()
        assigned_frame_names = self.list_assigned_frame_names()
        if len(assigned_frame_names) == 1:
            return assigned_frame_names[0]
        return None

    @staticmethod
    def _normalize_refresh_frame_names(
            frame_names: Sequence[str],
    ) -> Tuple[str, ...]:
        """
        Normalize one explicit projection-refresh frame batch.

        Args:
            frame_names:
                Requested frame names for the refresh batch.

        Returns:
            Tuple[str, ...]: Deduplicated frame names in first-seen order.

        Raises:
            ValueError:
                If the payload is empty, is a bare string, or contains an empty
                frame name.
        """
        if isinstance(frame_names, str):
            raise ValueError(
                "frame_names must be a sequence of frame names, not one string."
            )
        normalized_frame_names = []
        seen_frame_names = set()
        for frame_name in frame_names:
            if not isinstance(frame_name, str) or not frame_name:
                raise ValueError("frame_names must contain non-empty frame names.")
            if frame_name in seen_frame_names:
                continue
            seen_frame_names.add(frame_name)
            normalized_frame_names.append(frame_name)
        if len(normalized_frame_names) == 0:
            raise ValueError("frame_names cannot be empty.")
        return tuple(normalized_frame_names)

    def get_frame_viewer(self) -> FrameViewer:
        """
        Internal

        Return the attached frame viewer for the owned space or raise.

        Contract:
            - Returns the space's frame viewer BY REFERENCE. It is owned by the space,
              not created here, so repeated calls yield the SAME viewer - unlike the
              viewer's own `get_view_*` accessors, which build fresh helpers per call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3), so it is refused at once while a
            removal closes the gate. Otherwise an unsynchronized read; a snapshot
            only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned, or its gate refuses
                the call.

        Returns:
            FrameViewer: Attached frame viewer for the owned space.
        """
        self.check_cleaned()
        with self._entered_door():
            return self.space.frame_viewer

    @property
    def space(self) -> RiftSpace:
        """
        Purpose:
            Return the one owned RiftSpace for this Rift.

        Returns:
            RiftSpace: Owned primary space.
        """
        self.check_cleaned()
        if self._space is None:
            raise ValueError("Rift has no owned space.")
        return self._space

    @property
    def metadata(self) -> Dict[str, object]:
        """
        Purpose:
            Return the live Rift metadata map.

        Contract:
            Returns the live mutable metadata dict owned by this Rift, not a
            detached copy.

        Returns:
            Dict[str, object]: Rift-level metadata.
        """
        self.check_cleaned()
        return self._metadata

    @property
    def is_registered(self) -> bool:
        """
        Purpose:
            Return whether this Rift is registered in Nexus.

        Returns:
            bool: True when registered.
        """
        self.check_cleaned()
        return self._is_registered

    @property
    def is_active(self) -> bool:
        """
        Purpose:
            Return whether this Rift is currently active.

        Returns:
            bool: True when active.
        """
        self.check_cleaned()
        return self._is_active

    def mark_registered(self) -> None:
        """
        Internal

        Mark this Rift as registered in Nexus.

        Contract:
            - Sets the local registration flag under the Rift lock.
            - Does not register the Rift in Nexus by itself; callers should
              use this after the owning Nexus registry mutation succeeds.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._is_registered = True

    def mark_active(self) -> None:
        """
        Internal

        Mark this Rift as active.

        Contract:
            - Sets only the local active-state flag under the Rift lock.
            - Does not create spaces or register additional runtime objects.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._is_active = True

    def mark_inactive(self) -> None:
        """
        Internal

        Mark this Rift as inactive.

        Contract:
            - Clears only the local active-state flag under the Rift lock.
            - Does not remove spaces or detach frame assignments.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._is_active = False

    def _create_primary_space_from_configuration(
            self,
            *,
            space_id: Optional[str] = None,
    ) -> RiftSpace:
        """
        Internal

        Create the one primary concrete space declared by the Rift
        configuration.

        Contract:
            - Instantiates exactly one primary room from the configured
              `space_type`.
            - Uses the configured space name.
            - Returns the resulting room so the Rift can own it directly as its
              immutable primary space.
            - Current mapping is:
              - `static` -> `StaticRiftSpace`
              - `capability` -> `CapabilityRiftSpace`
              - `codegen` -> `CodegenRiftSpace`

        Args:
            space_id:
                Optional explicit primary-space id.

        Returns:
            RiftSpace: Primary space for this Rift.
        """
        self.check_cleaned()
        configured_space_type = self._configuration.space_type
        configured_space_name = self._configuration.get_property("space_name")
        if configured_space_name is not None and not isinstance(
                configured_space_name,
                str,
        ):
            raise TypeError("space_name must be a string or None.")
        primary_space: RiftSpace
        if configured_space_type == RiftSpaceType.codegen:
            primary_space = CodegenRiftSpace(
                owner_rift_id=self._id,
                rift=self,
                space_name=configured_space_name,
                rift_gate=self._rift_gate,
                space_id=space_id,
            )
        elif configured_space_type == RiftSpaceType.capability:
            primary_space = CapabilityRiftSpace(
                owner_rift_id=self._id,
                rift=self,
                space_name=configured_space_name,
                rift_gate=self._rift_gate,
                space_id=space_id,
            )
        else:
            primary_space = StaticRiftSpace(
                owner_rift_id=self._id,
                rift=self,
                space_name=configured_space_name,
                rift_gate=self._rift_gate,
                space_id=space_id,
            )
        return primary_space
    def get_nexus_frame(self, frame_name: Optional[str] = None) -> Conduit:
        """
        Internal

        Return one rooted Nexus-managed conduit through Nexus policy.

        Args:
            frame_name:
                Optional explicit Nexus frame name.

        Contract:
            Delegates rooted conduit resolution to Nexus using this Rift's
            identity and the current Nexus/Rift frame policy.

        Returns:
            Conduit: Root conduit for the resolved Nexus-managed frame.

        Raises:
            ValueError: If the requested frame is not available to this Rift
                under the current frame policy.
            RuntimeError: If the Rift is cleaned, or its gate refuses the call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3); `CommandSystem.get_nexus_frame`
            reaches it by re-entry.
        """
        self.check_cleaned()
        with self._entered_door():
            return self._nexus.get_nexus_frame_for_rift(self._id, frame_name=frame_name)

    def create_nexus_frame(
            self,
            frame_name: Optional[str] = None,
            root_conduit_name: str = "root",
            immutable: bool = False,
    ) -> Conduit:
        """
        Internal

        Create one new rooted Nexus-managed conduit through Nexus policy.

        Args:
            frame_name:
                Optional explicit Nexus frame name.
            root_conduit_name:
                Root conduit name to use for newly created frames.
            immutable:
                Immutable flag for indexed/shared creation.

        Contract:
            Delegates strict frame creation to Nexus using this Rift's
            identity and current frame policy.

        Returns:
            Conduit: Root conduit for the newly created frame.

        Raises:
            ValueError: If the target Nexus-managed frame already exists or
                creation is invalid under the current topology rules.
            RuntimeError: If the Rift is cleaned, or its gate refuses the call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3).
        """
        self.check_cleaned()
        with self._entered_door():
            return self._nexus.create_nexus_frame_for_rift(
                self._id,
                frame_name=frame_name,
                root_conduit_name=root_conduit_name,
                immutable=immutable,
            )

    def list_accessible_nexus_frame_names(self) -> Tuple[str, ...]:
        """
        Internal

        Return the Nexus frame names this Rift may currently access.

        Contract:
            Delegates to Nexus and returns a snapshot tuple of currently
            accessible frame names for this Rift.

        Returns:
            Tuple[str, ...]: Accessible Nexus frame names.

        Raises:
            RuntimeError: If the Rift is cleaned, or its gate refuses the call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3); the viewer's multi-frame reads
            reach it by re-entry.
        """
        self.check_cleaned()
        with self._entered_door():
            return self._nexus.list_accessible_nexus_frame_names(self._id)

    def list_accessible_non_nexus_frame_names(self) -> Tuple[str, ...]:
        """
        Internal

        Return the published non-Nexus frame names this Rift may currently
        target.

        Contract:
            Delegates to Nexus and returns a snapshot tuple of currently
            accessible published non-Nexus frame names for this Rift.

        Returns:
            Tuple[str, ...]: Accessible published non-Nexus frame names.

        Raises:
            RuntimeError: If the Rift is cleaned, or its gate refuses the call.

        Threading:
            An agent door: holds the calling thread's ticket on this Rift's gate
            for the call (GitHub #274, step 3); the viewer's multi-frame reads
            reach it by re-entry.
        """
        self.check_cleaned()
        with self._entered_door():
            return self._nexus.list_accessible_non_nexus_frame_names(self._id)

    @contextmanager
    def _entered_door(self) -> Iterator[None]:
        """
        Hold this Rift's gate for one call through an agent door.

        Contract:
            - Admits the calling thread at the gate - a thread already inside
              the Rift passes by re-entry - and releases the admission when the
              call returns or raises (GitHub #274, step 3).
            - The gate is held in a local: a removal during the call - the same
              thread's removal of its own Rift - deletes `_rift_gate`, and the
              release after a cleaned gate is a quiet no-op.
            - Callers check `_cleaned` first; a cleaned Rift has no gate field.

        Yields:
            None.

        Raises:
            RuntimeError: If the gate refuses the call (terminally closed for a
                removal, or disabled in "raise" entry mode).
        """
        rift_gate = self._rift_gate
        rift_gate.admit_ticket()
        try:
            yield
        finally:
            rift_gate.unregister_ticket()

    def on_nexus_frame_disposed(self, frame_name: str) -> None:
        """
        Internal

        Placeholder hook for later Rift/workspace frame-disposal event
        propagation.

        Args:
            frame_name:
                Frame name that was disposed externally.

        Contract:
            Currently logs the disposal observation only; it does not yet
            mutate local frame-name state or room attachments.

        Returns:
            None.
        """
        self.check_cleaned()
        self._logger.info(
            "Observed disposal of Nexus frame '{0}'.".format(frame_name),
            "on_nexus_frame_disposed",
        )
        return




