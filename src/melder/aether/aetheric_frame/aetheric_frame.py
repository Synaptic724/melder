import threading
from types import TracebackType
from typing import TYPE_CHECKING, Optional, Set, Dict, Tuple, Type, ClassVar, Any

from melder.utilities.helpers.ulid_factory import new_ulid

# Melder Imports
from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.aetheric_frame.aetheric_frame_configuration import AethericFrameConfiguration
from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.aetheric_frame.lookup_container import LookupContainer
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.aetheric_frame.dev_ops.dev_ops_manager import DevOpsManager
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.spellbook.configuration.system_state import SystemState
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
      - Owns one `DevOpsInformationRegistry` as the frame-local topology and
        transaction mirror for reporting and future strategy resolution.
      - Owns one `ConduitCloud` over the frame-local conduit registries.
      - Owns `SpellSystemStates` and `DevOpsManager` for this frame.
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
        "_selected_spell_registry",
        "_lookup_container",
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

        # SHA256 version registry per conduit:
        #   conduit_id -> Set[str]
        self._selected_spell_registry: Dict[str, Set[str]] = {}

        # Framewide ACTIVE binding-signature lookup. Owns its own lock, so
        # claim/release never take the frame RLock.
        #   (frame_key, bind_key) -> active spell_id
        self._lookup_container: LookupContainer = LookupContainer()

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
        # `_lock` is kept, a documented post-cleanup field: the cleanup-safe probes
        # (`_has_spell_unless_cleaned` and kin) and the re-checks in has_spell and
        # spells_in_index take it on a frame another thread may have cleaned, as Spell
        # keeps its lock for `_spell_index_unless_cleaned` (cross_object_lock_gaps, 0.2.8231).



    def _cleanup_data_structures(self) -> None:
        """
        Clean up all frame-owned registries and child services.

        Contract:
        - Cleans child conduits before clearing conduit registries. A conduit whose
          teardown raises (disposal failures are raised only after its teardown
          finishes) is logged through the Aether logger and the frame keeps going.
        - Cleans the frame-owned dev-ops registry after child objects and
          after `DevOpsManager` drops its borrowed reference.
        - Clears spell and version registries owned by the frame.
        - Cleans conduit cloud, spell-system-state, and DevOps services when
          present. The cloud raises its clusters' team-store disposal failures
          after it finished (0.2.8237); frame teardown logs them through the
          Aether logger, as it does a failing conduit, and keeps going.

        Returns:
            None.
        """
        # Conduits
        if self._conduits is not None:
            for conduit in list(self._conduits.values()):
                try:
                    conduit.permanent_cleanup()
                except Exception:
                    # Frame cleanup never dies on conduit cleanup: log the failure
                    # and keep going (DevOps surfaces can record incidents from the
                    # log). A conduit raises its disposal failures only after its
                    # own teardown finished.
                    if self._aether._logger is not None:
                        self._aether._logger.error(
                            "Error cleaning conduit during frame teardown",
                            "_cleanup_data_structures",
                            exc_info=True,
                        )
            self._conduits.clear()

        if self._conduit_ids_by_name is not None:
            self._conduit_ids_by_name.clear()

        # SpellIndex registry
        if self._spell_registry is not None:
            self._spell_registry.clear()

        # Version registry
        if self._selected_spell_registry is not None:
            self._selected_spell_registry.clear()

        # Dynamic conduit cloud (cleaned after every root, so each root has left
        # its cluster and only the clusters' team stores remain to dispose).
        if self._conduit_cloud is not None:
            try:
                self._conduit_cloud.cleanup()
            except Exception:
                if self._aether._logger is not None:
                    self._aether._logger.error(
                        "Error cleaning the conduit cloud during frame teardown",
                        "_cleanup_data_structures",
                        exc_info=True,
                    )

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

        del self._conduits
        del self._conduit_ids_by_name
        del self._spell_registry
        del self._selected_spell_registry
        del self._conduit_cloud
        del self._devops_information_registry
        del self._lookup_container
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

    def has_spell(self, spell_id: str) -> bool:
        """
        Check whether the given SHA256 `spell_id` exists in this frame.

        Contract:
          - Uses the cached `_selected_spell_registry`.
          - Returns False for empty ids or when the cache is unavailable.

        Returns:
            bool:
                True when any conduit in this frame owns a `SpellIndex` whose
                member-id set contains `spell_id`.

        Raises:
            RuntimeError: If the frame is cleaned, including by a cleanup that
                races this call (checked again under the frame lock). (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        if not spell_id:
            return False

        with self._lock:
            # Again under the lock cleanup() deletes the registries under: a racing cleanup raises the
            # documented RuntimeError, never AttributeError (cross_object_lock_gaps, 0.2.8231).
            self.check_cleaned()
            if self._selected_spell_registry is None:
                return False

            for spell_id_set in self._selected_spell_registry.values():
                if spell_id in spell_id_set:
                    return True
        return False

    def spells_in_index(self) -> set[str]:
        """
        Return a flat set of all cached SHA256 spell_ids in this frame.

        Contract:
          - Uses the cached `_selected_spell_registry`.
          - Returns an empty set when the cache is unavailable.

        Returns:
            set[str]:
                All cached spell_ids across every conduit in the frame.

        Raises:
            RuntimeError: If the frame is cleaned, including by a cleanup that
                races this call (checked again under the frame lock). (cross_object_lock_gaps, 0.2.8231)

        Threading:
            Holds the frame lock for the read and takes each conjured Book's live
            `_spell_ids` with one `set.update` call, so a bind into that Book on
            another thread cannot tear the copy. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        result: set[str] = set()
        with self._lock:
            # Again under the lock cleanup() deletes the registries under: a racing cleanup raises the
            # documented RuntimeError, never AttributeError (cross_object_lock_gaps, 0.2.8231).
            self.check_cleaned()
            if self._selected_spell_registry is None:
                return result

            # One update call per conjured Book: each value is a LIVE reference to that Book's `_spell_ids`, which
            # the Book writes under its own lock, not this one, so an element-by-element copy raised "Set changed
            # size during iteration" while that Book bound (cross_object_lock_gaps, 0.2.8231).
            for spell_id_set in self._selected_spell_registry.values():
                result.update(spell_id_set)
        return result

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
    def _has_spell_unless_cleaned(self, spell_id: str) -> bool:
        """
        Internal

        `has_spell` for a caller that does not own this frame: False once the
        frame is cleaned instead of raising.

        Purpose:
            Let Aether's cross-frame duplicate sweep ask a frame that another
            thread may be tearing down; a frame being torn down holds nothing.

        Returns:
            bool: `has_spell(spell_id)` while the frame is live; False when cleaned.

        Threading:
            Takes the frame lock once - the lock cleanup() sets `_cleaned` and
            deletes the registries under, and keeps - so the check and the read
            cannot interleave with it. The membership test is `has_spell`'s: one
            `in` per conjured Book's live `_spell_ids`, a single call that a
            concurrent bind into that Book cannot tear. No re-entry, no second
            check on the bind path, no other lock. (cross_object_lock_gaps, 0.2.8231)
        """
        if not spell_id:
            return False
        with self._lock:
            if self._cleaned:
                return False
            for spell_id_set in self._selected_spell_registry.values():
                if spell_id in spell_id_set:
                    return True
        return False

    def _find_index_for_spell_unless_cleaned(self, spell_id: str) -> Optional[SpellIndex]:
        """
        Internal

        `find_index_for_spell` for a caller that does not own this frame: None
        once the frame is cleaned instead of raising.

        Returns:
            Optional[SpellIndex]: The index whose members hold `spell_id` while the
                frame is live; None when none does or the frame is cleaned.

        Threading:
            Takes the frame lock once, as `_has_spell_unless_cleaned`, and asks each
            index `SpellIndex._has_spell_unless_cleaned` under that index's lock (the
            frame -> index order `find_index_for_spell` already takes): one O(1)
            membership test per index, where `find_index_for_spell` copies every
            index's member set, and an index cleaned meanwhile answers False
            instead of raising. (cross_object_lock_gaps, 0.2.8231)
        """
        if not spell_id:
            return None
        with self._lock:
            if self._cleaned:
                return None
            for spell_set in self._spell_registry.values():
                for spell_index in spell_set:
                    if spell_index._has_spell_unless_cleaned(spell_id):
                        return spell_index
        return None

    def _spells_in_index_unless_cleaned(self) -> set[str]:
        """
        Internal

        `spells_in_index` for a caller that does not own this frame: an empty
        set once the frame is cleaned instead of raising.

        Returns:
            set[str]: The frame's cached spell_ids while it is live; empty when
                cleaned.

        Threading:
            As `_has_spell_unless_cleaned`; each conjured Book's live `_spell_ids`
            is taken with one `set.update` call, exact while that Book binds.
            (cross_object_lock_gaps, 0.2.8231)
        """
        result: set[str] = set()
        with self._lock:
            if self._cleaned:
                return result
            for spell_id_set in self._selected_spell_registry.values():
                result.update(spell_id_set)
        return result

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
    # callers (aether.py) never poke the dict directly. The owned-id set is a
    # LIVE REFERENCE handed in by the spellbook (`Spellbook._spell_ids`) and
    # mutated in place there -- the frame stores the reference and never
    # re-derives ids from index objects. The lock still serializes these writes
    # against the cache readers (`has_spell` / `spells_in_index`).
    # The verbs split by lifetime (spell_cleanup_route_2026_11_30, 0.2.8318): a
    # root's entry - its index set and the id-set link - is made at conjure
    # (`register_conduit_spells`) and dropped at the root's teardown
    # (`unregister_conduit_spells`); in between, `register_spell_index` and
    # `unregister_spell_index` change one index and never touch the link, so a
    # Book whose last index goes keeps its ids visible to the frame's readers.

    def register_conduit_spells(
            self,
            conduit_id: str,
            spell_set: Set[SpellIndex],
            spell_ids: Set[str],
    ) -> None:
        """
        Register a conduit's SpellIndex set plus a LIVE REFERENCE to the owning
        spellbook's owned-id set (`Spellbook._spell_ids`), atomically under the
        frame lock. The frame never re-derives ids from index objects.

        Raises:
            ValueError: If `conduit_id` is already registered.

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
            # Live REFERENCE to the spellbook's owned-id set -- frame never re-derives.
            self._selected_spell_registry[conduit_id] = spell_ids

    def unregister_conduit_spells(self, conduit_id: str) -> None:
        """
        Drop a root conduit's whole entry from the frame's spell registry: its
        SpellIndex set and its live link to the owning Book's spell ids.

        Purpose:
            The root-lifetime counterpart of `register_conduit_spells`: the
            entry conjure made ends with the root, whatever it still holds.

        Contract:
            - Pops `_spell_registry[conduit_id]` and
              `_selected_spell_registry[conduit_id]` together, whatever they
              hold - an empty index set and its link included.
            - No-op when the frame holds no entry for `conduit_id`.
            - The only caller is the root's teardown, through
              `Spellbook._unregister_conduit_spells_from_aether`. Taking one
              index out while the root lives is `unregister_spell_index`, which
              keeps the link. Until 0.2.8318 this verb took a set of indexes
              and dropped the entry when the set emptied, so the removal of a
              Book's last spell dropped the link and the frame's readers
              (`has_spell`, `spells_in_index` and their `_unless_cleaned`
              forms) missed every id the Book bound afterwards; and a root
              whose Book listed no index kept its entry past its teardown
              (spell_cleanup_route_2026_11_30).

        Args:
            conduit_id: The root conduit whose entry ends.

        Raises:
            RuntimeError: If the frame has been cleaned.

        Threading:
            Both pops run under the frame lock, serialized against the readers.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_registry is None:
                return
            self._spell_registry.pop(conduit_id, None)
            # The link is the Book's live `_spell_ids` reference; it ends with the root, never with an index.
            self._selected_spell_registry.pop(conduit_id, None)

    def register_spell_index(
            self,
            conduit_id: str,
            spell_index: SpellIndex,
    ) -> None:
        """
        Add a single SpellIndex under a conduit, atomically under the frame lock.

        Contract:
            - Creates the conduit's index set when the frame holds none. It
              never creates or touches the conduit's id-set link: conjure makes
              that (`register_conduit_spells`) and the root's teardown drops it
              (`unregister_conduit_spells`); an index set this creates for a
              conduit with no entry carries no link.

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
            # _selected_spell_registry is a live reference to the spellbook's _spell_ids,
            # maintained incrementally by the spellbook -- nothing to update here.

    def unregister_spell_index(
            self,
            conduit_id: str,
            spell_index: SpellIndex,
    ) -> None:
        """
        Remove a single SpellIndex from a conduit, atomically under the frame
        lock. No-op when the conduit is absent.

        Contract:
            - Leaves the conduit's entry and its id-set link in place, even when
              this empties the index set: every index removal while the root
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
            # _selected_spell_registry is a live reference; no re-derivation needed.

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
