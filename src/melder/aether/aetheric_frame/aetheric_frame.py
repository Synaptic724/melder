import threading
from types import TracebackType
from typing import TYPE_CHECKING, List, Optional, Set, Dict, Tuple, Type, ClassVar, Any

from melder.utilities.helpers.ulid_factory import new_ulid

# Melder Imports
from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.aetheric_frame.aetheric_frame_configuration import AethericFrameConfiguration
from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.aetheric_frame.lookup_container import LookupContainer
from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.aetheric_frame.dev_ops.dev_ops_manager import DevOpsManager
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.utilities.synchronization.running_checks import RunningChecks
if TYPE_CHECKING:
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.spellbook.bind.spell_index import SpellIndex
    from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
    from melder.aether.aether import Aether
    from melder.crystallizer.crystallizer import Crystallizer


class AethericFrame(Cleanable):
    """
    Manage one isolated runtime frame within `Aether`.

    `AethericFrame` is the per-frame ownership boundary beneath the global
    `Aether` singleton. It owns the frame-local conduit registry, spell/index
    registries, frame-level posture/config references, and the DevOps services
    tied to that frame. It also owns the frame-local `ConduitCloud`, which in
    turn owns the cluster registry and cluster lifecycle.

    Contract:
      - Owns root conduits and their spell registries.
      - Owns a stable root-conduit name index for per-frame lookup.
      - Owns the version registry for every `SpellIndex` in this frame.
      - Holds the `SpellIdRegistry` its Spellbooks claim spell_ids in (`spell_id_registry`): under process-wide
        unique spell ids the Aether's, which every frame shares; under per-frame ones its own, cleaned with the
        frame (0.2.8327, GitHub #361).
      - Owns one `DevOpsInformationRegistry` as the frame-local topology and
        transaction mirror for reporting and future strategy resolution.
      - Owns one `ConduitCloud` over the frame-local conduit registries.
      - Owns `SpellSystemStates` and `DevOpsManager` for this frame.
      - Owns one `RunningChecks`, the count of the checks that are running in this frame. A spell's cleanup waits there
        before it takes the spell apart (0.2.8351, GitHub #391).
      - Owns one narrow frame-level AR posture object distinct from the richer
        shared Spellbook configuration object.
      - Detaches itself from `Aether` only after frame-owned cleanup completes.

    Threading / Concurrency:
      - Uses one frame-local `RLock` to guard cleanup and frame-owned registry
        mutation.
      - Relies on child objects to guard their own internal state.

    Threading:
        One frame-local `RLock` guards cleanup and frame-owned registry
        mutation; children guard their own state. The frame does NOT take a
        child's lock, which keeps the lock order strictly downward:
        frame -> child, never child -> frame.

    Lifecycle / Cleanup:
        Under V3 Horizon lazy frames, `import melder` creates ZERO frames - the
        first `Spellbook` births the frame it names via `_ensure_frame`
        (get-or-create is the intended semantic), and a collapsed configuration
        falls back to a lazily created "default". Teardown detaches from
        `Aether` only AFTER frame-owned cleanup completes, so a half-torn frame
        is never reachable from the global registry.

    Registration:
        MELDER KERNEL - guarded. Frames are created through Spellbook conjure
        or Nexus-managed creation, never constructed directly.

    Subsystem Context:
        Layer 2 of the runtime, between the `Aether` singleton and `Spellbook`.
        It owns three distinct families: RUNTIME (root conduits, spell/index
        registries, `ConduitCloud`), CONTROL PLANE (`SpellSystemStates`,
        `DevOpsManager` and through it `ChangeControlManager` + `RiskManager`),
        and POSTURE (the narrow `AethericFrameConfiguration`). Conduits live
        inside a frame; they never reach across to another.

    System Context:
        The frame is the ISOLATION BOUNDARY that makes multi-tenant runtime
        work possible in one process. Two frames can hold identically named
        conduits, clusters, and spells without collision, which is why
        Nexus can offer `single`, `indexed`, and `one_per_workspace` topologies
        as pure frame policy rather than as runtime special-cases.
        Frames also come BEFORE books in the canonical boot order
        (Aether|AetherUtilitySystem -> Crystallizer -> MutationResearch ->
        Nexus -> AETHERIC_FRAME -> Spellbook -> Conduit|Ward), and the reason is
        concrete: the frame owns the dynamic gate that conjure's
        `check_system_state` reads. A book cannot decide whether it may conjure
        dynamically until its frame's posture exists - which is exactly why the
        crystallizer's `frame_posture` preflight row warns when a restore finds
        a book whose frame twin is missing.
        Posture is bound ONCE per frame: a later same-frame conjure does not
        overwrite it, so the first book to land defines the frame's contract and
        subsequent books join it rather than silently redefining it underneath
        the conduits already running there.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Manage one isolated runtime frame within `Aether`. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_aether",
        "name",
        "_id",
        "_lock",
        "_conduits",
        "_conduit_ids_by_name",
        "_spell_registry",
        "_spell_id_registry",
        "_owns_spell_id_registry",
        "_lookup_container",
        "_running_checks",
        "_conduit_cloud",
        "_devops_information_registry",
        "_spell_system_states",
        "_dev_ops_manager",
        "_configuration",
        "_frame_configuration",
        "_crystallizer",
    ]

    def __init__(self, aether: "Aether", name: str) -> None:
        """
        Initialize a new AethericFrame.

        Args:
            aether:
                Owning `Aether` singleton is responsible for registry attachment
                and detachment of this frame.
            name: Human-readable name for this frame. Used for identification
                  and logging; uniqueness is expected but not enforced here.

        Contract:
            - Creates the frame-owned dev-ops information registry before
              child dev-ops services that borrow it.
            - Passes that registry into `ConduitCloud` and `DevOpsManager`
              during construction.
            - Keeps frame-local ownership centralized here so runtime objects
              can unregister against the frame boundary during cleanup.
            - Takes its `SpellIdRegistry` by the spell-id regime the Aether
              holds as the frame is born: the Aether's shared registry,
              borrowed, under process-wide unique spell ids; a registry of its
              own under per-frame ones. Both of the Aether's frame-birth paths
              construct the frame under the Aether lock, and the regime cannot
              change while any frame exists, so every live frame took its
              registry under the same regime.

        Returns:
            None.
        """
        super().__init__()

        if aether is None:
            raise TypeError("aether cannot be None")
        from melder.aether.aether import Aether as _Aether
        if not isinstance(aether, _Aether):
            raise TypeError("aether must satisfy Aether")
        if not name:
            raise ValueError("name cannot be empty")

        self._aether: "Aether" = aether
        self._crystallizer: Crystallizer = aether._crystallizer
        self.name: str = name
        self._id: str = new_ulid()
        self._lock: threading.RLock = threading.RLock()

        # All root conduits created in this frame:
        #   conduit_id -> Conduit
        self._conduits: Dict[str, Conduit] = {}
        # Stable root-conduit name registry:
        #   conduit_name -> conduit_id
        self._conduit_ids_by_name: Dict[str, str] = {}

        # SpellIndex registry per conduit:
        #   conduit_id -> Set[SpellIndex]
        self._spell_registry: Dict[str, Set[SpellIndex]] = {}

        # Spell-id ownership: spell_id -> the Spellbook that owns it, claimed at every bind (0.2.8327, GitHub #361).
        # Under process-wide unique spell ids every frame shares the Aether's registry, borrowed; under per-frame ones
        # this frame owns a registry of its own and cleans it at its teardown.
        self._owns_spell_id_registry: bool = not aether._process_wide_unique_spell_ids
        self._spell_id_registry: SpellIdRegistry = (
            SpellIdRegistry() if self._owns_spell_id_registry else aether._spell_id_registry
        )

        # Framewide ACTIVE binding-signature lookup. Owns its own lock, so
        # claim/release never take the frame RLock.
        #   (frame_key, bind_key) -> active spell_id
        self._lookup_container: LookupContainer = LookupContainer()

        # The checks that are running in this frame, whichever Book they are about. Whoever reads spells out of a copy
        # registers here, and `Spellbook._wait_for_running_checks` waits here before a spell is taken apart (0.2.8351,
        # GitHub #391). Owns its own lock, so neither takes the frame RLock.
        self._running_checks: RunningChecks = RunningChecks()

        # Frame-local topology and transaction registry used by DevOps-facing
        # reporting and future transaction resolution.
        self._devops_information_registry: DevopsInformationRegistry = (
            DevopsInformationRegistry(self.name)
        )

        # Cloud borrows roots for clusters and owns separate named-scope discovery.
        self._conduit_cloud: ConduitCloud = ConduitCloud(
            name=name,
            aetheric_frame=self,
            conduits=self._conduits,
            devops_information_registry=self._devops_information_registry,
        )

        # Per-frame graph + dirtiness registry for all spell indexes.
        self._spell_system_states: SpellSystemStates = SpellSystemStates(
            self,
            self._devops_information_registry,
        )

        # Per-frame DevOps hub: incidents + change-control over this frame.
        # The Aether-owned LoadGate is borrowed here (documented private seam:
        # frames are Aether-owned) and forwarded to the TransactionMediator so
        # root transaction starts on this frame respect load authority - even
        # for frames born mid-load, since the gate predates every frame.
        self._dev_ops_manager: DevOpsManager = DevOpsManager(
            self._spell_system_states,
            self._devops_information_registry,
            load_gate=aether._load_gate,
        )

        # Optional explicit frame-owned shared rich Spellbook configuration.
        self._configuration: Optional[SpellbookConfiguration] = None
        # Narrow frame-level AR posture owned by the frame itself.
        self._frame_configuration: AethericFrameConfiguration = (
            AethericFrameConfiguration(
                origin_spellbook_id=None,
                system_state=SystemState.automatic,
                ai_native_enabled=False,
                rift_enabled=False,
                shared_framewide_spellbook_configuration=False,
            )
        )

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        """
        Clean up the frame and all of its owned runtime state.

        Contract:
        - Idempotent and lock-guarded.
        - Cleans frame-owned conduits, registries, mutation services, and
          DevOps services before dropping top-level references.
        - Detaches the cleaned frame from its owner `Aether` after teardown is
          complete.

        Returns:
            None.

        Lifecycle:
            Deletes the frame's owned references but keeps `_lock` (and the
            `_cleaned` flag), so a reader that holds the frame - Aether's cross-frame
            sweep - can take the lock on a cleaned frame and read `_cleaned` under it.
            (cross_object_lock_gaps, 0.2.8231)
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._cleanup_data_structures()
            # True frame death: the frame detaches from the live Aether
            # below, so its twin leaves the record. The conduit/spellbook
            # subtree already evicted itself during the cascade above; the
            # profile's by-frame net covers anything that slipped a gate.
            if self._crystallizer.activated:
                self._crystallizer.emit_frame_removed(self.name)
            if self._frame_configuration is not None:
                self._frame_configuration.cleanup()
            if self._configuration is not None:
                self._configuration.cleanup()
            self._aether._detach_cleaned_frame(self.name, self)

            del self._frame_configuration
            del self._configuration
            del self._id
            del self.name
            del self._aether
            del self._crystallizer
        # `_lock` is kept, a documented post-cleanup field: a reader that passed `check_cleaned()` just before a
        # racing cleanup still takes it on a frame another thread cleaned, as Spell keeps its lock for
        # `_spell_index_unless_cleaned` (cross_object_lock_gaps, 0.2.8231). The cleanup-safe spell-id probes it was
        # kept for left with the spell-id registry (0.2.8327, GitHub #361).



    def _roots_borrowers_first(self) -> List[Conduit]:
        """
        Return the frame's roots in the order in which they have to end.

        Purpose:
            A borrower's objects may use what its lender built. So they are closed while that is still open
            (GitHub #403). In the order of conjuring, a lender often came first.

        Contract:
            - Whoever borrows stands before whoever lends to it, also over several links. Otherwise, the order of
              conjuring stays.
            - In a ring of roots that borrow from each other, one has to end after its lender. Each of them still ends
              once, and closes what it holds.
            - Best-effort, like the teardown that it serves: a root whose links can't be read, because it's ending on
              another thread, is logged and counts as one that lends nothing.

        Returns:
            List[Conduit]: Every root of the frame, once.

        Threading:
            Runs inside `cleanup()`, under the frame's lock. Takes one ward's lock at a time.
        """
        ordered: List[Conduit] = []
        seen: Set[int] = set()
        for root in list(self._conduits.values()):
            pending: List[Tuple[Conduit, bool]] = [(root, False)]
            while pending:
                conduit, borrowers_are_in = pending.pop()
                if borrowers_are_in:
                    ordered.append(conduit)
                    continue
                if id(conduit) in seen:
                    continue
                seen.add(id(conduit))
                pending.append((conduit, True))
                try:
                    borrowers = conduit._conduit_ward._get_borrowing_conduits()
                except Exception:
                    self._log_teardown_error("Error reading who borrows from a conduit during frame teardown")
                    continue
                pending.extend((borrower, False) for borrower in reversed(borrowers))
        return ordered

    def _log_teardown_error(self, message: str) -> None:
        """
        Log the error that is being handled, and let the teardown go on.

        Args:
            message: What the frame was doing.

        Returns:
            None.
        """
        if self._aether._logger is not None:
            self._aether._logger.error(message, "_cleanup_data_structures", exc_info=True)

    def _cleanup_data_structures(self) -> None:
        """
        Clean up all frame-owned registries and child services.

        Contract:
        - Ends a borrower before its lender (`_roots_borrowers_first`), so what a
          borrower built is closed while the things it uses are still open.
        - Cleans child conduits before clearing conduit registries. A conduit whose
          teardown raises (disposal failures are raised only after its teardown
          finishes) is logged through the Aether logger and the frame keeps going.
        - Cleans the frame-owned dev-ops registry after child objects and
          after `DevOpsManager` drops its borrowed reference.
        - Clears the SpellIndex registry owned by the frame.
        - Cleans its `SpellIdRegistry` when the frame owns it (per-frame spell
          ids), after its conduits - their Books release their ids as they are
          torn down; a shared registry, the Aether's, is only dropped.
        - Cleans the count of running checks after its conduits, whose teardown
          still lets the melds inside them finish their checks.
        - Cleans conduit cloud, spell-system-state, and DevOps services when
          present. The cloud raises its clusters' team-store disposal failures
          after it finished (0.2.8237); frame teardown logs them through the
          Aether logger, as it does a failing conduit, and keeps going.

        Returns:
            None.
        """
        # Conduits
        if self._conduits is not None:
            for conduit in self._roots_borrowers_first():
                try:
                    conduit.permanent_cleanup()
                except Exception:
                    # Frame cleanup never dies on conduit cleanup: log the failure
                    # and keep going (DevOps surfaces can record incidents from the
                    # log). A conduit raises its disposal failures only after its
                    # own teardown finished.
                    self._log_teardown_error("Error cleaning conduit during frame teardown")
            self._conduits.clear()

        if self._conduit_ids_by_name is not None:
            self._conduit_ids_by_name.clear()

        # SpellIndex registry
        if self._spell_registry is not None:
            self._spell_registry.clear()

        # Spell-id registry: cleaned only when this frame owns it (per-frame spell ids). The Aether's shared registry
        # outlives every frame and is cleaned by the Aether.
        if self._owns_spell_id_registry:
            self._spell_id_registry.cleanup()

        # Dynamic conduit cloud (cleaned after every root, so each root has left
        # its cluster and only the clusters' team stores remain to dispose).
        if self._conduit_cloud is not None:
            try:
                self._conduit_cloud.cleanup()
            except Exception:
                self._log_teardown_error("Error cleaning the conduit cloud during frame teardown")

        # Spell system states registry
        if self._spell_system_states is not None:
            self._spell_system_states.cleanup()

        # DevOps manager (incidents + change control)
        if self._dev_ops_manager is not None:
            self._dev_ops_manager.cleanup()

        if self._devops_information_registry is not None:
            self._devops_information_registry.cleanup()

        if self._lookup_container is not None:
            self._lookup_container.cleanup()

        self._running_checks.cleanup()

        del self._conduits
        del self._conduit_ids_by_name
        del self._spell_registry
        del self._spell_id_registry
        del self._owns_spell_id_registry
        del self._conduit_cloud
        del self._devops_information_registry
        del self._lookup_container
        del self._running_checks
        del self._spell_system_states
        del self._dev_ops_manager

    def register_root_conduit(self, conduit: Conduit) -> None:
        """
        Register one root conduit into the frame-owned root-conduit stores.

        Contract:
            Admit its name through Cloud's shared root/lesser namespace before
            changing root ownership. Promotion may replace this same identity's
            prior lesser alias. Lock order is frame then the leaf Cloud lock.

        Args:
            conduit:
                Root conduit to attach to this frame.

        Returns:
            None.

        Raises:
            ValueError:
                If the conduit name is missing, its root id is registered, or
                another root/lesser owns or reserves the requested name.
        """
        self.check_cleaned()
        with self._lock:
            if conduit._conduit_state is not ConduitState.normal:
                raise ValueError("Only normal conduits can be registered as root conduits.")
            conduit_id = conduit._id
            conduit_name = conduit._name
            if not conduit_name:
                raise ValueError("Root conduit name is required.")
            if conduit_id in self._conduits:
                raise ValueError(
                    "Conduit with ID {0} already exists.".format(conduit_id)
                )
            self._conduit_cloud._register_named_conduit(conduit)
            self._conduits[conduit_id] = conduit
            self._conduit_ids_by_name[conduit_name] = conduit_id
            self._devops_information_registry.register_spellbook_conduit_ownership(
                spellbook_id=conduit._spellbook._id,
                conduit_id=conduit_id,
            )

    def unregister_root_conduit(self, conduit: Conduit) -> None:
        """
        Remove one root conduit from the frame-owned root-conduit stores.

        Contract:
            Retire this exact identity's named entry before dropping root maps.
            Also retire an old lesser alias when a post-attachment promotion
            failed before root registration; the missing-root error still raises.
            Directory helpers do not call back into the frame or the conduit.

        Args:
            conduit:
                Root conduit to detach from this frame.

        Returns:
            None.

        Raises:
            ValueError:
                If the conduit id is not currently registered in this frame.
        """
        self.check_cleaned()
        with self._lock:
            conduit_id = conduit._id
            self._conduit_cloud._unregister_named_conduit(conduit)
            removed = self._conduits.pop(conduit_id, None)
            if removed is None:
                raise ValueError(
                    "Conduit with ID {0} does not exist.".format(conduit_id)
                )
            conduit_name = removed._name
            if conduit_name:
                mapped_id = self._conduit_ids_by_name.get(conduit_name)
                if mapped_id == conduit_id:
                    self._conduit_ids_by_name.pop(conduit_name, None)
            self._devops_information_registry.unregister_spellbook_conduit_ownership(
                spellbook_id=removed._spellbook._id,
                conduit_id=conduit_id,
            )


    # ------------------------------------------------------------------
    # Context Manager
    # ------------------------------------------------------------------
    def __enter__(self) -> "AethericFrame":
        """
        Enter the frame lock context and return `self`.

        Returns:
            AethericFrame:
                This frame instance while the frame-level lock is held.
        """
        self.check_cleaned()
        self._lock.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[Type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Exit the frame lock context and release the frame-level lock.

        Returns:
            None.
        """
        # No check_cleaned() here to guarantee lock release on teardown paths.
        self._lock.release()

    # ------------------------------------------------------------------
    # DevOps / control-plane accessors
    # ------------------------------------------------------------------
    @property
    def spell_system_states(self) -> SpellSystemStates:
        """
        Per-frame SpellSystemStates registry.

        This is the "control tower" for:
          - SpellIndex graph topology,
          - dirty vs transitively dirty flags,
          - basic impact analysis.

        MutationResearch and DevOpsManager both use this as the ground truth.
        """
        self.check_cleaned()
        return self._spell_system_states

    @property
    def conduit_cloud(self) -> "ConduitCloud":
        """
        Return the frame-owned conduit cloud (public accessor).

        Purpose:
            Retire the documented cross-package seam (public_cloud_seams
            2026-07-12): the restore engine and the load-admission host
            preflight previously read `_conduit_cloud` directly with a
            deliberate-seam comment; borrowers now come through here.

        Returns:
            ConduitCloud: The cloud owned by this frame.

        Raises:
            RuntimeError: If the frame has been cleaned.
        """
        self.check_cleaned()
        return self._conduit_cloud

    @property
    def dev_ops_manager(self) -> DevOpsManager:
        """
        Per-frame DevOps hub.

        Exposes:
          - incident_manager
          - change_control_manager
          - direct access back to SpellSystemStates

        This is the primary entrypoint for AI / tools that want to reason
        about health, incidents, and pending changes in this frame.
        """
        self.check_cleaned()
        return self._dev_ops_manager

    @property
    def devops_information_registry(self) -> DevopsInformationRegistry:
        """
        Frame-owned topology and transaction registry.

        Purpose:
            Expose the frame-local registry that runtime objects and dev-ops
            services use for identity, relation, and live-transaction
            bookkeeping.

        Returns:
            DevopsInformationRegistry:
                The registry owned by this frame.
        """
        self.check_cleaned()
        return self._devops_information_registry

    def register_devops_identity(
            self,
            identity: DevopsIdentity,
            *,
            object_ref: Optional[Any] = None,
    ) -> None:
        """
        Register one object identity into the frame-owned dev-ops registry.

        Args:
            identity:
                Identity surface to register.
            object_ref:
                Optional live object reference to store beside the identity.

        Contract:
            - Delegates registration directly into the frame-owned registry.
            - Does not mutate any other frame-owned registries.

        Returns:
            None.
        """
        self.check_cleaned()
        self._devops_information_registry.register_identity(
            identity,
            object_ref=object_ref,
        )

    def unregister_devops_identity(self, identity: DevopsIdentity) -> None:
        """
        Remove one object identity from the frame-owned dev-ops registry.

        Args:
            identity:
                Identity surface to remove.

        Contract:
            - Delegates unregister work directly into the frame-owned registry.
            - Safe for identity cleanup flows that need a stable frame entry
              point for detachment.

        Returns:
            None.
        """
        self.check_cleaned()
        self._devops_information_registry.unregister_identity(identity)

    @property
    def frame_configuration(self) -> Optional[AethericFrameConfiguration]:
        """
        Return the frame-owned narrow frame-level AR posture.

        Returns:
            Optional[AethericFrameConfiguration]: Frame posture object while the
            frame is live. Frames create a default posture during init, and later
            Spellbook/Nexus paths freeze that object into its canonical state.
        """
        self.check_cleaned()
        return self._frame_configuration

    @property
    def shared_spellbook_configuration(self) -> Optional[SpellbookConfiguration]:
        """
        Return the frame-wide shared rich Spellbook configuration, when this frame shares one.

        Purpose:
            Public read of the configuration Spellbooks in this frame adopt while the frame posture shares the rich
            configuration, so a host can compare a configuration against it without reading `_configuration`.

        Contract:
            - Returns the configuration only while `frame_configuration.shared_framewide_spellbook_configuration` is
              True, and None otherwise: the same gate a Spellbook applies before adopting it.
            - Also None while sharing is on but no Spellbook has bound one yet. The first conjuring Spellbook binds
              its frozen configuration; later Spellbooks adopt that object.
            - Returns the live object by reference. The frame owns it and cleans it with the frame; the caller must
              not clean it.

        Threading:
            Unsynchronized reads: the posture flag (read under the posture's own lock), then the bound reference,
            which is set once under the Aether lock and not replaced while the frame lives.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Returns:
            Optional[SpellbookConfiguration]: The shared configuration, or None.

        Raises:
            RuntimeError: If the frame has been cleaned.
        """
        self.check_cleaned()
        if not self._frame_configuration.shared_framewide_spellbook_configuration:
            return None
        return self._configuration

    def freeze_frame_configuration(
            self,
            origin_spellbook_id: Optional[str] = None,
    ) -> AethericFrameConfiguration:
        """
        Freeze the frame-owned posture configuration and return it.

        Purpose:
            Seal the frame's narrow AR posture into its canonical, immutable
            state at the Spellbook/Nexus activation boundary, and let the
            configuration emit its crystallizer twin at that moment (freeze IS
            the emission factor).

        Contract:
            - Serialized by the frame instance lock.
            - Delegates to the configuration's own `freeze`, supplying the
              frame's identity (`origin_frame_name = self.name`, plus the
              optional originating spellbook id) so the emitted twin anchors by
              frame name.
            - Returns the SAME live configuration object (now frozen), never a
              copy; a subsequent freeze is a no-op at the configuration level.

        Args:
            origin_spellbook_id:
                Spellbook driving the activation, recorded on the emitted twin;
                None when the frame freezes outside a spellbook context.

        Returns:
            AethericFrameConfiguration: The frozen frame posture configuration.

        Raises:
            RuntimeError: If the frame has no configuration to freeze, or the
                frame has already been cleaned.

        Threading:
            Holds the frame instance lock across the freeze and twin emission so
            no concurrent posture read observes a half-frozen configuration.
        """
        self.check_cleaned()
        with self._lock:
            if self._frame_configuration is None:
                raise RuntimeError("Frame configuration is unavailable.")
            # The frame configuration owns its own twin emission at freeze
            # (configuration activation is the emission factor); the frame
            # supplies its identity so the twin can anchor by frame name.
            self._frame_configuration.freeze(
                origin_spellbook_id=origin_spellbook_id,
                origin_frame_name=self.name,
            )
            return self._frame_configuration

    def bind_frame_configuration(
            self,
            frame_configuration: AethericFrameConfiguration,
    ) -> AethericFrameConfiguration:
        """
        Bind one frame-level posture object onto this frame.

        Purpose:
            Keep the frame-posture lifecycle inside the owning `AethericFrame`
            instead of routing the behaviour through `Aether`.

        Contract:
            - First successful bind freezes the frame-owned posture.
            - A later same-posture bind is idempotent.
            - A later conflicting bind keeps the canonical frame posture and
              cleans the attempted object.
            - When the frame still holds the default unfrozen posture object,
              the attempted posture values are copied into that canonical object
              and the attempted object is cleaned.

        Args:
            frame_configuration:
                Attempted posture object to bind.

        Returns:
            AethericFrameConfiguration: The canonical frame-owned posture object
            after the bind attempt.

        Raises:
            TypeError: If `frame_configuration` is not an
                `AethericFrameConfiguration`.
            RuntimeError: If the frame has been cleaned.
        """
        self.check_cleaned()
        if not isinstance(frame_configuration, AethericFrameConfiguration):
            raise TypeError(
                "frame_configuration must be an AethericFrameConfiguration."
            )

        with self._lock:
            existing_frame_configuration = self._frame_configuration
            if existing_frame_configuration is None:
                self._frame_configuration = frame_configuration
                canonical = self.freeze_frame_configuration(
                    origin_spellbook_id=frame_configuration.origin_spellbook_id
                )
                self._propagate_transaction_wait_posture(canonical)
                return canonical

            if not existing_frame_configuration._frozen:
                origin_spellbook_id = frame_configuration.origin_spellbook_id
                if existing_frame_configuration is not frame_configuration:
                    existing_frame_configuration.with_system_state(
                        frame_configuration.system_state
                    )
                    existing_frame_configuration.with_ai_native(
                        frame_configuration.ai_native_enabled
                    )
                    existing_frame_configuration.with_rift_enabled(
                        frame_configuration.rift_enabled
                    )
                    existing_frame_configuration.with_shared_framewide_spellbook_configuration(
                        frame_configuration.shared_framewide_spellbook_configuration
                    )
                    # The caching posture travels with the rest (2026-09-26): a
                    # recorded frame twin carries the cache flag and root, and a
                    # restore that dropped them would silently conjure against
                    # the default cache root instead of the recorded one.
                    existing_frame_configuration.with_system_caching_enabled(
                        frame_configuration.system_caching_enabled
                    )
                    existing_frame_configuration.with_system_cache_root_path(
                        frame_configuration.system_cache_root_path
                    )
                    existing_frame_configuration.with_disable_all_transactions_after_conjure(
                        frame_configuration.disable_all_transactions_after_conjure
                    )
                    existing_frame_configuration.with_disable_mutations(
                        frame_configuration.disable_mutations
                    )
                    existing_frame_configuration.with_disable_linking(
                        frame_configuration.disable_linking
                    )
                    existing_frame_configuration.with_disable_bind(
                        frame_configuration.disable_bind
                    )
                    existing_frame_configuration.with_disable_conduit_cluster(
                        frame_configuration.disable_conduit_cluster
                    )
                    existing_frame_configuration.with_disable_transfer_of_ownership(
                        frame_configuration.disable_transfer_of_ownership
                    )
                    existing_frame_configuration.with_disable_contract_mutation(
                        frame_configuration.disable_contract_mutation
                    )
                    existing_frame_configuration.with_max_transaction_wait_time_in_seconds(
                        frame_configuration.max_transaction_wait_time_in_seconds
                    )
                    frame_configuration.cleanup()
                # Identity must ride EVERY freeze lane: the copy-into-existing
                # branch is the one live conjures actually hit (frames mint a
                # default posture at init), and the frame-twin emission inside
                # freeze() is gated on origin_frame_name being present.
                existing_frame_configuration.freeze(
                    origin_spellbook_id=origin_spellbook_id,
                    origin_frame_name=self.name,
                )
                self._propagate_transaction_wait_posture(
                    existing_frame_configuration
                )
                return existing_frame_configuration

            if existing_frame_configuration.matches_posture(frame_configuration):
                if existing_frame_configuration is not frame_configuration:
                    frame_configuration.cleanup()
                return existing_frame_configuration

            if self._aether._logger is not None:
                self._aether._logger.warning(
                    "Ignored conflicting AethericFrameConfiguration for frame "
                    "'{0}'. Existing={1}, attempted={2}.".format(
                        self.name,
                        existing_frame_configuration.describe_posture(),
                        frame_configuration.describe_posture(),
                    ),
                    "bind_frame_configuration",
                )
            frame_configuration.cleanup()
            return existing_frame_configuration

    def _propagate_transaction_wait_posture(
            self,
            posture: AethericFrameConfiguration,
    ) -> None:
        """
        Internal

        Push the canonical posture's transaction wait bound into the live
        TransactionMediator.

        Purpose:
            Close the recorded-posture propagation gap (2026-07-11,
            source-verified): the mediator captures
            max_transaction_wait_time_in_seconds ONCE at frame
            construction, so a posture bound AFTER construction - every
            restore under lazy frames (frames are born mid-replay with the
            default posture before the frames stage rebinds recorded
            truth) and every live rebind - would otherwise leave the
            mediator enforcing the boot-time value forever.

        Contract:
            - Routes through the EXISTING public verbs only
              (dev_ops_manager -> change_control_manager ->
              transaction_mediator().configure): normal-verbs law; the
              reload exception stays on the configuration side. NOTE:
              transaction_mediator is a plain accessor METHOD on the CCM
              (not a property) - it must be CALLED.
            - Called from the two posture-LANDING branches of
              `bind_frame_configuration` only; the idempotent-match and
              conflict-refusal branches change nothing so they propagate
              nothing.
            - Propagating an unchanged value is a harmless re-set.

        Args:
            posture:
                The canonical frame-owned posture after a successful bind.

        Returns:
            None.
        """
        self._dev_ops_manager.change_control_manager.transaction_mediator().configure(
            max_transaction_wait_time_in_seconds=(
                posture.max_transaction_wait_time_in_seconds
            ),
        )

    @property
    def spell_id_registry(self) -> SpellIdRegistry:
        """
        The `SpellIdRegistry` this frame's Spellbooks claim their spell_ids in.

        Contract:
            - Under process-wide unique spell ids (the default): the Aether's registry, shared by every frame, so a
              spell_id belongs to one Book of the process. Under per-frame spell ids: this frame's own registry, so
              it belongs to one Book of the frame.
            - Fixed when the frame is born; a Spellbook borrows it at construction and claims in it at every bind.
            - Replaces the frame's per-Book links to each conjured Book's owned-id set and their readers
              (`has_spell`, `spells_in_index` and their `_unless_cleaned` forms), which saw a Book's ids only once it
              was conjured (0.2.8327, GitHub #361).

        Returns:
            SpellIdRegistry: The registry, borrowed: the frame cleans it only when it owns it.

        Raises:
            RuntimeError: If the frame has been cleaned.

        Threading:
            A plain read of a field written once at construction.
        """
        self.check_cleaned()
        return self._spell_id_registry

    def find_index_for_spell(self, spell_id: str) -> Optional[SpellIndex]:
        """
        Find and return the `SpellIndex` that contains the given spell_id.

        Contract:
          - Scans the frame-owned `_spell_registry`.
          - Returns `None` for empty ids or when no matching SpellIndex is found.

        Args:
            spell_id: The SHA256 spell_id to search for.

        Returns:
            SpellIndex | None:
                The index that owns `spell_id`, or `None` when no index
                in this frame advertises that version.
        """
        self.check_cleaned()
        if not spell_id:
            return None

        with self._lock:
            if self._spell_registry is None:
                return None

            for spell_set in self._spell_registry.values():
                for spell_index in spell_set:
                    if spell_id in spell_index.spells_in_index():
                        return spell_index
        return None

    # ------------------------------------------------------------------
    # Framewide Lookup Registry (active binding signatures)
    # ------------------------------------------------------------------
    # Facade over the frame-owned LookupContainer, which carries its own
    # lock -- these never take the frame RLock.
    def claim_lookup(self, key: Tuple[str, str], spell_id: str) -> None:
        """
        Claim a binding signature for `spell_id` frame-wide.

        Contract:
            - Delegates to the frame-owned LookupContainer. Raises when the
              signature is already active for a different spell_id.

        Args:
            key: The binding signature `(frame_key, bind_key)`.
            spell_id: The active spell_id taking that signature.

        Raises:
            RuntimeError: If the signature is already active for a different
                spell_id in this frame.

        Returns:
            None.
        """
        self._lookup_container.claim(key, spell_id)

    def release_lookup(self, key: Tuple[str, str]) -> None:
        """
        Release a binding signature from the framewide active lookup.

        Contract:
            - Idempotent; delegates to the frame-owned LookupContainer.

        Args:
            key: The binding signature `(frame_key, bind_key)` to release.

        Returns:
            None.
        """
        self._lookup_container.release(key)

    def release_lookup_by_spell_id(self, spell_id: str) -> None:
        """
        Release a binding signature located by its active spell_id.

        Contract:
            - Idempotent; O(1) via the container's reverse index.

        Args:
            spell_id: The active spell_id whose signature should be released.

        Returns:
            None.
        """
        self._lookup_container.release_by_spell_id(spell_id)

    def update_lookup(self, key: Tuple[str, str], spell_id: str) -> None:
        """
        Re-point an active binding signature to a spell_id unconditionally.

        Contract:
            - Delegates to `LookupContainer.update`, which sets the signature
              whoever held it: for setting a claim back to a recorded value
              (`Spellbook._restore_binding_key`). A notch moves its claim with
              `repoint_lookup` (2026-10-25; it called this method until then).

        Args:
            key: The binding signature `(frame_key, bind_key)`.
            spell_id: The new active spell_id for that signature.

        Returns:
            None.
        """
        self._lookup_container.update(key, spell_id)

    def repoint_lookup(self, key: Tuple[str, str], spell_id: str, *, from_spell_id: Optional[str]) -> Optional[str]:
        """
        Move a binding signature to `spell_id` only from the spell the caller expects (a notch's claim move).

        Contract:
            - Delegates to the frame-owned `LookupContainer.repoint`: one
              compare-and-set. The signature moves to `spell_id` when it is
              unclaimed, held by `from_spell_id` or already held by `spell_id`;
              held by any other spell, nothing changes and the holder is
              returned. `Spellbook._apply_notch` refuses the notch then
              (2026-10-25, STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).

        Args:
            key: The binding signature `(frame_key, bind_key)`.
            spell_id: The spell_id that should hold the signature.
            from_spell_id: The spell_id expected to hold it now, or None when it is expected unclaimed.

        Returns:
            Optional[str]: None when the signature now names `spell_id`; otherwise its holder's spell_id.

        Threading:
            The container's leaf lock only; callers hold the Book lock around it, as around `update_lookup`.
        """
        return self._lookup_container.repoint(key, spell_id, from_spell_id=from_spell_id)

    def get_lookup(self, key: Tuple[str, str]) -> Optional[str]:
        """
        Return the active spell_id for a signature, or None when unclaimed.

        Args:
            key: The binding signature `(frame_key, bind_key)`.

        Returns:
            Optional[str]: The active spell_id, or None.
        """
        return self._lookup_container.get(key)

    def get_lookup_sig_by_spell_id(self, spell_id: str) -> Optional[Tuple[str, str]]:
        """
        Return the signature an active spell_id holds, or None (O(1)).

        Args:
            spell_id: The active spell_id to resolve.

        Returns:
            Optional[Tuple[str, str]]: The `(frame_key, bind_key)` signature, or
                None when the spell_id holds no active signature in this frame.
        """
        return self._lookup_container.get_sig_by_spell_id(spell_id)

    def has_lookup(self, key: Tuple[str, str]) -> bool:
        """
        Report whether a binding signature is active in this frame.

        Args:
            key: The binding signature `(frame_key, bind_key)`.

        Returns:
            bool: True when an active spell holds the signature.
        """
        return self._lookup_container.contains(key)

    def has_lookup_spell_id(self, spell_id: str) -> bool:
        """
        Report whether a spell_id currently holds an active signature.

        Args:
            spell_id: The spell_id to test.

        Returns:
            bool: True when `spell_id` holds an active signature.
        """
        return self._lookup_container.contains_spell_id(spell_id)

    # ------------------------------------------------------------------
    # Spell-Registry Mutation (frame-owned, lock-serialized)
    # ------------------------------------------------------------------
    # These own every `_spell_registry` write under `self._lock`, so external
    # callers (aether.py) never poke the dict directly. The registry maps a root
    # conduit to its SpellIndex set; its readers (`find_index_for_spell`,
    # `find_conduit_id_for_spell`) find an index or its owner root by spell_id.
    # Spell-id ownership is not here: it is the `SpellIdRegistry`
    # (`spell_id_registry`), which a Book claims in at every bind. Until 0.2.8327
    # a root's entry also held a live link to its Book's owned-id set, read by
    # bind's duplicate guard, so a Book's ids reached the frame only at its
    # conjure (GitHub #361).
    # The verbs split by lifetime (spell_cleanup_route_2026_11_30, 0.2.8318): a
    # root's entry is made at conjure (`register_conduit_spells`) and dropped at
    # the root's teardown (`unregister_conduit_spells`); in between,
    # `register_spell_index` and `unregister_spell_index` change one index.

    def register_conduit_spells(
            self,
            conduit_id: str,
            spell_set: Set[SpellIndex],
    ) -> None:
        """
        Register a root conduit's SpellIndex set, atomically under the frame lock.

        Contract:
            - Made at conjure; dropped at the root's teardown
              (`unregister_conduit_spells`).
            - Until 0.2.8327 it also stored a live link to the owning Book's
              owned-id set for bind's duplicate guard; spell-id ownership is the
              `SpellIdRegistry` now (GitHub #361).

        Raises:
            ValueError: If `conduit_id` is already registered.
            RuntimeError: If the frame has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_registry is None:
                return
            if conduit_id in self._spell_registry:
                raise ValueError(
                    f"Spell registry already contains Conduit ID {conduit_id}."
                )
            self._spell_registry[conduit_id] = spell_set

    def unregister_conduit_spells(self, conduit_id: str) -> None:
        """
        Drop a root conduit's whole entry from the frame's spell registry: its
        SpellIndex set.

        Purpose:
            The root-lifetime counterpart of `register_conduit_spells`: the
            entry conjure made ends with the root, whatever it still holds.

        Contract:
            - Pops `_spell_registry[conduit_id]`, whatever it holds - an empty
              index set included.
            - No-op when the frame holds no entry for `conduit_id`.
            - The only caller is the root's teardown, through
              `Spellbook._unregister_conduit_spells_from_aether`. Taking one
              index out while the root lives is `unregister_spell_index`. Until
              0.2.8318 this verb took a set of indexes and dropped the entry when
              the set emptied, and a root whose Book listed no index kept its
              entry past its teardown (spell_cleanup_route_2026_11_30). Until
              0.2.8327 the entry also carried the link to the Book's owned-id
              set, popped here with it (GitHub #361).

        Args:
            conduit_id: The root conduit whose entry ends.

        Raises:
            RuntimeError: If the frame has been cleaned.

        Threading:
            The pop runs under the frame lock, serialized against the readers.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_registry is None:
                return
            self._spell_registry.pop(conduit_id, None)

    def register_spell_index(
            self,
            conduit_id: str,
            spell_index: SpellIndex,
    ) -> None:
        """
        Add a single SpellIndex under a conduit, atomically under the frame lock.

        Contract:
            - Creates the conduit's index set when the frame holds none.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_registry is None:
                return
            spell_set = self._spell_registry.get(conduit_id)
            if spell_set is None:
                spell_set = set()
                self._spell_registry[conduit_id] = spell_set
            spell_set.add(spell_index)

    def unregister_spell_index(
            self,
            conduit_id: str,
            spell_index: SpellIndex,
    ) -> None:
        """
        Remove a single SpellIndex from a conduit, atomically under the frame
        lock. No-op when the conduit is absent.

        Contract:
            - Leaves the conduit's entry in place, even when this empties the
              index set: every index removal while the root
              lives comes here (an ended lineage through
              `Spellbook._destroy_spell_index`, the #330 unwind, a transfer's
              source), and only the root's teardown drops the entry
              (`unregister_conduit_spells`).

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_registry is None:
                return
            spell_set = self._spell_registry.get(conduit_id)
            if spell_set is None:
                return
            spell_set.discard(spell_index)

    def find_conduit_id_for_spell(self, spell_id: str) -> Optional[str]:
        """
        Return the conduit id whose SpellIndex set advertises `spell_id`,
        scanning the frame-owned `_spell_registry` under the frame lock.

        Returns:
            str | None: Owning conduit id, or `None` when no SpellIndex in this
            frame advertises that version.
        """
        self.check_cleaned()
        if not spell_id:
            return None
        with self._lock:
            if self._spell_registry is None:
                return None
            for conduit_id, spell_set in self._spell_registry.items():
                for spell_index in spell_set:
                    if spell_index.has_spell(spell_id):
                        return conduit_id
        return None
