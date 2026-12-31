import threading
import time
import uuid
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from types import ModuleType, TracebackType
from typing import (
    TYPE_CHECKING,
    FrozenSet,
    Optional,
    Union,
    Any,
    Tuple,
    Callable,
    Iterable,
    Dict,
    Generator,
    ClassVar,
    List,
    Set,
    Type,
)
# Melder Imports
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.permissions.lending_rule import LendingRule
from melder.aether.conduit.conduit_ward.contract.detail_reason import DetailReason
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.aether.spellbook.existence.existence import Existence
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder
from melder.utilities.helpers.init_helpers import InitHelpers
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.conduit.meld.conduit_meld import ConduitMeld
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.creations.conduit_creations import ConduitCreations
from melder.aether.conduit.creations.cluster_creations import ClusterCreations
from melder.aether.conduit.creations.managed_spell_lease import ManagedSpellLease
from melder.aether.conduit.conduit_pool import ConduitPool
from melder.crystallizer.crystals.conduit_crystal import ConduitCrystal
from melder.aether.conduit.spell_space.spell_space import SpellSpace
from melder.aether.conduit.spell_space.spell_space_pool import SpellSpacePool
from melder.aether.conduit.spell_space.spell_space_thread_state import (
    SpellSpaceThreadState,
)
from melder.utilities.custom_exceptions.spell_space_scope_error import SpellSpaceScopeError
from melder.aether.aetheric_frame.dev_ops.devops_identity import (
    DevopsIdentity,
)
from melder.aether.spellbook.bind.scan import Scan
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import SpellStateChangeReason
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
# Incidents and change records (patch incidents_and_change_records_2026_12_15, 0.2.8335): the agent lookup, the
# batch check, `validate_resolution()`'s incidents and `cleanup_spell`'s own change record.
from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.synchronization.creation_gate import CreationGate
if TYPE_CHECKING:
    from melder.nexus.nexus import Nexus
    from melder.utilities.synchronization.running_checks import RunningChecks
    from melder.aether.spellbook.spell_compiler.system.system_diagnostic import SystemDiagnostic
    from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
    from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
        TransactionMediator,
    )
    from melder.aether.spellbook.spell import Spell
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import (
        SpellSystemStates,
    )
    from melder.aether.spellbook.bind.spell_index import SpellIndex
    from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
        DevopsInformationRegistry,
    )
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.conduit_resolution_state import ConduitResolutionState
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
    from melder.utilities.logger.safe_logger import SafeLogger
    from melder.utilities.synchronization.creation_gate_controller import CreationGateController
    from melder.crystallizer.crystallizer import Crystallizer
    from melder.mutation_research.mutation_research import MutationResearch


# NOTE: the former `_SpellSpaceContextManager` wrapper was removed:
# `SpellSpace` is now its own context manager, so the managed
# `with conduit.enter_spellspace() as space:` lane allocates zero per-cycle
# wrapper objects. Activation (pool acquire + thread-stack push) happens in
# `Conduit.enter_spellspace()`; LIFO-validated exit and pooled recycling live
# on `SpellSpace.__exit__`.

#region Conduit

class Conduit(Cleanable):
    """
    A `Conduit` is the runtime scope, execution boundary, and contract-aware access
    surface for one branch of the Melder graph.

    At runtime a conduit acts as the object that owns meld execution, spellspace
    scope, contract/link behavior, lesser-conduit lineage, and access to the
    frame-level services needed to create, share, and tear down spell-backed
    objects safely.

    Contract:
    - Owns one meld runtime, one creations manager, one conduit ward, one creation
      gate, spellspace tracking state, and conduit-local hook overlays.
    - Can create lesser conduits beneath its current root lineage.
    - Can link to peer conduits only when the runtime is in dynamic mode and the
      active policy allows it.
    - Uses a `CreationGate` to control meld entry and track in-flight meld work for
      safe drain and shutdown behavior.
    - Normal conduits own the Spellbook lifecycle; lesser conduits share the parent
      Spellbook and retire only their own named discovery entry, never root ownership.
    - Becomes unusable after cleanup completes.

    Meld gating:
        Each conduit owns a `CreationGate` that can block or deny new meld calls.
        The gate tracks active melds via ticket registration so the system can
        drain in-flight work before shutdown or dynamic reconfiguration.

    Threading / Concurrency:
        - Uses an internal `RLock` for multi-step conduit state transitions.
        - Relies on `CreationGate` and `CreationGateController` for meld admission
          and lineage-aware gate control.
        - Delegates current-frame registration to the injected AethericFrame and
          reads lookup/cluster coordination through the frame-owned cloud service.
        - Delegates gate governance to the injected frame-owned
          `CreationGateController`.

    Lifecycle / Cleanup:
        - Normal and lesser conduits follow different cleanup paths.
        - Cleanup tears down meld/runtime state first, then contracts/links, then
          owned registries and logger state.
        - Logger cleanup is intentionally last.

    Registration:
        MELDER KERNEL - guarded. A conduit is obtained from
        `Spellbook.conjure(...)` or `Conduit.create_lesser_conduit(...)`, never
        constructed directly and never bound as a spell. Guarding does not
        restrict USE: the conduit is the primary object a user holds and calls
        `meld(...)` on.

    Subsystem Context:
        The owner of the whole conduit subsystem. It composes one `ConduitMeld`
        (resolution), one `ConduitCreations` (live-object storage), one
        `ConduitWard` (contracts, policies, lineage), one `CreationGate`
        (admission), one `SpellSpacePool`, and one `ConduitPool`. Everything
        else in this package is reached THROUGH a conduit - which is why the
        vocabulary classes (`Policies`, `Permissions`, `ConduitState`) are the
        values a user hands to conduit verbs.

    System Context:
        A conduit is the boundary at which Melder's promises become concrete.
        Layer 4 of the runtime (Aether -> AethericFrame -> Spellbook -> CONDUIT
        -> Meld -> Creations): a `Spellbook` conjures exactly ONE conduit, and
        from that point the conduit is what the user actually holds.
        Two invariants explain most of its surface. First, DYNAMIC MODE GATES
        STRUCTURE: linking, severing, ownership transfer, and lesser-to-normal
        upgrade all require dynamic mode, because each rewires the resolution
        graph after conjure and an automatic-mode world promises a fixed,
        self-contained graph. Second, DRAIN BEFORE MUTATE: the `CreationGate`
        exists so in-flight melds can finish before shutdown or reconfiguration
        rather than being torn out mid-resolution - which is why the gate tracks
        tickets rather than just holding a boolean.
        The normal/lesser split is a lifetime story, not a capability one. A
        lesser conduit shares its parent's Spellbook and does not unregister
        frame-level state, so tearing one down cannot damage the root; upgrading
        one to normal PRESERVES its already-constructed objects rather than
        rebuilding them, because callers may already hold those instances.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. The runtime scope you hold after conjure. Call meld(...) to resolve
        instances, create_lesser_conduit(...) for child scopes, enter_spellspace() for request
        scope, and link(...)/sever_link(...)/transfer_spell_ownership(...) in dynamic mode only.
        What melder found broken or still owed in a dynamic Book is read and checked in Nexus
        rooms (devops_list_incidents and devops_validate_pending in capability and codegen rooms), not here.
    """
    __slots__ = Cleanable.__slots__ + [
       "_id",
       "_lock",
       "_name",
       "__dynamic_environment__",
       "_nexus_publish_enabled",
       "_aetheric_frame_name",
       "_aetheric_frame",
       "_configuration",
       "_conduit_state",
       "_spellbook",
       "_nexus",
       "_logger",
       "_root_conduit_id",
       "_transaction_identity",
       "_spellspace_stack",
       "_spellspace_registry",
       "_spellspace_pool",
       "_conduit_pool",
       "_creations",
       "_cluster_creations",
       "_creation_gate_controller",
       "_creation_gate",
       "_conduit_hooks",
       "_meld_hooks",
       "_local_conduit_hooks",
       "_meld",
       "_conduit_ward",
        "_permanent_cleanup_requested",
        "_crystallizer",
        "_mutation_research",
    ]
    _DEFAULT_ROOT_CONDUIT_NAME: ClassVar[str] = "default"
    # The longest a root's teardown waits for the melds already inside its gates (the owner's decision of
    # 2026-12-12; C10 of GitHub #209, 0.2.8331). A meld normally leaves in microseconds; one still inside after this
    # is logged and the teardown goes on.
    _TEARDOWN_DRAIN_SECONDS: ClassVar[float] = 1.0
    def __init__(
            self,
            spellbook: Spellbook,
            configuration: SpellbookConfiguration,
            conduit_state: ConduitState,
            aetheric_frame_name: str,
            aetheric_frame: AethericFrame,
            policy: Policies,
            creation_gate_controller: CreationGateController,
            dynamic: bool = False,
            name: Optional[str] = None,
            logger: Optional[Any] = None,
            conduit_id: Optional[str] = None,
            root_conduit_id: Optional[str] = None,
            creation_gate: Optional[CreationGate] = None,
            conduit_hooks: Optional[dict[str, list[Any]]] = None,
            meld_hooks: Optional[dict[str, list[Callable[..., Any]]]] = None,
    ):
        """
        Public API

        Initializes a new Conduit.

        Contract:
            - Generates a conduit id when none is supplied; a supplied non-string id is
              rejected with `TypeError` rather than coerced.
            - Creates the reentrant lock that guards every later conduit operation.
            - A conduit is born in a specific `ConduitState`, and that state - not the
              frame posture - is what decides whether `scan`, `link` and cluster
              operations are even reachable: several refuse anything but `normal`.

        Args:
            spellbook (Spellbook):
                The Spellbook governing this Conduit.
            configuration (SpellbookConfiguration):
                The locked system configuration.
            conduit_state (ConduitState):
                The role of this Conduit ('normal' or 'lesser').
            aetheric_frame_name (str):
                The Aetheric frame name this Conduit belongs to.
            aetheric_frame (AethericFrame):
                The live frame object that owns registration and frame-local
                cloud services for this conduit.
            policy (Policies):
                The Conduit policy that governs linking and contract behavior.
            dynamic (bool, optional):
                If True, operate in dynamic mode.
            name (str, optional):
                An optional name for easier identification.
            logger (Any | None, optional):
                Optional logger instance or logger-like object.
            conduit_id (str | None, optional):
                Optional explicit conduit identifier. When None, an ID is generated
                via IDBuilder.create_id().
            root_conduit_id (str | None, optional):
                Root conduit id for this lineage. Required for lesser conduits.
            creation_gate_controller (CreationGateController):
                Frame-owned CreationGateController injected into this conduit at
                construction time.
            creation_gate (CreationGate | None, optional):
                Optional CreationGate to register for this conduit. When None,
                a new gate is created via the injected frame-owned
                CreationGateController.
            conduit_hooks (Optional[dict[str, list[Any]]], optional):
                Selected lifecycle hooks. Normal roots copy the containers;
                lessers borrow the root map when no explicit map is supplied.
            meld_hooks (Optional[dict[str, list[Callable[..., Any]]]], optional):
                Selected Meld hooks, with the same root-copy/lesser-borrow rule.

        Raises:
            TypeError:
                If configuration is not an SpellbookConfiguration, conduit_id is not a string,
                or root_conduit_id is not a string.
            ValueError:
                If conduit_id is provided but empty, or root_conduit_id is invalid
                for the requested conduit_state.

        Returns:
            None.
        """
        super().__init__()
        # General Init
        self._lock: threading.RLock = threading.RLock()
        if conduit_id is None:
            conduit_id = IDBuilder.create_id()
        elif not isinstance(conduit_id, str):
            raise TypeError(
                f"conduit_id must be a string when provided, got {type(conduit_id).__name__}"
            )
        elif not conduit_id:
            raise ValueError("conduit_id cannot be empty.")

        self._id: str = conduit_id
        self._permanent_cleanup_requested: bool = False
        self._name: Optional[str] = name
        self.__dynamic_environment__: bool = bool(dynamic)
        self._nexus_publish_enabled: bool = False
        self._aetheric_frame_name: str = aetheric_frame_name
        self._aetheric_frame: AethericFrame = aetheric_frame
        # Special Configuration
        if not isinstance(configuration, SpellbookConfiguration):
            raise TypeError(f"Expected SpellbookConfiguration instance, got {type(configuration).__name__}")

        self._configuration: SpellbookConfiguration = configuration
        self._conduit_state: ConduitState = conduit_state  # can be normal, lesser
        self._spellbook: Spellbook = spellbook
        self._crystallizer: Crystallizer = spellbook._crystallizer
        # Borrowed world-root reference (owner ruling 2026-07-12): inherited
        # from the owning spellbook exactly like `_crystallizer` above, so
        # lesser conduits and the upgrade path share the same root for free.
        self._mutation_research: MutationResearch = spellbook._mutation_research
        self._nexus: Nexus = spellbook._nexus
        if creation_gate_controller is None:
            raise ValueError("creation_gate_controller cannot be None.")
        self._creation_gate_controller: CreationGateController = (
            creation_gate_controller
        )
        self._logger: SafeLogger = self._configure_logger(logger)

        if conduit_state is ConduitState.lesser:
            if root_conduit_id is None:
                raise RuntimeError(
                    "Lesser conduits require a root_conduit_id."
                )
            self._root_conduit_id: str = root_conduit_id
        else:
            self._root_conduit_id = self._id
        self._transaction_identity: Optional[DevopsIdentity] = None
        if conduit_state is ConduitState.normal:
            self._ensure_transaction_identity_registered()
        self._spellspace_stack: SpellSpaceThreadState = SpellSpaceThreadState()
        self._spellspace_registry: set[SpellSpace] = set()
        self._creations: ConduitCreations = ConduitCreations(
            conduit_id=self._id,
        )
        if creation_gate is None:
            creation_gate = self._create_gate_for_current_root(conduit_id)
        else:
            self._register_existing_gate_for_current_root(conduit_id, creation_gate)
        self._creation_gate: CreationGate = creation_gate

        self._initialize_hook_baselines(conduit_hooks=conduit_hooks, meld_hooks=meld_hooks)

        self._meld: ConduitMeld = ConduitMeld(
            conduit_creations=self._creations,
            spellbook=self._spellbook,
            conduit_id=self._id,
            resolution_conduit_id=self._root_conduit_id,
            dynamic_environment=self.__dynamic_environment__,
            meld_hooks=self._meld_hooks,
        )
        self._spellspace_pool: SpellSpacePool = SpellSpacePool(
            owner_conduit_id=self._id,
            conduit_meld=self._meld,
            owner_conduit_creations=self._creations,
            spellspace_registry=self._spellspace_registry,
            spellspace_stack_state=self._spellspace_stack,
            # Elastic retention (0.2.8234): 20 idle shells always kept; under
            # demand the pool keeps up to 256 and decays back when quiet.
            baseline_idle=20,
            max_idle=256,
        )
        if conduit_state is ConduitState.normal:
            self._conduit_pool: ConduitPool = ConduitPool(
                root_conduit=self,
                baseline_idle=20,
                max_idle=256,
            )
            # Lineage-root store: a normal conduit is its own lineage root, so
            # its meld defaults `_root_creations` to its own creations at
            # construction; the door is handed that store for
            # `unique_per_conduit_lineage` melds.
            # Cluster team-store facade: a normal conduit is its own cluster
            # root, so it owns a fresh empty (inert) facade; it fills on
            # election, and a `unique_per_conduit_cluster` meld hard-errors until
            # then.
            self._cluster_creations = ClusterCreations()
        else:
            root_conduits = self._aetheric_frame._conduits
            root_conduit = root_conduits.get(self._root_conduit_id)
            if root_conduit is None:
                raise RuntimeError(
                    "Root conduit is unavailable for conduit pool wiring."
                )
            self._conduit_pool = root_conduit._conduit_pool
            # Lineage-root store: a lesser resolves `unique_per_conduit_lineage`
            # into the lineage root's creations (the single store shared across
            # the whole lineage), so point its meld at the root conduit's
            # lineage-root store.
            self._meld._root_creations = root_conduit._meld._root_creations
            # Cluster team-store facade: the conduit owns this resource (like
            # `_creations`); a lesser borrows its lineage root's facade so an
            # election on this lineage is visible here too.
            self._cluster_creations = root_conduit._cluster_creations
        # Hand the meld a reference to this conduit's cluster facade for
        # `unique_per_conduit_cluster` store-selection (the conduit owns it).
        self._meld._cluster_creations = self._cluster_creations
        self._configure_conduit_state()
        self._conduit_ward: ConduitWard = ConduitWard(
            conduit=self,
            dynamic=self.__dynamic_environment__,
            conduit_type=self._conduit_state,
            policy=policy,
            aetheric_frame=self._aetheric_frame,
        )
        self._refresh_devops_identity_state()
        # Config-less roots emit at initialization. Named lesser acquisition
        # emits later, after its name and actual parent link have been established;
        # unpublished/unnamed shells do not record a structural scope here.
        if conduit_state is ConduitState.normal:
            self._emit_conduit_twin()

    def _emit_conduit_twin(self) -> None:
        """
        Internal

        Emit a normal root or active named lesser's structural twin.

        Purpose:
            Roots emit at conjure and structural changes. Named lessers emit
            after parent attachment, including pooled acquisition. Their required
            ancestor descriptions are detached values inside this twin, so ordinary
            unnamed scopes need neither their own record nor a cleanup probe.

        Contract:
            - NO-OP unless a normal root or named lesser in the active dynamic
              recorded lane. No created objects, callback code or runtime resources
              enter the payload. Caller serializes the named lifecycle with its lock.
            - `link_targets` records OUTBOUND (initiated) links only:
              the ward's `_initiated_index` keys. Inbound edges are
              derivable from the initiators' twins, and restore
              re-establishes each link from its initiating side.

        Returns:
            None.
        """
        if self._conduit_state is not ConduitState.normal and (
                self._conduit_state is not ConduitState.lesser or self._name is None
        ):
            return
        if not self.__dynamic_environment__ or not self._crystallizer.activated:
            return
        configuration_payload: Dict[str, object] = {
            "conduit_state": self._conduit_state.name,
            "root_conduit_id": self._root_conduit_id,
            "spellspace_pool_present": self._spellspace_pool is not None,
            "conduit_pool_present": self._conduit_pool is not None,
        }
        if self._conduit_state is ConduitState.lesser:
            parent = self._conduit_ward._parent_conduit
            if parent is None:
                raise RuntimeError("A named lesser must be attached before recording its structure.")
            configuration_payload["parent_conduit_id"] = parent._id
            configuration_payload["lineage_ancestors"] = self._recorded_lineage_ancestors()
        self._crystallizer.emit(
            ConduitCrystal(
                conduit_id=self._id,
                spellbook_id=self._spellbook._id,
                conduit_name=self._name,
                policy_name=self._conduit_ward._policy.name,
                dynamic=self.__dynamic_environment__,
                link_targets=list(self._conduit_ward._initiated_index.keys()),
                configuration_payload=configuration_payload,
            )
        )

    def _recorded_lineage_ancestors(self) -> list[Dict[str, object]]:
        """Capture root-to-parent value rows for this attached named lesser.

        Contract:
            Called only while emitting a named structural record. Named ancestors
            remain references to their own twins; unnamed ancestors are the support
            values needed to rebuild the original hierarchy. No live object escapes.
            The caller holds its lifecycle/attachment window; callers must quiesce
            concurrent lineage mutation during promotion and live restore.
        Returns:
            list[Dict[str, object]]: Ancestor id/name/parent/policy, root first.
        """
        lineage: list[Dict[str, object]] = []
        ancestor = self._conduit_ward._parent_conduit
        while ancestor is not None:
            parent = ancestor._conduit_ward._parent_conduit
            lineage.append({
                "conduit_id": ancestor._id,
                "conduit_name": ancestor._name,
                "parent_conduit_id": None if parent is None else parent._id,
                "policy_name": ancestor._conduit_ward._policy.name,
            })
            ancestor = parent
        lineage.reverse()
        return lineage

    def _emit_conduit_retirement(self) -> None:
        """Retire this identity's structural record without touching its Book.

        Contract:
            Internal teardown may call after _cleaned is set. Dynamic/recorder
            gates are checked before reaching the facade. Lesser callers enter only
            inside the existing named branch, preserving unnamed pool-return cost.
            Identity-based removal also covers a failed normal promotion whose last
            emitted twin still referred to its former Book.
        Returns:
            None.
        """
        if self.__dynamic_environment__ and self._crystallizer.activated:
            self._crystallizer.emit_conduit_removed(self._id)

    def _emit_contract_record_for(self, peer_conduit: "Conduit") -> None:
        """
        Internal

        Re-emit the relationship snapshot for this conduit's contract with
        one peer, if such a contract exists.

        Purpose:
            Contract mutations commit through the ward but are admitted by
            this conduit's public contract verbs; each verb's success tail
            calls here so the record's ContractCrystal always reflects the
            post-transaction truth. Tolerates an absent contract (the
            mutation may have severed it - eviction is emitted by the
            ward's _remove_contract seam in that case).

        Args:
            peer_conduit:
                The other end of the contract relationship.

        Returns:
            None.
        """
        ward = self._conduit_ward
        contract_id = (
            ward._initiated_index.get(peer_conduit._id)
            or ward._received_index.get(peer_conduit._id)
        )
        if contract_id is None:
            return
        contract = ward._contracts.get(contract_id)
        if contract is None:
            return
        ward._emit_contract_record(contract)

    def _ensure_transaction_identity_registered(self) -> None:
        """
        Internal

        Ensure this conduit owns one attached transaction identity when normal.

        Contract:
            - No-op for lesser conduits.
            - Creates the conduit identity lazily on first normal-only need.
            - Attaches that identity to the frame dev-ops registry when not
              already attached.
        """
        if self._conduit_state is not ConduitState.normal:
            return
        if self._transaction_identity is None:
            self._transaction_identity = DevopsIdentity(
                owner_kind="conduit",
                owner_id=self._id,
                aetheric_frame_name=self._aetheric_frame_name,
                metadata={},
                available_transactions=tuple(),
            )
        if self._transaction_identity._registry is None:
            self._transaction_identity.attach_registry(
                self._aetheric_frame.devops_information_registry,
                object_ref=self,
            )



    #region Cleanup and Disposal
    def cleanup(self) -> None:
        """
        Public API

        Release this scope, recycling a lesser or permanently tearing down a root.

        Contract:
            - Permanent cleanup is idempotent after `_cleaned` flips. A successful
              soft lesser return ends its current use; callers must reacquire it
              through create_lesser_conduit before starting another use.
            - Soft cleanup of a lesser already in its pool (`pooled_lesser`) does
              nothing, so a second cleanup never pools the shell twice.
            - Permanent teardown fires `on_conduit_cleanup_start` and
              `on_conduit_cleanup_complete`. Soft return preserves the shell.
            - A root's permanent teardown refuses new melds at every gate it owns
              and waits up to one second for the melds already inside before it
              tears anything down; a meld still inside after that fails loudly
              when it leaves (0.2.8331, C10 of GitHub #209). A check that is still
              running in the frame, such as that of a borrower's bind, gets what is
              left of that second (0.2.8357, GitHub #415).
            - Permanent teardown ends this conduit's spell spaces, those that other
              threads hold included: their objects are closed, and a later use of
              such a space raises SpellSpaceScopeError (0.2.8357, GitHub #474). A
              lesser that only returns to its pool leaves them to their threads.
            - Dispatches to the lesser- or normal-conduit cleanup path based on the
              current conduit state.
            - Tears down logger state last, after the rest of the runtime surface has
              been released.
            - This is local conduit teardown only; it does not clean Aether or the
              owning frame itself.
            - Soft cleanup does not publish idle until descendants and named record/
              directory retirement finish. A descendant that cannot finish its own
              return, or a failed retirement, keeps this scope owned for retry;
              already completed disposal work is not rolled back.
            - A failing disposal method stops neither path: the lesser still returns
              to its pool and a permanent teardown still finishes, and then every
              disposal failure is raised as one ExceptionGroup (since 0.2.8203;
              permanent teardown used to only log them).

        Returns:
            None.

        Raises:
            ExceptionGroup: A disposal method failed (raised after the pool return or
                the teardown finished), or a descendant could not finish its own pool
                return (this scope stays attached for retry).
            Exception: Named record/directory retirement failed before pool return.

        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            if self._permanent_cleanup_requested:
                self._permanent_cleanup()
            else:
                self._prepare_for_pool()

    def _prepare_for_pool(self) -> None:
        """
        Reset one lesser conduit into the pooled idle state.

        Contract:
            - Normal conduits do not enter the lesser pool and still hard-clean.
            - A lesser already in its pool (`pooled_lesser`) returns at once, so a
              second soft cleanup never pools the shell twice.
            - Lesser conduits transition to `pooled_lesser` locally before they
              are returned to the root-owned pool.
            - Anonymous pool return stays local and does not refresh dev-ops or
              Nexus. Named return first retires its published scope metadata.
            - Disposes descendants first, then Spaces, then its own creations (the
              permanent teardown order), before clearing local lifecycle hooks and
              restoring temporary Meld hooks. The ordinary path checks one bool;
              only a modified Meld acquires its existing mutation lock.
            - Finishes the return when a disposal method fails: every child, Space
              and store is emptied before any of its methods run, so their failures
              are collected, the scope is pooled, and then one ExceptionGroup of
              them is raised. The no-failure path allocates nothing for this.
            - Named scopes unregister and clear their label before idle publication.
              Unnamed return performs only the direct name check: no directory
              call, lock, allocation or scan is introduced on that branch.
            - A descendant that cannot finish its own return, or a failed named
              record retirement or detach, keeps this scope attached and out of the
              pool so its owner can retry cleanup; failures collected before it are
              raised together with that error.

        Returns:
            None. The caller holds the conduit lock through idle publication.

        Raises:
            ExceptionGroup: Disposal failures, after this scope is back in its pool;
                or an unfinished descendant or a retirement failure together with the
                disposal failures collected before it (this scope stays attached).
            Exception: Named record retirement or detach failed and nothing else did.
        """
        # Hot path (one call per scope cycle). Read the state once: only a lesser
        # is returned, so the common case pays one comparison, as before.
        state = self._conduit_state
        if state is not ConduitState.lesser:
            if state is ConduitState.normal:
                self._permanent_cleanup()
            # pooled_lesser: already back in its pool, nothing to do.
            return
        # One read each of the ward and the pooled state serves every use below:
        # on the free-threaded build an attribute or enum-member load of a shared
        # object costs about 5-14 ns (measured 2026-09-27, scope_exit_dispose lane).
        ward = self._conduit_ward
        pooled = ConduitState.pooled_lesser
        failures: Optional[List[Exception]] = None
        # The caller holds this conduit's lock, which every new child link also
        # takes, so this unlocked read cannot miss a racing attachment.
        if ward._lesser_conduits:
            failures = ward._cleanup_children_for_pool(collect_finished=True)
        space_failures = self._cleanup_spellspaces_for_pool()
        if space_failures is not None:
            if failures is None:
                failures = space_failures
            else:
                failures.extend(space_failures)
        try:
            self._creations.reset_for_pool()
        except ExceptionGroup as store_failures:
            if failures is None:
                failures = [store_failures]
            else:
                failures.append(store_failures)
        try:
            if self._name is not None:
                self._prepare_named_for_pool()
            else:
                ward._detach_for_pool()
        except Exception as retirement_failure:
            if failures is None:
                raise
            raise ExceptionGroup(
                "Lesser conduit could not finish its pool return and stays attached for retry.",
                [*failures, retirement_failure],
            ) from None
        self._conduit_state = pooled
        ward._conduit_type = pooled
        if self._local_conduit_hooks is not None:
            self._local_conduit_hooks.clear()
        if self._meld._meld_hooks_modified:
            self._meld._reset_pooled_meld_hooks()
        self._conduit_pool.return_lesser_conduit(self)
        if failures is not None:
            raise ExceptionGroup("Lesser conduit returned to its pool with disposal failures.", failures)

    def _prepare_named_for_pool(self) -> None:
        """Retire a named scope only after descendants finish, retaining ownership on failure.

        Contract:
            The caller holds this Conduit's lock and has disposed its own stores.
            Children retire first so no checkpoint loses a named parent while its
            recorded descendants remain. Existing Nexus records become unnamed
            pooled values before the shell can be reused; this does not refresh
            compiled Rift membership. Keep the live name and parent until fallible
            publication finishes so a failure retains the cleanup route for retry.
            Own detachment is the final step; completed record/Cloud retirement
            is not rolled back if later publication fails.
            This helper is never entered for an unnamed pool return.
        Returns:
            None.
        Raises:
            ExceptionGroup: One or more descendants could not finish cleanup.
            Exception: Record, directory or Nexus publication failed before detachment.
        """
        self._conduit_ward._cleanup_children_for_pool()
        self._emit_conduit_retirement()
        self._publish_conduit_record_to_nexus(pooled=True)
        self._aetheric_frame._conduit_cloud._unregister_named_conduit(self)
        self._publish_frame_record_to_nexus()
        self._name = None
        self._conduit_ward._detach_for_pool()

    def _cleanup_spellspaces_for_pool(self) -> Optional[List[Exception]]:
        """
        Internal

        Soft-clean active and registered spellspaces without destroying the pool.

        Contract:
            - `_spellspace_stack` is always a `SpellSpaceThreadState`: it is
              assigned exactly once in `__init__` and only deleted during
              permanent teardown, so this path drains it directly without a
              defensive type probe.
            - Every space is cleaned even when one raises. A space finishes its
              own pool return before raising (its store is emptied first), so each
              error is collected, not logged, for the caller to raise once this
              conduit's return is complete.
            - The list is allocated only when a space failed.
            - Returns None at once when this thread has no open managed Space
              and no manual Space is registered (the common case), without the
              drain call.

        Returns:
            Optional[List[Exception]]: The spaces' cleanup errors, or None.
        """
        # Hot path: runs once per pooled lesser cleanup (one per scope cycle).
        # Nothing to sweep in the common case: return before the drain call.
        # Reads the owned thread state's per-thread stack directly (saves a
        # call per cycle, measured 2026-09-27); keep in step with
        # SpellSpaceThreadState.drain.
        if not self._spellspace_registry and not self._spellspace_stack._local.spellspace_stack:
            return None
        # The stack holder type is an owned lifecycle invariant; drain directly.
        failures: Optional[List[Exception]] = None
        active_spellspaces = self._spellspace_stack.drain()
        for spellspace in active_spellspaces:
            try:
                spellspace.cleanup()
            except Exception as error:
                if failures is None:
                    failures = [error]
                else:
                    failures.append(error)

        while self._spellspace_registry:
            try:
                self._spellspace_registry.pop().cleanup()
            except Exception as error:
                if failures is None:
                    failures = [error]
                else:
                    failures.append(error)
        return failures

    def permanent_cleanup(self) -> None:
        """
        Permanently destroy this spellspace instead of returning it to a pool.

        Contract:
            - Flips the permanent cleanup flag immediately.
            - Reuses the normal cleanup entrypoint so all public teardown still
              flows through one surface.

        Returns:
            None.
        """
        self._permanent_cleanup_requested = True
        self.cleanup()

    def _permanent_cleanup(self) -> None:
        """
        Internal

        Cleans up all resources associated with the Conduit, including
        deregistering from Aether and Spellbook, and removing all references.

        Contract:
            - Every teardown step runs when a disposal method fails: the ward's
              lesser lineage, the SpellSpaces, the stores and (normal) the cluster
              facade each finish before their disposal failures are collected;
              other step errors stay logged.
            - Hooks fire, hook maps are deleted and the logger goes last; then the
              collected disposal failures are raised as one ExceptionGroup.

        Raises:
            ExceptionGroup: One or more owned objects failed a disposal method.
            RuntimeError: The conduit state is unknown.
        """
        if self._conduit_hooks or self._local_conduit_hooks:
            self._fire_conduit_hooks("on_conduit_cleanup_start", self)
            self._cleaned = True
            if self._conduit_state in (
                    ConduitState.lesser,
                    ConduitState.pooled_lesser,
            ):
                disposal_failures = self._cleanup_lesser_conduit()
            elif self._conduit_state == ConduitState.normal:
                disposal_failures = self._cleanup_normal_conduit()
            else:
                self._logger.error("Unknown Conduit state during cleanup", "cleanup")
                raise RuntimeError("Conduit state is unknown during cleanup")
            self._fire_conduit_hooks("on_conduit_cleanup_complete", self)

            del self._conduit_hooks
            del self._meld_hooks
            del self._local_conduit_hooks

            # Logger last
            try:
                if hasattr(self._logger, "cleanup"):
                    self._logger.cleanup()
            except Exception:
                pass
            del self._logger
        else:
            self._cleaned = True
            if self._conduit_state in (
                    ConduitState.lesser,
                    ConduitState.pooled_lesser,
            ):
                disposal_failures = self._cleanup_lesser_conduit()
            elif self._conduit_state == ConduitState.normal:
                disposal_failures = self._cleanup_normal_conduit()
            else:
                self._logger.error("Unknown Conduit state during cleanup", "cleanup")
                raise RuntimeError("Conduit state is unknown during cleanup")

            del self._conduit_hooks
            del self._meld_hooks
            del self._local_conduit_hooks

            # Logger last
            try:
                if hasattr(self._logger, "cleanup"):
                    self._logger.cleanup()
            except Exception:
                pass
            del self._logger
        if disposal_failures:
            raise ExceptionGroup("Conduit torn down with disposal failures.", disposal_failures)

    def _cleanup_lesser_conduit(self) -> List[Exception]:
        """
        Internal

        Permanently retire a lesser and its owned runtime collaborators.

        Contract:
            Remove named discovery before deleting frame/ward references. Unnamed
            shells skip directory work. The shared Book and root maps remain owned
            by the lineage root; local children and stores follow existing teardown.
            The ward (lesser lineage), the SpellSpaces and the own store raise their
            disposal failures only after finishing; those groups are collected and
            returned, other step errors stay logged.
        Returns:
            List[Exception]: Collected disposal failure groups; empty when none failed.
        """
        failures: List[Exception] = []
        if self._name is not None:
            try:
                self._emit_conduit_retirement()
            except Exception:
                # Hard teardown must still remove discovery and release resources
                # if recording/cadence fails. Soft pool return remains retryable.
                self._logger.error("Error retiring lesser record", "_cleanup_lesser_conduit", exc_info=True)
            self._aetheric_frame._conduit_cloud._unregister_named_conduit(self)
            self._name = None
            try:
                self._publish_frame_record_to_nexus()
            except Exception:
                # Hard teardown must release owned resources even when an
                # observational frame-summary sink is unavailable.
                self._logger.error("Error publishing retired scope summary", "_cleanup_lesser_conduit", exc_info=True)
        self._remove_conduit_record_from_nexus()
        # Lesser conduits share the parent Spellbook and are not root-registered
        # in Aether. We tear down local runtime and lineage links, but do not
        # touch the shared Spellbook/Aether registries.
        if self._creation_gate_controller is not None:
            try:
                self._creation_gate_controller.unregister_conduit_gate(self._id)
            except Exception:
                self._logger.error(
                    "Error unregistering creation gate", "_cleanup_lesser_conduit", exc_info=True
                )
        if self._creation_gate is not None:
            self._creation_gate.cleanup()
        try:
            if self._meld is not None:
                self._meld.cleanup()
        except Exception:
            self._logger.error("Error cleaning meld", "_cleanup_lesser_conduit", exc_info=True)

        try:
            if self._conduit_ward is not None:
                self._conduit_ward.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        except Exception:
            self._logger.error("Error cleaning conduit ward", "_cleanup_lesser_conduit", exc_info=True)

        failures.extend(self._cleanup_spellspaces())

        try:
            if self._creations is not None:
                self._creations.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        except Exception:
            self._logger.error("Error cleaning creations", "_cleanup_lesser_conduit", exc_info=True)

        # Null internal references
        del self._conduit_ward
        del self._meld
        del self._creation_gate
        del self._creation_gate_controller
        del self._creations
        # Cluster facade is borrowed from the root; drop the reference only --
        # never clean it (the root owns and cleans the facade).
        del self._cluster_creations
        del self._aetheric_frame
        if self._transaction_identity is not None:
            self._transaction_identity.cleanup()
        del self._transaction_identity
        del self._spellspace_stack
        del self._spellspace_registry
        del self._conduit_pool
        del self._spellbook
        del self._configuration
        del self._root_conduit_id
        del self._nexus
        return failures


    def _leave_cluster_for_teardown(self) -> None:
        """
        Internal

        Take this root out of its cluster as the first step of its teardown.

        Purpose:
            A torn-down root must leave no trace in a cluster: not in `members`,
            not as `master_conduit_id`, not in the share records, not in the
            DevOps membership index. Until 0.2.8236 root teardown never touched
            cluster membership, so the cluster kept the dead id and every later
            member walk (unelect, elect, join, delete) failed on it.

        Contract:
            - Finds the root's clusters through the frame's DevOps conduit->cluster
              index: one keyed read, and each of them is left in turn. A root in no
              cluster pays only that read.
            - While the frame is live, runs the cluster's ordered exit
              (`ConduitCluster.release_member`: unelect first when this root leads,
              unshare both directions, then drop the membership) inside its
              transactions. It runs before any other teardown step, while this
              root is registered, its creation gate is live (the unelect drains
              member lineages through it) and its cluster facade is not cleaned.
            - While another thread deletes the cluster, this waits for that deletion instead, at most the frame's
              claim limit (`max_transaction_wait_time_in_seconds`): the deletion takes back what this root holds, so
              nothing is left to do and nothing is logged (GitHub #549).
            - During frame teardown the frame is marked cleaned before its roots
              are torn down, so no transaction can start; the root then runs
              `ConduitCluster.drop_member`, the same effects without transactions.
              That is the designed path, not a failure, and logs nothing.
            - A transactional exit that raises is logged and replaced by
              `drop_member`: the root is going away and cannot retry. A failing
              drop is logged too. Nothing is re-raised, so the teardown keeps
              going, as its other steps do.

        Threading:
            Reads the frame's registry slot directly, because the frame's public
            accessor refuses once the frame is marked cleaned. Takes no lock of
            its own: the cluster's transactions and its leaf lock serialize the
            exit.

        Returns:
            None.
        """
        frame = self._aetheric_frame
        clusters = frame._devops_information_registry.get_cluster_objects_for_conduit(
            self._id
        )
        for cluster in clusters:
            if not frame._cleaned:
                try:
                    # While the cluster is being deleted, this waits for the deletion, which gives everything back.
                    cluster._release_ending_root(
                        self, frame.frame_configuration.max_transaction_wait_time_in_seconds,
                    )
                    continue
                except Exception:
                    self._logger.error(
                        "Error leaving the cluster during root teardown; dropping the membership",
                        "_leave_cluster_for_teardown",
                        exc_info=True,
                    )
            try:
                cluster.drop_member(self)
            except Exception:
                self._logger.error(
                    "Error dropping the cluster membership during root teardown",
                    "_leave_cluster_for_teardown",
                    exc_info=True,
                )

    def _close_gates_for_teardown(self) -> float:
        """
        Internal

        Close every creation gate this root owns and give the melds already inside them up to one second to finish
        (C10 of GitHub #209; the owner's decisions of 2026-12-12; 0.2.8331).

        Contract:
            - The first teardown step after the root leaves its cluster and its Nexus record, before anything is
              cleaned. The gates closed are this root's own, its lessers' (the conduit lineage) and those of the
              indexes its own Book holds (`Spellbook._own_spell_index_ids`) - never a lender's index gate, which a
              borrower's melds share with the lender.
            - The close is terminal (`CreationGateController.close_for_teardown`): from then on a meld arriving
              through a lesser, or through another Book that borrows one of these indexes, raises RuntimeError
              ("CreationGate is closed."); a meld arriving through this root is already refused by its cleaned flag.
            - It waits at most `_TEARDOWN_DRAIN_SECONDS` (one second) for the melds already inside. A meld that
              outstays it is logged at WARNING with the gates it still holds, and the teardown goes on; that meld
              fails loudly when it leaves, as a meld racing a teardown always has.
            - A teardown started from inside a meld of this root waits the whole second on its own ticket - the close
              counts tickets and doesn't ask whose they are - and then goes on.
            - Best effort, like every teardown step: an error is logged at ERROR and the teardown continues. A Book
              an out-of-order teardown already cleaned has no index gates left to close.

        Returns:
            float: The seconds that this took, nearly all of them spent on the melds inside. The teardown takes them off
            the time that it gives to running checks later (`_let_running_checks_end`), so both share one second.

        Threading:
            Runs under this conduit's lock (`cleanup`). It takes the Book lock to read the index ids, the order step
            5 already takes; the wait holds no Melder lock but this one, which no meld takes.
        """
        index_ids: tuple[str, ...] = ()
        started = time.monotonic()
        try:
            if self._spellbook is not None and not self._spellbook.cleaned:
                index_ids = self._spellbook._own_spell_index_ids()
            held = self._creation_gate_controller.close_for_teardown(
                self._id,
                index_ids,
                timeout=Conduit._TEARDOWN_DRAIN_SECONDS,
            )
        except Exception:
            self._logger.error(
                "Error closing the creation gates for teardown", "_close_gates_for_teardown", exc_info=True
            )
            return time.monotonic() - started
        if held:
            self._logger.warning(
                f"Root teardown went ahead after {Conduit._TEARDOWN_DRAIN_SECONDS} s with melds still inside: {held}",
                "_close_gates_for_teardown",
            )
        return time.monotonic() - started

    def _let_running_checks_end(self, seconds: float) -> None:
        """
        Internal

        Let the checks that are running in this frame end, before this root's Book takes its spells apart.

        Purpose:
            A check goes over a copy of a Book's spells, and the copy holds the live ones, those that a lender has lent
            included. When the lender's root ended in the middle of it, the check met a spell without its fields, and a
            borrower's bind failed that had nothing to do with it (0.2.8357, GitHub #415). `cleanup_spell` waits in the
            same way (GitHub #391).

        Contract:
            - Runs after this root's links have ended, so no other Book can copy its spells any more, and before its own
              Book is cleaned.
            - Waits only for the checks that began before the call, and never for one of its own thread
              (`RunningChecks.wait_for_earlier`).
            - Waits `seconds` at most; with none left, it only looks. A check that outstays it is logged at WARNING, and
              the teardown goes on.
            - Best effort, like every teardown step: an error is logged at ERROR and the teardown continues. A frame
              that is being cleaned up itself has ended its count already, and there is nothing to wait for.

        Args:
            seconds: What is left of the one second that a root's end may wait (`_TEARDOWN_DRAIN_SECONDS`).

        Returns:
            None.

        Threading:
            Runs under this conduit's lock, which no check takes.
        """
        try:
            checks = self._aetheric_frame._running_checks
            if checks.cleaned:
                return
            ended = checks.wait_for_earlier(until=time.monotonic() + max(0.0, seconds))
        except Exception:
            self._logger.error(
                "Error waiting for running checks during teardown", "_let_running_checks_end", exc_info=True
            )
            return
        if not ended:
            self._logger.warning(
                "Root teardown went ahead with a check still running in its frame", "_let_running_checks_end"
            )

    def _cleanup_normal_conduit(self) -> List[Exception]:
        """
        Internal

        Cleans up a normal Conduit.

        Contract:
            - First leaves its cluster (`_leave_cluster_for_teardown`), while this
              root is registered, its creation gate is live and its cluster facade
              is not cleaned, so no cluster keeps a torn-down root (0.2.8236).
            - Then closes every creation gate it owns - its own, its lessers', its
              Book's indexes' - and waits up to one second for the melds already
              inside (`_close_gates_for_teardown`; C10 of GitHub #209, 0.2.8331);
              its Book's teardown later releases the index gates.
            - Right before its Book is cleaned, and after its links have ended, it lets
              the checks that are still running in the frame end, for what is left of
              that second (`_let_running_checks_end`; 0.2.8357, GitHub #415).
            - The cluster facade, the ward (lesser lineage), the SpellSpaces and the
              own store raise their disposal failures only after finishing; those
              groups are collected and returned, other step errors stay logged, and
              every later step still runs.

        Returns:
            List[Exception]: Collected disposal failure groups; empty when none failed.
        """
        failures: List[Exception] = []
        # 0) Leave the cluster first; failures are logged and teardown keeps going.
        self._leave_cluster_for_teardown()
        self._remove_conduit_record_from_nexus()
        # 0.5) Close every gate this root owns - its own, its lessers', its Book's indexes' - so an arriving meld is
        # refused, and give the melds already inside up to one second to finish (C10 of GitHub #209, 0.2.8331).
        seconds_waited = self._close_gates_for_teardown()
        # 1) Meld runtime (stop new object creation paths)
        if self._creation_gate_controller is not None:
            try:
                self._creation_gate_controller.unregister_conduit_gate(self._id)
            except Exception:
                self._logger.error(
                    "Error unregistering creation gate", "_cleanup_normal_conduit", exc_info=True
                )
        if self._creation_gate is not None:
            self._creation_gate.cleanup()
        # Cluster facade: a normal conduit is its own cluster root and owns the
        # facade, so clean it here (lessers borrow it and never clean it).
        try:
            if self._cluster_creations is not None:
                self._cluster_creations.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        except Exception:
            self._logger.error(
                "Error cleaning cluster facade", "_cleanup_normal_conduit", exc_info=True
            )
        try:
            if self._meld is not None:
                self._meld.cleanup()
        except Exception:
            self._logger.error("Error cleaning meld", "_cleanup_normal_conduit", exc_info=True)

        # 2) Ward (contracts + lesser lineage)
        try:
            if self._conduit_ward is not None:
                self._conduit_ward.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        except Exception:
            self._logger.error("Error cleaning conduit ward", "_cleanup_normal_conduit", exc_info=True)

        # 2.5) Spellspaces (ensure stack is flushed)
        failures.extend(self._cleanup_spellspaces())

        # 3) Creations
        try:
            if self._creations is not None:
                self._creations.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        except Exception:
            self._logger.error("Error cleaning creations", "_cleanup_normal_conduit", exc_info=True)

        try:
            if self._conduit_pool is not None:
                self._conduit_pool.cleanup()
        except Exception:
            self._logger.error("Error cleaning conduit pool", "_cleanup_normal_conduit", exc_info=True)

        # 4) Unregister from Aether (spells + root conduit + cloud).
        # Frame truth FIRST and independently (frame-truth hardening,
        # 2026-07-19): the frame's root-conduit registry must never retain
        # a cleaned husk because a sibling verb failed - e.g. a spellbook
        # already cleaned by an out-of-order teardown makes the spell
        # unregistration raise, and one shared try/except used to skip the
        # frame removal entirely. Each verb now fails alone and is logged
        # alone. Ordering is safe: spell unregistration works the frame's
        # SPELL registry keyed by conduit id and never reads the
        # root-conduit registry this removal pops.
        try:
            self._remove_root_conduit()
        except Exception as e:
            self._logger.error(f"Error removing root conduit from frame: {e}", "_cleanup_normal_conduit", exc_info=True)
        try:
            if self._spellbook is not None:
                self._spellbook._unregister_conduit_spells_from_aether(self._id)
        except Exception as e:
            self._logger.error(f"Error unregistering conduit spells: {e}", "_cleanup_normal_conduit", exc_info=True)
        try:
            self._publish_frame_record_to_nexus()
        except Exception as e:
            self._logger.error(f"Error publishing frame record to Nexus: {e}", "_cleanup_normal_conduit", exc_info=True)

        # 4.5) Drop per-conduit resolution state (normal conduits only)
        try:
            if self._spellbook is not None and self._spellbook._spell_system_states is not None:
                self._spellbook._spell_system_states.drop_conduit_resolution_state(self._id)
        except Exception:
            self._logger.error("Error dropping conduit resolution state", "_cleanup_normal_conduit", exc_info=True)

        # 5) Spellbook (owned by normal conduits)
        # Retire by scope identity before Book eviction too: failed promotion can
        # leave its last twin under the former Book even after runtime attachment.
        try:
            self._emit_conduit_retirement()
        except Exception:
            # Permanent teardown stays best-effort like adjacent owner cleanup;
            # a recorder/cadence failure must not strand the owned Book/resources.
            self._logger.error("Error retiring conduit record", "_cleanup_normal_conduit", exc_info=True)
        self._let_running_checks_end(Conduit._TEARDOWN_DRAIN_SECONDS - seconds_waited)
        try:
            if self._spellbook is not None:
                self._spellbook.cleanup()
        except Exception:
            self._logger.error("Error cleaning spellbook", "_cleanup_normal_conduit", exc_info=True)

        # 6) Null internal references
        del self._conduit_ward
        del self._meld
        del self._creation_gate
        del self._creation_gate_controller
        del self._aetheric_frame
        del self._creations
        # Cluster facade was cleaned above (it is root-owned); drop the slot here.
        del self._cluster_creations
        del self._spellbook
        del self._configuration
        if self._transaction_identity is not None:
            self._transaction_identity.cleanup()
        del self._transaction_identity
        del self._spellspace_stack
        del self._spellspace_registry
        del self._conduit_pool
        del self._aetheric_frame_name
        del self._root_conduit_id
        del self._crystallizer
        del self._mutation_research
        del self._nexus
        return failures

    def _publish_conduit_record_to_nexus(self, *, pooled: bool = False) -> None:
        """
        Internal

        Publish this conduit's current canonical record into Nexus when the
        conduit is eligible for passive ingest.

        Contract:
            - Publishes normal, lesser and retained pooled scope records.
            - Publication is skipped when Nexus publication is disabled for this
              conduit.
            - Uses the conduit-owned Nexus reference directly.
            - Named soft return may publish cleared pooled values before runtime
              detachment. It retains an existing record only; failed acquisition
              does not create a new record through this retirement path.

        Args:
            pooled: Publish an unnamed, detached pooled payload for this identity.
                The caller holds the scope's cleanup lock until actual pool return.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if self._conduit_state not in (
                ConduitState.normal,
                ConduitState.lesser,
                ConduitState.pooled_lesser,
        ):
            return

        self._nexus._publish_conduit_record(self, pooled=pooled)

    def _publish_frame_record_to_nexus(self) -> None:
        """
        Internal

        Republish the owning frame summary into Nexus when this conduit changes
        frame-level overview data.

        Contract:
            - Uses the owning Spellbook as the frame-record publication source.
            - Skips publication when Nexus publication is disabled for this
              conduit.
            - Intended only for mutations that affect frame summary fields such
              as root-conduit inventory, conduit-cloud entries, or cluster
              inventory.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if self._spellbook is None:
            return

        self._nexus._publish_frame_record(self._spellbook)

    def _remove_conduit_record_from_nexus(self) -> None:
        """
        Internal

        Remove this conduit's canonical record from Nexus when the conduit is
        eligible for passive ingest.

        Contract:
            - Published conduit states in the current passive-ingest slice are
              normal and lesser.
            - Removal is skipped when Nexus publication is disabled for this
              conduit.
            - Uses the conduit-owned Nexus reference directly.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if self._conduit_state not in (
                ConduitState.normal,
                ConduitState.lesser,
                ConduitState.pooled_lesser,
        ):
            return

        self._nexus._remove_conduit_record(self._id, self._aetheric_frame_name)

    def _cleanup_spellspaces(self) -> List[Exception]:
        """
        Internal

        Best-effort cleanup of any spellspaces still on the stack.

        Contract:
            - Permanently cleans the calling thread's managed spaces and every
              registry-tracked space, then ends the spaces that other threads
              still hold (`SpellSpace.end_with_conduit`, 0.2.8357, GitHub #474),
              then cleans the spellspace pool.
            - A space's disposal failures - the ExceptionGroup its permanent cleanup
              raises after finishing - are collected and returned; other errors are
              logged, as before.

        Returns:
            List[Exception]: Collected disposal failure groups; empty when none failed.
        """
        if self._spellspace_stack is None:
            return []
        try:
            stack_holder = self._spellspace_stack
            if isinstance(stack_holder, SpellSpaceThreadState):
                stack = list(stack_holder.drain())
            else:
                stack = list(stack_holder.get())
                stack_holder.set([])
        except Exception:
            self._logger.error(
                "Error flushing spellspace stack",
                "_cleanup_spellspaces",
                exc_info=True,
            )
            return []
        registry = list(self._spellspace_registry) if self._spellspace_registry is not None else []
        spellspaces = list(dict.fromkeys([*stack, *registry]))
        if self._spellspace_registry is not None:
            self._spellspace_registry.clear()
        failures: List[Exception] = []
        for spellspace in spellspaces:
            try:
                spellspace.permanent_cleanup()
            except ExceptionGroup as disposal_failures:
                failures.append(disposal_failures)
            except Exception:
                self._logger.error(
                    "Error cleaning spellspace",
                    "_cleanup_spellspaces",
                    exc_info=True,
                )
        if self._spellspace_pool is not None:
            for spellspace in self._spellspace_pool.spaces_in_use():
                try:
                    spellspace.end_with_conduit()
                except ExceptionGroup as disposal_failures:
                    failures.append(disposal_failures)
                except Exception:
                    self._logger.error(
                        "Error ending a spellspace that another thread holds",
                        "_cleanup_spellspaces",
                        exc_info=True,
                    )
            try:
                self._spellspace_pool.cleanup()
            except Exception:
                self._logger.error(
                    "Error cleaning spellspace pool",
                    "_cleanup_spellspaces",
                    exc_info=True,
                )
        return failures


    #endregion Cleanup and Disposal


    # ------------------------------------------------------------------ #
    # SpellSpace support
    # ------------------------------------------------------------------ #

    def get_active_spellspace(self) -> Optional[SpellSpace]:
        """
        Return the currently active SpellSpace for this Conduit, if any.

        Contract:
            - THREAD-LOCAL: it returns the spellspace active on THE CALLING THREAD, not
              a conduit-wide value. Two threads inside the same conduit can see
              different answers, and one can see None while the other does not.
            - None means no spellspace is entered on this thread - a normal state,
              not an error.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            SpellSpace | None: The top-of-stack SpellSpace, or None if no spellspace is active.
        """
        self.check_cleaned()
        return self._spellspace_stack.get_active()

    def create_spellspace(self) -> SpellSpace:
        """
        Create a SpellSpace bound to this Conduit.

        Purpose:
            Create a new spellspace scope owned by this Conduit and register
            it for cleanup bookkeeping.
        Contract:
            - Returns a new SpellSpace owned by this Conduit.
            - The SpellSpace is registered in the spellspace registry.
            - Lifecycle is manual unless used via `enter_spellspace`.

        Returns:
            SpellSpace: A new SpellSpace owned by this Conduit.
        """
        self.check_cleaned()
        return self._spellspace_pool.acquire(track_registry=True)

    def _register_spellspace(self, space: SpellSpace) -> None:
        """
        Internal

        Track a SpellSpace for cleanup bookkeeping.

        Contract:
            - Adds the spellspace to the registry.
            - Safe to call multiple times for the same spellspace.

        Args:
            space (SpellSpace): The spellspace to track.
        """
        self._spellspace_registry.add(space)

    def _unregister_spellspace(self, space: SpellSpace) -> None:
        """
        Internal

        Remove a SpellSpace from cleanup bookkeeping.

        Contract:
            - Removes the spellspace from the registry if present.
            - Safe to call multiple times for the same spellspace.

        Args:
            space (SpellSpace): The spellspace to untrack.
        """
        self._spellspace_registry.discard(space)

    def enter_spellspace(self) -> SpellSpace:
        """
        Acquire and activate one managed spellspace scope.

        Usage:
            with conduit.enter_spellspace() as space:
                space.meld(...)

        Contract:
            - Acquires one pooled spellspace and pushes it onto the calling
              thread's active-scope stack immediately (activation happens
              here, not in `__enter__`), then returns the space itself, which
              acts as its own context manager. No per-cycle wrapper object is
              allocated.
            - Nested activation is first-class: calling this inside an active
              scope pushes a new independent scope (A -> B -> C -> D to any
              depth); exits must unwind in LIFO order and are validated.
            - The space is cleaned (recycled to the conduit-local pool) on
              `with`-block exit, even on exceptions.
            - Callers that do not use a `with` block own the exit: they must
              call `space.__exit__(None, None, None)` (or unwind through
              conduit cleanup, which drains abandoned scopes best-effort).

        Returns:
            SpellSpace: The newly activated spellspace, already the current
            top-of-stack scope for the calling thread.

        Raises:
            SpellSpaceScopeError:
                On scope exit, if stack integrity is violated.
        """
        space = self._spellspace_pool.acquire_untracked()
        # Hot path (one entry per managed scope): the owned thread state's push,
        # inlined to save a call per scope (measured 2026-09-27); keep in step
        # with SpellSpaceThreadState.push.
        self._spellspace_stack._local.spellspace_stack.append(space)
        return space

    def prewarm_spellspaces(self, count: int) -> int:
        """
        Public API

        Ensure pooled spellspace shells exist before traffic arrives.

        Purpose:
            Move first-use spellspace construction cost (the shell, its
            spellspace-local creations registry, and its meld front door) from
            the first scope cycles to an explicit, owner-chosen moment.

        Contract:
            - Acquires and immediately releases pooled spellspaces so the
              idle pool holds at least `min(count, pool.max_idle)` shells.
            - Clamped to pool capacity: never builds shells the pool would
              immediately evict and destroy.
            - Shells above the pool's `baseline_idle` stay idle like any burst
              the pool has seen (the builds count as misses) and decay back
              toward `baseline_idle` once no miss has happened for the pool's
              settle time (0.2.8234; through 0.2.8233 at most 20 were kept).
            - Prewarmed shells carry no scope contents and are not pushed on
              any thread's active-scope stack.
            - Idempotent in effect: already-idle shells count toward the
              target and are reused, not rebuilt.
            - Restore temporary owner hooks before publishing idle shells, just
              as normal Space return does. Acquisition reapplies current local
              owner hooks when the shell is actually leased.

        Args:
            count:
                Requested number of idle pooled spellspace shells. Must be
                positive.

        Returns:
            int: Number of idle shells ensured (the capacity-clamped target).

        Raises:
            ValueError: If `count` is not positive.
            RuntimeError: If the conduit has been cleaned.
        """
        self.check_cleaned()
        if count <= 0:
            raise ValueError(
                "prewarm_spellspaces requires a positive count; got "
                f"{count}. Provide how many idle shells should exist."
            )
        pool = self._spellspace_pool
        target = min(count, pool.max_idle)
        held = [pool.acquire_untracked() for _ in range(target)]
        for space in held:
            if space._meld._meld_hooks_modified:
                space._meld._reset_pooled_meld_hooks()
            pool.release(space)
        return target

    def prewarm_lesser_conduits(self, count: int) -> int:
        """
        Public API

        Ensure pooled lesser-conduit shells exist before traffic arrives.

        Purpose:
            Move first-use lesser construction cost (conduit shell, ward,
            creations registry, meld door, spellspace pool) from the first
            scope cycles to an explicit, owner-chosen moment. Useful for
            burst-concurrency starts; irrelevant for steady single-threaded
            reuse where one shell cycles forever.

        Contract:
            - Creates and immediately soft-cleans lesser conduits through the
              normal `create_lesser_conduit()` / `cleanup()` lanes, so all
              lifecycle hooks configured for lesser creation fire per shell
              exactly as they would for real traffic.
            - Clamped to pool capacity: ensures at most
              `min(count, pool.max_idle)` idle shells.
            - Shells above the pool's `baseline_idle` stay idle like any burst
              the pool has seen (the builds count as misses) and decay back
              toward `baseline_idle` once no miss has happened for the pool's
              settle time (0.2.8234; through 0.2.8233 at most 20 were kept).
            - Idempotent in effect: already-idle shells are drained and
              returned, not duplicated.

        Args:
            count:
                Requested number of idle pooled lesser shells. Must be
                positive.

        Returns:
            int: Number of idle shells ensured (the capacity-clamped target).

        Raises:
            ValueError: If `count` is not positive.
            RuntimeError: If the conduit has been cleaned or lesser creation
                is invalid for this conduit's lineage.
        """
        self.check_cleaned()
        if count <= 0:
            raise ValueError(
                "prewarm_lesser_conduits requires a positive count; got "
                f"{count}. Provide how many idle shells should exist."
            )
        pool = self._conduit_pool
        target = min(count, pool.max_idle)
        held = [self.create_lesser_conduit() for _ in range(target)]
        for lesser in held:
            lesser.cleanup()
        return target



    def _configure_logger(self, logger: Any) -> Any:
        """
        Internal

        Configures the logger for this Conduit.

        Args:
            logger (Any): The explicit logger instance, if one was supplied.
        Returns:
            SafeLogger: The configured SafeLogger instance.
        """
        if logger is not None:
            return InitHelpers.resolve_safe_logger(logger)
        return InitHelpers.resolve_channel_logger(
            self,
            groups=["lifecycle", "organization"],
            system_groups=["spellbook", "aether"],
            props={
                "aether_frame": self._aetheric_frame_name,
                "conduit_state": str(self._conduit_state),
            },
            channels="system",
        )

    def _refresh_devops_identity_state(self) -> None:
        """
        Internal

        Refresh the conduit dev-ops identity to match current runtime posture.

        Purpose:
            Keep the identity metadata and declared transaction surface aligned
            with the conduit role and dynamic posture, including lesser ->
            normal upgrade.
        """
        if self._conduit_state is not ConduitState.normal:
            return
        self._ensure_transaction_identity_registered()
        self._transaction_identity.set_available_transactions(
            (
                "bind",
                "scan",
                "link",
                "unlink",
                "cluster_link",
                "mutation",
                "transfer_ownership",
                "notch",
                "add_to_index",
                "remove_from_index",
                "add_spell_or_index_to_contract",
                "remove_spell_or_index_from_contract",
                "change_lending",
            )
        )
        self._transaction_identity.update_metadata(
            conduit_id=self._id,
            spellbook_id=self._spellbook._id,
            conduit_state=self._conduit_state.value,
            root_conduit_id=self._root_conduit_id,
            dynamic_environment=self.__dynamic_environment__,
            parent_conduit_id=None,
        )

    def _bind_family_blocked_for_current_posture(self) -> bool:
        """
        Internal

        Return whether bind-family entry is disabled for this live conduit.

        Contract:
            - Conduits are post-conjure runtime objects, so
              `disable_all_transactions_after_conjure` applies immediately.
            - Non-dynamic posture blocks bind-family entry here even if the
              narrow disable flag is not set explicitly.
        """
        frame_configuration = self._spellbook._aetheric_frame_configuration
        if frame_configuration is None:
            return not self.__dynamic_environment__
        if frame_configuration.disable_bind:
            return True
        if frame_configuration.disable_all_transactions_after_conjure:
            return True
        return frame_configuration.system_state is not SystemState.dynamic

    def _refuse_disabled_contract_mutation(self) -> None:
        """
        Internal
        Refuse one of the program's own contract calls when the frame disables contract mutation.

        Contract:
            - Reads the frame posture's `disable_contract_mutation`; a Book without a posture refuses nothing.
            - Only the public contract calls ask it. Melder's own changes of contracts - a cluster's shares, a
              load, the cleanup of a root or a spell, severing and ownership transfer - don't.

        Raises:
            RuntimeError: If the frame disables contract mutation.

        Returns:
            None.
        """
        frame_configuration = self._spellbook._aetheric_frame_configuration
        if frame_configuration is not None and frame_configuration.disable_contract_mutation:
            self._logger.error(
                "Contract mutation is disabled on this frame", "_refuse_disabled_contract_mutation",
            )
            raise RuntimeError(
                "[CONDUIT] This frame disables contract mutation (disable_contract_mutation=True), so a "
                "contract can't be added or removed. Conjure the frame without that setting to change contracts."
            )

    def _transaction_blocked_for_current_posture(
            self,
            transaction_name: Optional[Union[str, ChangeTransactionType]],
    ) -> bool:
        """
        Internal

        Return whether one conduit transaction kind is blocked by frame posture.

        Contract:
            - Bind-family requests use the narrower bind/scan gate.
            - All other dynamic transaction families are blocked when the frame
              is not dynamic or when their specific disable flag is set.
        """
        if not transaction_name:
            return False
        transaction_token = ChangeTransactionType._comparison_token(transaction_name)
        frame_configuration = self._spellbook._aetheric_frame_configuration
        if frame_configuration is None:
            return transaction_token != "bind" and not self.__dynamic_environment__
        if transaction_token == "bind":
            return self._bind_family_blocked_for_current_posture()
        if frame_configuration.disable_all_transactions_after_conjure:
            return True
        if transaction_token == "link":
            return (
                frame_configuration.disable_linking
                or frame_configuration.system_state is not SystemState.dynamic
            )
        if transaction_token == "transfer_ownership":
            return (
                frame_configuration.disable_transfer_of_ownership
                or frame_configuration.system_state is not SystemState.dynamic
            )
        if transaction_token == "cluster_link":
            return (
                frame_configuration.disable_conduit_cluster
                or frame_configuration.system_state is not SystemState.dynamic
            )
        if transaction_token == "mutation":
            return (
                frame_configuration.disable_mutations
                or frame_configuration.system_state is not SystemState.dynamic
            )
        return False

    def _resolve_logger_from_config(self) -> SafeLogger:
        """
        Internal

        Resolve a channel-backed SafeLogger from the supplied configuration context.

        Args:
            configuration (SpellbookConfiguration):
                The locked configuration driving conduit construction.

        Returns:
            SafeLogger: Resolved conduit logger instance.
        """
        return InitHelpers.resolve_channel_logger(
            self,
            groups=["lifecycle", "organization"],
            system_groups=["spellbook", "aether"],
            props={
                "aether_frame": self._aetheric_frame_name,
                "conduit_state": str(self._conduit_state),
            },
            channels="system",
        )

    def _configure_conduit_state(self) -> None:
        """
        Internal

        Register a normal root or retain an unpublished lesser shell.

        Contract:
            Root admission publishes both ownership and named discovery. Lesser
            names are assigned by create_lesser_conduit for each acquisition and
            published only when its parent link is established.

        Raises:
            RuntimeError: If normal conduit registration fails.
        Returns:
            None.
        """
        if self._conduit_state == ConduitState.normal:
            try:
                self._add_root_conduit()
                self._add_spells_to_aether()
            except Exception as e:
                self._logger.error(f"Normal conduit registration failed: {e}", "__init__", exc_info=True)
                raise

    def _register_to_creations(self, spell: Spell, instance: Any) -> None:
        """
        Internal

        Eagerly register an **existing-object** spell as a unique creation
        in this Conduit's Creations manager.

        Semantics
        ---------
        - This helper is intended for spells that were bound with an already-
          constructed instance (existing-object spells).
        - These spells are treated as **singletons** for this Conduit and
          must use `Existence.unique`.
        - The instance is registered under `spell.store_key` (its binding's
          slot, `<spell_id>:<binding_hash>`) via `Creations.add_creation(...)`:
          the key emitted plans read an existing-object dependency by, so the
          object is filed once (STORY-2026-10-25-creations_store_slots_by_binding).
        - Disposal metadata from the spell is forwarded only when the retained
          entry actually needs explicit disposal tracking.

        This is primarily used during the conjure flow when a Conduit is
        first wired into its Spellbook and needs to prime its Creations
        store with pre-existing objects.
        """
        # Existing-object spells are semantically singletons in Melder.
        existence: Existence = spell.existence
        if spell.existence is not Existence.unique:
            self._logger.error(
                f"_register_to_creations: existing-object spell {spell.spell_id} "
                f"has unsupported existence={existence}; expected Existence.unique.",
                "_register_to_creations",
            )
            raise RuntimeError(
                "Existing-object spells must use Existence.unique when "
                "registered into Creations."
            )

        self._creations.add_creation(
            spell.store_key,
            instance,
            has_disposal_methods=spell.has_disposal_methods,
            disposal_methods=spell.disposal_method_names,
        )



    #region Context Management
    def __enter__(self) -> Conduit:
        """
        Public API

        Enter a dispose scope over this conduit and return `self`.

        Purpose:
            Make `with conduit:` behave like a .NET `using` block: the conduit is
            released when the block ends. Pair it with `enter_lesser_conduit()` for a
            request-scoped lesser.

        Contract:
            - Returns `self` and does nothing else: no lock is taken and no state
              changes (changed 0.2.8203; `with conduit:` used to hold the conduit
              lock for the block).
            - Performs no cleaned-state check; entering a cleaned conduit is a caller
              contract violation, like any other use after cleanup.

        Returns:
            Conduit:
                This conduit, for use inside the block.

        """
        return self

    def __exit__(
            self,
            exc_type: Optional[Type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Public API

        End the dispose scope: clean this conduit up.

        Contract:
            - Calls `cleanup()` at every block exit, including when the block raised:
              a lesser disposes its descendants, SpellSpaces and own creations and
              returns to its pool; a normal (root) conduit is torn down permanently.
            - Never suppresses the block's exception (returns None).
            - Disposal failures are raised after the cleanup finished, as one
              ExceptionGroup; when the block raised too, that group rises with the
              block's exception as its `__context__` (Python's rule for an error
              raised in `__exit__`).
            - A lesser already returned inside the block (an explicit `cleanup()`)
              is not pooled twice while the shell is idle. If another caller
              acquired the shell in between, this exit reaches that new lease, so a
              scope must not be released inside its own block.

        Threading:
            Takes the conduit lock only inside `cleanup()`.

        Raises:
            ExceptionGroup: Disposal failures, after the scope was cleaned up.
            Exception: A named lesser's record retirement failed; the lesser stays
                attached for a retry.

        Returns:
            None.

        """
        self.cleanup()
        return None

    #endregion Context Management
    #region Logger
    #endregion Logger
    #region Utilities
    def __repr__(self) -> str:
        """
        Public API

        Return a concise diagnostic representation of this conduit.

        Contract:
            - GUARDED BY `check_cleaned()`, which is unusual for a repr: printing or
              logging a CLEANED conduit RAISES rather than degrading to a
              placeholder. Take care with debugger watches and post-teardown logging.
            - Shows name and id only, not state or contents.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            str:
                Human-readable representation including conduit name and id.

        """
        self.check_cleaned()
        return (
            f"<Conduit name={self.name} "
            f"id={self._id}>"
        )

    #endregion Utilities

    #region Properties
    @property
    def id(self) -> str:
        """
        Public API

        Return the unique identifier of this conduit.

        Contract:
            - The conduit's stable identity, assigned at construction and unchanged for
              its life - including across cluster join and leave.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            str:
                This conduit's unique identifier.

        """
        self.check_cleaned()
        return self._id

    @property
    def name(self) -> Optional[str]:
        """
        Public API

        Return the human-readable name for this conduit, if one exists.

        Contract:
            - NORMALIZES EMPTY TO NONE: an unnamed conduit and one named with an empty
              string are indistinguishable through this property, both reporting
              None.
            - Names are a convenience label, not identity - use `id` for identity.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            Optional[str]:
                The configured conduit name, or `None` when the conduit is unnamed.

        """
        self.check_cleaned()
        return self._name if self._name else None


    @name.setter
    def name(self, name: str) -> None:
        """
        Public API

        Assign a name to this conduit exactly once.

        Contract:
            - Normal-conduit labels remain write-once.
            - Lesser and pooled scopes reject this setter. Supply their name to
              create_lesser_conduit; release clears it internally before reuse.

        Args:
            name (str):
                Name to assign to this conduit.

        Raises:
            RuntimeError:
                If the conduit is lesser/pooled or its name is already set.


        Contract:
            - NORMALIZES EMPTY TO NONE: an unnamed conduit and one named with an empty
              string are indistinguishable through this property, both reporting
              None.
            - Names are a convenience label, not identity - use `id` for identity.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            raise RuntimeError(
                "Lesser conduit names are assigned only at creation; use "
                "create_lesser_conduit(name=...) for each scope."
            )
        if self._name is not None:
            self._logger.error("Attempt to rename conduit after name set", "name")
            raise RuntimeError("Conduit name is set.")
        self._name = name

    @property
    def spellbook(self) -> Spellbook:
        """
        Public API

        Return the Spellbook this conduit resolves through.

        Contract:
            - A root conduit returns the Spellbook that conjured it, whose `conduit` property returns this root.
              A lesser returns the Spellbook it was built with, its root's. `upgrade_to_normal` rebinds the upgraded
              conduit to its new Spellbook, which this then returns.
            - BORROWED: reading it keeps nothing alive, and the caller cleans the Spellbook only if it owns it.
            - The mirror of `Spellbook.conduit`.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the conduit has been cleaned.

        Returns:
            Spellbook: The borrowed Spellbook.
        """
        self.check_cleaned()
        return self._spellbook

    def get_conduit_cloud(self) -> "ConduitCloud":
        """
        Public API

        Return the frame-owned conduit cloud tied to this conduit.

        Contract:
            - Reaches THROUGH the aetheric frame to the frame-owned cloud, so the
              returned object is shared by every conduit on the frame - it is
              BORROWED, never owned here, and must not be cleaned by the caller.

        Returns:
            ConduitCloud: The `ConduitCloud` managed by this conduit’s
              `AethericFrame`.

        Raises:
            RuntimeError: If the conduit is cleaned.
        """
        self.check_cleaned()
        return self._aetheric_frame._conduit_cloud

    #endregion

    #region Conduit Configuration
    def _initialize_hook_baselines(
            self,
            *,
            conduit_hooks: Optional[dict[str, list[Any]]] = None,
            meld_hooks: Optional[dict[str, list[Callable[..., Any]]]] = None,
    ) -> None:
        """
        Establish hook-container ownership during construction or graduation.

        Args:
            conduit_hooks: Selected lifecycle events, or ordinary configuration/root defaults.
            meld_hooks: Selected Meld events, or ordinary configuration/root defaults.

        Contract:
            Normal roots own shallow container copies, even when empty. Lessers
            borrow root baselines so later shared edits remain visible. Callback
            objects are borrowed; frozen configuration containers are never mutated.
            Resets local lifecycle overlays. The caller initializes/rebinds Meld
            references afterward and owns quiescence during graduation.

        Returns:
            None.

        Raises:
            RuntimeError: A lesser has no live root from which to inherit hooks.
        """
        if self._conduit_state is ConduitState.normal:
            if conduit_hooks is None:
                conduit_hooks = self._configuration.get_conduit_hooks(self._spellbook._id)
            if meld_hooks is None:
                meld_hooks = self._configuration.get_meld_hooks(self._spellbook._id)
            self._conduit_hooks = {name: list(callbacks) for name, callbacks in conduit_hooks.items()}
            self._meld_hooks = {name: list(callbacks) for name, callbacks in meld_hooks.items()}
        else:
            root = self._aetheric_frame._conduits.get(self._root_conduit_id)
            if root is None:
                raise RuntimeError("Root conduit is unavailable for hook inheritance.")
            self._conduit_hooks = root._conduit_hooks if conduit_hooks is None else conduit_hooks
            self._meld_hooks = root._meld_hooks if meld_hooks is None else meld_hooks
        # Local event overlays are owned by this conduit only.
        self._local_conduit_hooks: Optional[dict[str, list[Any]]] = None

    @property
    def hooks_modified(self) -> bool:
        """
        Report local lifecycle overlays or temporary Meld hooks on this conduit.

        Contract:
            Diagnostic read under existing mutation locks. Root-shared changes
            update the baseline and do not themselves count as local divergence.
            Pool paths inspect existing local state and the Meld bool directly.

        Returns:
            bool: Whether lease return has local hook state to restore.

        Raises:
            RuntimeError: This conduit or its Meld has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return bool(self._local_conduit_hooks) or self._meld.hooks_modified

    def register_conduit_hooks(
            self,
            hooks: dict[str, Any],
            *,
            create_local_hooks: bool = True,
            overwrite: bool = False,
    ) -> None:
        """
        Public API

        Register hook callables for this Conduit.

        The default is local additive registration. Explicit shared mode updates
        a normal root's live baseline so inheriting scopes see the changes without
        a hierarchy walk. Configuration and other normal roots are unaffected.

        Contract:
            - Empty additive input is a no-op. Empty replacement selects both families.
            - SPLITS the supplied mapping into conduit-lane and meld-lane updates and
              applies each to its own registry, so one call can touch two subsystems.
            - Additive registration - it does not clear hooks registered earlier.
              overwrite=True replaces the supplied families instead.
            - Validates the whole batch before changing either family. Local
              lifecycle lists retain their existing event-shadow/fallback rules;
              local Meld updates copy the effective map. Shared mode selects the
              root baseline for the caller, dropping its selected local overrides.
            - Writers use existing locks and replace event lists. Readers retain
              current per-event semantics, not a whole-operation callback snapshot.

        Args:
            hooks: Mapping of hook name -> callable or iterable of callables.
            create_local_hooks: True isolates changes on this conduit. False is
                normal-root-only and publishes into its stable lineage maps.
            overwrite: True replaces each supplied family; omitted families stay
                unchanged. An empty replacement clears local lifecycle overlays
                (revealing inherited hooks) and installs an empty local Meld map;
                shared empty replacement clears both root baselines.

        Raises:
            RuntimeError: Cleaned conduit or a shared update attempted through a lesser.
            ValueError / TypeError: If hook names or values are invalid.

        Returns:
            None.
        """
        self.check_cleaned()
        if not hooks and not overwrite:
            return
        if not isinstance(hooks, dict):
            raise TypeError("Conduit hooks must be a dictionary of event names to callbacks.")
        if not create_local_hooks and self._conduit_state is not ConduitState.normal:
            raise RuntimeError("Shared hooks must be changed through the normal root conduit.")

        # Normalize into owned lists before publication, so a late invalid Meld
        # entry cannot leave a lifecycle update partially installed.
        normalized: dict[str, list[Any]] = {}
        self._merge_conduit_hooks(normalized, hooks)
        conduit_hook_updates: dict[str, Any] = {}
        meld_hook_updates: dict[str, Any] = {}
        for name, value in normalized.items():
            if name in self._configuration._MELD_HOOK_NAMES:
                meld_hook_updates[name] = value
            else:
                conduit_hook_updates[name] = value

        with self._lock:
            self.check_cleaned()
            if conduit_hook_updates or not normalized:
                if create_local_hooks:
                    if overwrite or self._local_conduit_hooks is None:
                        self._local_conduit_hooks = {}
                    target = self._local_conduit_hooks
                else:
                    target = self._conduit_hooks
                    if overwrite:
                        target.clear()
                    self._local_conduit_hooks = None
                for name, callbacks in conduit_hook_updates.items():
                    if callbacks:
                        target[name] = target.get(name, []) + callbacks
            if meld_hook_updates or not normalized:
                self._meld.register_meld_hooks(
                    meld_hook_updates,
                    create_local_hooks=create_local_hooks,
                    overwrite=overwrite,
                )

    def set_conduit_hooks(
            self,
            hooks: dict[str, Any],
            *,
            create_local_hooks: bool = True,
            overwrite: bool = True,
    ) -> None:
        """
        Replace supplied runtime hook families, with local state as the default.

        Args:
            hooks: Lifecycle/Meld events and callable or list/tuple values.
                Empty input replaces both families; it clears local lifecycle
                overlays and mutes local Meld callbacks, or clears shared roots.
            create_local_hooks: True changes this scope only. False publishes a
                normal root baseline update to inheriting scopes.
            overwrite: True replaces the selected family maps. False explicitly
                selects additive registration through the same implementation.

        Contract:
            Delegates complete validation, root authority and mutation locking to
            register_conduit_hooks. Callback objects are not cloned or invoked.

        Returns:
            None.

        Raises:
            RuntimeError: Cleaned scope or shared changes requested from a lesser.
            ValueError: Unknown hook event.
            TypeError: Invalid callback payload.
        """
        self.register_conduit_hooks(
            hooks, create_local_hooks=create_local_hooks, overwrite=overwrite,
        )

    def _validate_conduit_hooks_payload(
            self,
            hooks: Optional[Dict[str, Any]],
    ) -> None:
        """
        Internal

        Validate a hooks mapping without mutating any hook registry.

        Purpose:
            Give mutation-bearing flows a validate-before-mutate seam
            (BUG-071, 2026-07-17 audit: `upgrade_to_normal` registered hooks
            LAST, so an invalid payload raised after the upgrade had already
            committed irreversibly). Rejecting a bad payload here, before the
            first mutation, keeps a reported failure equal to zero state
            change.

        Contract:
            - Accepts None/empty as valid (registration would no-op).
            - Applies exactly the `_merge_conduit_hooks` rules by merging into
              a throwaway map: hook names must be in
              `Configuration._ALLOWED_HOOKS`; values must be a callable or a
              list/tuple of callables. Identical error surface by
              construction, zero duplicated validation logic.
            - Never touches `_local_conduit_hooks`, meld hooks, or any other
              owned state.

        Args:
            hooks:
                Candidate mapping of hook name -> callable or iterable of
                callables, or None.

        Raises:
            ValueError: On an unknown hook name.
            TypeError: On a non-callable hook value shape.
        """
        if not hooks:
            return
        scratch: Dict[str, Any] = {}
        self._merge_conduit_hooks(scratch, hooks)

    def _add_root_conduit(self) -> None:
        """
        Internal

        Add this normal conduit into the current frame's root-conduit state.

        Raises:
            ValueError: If the conduit id or name already exists in the frame.
        """
        self._aetheric_frame.register_root_conduit(self)

    def _remove_root_conduit(self) -> None:
        """
        Internal

        Remove this normal conduit from the current frame's root-conduit state.

        Raises:
            ValueError: If the conduit is not present in the frame state.
        """
        self._aetheric_frame.unregister_root_conduit(self)


    #endregion Conduit Configuration
    #region Conduit Management
    def _ensure_local_conduit_hooks(self) -> None:
        """
        Internal

        Ensure the conduit has a local hook map for conduit-only overlays.

        Contract:
            - Local hooks are stored separately from shared lineage hooks.
            - Shared hook references remain intact.
        """
        if self._local_conduit_hooks is None:
            self._local_conduit_hooks = {}

    def _merge_conduit_hooks(self, hook_map: dict[str, list[Any]], hooks: dict[str, Any]) -> None:
        """
        Internal

        Merge hook values into the provided hook map.

        Contract:
            - Hook names must be in Configuration._ALLOWED_HOOKS.
            - Hook values must be a callable or a list/tuple of callables.
        """
        for name, value in hooks.items():
            if name not in self._configuration._ALLOWED_HOOKS:
                raise ValueError(f"Unknown hook name: {name!r}")
            if callable(value):
                hook_map.setdefault(name, []).append(value)
                continue
            if not isinstance(value, (list, tuple)):
                raise TypeError(
                    f"Value for hook '{name}' must be a callable or a list/tuple of callables."
                )
            for fn in value:
                if not callable(fn):
                    raise TypeError(
                        f"All entries for hook '{name}' must be callable."
                    )
            hook_map.setdefault(name, []).extend(value)

    def _collect_conduit_hook_chain(self, hook_name: str) -> list[Callable[..., Any]]:
        """
        Internal

        Collect the effective hook sequence for a hook name.

        Contract:
            - Local conduit hooks override shared conduit hooks for the same
              hook name.
            - Returned list is detached from internal maps only when needed.
        """
        if self._local_conduit_hooks is not None:
            local_hooks = self._local_conduit_hooks.get(hook_name)
            if local_hooks:
                return list(local_hooks)

        if self._conduit_hooks is not None:
            shared_hooks = self._conduit_hooks.get(hook_name)
            if shared_hooks:
                return list(shared_hooks)

        return []

    def _create_gate_for_current_root(self, conduit_id: str) -> CreationGate:
        """
        Internal

        Create and register a gate under this conduit's current root id.

        Purpose:
            Centralize conduit gate creation so root-lineage indexing is
            always applied consistently.

        Args:
            conduit_id (str):
                Conduit id used as the gate registry key.

        Returns:
            CreationGate:
                Newly created gate registered on the active controller.

        Raises:
            RuntimeError:
                Propagated if the controller has been cleaned.
            ValueError:
                Propagated for invalid or duplicate conduit/root keys.
        """
        return self._creation_gate_controller.create_conduit_gate(
            conduit_id,
            root_conduit_id=self._root_conduit_id,
        )

    def _register_existing_gate_for_current_root(
            self,
            conduit_id: str,
            gate: CreationGate,
    ) -> None:
        """
        Internal

        Register an existing gate under this conduit's current root id.

        Purpose:
            Attach caller-provided gate instances into controller lineage
            indices using current conduit root metadata.

        Args:
            conduit_id (str):
                Conduit id used as the gate registry key.
            gate (CreationGate):
                Existing gate instance to register.

        Returns:
            None.

        Raises:
            RuntimeError:
                Propagated if the controller has been cleaned.
            ValueError:
                Propagated for invalid or duplicate conduit/root keys.
        """
        self._creation_gate_controller.register_conduit_gate(
            conduit_id,
            gate,
            root_conduit_id=self._root_conduit_id,
        )

    def _set_creation_gate_controller_for_lineage(self) -> None:
        """
        Internal

        Rebind this conduit lineage into the frame-owned CreationGateController.

        Purpose:
            Ensure every conduit in the lineage is registered in the same
            DevOps-owned controller under the current root conduit id.

        Contract:
            - Requires a live conduit instance (`check_cleaned()` enforced).
            - Requires a live ConduitWard lineage on this conduit.
            - Uses `self._creation_gate_controller` as the single authority.
            - Re-registers each conduit's current gate under the current root id.
            - Creates a gate when a conduit has no existing gate.
            - Uses the ConduitWard lineage map to find descendants.
            - Uses strict controller calls (no swallowed errors or legacy paths).

        Threading:
            - Reads descendant snapshots under ConduitWard lock before
              recursive rebinding.

        Returns:
            None.
        """
        creation_gate_controller = self._creation_gate_controller
        if self._creation_gate is None:
            existing = creation_gate_controller.get_conduit_gate(self._id)
            if existing is None:
                self._creation_gate = self._create_gate_for_current_root(self._id)
            else:
                self._creation_gate = existing
        else:
            creation_gate_controller.unregister_conduit_gate(self._id)
            self._register_existing_gate_for_current_root(self._id, self._creation_gate)

        ward = self._conduit_ward
        with ward._lock:
            lesser_conduits = list(ward._lesser_conduits.values())
        for lesser_conduit in lesser_conduits:
            lesser_conduit._creation_gate_controller = creation_gate_controller
            lesser_conduit._root_conduit_id = self._root_conduit_id
            lesser_conduit._meld._resolution_conduit_id = self._root_conduit_id
            # Propagate the lineage-root store down with the root id: self is in
            # this lineage, so its meld already points at the lineage root's
            # store; the lesser's meld shares that same root store.
            lesser_conduit._meld._root_creations = self._meld._root_creations
            # Propagate the one lineage cluster facade down (the conduit owns it,
            # the meld only references it). Re-point the borrowed reference on
            # both the lesser conduit and its meld; never cleaned here.
            lesser_conduit._cluster_creations = self._cluster_creations
            lesser_conduit._meld._cluster_creations = self._cluster_creations
            lesser_conduit._set_creation_gate_controller_for_lineage()

    def upgrade_to_normal(
            self,
            name: str,
            *,
            configuration: Optional[SpellbookConfiguration] = None,
            hooks: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        Public API

        Promote this childless lesser into an independent normal root in place.

        Purpose:
            Keep this runtime's identity and retained creations while giving it
            a fresh, empty Spellbook for its own bindings and links. Spellbook's
            private existing-conduit conjure route owns configuration, phases,
            attachment and normal activation; this method prepares its target.

        Contract:
            - Requires a live, attached, childless lesser in a dynamic frame.
            - The new root has no parent or inherited definitions/contracts.
              Old spell IDs are no longer resolvable; retained objects remain
              in their existing stores for eventual disposal.
            - A retained object may hold references to instances the former
              lineage owns (a `unique` instance of a former root's spell, a
              lineage instance): those are disposed by their own owner, on that
              owner's schedule, not with this conduit, so a retained holder can
              outlive what it references. Melder does not serve a retained
              holder again (its spell ID no longer resolves) and never revokes
              references application code keeps.
            - Uses ordinary Spellbook configuration selection: omitted local
              configuration means fresh defaults; frame-wide sharing adopts its
              canonical configuration and refuses a conflicting supplied object.
            - Bind callbacks start empty unless the selected configuration seeds
              them. Conduit/Meld hooks likewise start from that configuration.
              Changes to the new Book's Bind registry never change the old Book.
            - Validates hooks before mutation. Configuration/setup failures before
              Book attachment restore the lesser and retire only newly owned state.
              After attachment, publication failures leave a normal root whose
              cleanup belongs to the caller, as with ordinary conjure.
            - Reserves the requested name during preparation, retaining any existing
              lesser entry until root registration atomically replaces its alias.
              Same-name promotion is legal. Failure releases the temporary claim.

        Args:
            name: Name for the new root and ConduitCloud registration.
            configuration: Prepared same-frame configuration, or None for ordinary
                default/shared selection. A local configuration already owned by
                the former Book cannot be reused; supply a new one instead.
            hooks: Optional local runtime additions, installed after normal conjure
                activation. Values are callables or lists/tuples of callables.

        Raises:
            RuntimeError: Invalid lifecycle/posture, children, detached target,
                configuration conflict, gate drain timeout or conjure failure.
                Also when it is called from inside a meld of this conduit, by a
                constructor, a factory or a hook: it would wait for that meld, so
                it's refused at once, with nothing changed (0.2.8357, #473).
            ValueError: Duplicate name, invalid configuration, or unknown hook.
            TypeError: Invalid name, configuration type or hook payload.

        Returns:
            None. The same Conduit becomes the new Book's sole normal root.

        Threading / Lifecycle:
            Drains this conduit before taking structural locks. Parent ward is
            locked before the target conduit/ward for detachment. Admission is
            restored before activation callbacks; an initially parked gate stays
            parked. Callers must quiesce concurrent scope acquisition, managed
            SpellSpaces on other threads, and lineage mutation/teardown during
            graduation. No locking or checks are added to ordinary meld calls.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            parent, root = self._validate_normal_upgrade(name)
            # BUG-071: reject the complete hook payload before changing status.
            self._validate_conduit_hooks_payload(hooks)
            if configuration is not None:
                if not isinstance(configuration, SpellbookConfiguration):
                    raise TypeError("configuration must be a SpellbookConfiguration or None.")
                configuration.check_cleaned()
                if (
                        configuration is self._configuration
                        and not self._spellbook._is_frame_owned_shared_configuration(configuration)
                ):
                    raise ValueError(
                        "The former Spellbook owns this local configuration. Supply a new "
                        "configuration or omit it for defaults; only frame-owned policy is shared."
                    )

        # The concrete constructor is needed here; importing locally avoids the
        # Spellbook -> Conduit module cycle while keeping conjure owned by Book.
        from melder.aether.spellbook.spellbook import Spellbook

        gate = self._creation_gate
        # Before anything is reserved or closed: from inside its own meld, it would wait for itself (GitHub #473).
        CreationGate.refuse_calling_thread_inside((gate,))
        gate_was_enabled = gate.enabled
        new_book: Optional[Spellbook] = None
        prepared = False
        # Retain only the state needed to unwind a failed, pre-attachment promotion.
        previous_name = self._name
        previous_policy = self._conduit_ward._policy
        cloud = self._aetheric_frame._conduit_cloud
        cloud._reserve_conduit_name(self, name)
        try:
            gate.close_and_drain()
            with parent._conduit_ward._lock:
                with self._lock:
                    self.check_cleaned()
                    self._validate_normal_upgrade(name)
                    new_book = Spellbook(
                        aetheric_frame=self._aetheric_frame_name,
                        configuration=configuration,
                    )
                    new_book.get_configuration().validate()
                    # Retain Creations; its owner/scope already use this conduit ID.
                    # New root resources replace borrowed ones without cleaning them.
                    self._conduit_pool = ConduitPool(root_conduit=self, baseline_idle=20, max_idle=256)
                    self._cluster_creations = ClusterCreations()
                    prepared = True
                    self._conduit_state = ConduitState.normal
                    self._root_conduit_id = self._id
                    self._conduit_ward._convert_to_normal_conduit()
                    self._set_creation_gate_controller_for_lineage()

            # Do not copy old root verdicts: the independent empty Book runs its
            # own normal phases under this preserved conduit ID before attachment.
            new_book._conjure_existing_conduit(
                self, dynamic=True, name=name, restore_gate_enabled=gate_was_enabled,
            )
            if hooks:
                self.register_conduit_hooks(hooks)
        finally:
            try:
                if new_book is not None and self._spellbook is not new_book:
                    # Conjure has not attached the new owner. Restore the original
                    # lesser before retiring the failed Book and its local resources.
                    try:
                        if prepared:
                            self._restore_lesser_after_failed_upgrade(
                                parent, root, previous_name, previous_policy,
                            )
                        new_book._spell_system_states.drop_conduit_resolution_state(self._id)
                    finally:
                        new_book.cleanup()
            finally:
                try:
                    cloud._release_conduit_name(self, name)
                finally:
                    if gate_was_enabled and not gate.is_closed():
                        gate.open()

    def _validate_normal_upgrade(self, name: str) -> tuple[Conduit, Conduit]:
        """
        Validate promotion admission without mutating the lesser or its owners.

        Args:
            name: Requested nonempty normal-root name.

        Contract:
            Called before draining and rechecked under the structural locks.
            Rejects pooled/detached shells, descendants and other scopes' names.
            The same live identity may keep its own name during promotion.
            The public upgrade entry point owns cleaned-state admission.

        Returns:
            tuple[Conduit, Conduit]: Former direct parent and lineage root.

        Raises:
            RuntimeError: Non-dynamic, non-lesser, closed or invalid lineage.
            TypeError: Name is not a string.
            ValueError: Name is empty or belongs to another root/lesser in this frame.
        """
        if not self.__dynamic_environment__:
            raise RuntimeError("Dynamic environment is not enabled. Cannot upgrade to normal conduit.")
        if self._conduit_state is not ConduitState.lesser:
            raise RuntimeError("Only lesser conduits can be upgraded.")
        if not isinstance(name, str):
            raise TypeError("The upgraded conduit's name must be a string.")
        if not name:
            raise ValueError("The upgraded conduit requires a nonempty root name.")
        if self._creation_gate.is_closed():
            raise RuntimeError("A terminally closed conduit cannot be upgraded.")
        parent = self._conduit_ward._parent_conduit
        root = self._conduit_ward._root_conduit
        if parent is None or root is None:
            raise RuntimeError("Only an attached lesser conduit can be upgraded; acquire it from its root first.")
        if self._conduit_ward._lesser_conduits:
            raise RuntimeError("Cannot upgrade a lesser with children. Clean up its lesser conduits first.")
        self._aetheric_frame._conduit_cloud._assert_name_available(name, self._id)
        return parent, root

    def _restore_lesser_after_failed_upgrade(
            self,
            parent: Conduit,
            root: Conduit,
            name: Optional[str],
            policy: Policies,
    ) -> None:
        """
        Undo target preparation when conjure failed before replacing its Book.

        Args:
            parent: Original direct parent, quiesced for this transition.
            root: Original lineage owner of the borrowed pool/cluster facade.
            name: Original lesser name.
            policy: Original ward policy.

        Contract:
            Retires newly allocated root resources and ward identity, restores
            both lineage directions and gate membership, and keeps Creations and
            the borrowed Book alive. Called only while the creation gate is parked.
            Parent ward locks precede target locks, matching detachment ordering.

        Returns:
            None. Any teardown failure propagates instead of claiming a full undo.
        """
        with parent._conduit_ward._lock:
            with self._lock:
                self._conduit_pool.cleanup()
                self._cluster_creations.cleanup()
                self._conduit_pool = root._conduit_pool
                self._cluster_creations = root._cluster_creations
                self._conduit_state = ConduitState.lesser
                self._root_conduit_id = root._id
                self._name = name
                with self._conduit_ward._lock:
                    if self._conduit_ward._devops_identity is not None:
                        self._conduit_ward._devops_identity.cleanup()
                        self._conduit_ward._devops_identity = None
                    self._conduit_ward._conduit_type = ConduitState.lesser
                    self._conduit_ward._parent_conduit = parent
                    self._conduit_ward._root_conduit = root
                    self._conduit_ward._policy = policy
                    parent._conduit_ward._lesser_conduits[self._id] = self
                self._set_creation_gate_controller_for_lineage()




    @property
    def policy(self) -> Policies:
        """
        Public API

        Return the linking policy currently in force on this Conduit's ward.

        Purpose:
            The counterpart read for `set_new_policy`. Without it the policy is
            a WRITE-ONLY setting: a caller could change how linking behaves and
            then had no public way to ask what the behaviour now is. Melder
            does not conflate "I set it" with "it is in force" anywhere else,
            and the ward is no exception - `set_new_policy` can refuse (lesser
            conduit, existing contracts, automatic frame), so the value a
            caller last passed is not evidence of the value that is live.

        Contract:
            - Reports the LIVE ward policy, not a remembered argument. After a
              `set_new_policy` that raised, this still reads the policy that
              survived the refusal.
            - Available in every mode. Unlike `set_new_policy`, reading is not
              gated on a dynamic frame - an automatic conduit can be asked what
              it enforces even though it can never be told to enforce something
              else.
            - Available on lesser conduits, which also cannot be written to.
            - Returns the `Policies` MEMBER, not its name. `Policies` is a
              StrEnum: `.value` equals `.name`, and the member compares equal
              to that string.
            - The returned member may be passed straight back into
              `set_new_policy`, which accepts a member or its string name.

        Threading:
            Unsynchronized read of a single attribute. A caller racing
            `set_new_policy` observes either the old or the new member and
            never a partial state, but the answer is a snapshot - do not cache
            it across an operation that may re-policy the conduit.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. The ward is owned by this conduit and
            is torn down with it.

        Returns:
            Policies: The linking policy the ward is currently enforcing.

        Raises:
            RuntimeError: If the Conduit has been cleaned.
        """
        self.check_cleaned()
        return self._conduit_ward._policy

    def set_new_policy(self, policy: Union[str, Policies]) -> None:
        """
        Public API

        Sets a new policy for this Conduit. This is only allowed in dynamic mode.

        Contract:
            - DYNAMIC MODE ONLY. On an automatic frame this raises `RuntimeError`
              rather than silently ignoring the request, and the refusal is logged.
            - Applies the policy through the conduit ward under the conduit lock, so
              the swap is atomic with respect to other conduit operations.
            - NOT A CONFIRMATION. A successful return means the ward accepted
              the swap; read `policy` when you need the value that is live.
            - A recording world records the conduit again, so a load gives it this
              policy (GitHub #575; until then only its next link, sever or transfer
              did).

        Args:
            policy (Union[str, Policies]): The new policy to set, governing
                linking behavior. Accepts a `Policies` member or its lowercase
                string name, so the member returned by `policy` round-trips
                back through this call unchanged.

        Raises:
            RuntimeError: If dynamic environment is not enabled.
            RuntimeError: If leaving `block_all` while links stand and a borrower can't be given what they are now
                owed, after the policy stands (#569).
            RuntimeError: If `policy` is `block_all` and the conduit has a link or is in a cluster. Sever and
                leave first: nothing is cut unasked. `whitelist_all` can be set while links exist.
            ValueError: If `policy` is a string that names no `Policies` member.

        Returns:
            None.
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            self._logger.error("set_new_policy in non-dynamic env", "set_new_policy")
            raise RuntimeError("Dynamic environment is not enabled. Cannot set new policy.")
        with self._lock:
            self._conduit_ward._set_new_policy(policy)
            # Recorded for a load (GitHub #575), under this lock so that the last change is what stands.
            self._emit_conduit_twin()

        self._publish_conduit_record_to_nexus()

    def create_lesser_conduit(
            self,
            logger: Optional[Any] = None,
            *,
            name: Optional[str] = None,
    ) -> Conduit:
        """
        Public API

        Creates a **lesser Conduit** (child node) attached to this Conduit.

        The lesser conduit inherits the parent's Spellbook, Configuration, and
        injected frame-owned services, but is restricted in its ability to
        establish external links or register new spells. It owns a
        conduit-local CreationGate created by the lineage CreationGateController.
        Named acquisition publishes current Nexus metadata on both fresh and
        pooled paths before post-created callbacks. Anonymous fresh allocation
        keeps its existing publication; anonymous pooled cycles remain local
        without refreshing Nexus or dev-ops identity metadata.

        If this (parent) Conduit has lifecycle hooks attached via the Configuration
        for its Spellbook, the following hooks will be fired in order:

            1. "on_conduit_pre_created"
                   Fired *before* the lesser Conduit is constructed.

                   Signature:
                       hook(parent_conduit)

            2. "on_conduit_activated"
                   Fired immediately after the lesser Conduit instance has been
                   constructed (its __init__ has run).

                   Signature:
                       hook(new_conduit)

            3. "on_conduit_post_created"
                   Fired after the lesser Conduit has been constructed and
                   linked into this parent's ConduitWard.

                   Signature:
                       hook(parent_conduit, new_conduit)

        Concurrency:
            The parent lock is held only for the cleaned re-check and the
            ward link plus named-only publication (a narrow window inside
            `_link_new_lesser_under_lock`).
            Pool acquisition, fresh construction, pooled-shell reactivation,
            hook firing, and anonymous Nexus publishing run outside the parent lock,
            so concurrent lesser creation from many threads does not
            serialize on this parent. Hook implementations must be
            thread-safe under concurrent lesser creation.

        Contract:
            - The ROOT is resolved before anything is built: a normal conduit is
              its own root; a lesser borrows the original root's Book and pool
              while preserving this caller as its immediate parent.
            - Lesser conduits are a LINEAGE attachment, not a peer link; this is why
              `link()` explicitly refuses a lesser target.
            - A supplied name is an exact, nonempty, frame-wide unique string in
              either mode. Fresh and pooled scopes receive it before activation;
              Cloud publishes it with parent attachment, before post-created.
            - Names are creation-only. Cleanup unregisters and clears a name before
              pool return; unnamed scopes perform no directory mutation.
            - Discovery returns a borrowed reference and does not extend lifetime.

        Returns:
            Conduit: The newly created lesser Conduit instance.

        Raises:
            RuntimeError: If this conduit is a lesser that has ended and is back in its pool, or if the parent or
                named child is cleaned during acquisition.
            ValueError: Name is empty or already owned/reserved in this frame.
            TypeError: A supplied name is not a string.

        Args:
            logger:
                Optional logger; its existing positional calling convention is retained.
            name:
                Optional exact name for this use of the child scope.
        """
        self.check_cleaned()
        if name is not None:
            if self._conduit_state is ConduitState.pooled_lesser:
                raise RuntimeError("Named lesser creation requires an active parent, not a pooled conduit.")
            self._aetheric_frame._conduit_cloud._assert_name_available(name)

        root_conduit: Optional["Conduit"]
        if self._conduit_state == ConduitState.normal:
            root_conduit = self
        else:
            if self._conduit_state is ConduitState.pooled_lesser:
                # Its pool would hand it out to itself (0.2.8363, GitHub #480).
                raise RuntimeError(
                    "Cannot open a child conduit here: this conduit has ended and is back in its pool. "
                    "Open the child from the root, or from a conduit that is still open."
                )
            if self._conduit_ward is None:
                raise RuntimeError("Root conduit is not set for this lineage.")
            root_conduit = self._conduit_ward.root_conduit
        if root_conduit is None:
            raise RuntimeError("Root conduit is not set for this lineage.")
        if root_conduit._conduit_state != ConduitState.normal:
            raise RuntimeError("Root conduit must be a normal conduit.")
        root_conduit_id = root_conduit._id
        if self._conduit_hooks or self._local_conduit_hooks:
            # 1) Pre-create hook on the parent, if any.
            self._fire_conduit_hooks(
                "on_conduit_pre_created",
                self,  # parent_conduit
            )
            # 2) Construct the lesser conduit (activation point).
            new_conduit = root_conduit._conduit_pool.create_object()
            reused_from_pool = new_conduit is not None
            if new_conduit is None:
                new_conduit = Conduit(
                    spellbook=self._spellbook,
                    configuration=self._configuration,
                    conduit_state=ConduitState.lesser,
                    aetheric_frame_name=self._aetheric_frame_name,
                    aetheric_frame=self._aetheric_frame,
                    policy=Policies.default,
                    dynamic=self.__dynamic_environment__,
                    logger=logger,
                    root_conduit_id=root_conduit_id,
                    creation_gate_controller=self._creation_gate_controller,
                    conduit_hooks=root_conduit._conduit_hooks,
                    meld_hooks=root_conduit._meld_hooks,
                )
            if reused_from_pool:
                # Only pooled shells need the pooled_lesser -> lesser
                # transition; freshly constructed conduits already
                # initialized both state fields as lesser.
                new_conduit._conduit_state = ConduitState.lesser
                new_conduit._conduit_ward._conduit_type = ConduitState.lesser
            new_conduit._nexus_publish_enabled = self._nexus_publish_enabled

            if name is not None:
                new_conduit._name = name

            # Fire activation hook with the new conduit instance.
            self._fire_conduit_hooks(
                "on_conduit_activated",
                new_conduit,  # new lesser conduit
            )

            # 3) Link the lesser conduit into the parent's ConduitWard
            #    inside the narrow parent-lock window.
            self._link_new_lesser_under_lock(new_conduit, name=name)

            # Fire post-create hook with both parent and child.
            self._fire_conduit_hooks(
                "on_conduit_post_created",
                self,         # parent_conduit
                new_conduit,  # child_conduit
            )
            if not reused_from_pool and name is None:
                new_conduit._publish_conduit_record_to_nexus()
        else:
            new_conduit = root_conduit._conduit_pool.create_object()
            reused_from_pool = new_conduit is not None
            if new_conduit is None:
                new_conduit = Conduit(
                    spellbook=self._spellbook,
                    configuration=self._configuration,
                    conduit_state=ConduitState.lesser,
                    aetheric_frame_name=self._aetheric_frame_name,
                    aetheric_frame=self._aetheric_frame,
                    policy=Policies.default,
                    dynamic=self.__dynamic_environment__,
                    logger=logger,
                    root_conduit_id=root_conduit_id,
                    creation_gate_controller=self._creation_gate_controller,
                    conduit_hooks=root_conduit._conduit_hooks,
                    meld_hooks=root_conduit._meld_hooks,
                )
            if reused_from_pool:
                # Only pooled shells need the pooled_lesser -> lesser
                # transition; freshly constructed conduits already
                # initialized both state fields as lesser.
                new_conduit._conduit_state = ConduitState.lesser
                new_conduit._conduit_ward._conduit_type = ConduitState.lesser
            new_conduit._nexus_publish_enabled = self._nexus_publish_enabled
            if name is not None:
                new_conduit._name = name
            self._link_new_lesser_under_lock(new_conduit, name=name)
            if not reused_from_pool and name is None:
                new_conduit._publish_conduit_record_to_nexus()

        return new_conduit

    def enter_lesser_conduit(
            self,
            logger: Optional[Any] = None,
            *,
            name: Optional[str] = None,
    ) -> Conduit:
        """
        Public API

        Create a lesser conduit for use as a `with` block scope.

        Usage:
            with conduit.enter_lesser_conduit() as lesser:
                service = lesser.meld(spell_id=service_id)
            # the block exit ran lesser.cleanup(): its objects are disposed and
            # the shell is back in the root's pool

        Contract:
            - Returns exactly what `create_lesser_conduit(logger, name=name)` returns:
              a live lesser attached to this conduit, named when `name` is given.
            - `with` calls `cleanup()` at block exit, even when the block raised: the
              lesser disposes its descendants, SpellSpaces and own creations and
              returns to its pool. Disposal failures are raised after the return as
              one ExceptionGroup, carrying the block's exception as `__context__`
              when the block raised too.
            - Plain: nothing is pushed on a per-thread stack and no implicit current
              scope is tracked, so the call costs what `create_lesser_conduit` costs
              and blocks nest freely.
            - Called without `with`, the caller calls `cleanup()` itself, exactly as
              for `create_lesser_conduit`.

        Args:
            logger:
                Optional logger, passed to `create_lesser_conduit` unchanged.
            name:
                Optional exact name for this use of the child scope.

        Returns:
            Conduit: The new lesser conduit, to use as the `with` target.

        Raises:
            RuntimeError: If this conduit is a lesser that has ended, or this conduit or the named child is cleaned
                during acquisition.
            ValueError: Name is empty or already owned/reserved in this frame.
            TypeError: A supplied name is not a string.
        """
        return self.create_lesser_conduit(logger, name=name)

    def _link_new_lesser_under_lock(
            self, new_conduit: Conduit, *, name: Optional[str] = None,
    ) -> None:
        """
        Internal

        Link one just-acquired lesser conduit inside the narrow parent-lock
        window.

        Contract:
            - Holds the parent lock ONLY for the cleaned re-check, ward link and
              named-only publication. Pool acquisition, fresh construction, pooled-shell
              reactivation, hook firing, and anonymous Nexus publishing all run
              outside this lock. Named publication runs inside the existing
              named-only child lock, ordering it before cleanup and reuse.
              (Contention harness, melds-off mode: the
              previous whole-body hold cost 58-73% of thread-time in
              root-lock wait at threads=3/5 with negative throughput
              scaling; see profile_scope_cycle_contention.py.)
            - Create racing parent cleanup stays safe: cleanup holds this
              same lock, so the re-check either links before the teardown
              sweep observes the child or takes the unwind path below.
            - Unwind path: an unnamed shell uses its existing soft-cleanup path.
              A named orphan is permanently retired when its parent has already
              been cleaned/pooled, because the old owner's pool may be gone.
            - Named children additionally hold their own lock across attachment
              and directory publication. Cleanup cannot publish that shell idle
              between those steps. Failed named admission retires the shell through
              existing cleanup after the directory lock has been released.

        Args:
            new_conduit (Conduit): The unlinked lesser conduit to link.
            name: Requested creation name; None preserves ordinary unnamed linking.

        Raises:
            RuntimeError: Parent or named child was retired during acquisition.
            ValueError: A competing scope claimed the requested name.
        """
        with self._lock:
            if not self._cleaned:
                if name is not None:
                    if self._conduit_state is ConduitState.pooled_lesser:
                        new_conduit.permanent_cleanup()
                        raise RuntimeError("Named lesser creation requires an active parent, not a pooled conduit.")
                    with new_conduit._lock:
                        if new_conduit._cleaned or new_conduit._conduit_state is not ConduitState.lesser:
                            raise RuntimeError("Named lesser was retired (cleaned or pooled) during its creation hook.")
                        try:
                            self._conduit_ward._link_lesser_conduit(new_conduit)
                            self._aetheric_frame._conduit_cloud._register_named_conduit(new_conduit)
                            # Cloud's leaf lock is released before record callbacks.
                            # The child lock orders emission before any return/reuse.
                            new_conduit._emit_conduit_twin()
                            new_conduit._publish_conduit_record_to_nexus()
                            new_conduit._publish_frame_record_to_nexus()
                        except Exception:
                            # Admission failed after shell acquisition: retire only
                            # this candidate, preserving the registered name owner.
                            new_conduit.cleanup()
                            raise
                    return
                self._conduit_ward._link_lesser_conduit(new_conduit)
                return
        # Parent cleaned between shell acquisition and the link window:
        # recycle the orphan shell, then raise the standard cleaned error.
        if name is not None:
            new_conduit.permanent_cleanup()
        else:
            new_conduit.cleanup()
        raise RuntimeError("Conduit has been cleaned.")




    #endregion Conduit Management
    #region Spellbook Management API
    def _add_spells_to_aether(self) -> None:
        """
        Internal

        Adds this Conduit's local spell indexes (SpellIndex keys) into the shared
        Aether world's registry.

        Aether is responsible for mapping individual version IDs inside each
        SpellIndex to the owning conduit.

        Raises:
            RuntimeError: If Aether is not initialized.
        """
        self._spellbook._register_conduit_spells_in_aether(self._id)



    def get_conduit_by_spell_id(self, spell_id: str, aetheric_frame_name: str = "default") -> "Conduit":
        """
        Public API

        Retrieves the conduit that has registered a spell with the given spell_id.

        This method queries the Aether to find the original source conduit for a specific spell ID.

        Contract:
            - Searches ONE frame: this conduit's Spellbook frame by default ("default"
              means that frame), or the frame you name. An id bound only in another
              frame is not found unless you name that frame.
            - A miss RAISES; it never returns None. The `get_*` lookups raise ValueError on
              a miss and the `find_*` lookups return None (owner decision 2026-10-11; the
              convention of the Aether conduit and frame lookups). Until 0.2.8230 this
              docstring and the annotation promised None, which the method never returned.
            - Runs under the conduit lock.

        Args:
            spell_id (str): The unique identifier of the spell.
            aetheric_frame_name (str): The aetheric frame to check against. Defaults to "default".

        Returns:
            Conduit: The root conduit that owns the spell.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            ValueError: If no conduit in the frame claims the id - unknown or removed, bound in
                another frame, its owner cleaned, or its SpellIndex between owners while an
                ownership transfer runs - or the frame does not exist.
        """
        self.check_cleaned()
        with self._lock:
            return self._spellbook._get_conduit_by_spell_id(
                spell_id,
                aetheric_frame_name,
            )

    def check_spell_id(self, spell_id: str, aetheric_frame_name: str = "default") -> bool:
        """
        Public API

        Checks if a spell with the given spell_id exists within the global Aether registry.

        Contract:
            - An EXISTENCE PROBE across the Aether rather than a local check, so a True
              answer does not mean this conduit can reach or meld the spell - only
              that the id is known.
            - Runs under the conduit lock.

        Args:
            spell_id (str): The unique identifier of the spell to check (version SHA).
            aetheric_frame_name (str): The Aetheric Frame to search within. Defaults to "default".

        Returns:
            bool: True if the spell exists in the Aether, False otherwise.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._spellbook._check_spell_id_in_aether(
                spell_id,
                aetheric_frame_name,
            )


    def get_spell_by_spell_id(self, spell_id: str, aetheric_frame_name: str = "default") -> Optional[Spell]:
        """
        Public API

        Return the spell that owns `spell_id` - the spell_id `bind` or
        `bind_inactive` returned - from the Spellbook of the conduit that owns it.

        The method:
          1) Uses Aether to locate the conduit that owns the spell_id.
          2) Looks the spell_id up in that conduit's Spellbook
             (`Spellbook.find_spell_by_spell_id`): the spell bound under it, active or
             parked.
          3) Returns that Spell instance.

        Contract:
            - A lookup by spell_id returns the spell that owns the spell_id, never the
              spell its SpellIndex has active in its place; that is a lookup by the
              index's id (`get_spell_by_index_id`). A spell_id and a SpellIndex are
              separate things (owner ruling, 2026-10-17). Until 0.2.8253 this method was
              `get_spell_by_id`, and a parked spell_id answered with the spell its index
              had active.
            - Resolves via the spellbook's Aether-wide lookup, so the returned spell may
              belong to a different conduit; ownership and permission are separate
              questions from resolvability.
            - Unlike its siblings, this one does NOT hold the conduit lock across the
              lookup.

        Args:
            spell_id (str): The spell_id of the spell (SHA256), active or parked.
            aetheric_frame_name (str): The aetheric frame to check against. Defaults to "default".

        Returns:
            Optional[Spell]: The spell that owns `spell_id`, or None when the owner's
            Spellbook holds no spell under it (it moved or left between the frame lookup
            and the Book's).

        Raises:
            RuntimeError: If the Conduit is cleaned, or the owning conduit has no spellbook.
            ValueError: If no conduit in the frame claims the id - unknown or removed, bound in
                another frame, its owner cleaned, or its SpellIndex between owners while an
                ownership transfer runs - or the frame does not exist. A miss raises, as the
                `get_*` lookups do (owner decision 2026-10-11); until 0.2.8230 this docstring
                promised None.
        """
        self.check_cleaned()
        return self._spellbook._get_spell_by_id_via_aether(
            spell_id,
            aetheric_frame_name,
        )

    def get_spell_by_index_id(
            self,
            spell_index_id: str,
    ) -> Optional[Spell]:
        """
        Public API

        Retrieve a spell object by the stable id of its SpellIndex.

        Purpose:
            Expose the Spellbook-owned SpellIndex lookup path on the
            conduit facade so higher runtime surfaces can consume
            `spell_index_id` directly.

        Contract:
            - Resolves by SPELL INDEX id, so it addresses a whole SpellIndex
              rather than one version - the spell you get back is the index's
              current selection, not a fixed version.
            - Logs and handles an unavailable spellbook rather than dereferencing it,
              so a torn-down conduit fails loudly rather than with an AttributeError.

        Args:
            spell_index_id:
                Stable SpellIndex id (ULID) to resolve.

        Returns:
            Optional[Spell]:
                Matching spell object when found, otherwise None.

        Raises:
            RuntimeError:
                If the Conduit has been cleaned or the Spellbook is unavailable.
        """
        self.check_cleaned()
        spellbook = self._spellbook
        if spellbook is None:
            self._logger.error(
                "Spellbook is unavailable.",
                "get_spell_by_index_id",
                exc_info=True,
            )
            raise RuntimeError("Spellbook is unavailable.")
        return spellbook.get_spell_by_index_id(spell_index_id)


    def find_contracted_spell(self, spell_id: str) -> Optional[Spell]:
        """
        Internal

        Locate a contracted spell by its version spell_id across all peer
        conduits in this Spellbook.

        Args:
            spell_id (str): The unique version ID (SHA) of the spell to find.

        Contract:
            - Searches CONTRACTED spells across EVERY peer conduit's contract map in
              this spellbook, not just this conduit's own - it answers "is this spell
              reachable to me by contract", not "did I bind it".
            - Answers exactly the version the id names, active or parked, never another
              version of its index (GitHub #558); meld refuses a parked one.
            - Returns None when no contract exposes the id; that is a normal answer,
              not an error.

        Threading:
            Lock-free, like the other Conduit lookups. A link or sever started by a
            peer adds or removes that peer's id in the Book's `_contracted_spells`
            under the Book lock, holding the peer's conduit lock, not this one, so
            the peer ids are taken with one `list(...)` call - exact under
            concurrent writers on 3.14t, where walking the live keys raised
            "dictionary changed size during iteration" - and each peer is answered
            by `Spellbook._find_contracted_spell_by_id`, lock-free and keyed first.
            The copy is O(peers), the order of the walk itself. The Book lock is
            not taken: conjure holds it while phase workers and hooks run, and a
            hook calling this would deadlock. The conduit lock this used to take
            excluded none of those writers and made the parked-copy branch take a
            spell lock under it. A peer linked or severed during the call may be
            missed or still answered. (lock_residuals, 0.2.8232)

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. A teardown of this conduit racing the
            call is unsupported, as for every Conduit lookup.

        Raises:
            RuntimeError: If the conduit has been cleaned.

        Returns:
            Optional[Spell]: The contracted spell instance, or None if not found.
        """
        self.check_cleaned()
        spellbook = self._spellbook

        # Walk all peer conduit contract maps in this spellbook. No lock is held: the peer ids are copied in one
        # call, because a link or sever the peer starts writes them under the Book lock (lock_residuals, 0.2.8232).
        for conduit_id in list(spellbook._contracted_spells):
            # Delegate per-conduit search to Spellbook's helper
            spell = spellbook._find_contracted_spell_by_id(spell_id, conduit_id)
            if spell is not None:
                return spell

        return None



    def find_spell_id(self, spellframe: str, spell_name: str, binding_name: str) -> Optional[str]:
        """
        Public API

        Finds a spell's current version ID (SHA256 spell_id) using its logical identifiers.

        This now uses:
          1) Spellbook.find_spell_index(...) to locate the SpellIndex.
          2) Spellbook._find_spell(SpellIndex) to retrieve the Spell.
          3) Returns spell.spell_id (the version that SpellIndex selects now).

        Contract:
            - TRANSLATES THE UNDERLYING ERROR: the spellbook raises `RuntimeError` for
              a missing key and this method re-raises it as `ValueError`, chaining the
              original. Catch `ValueError` here, not `RuntimeError`.
            - The translation is deliberate - at the conduit boundary a missing spell
              is a caller-input problem, not a runtime fault.

        Args:
            spellframe (str): The logical namespace or grouping label.
            spell_name (str): The name of the spell class or function.
            binding_name (str): The secondary key to distinguish the spell.

        Returns:
            Optional[str]: The current SHA256 identifier of the spell.

        Raises:
            ValueError: If the spell is not found in the spellbook.
        """
        self.check_cleaned()
        # This will raise RuntimeError if the key is not found; we translate to ValueError
        try:
            spell_index = self._spellbook.find_spell_index(spellframe, spell_name, binding_name)
        except RuntimeError as e:
            self._logger.error(str(e), "find_spell_id")
            raise ValueError(f"Spell '{spell_name}' not found in the spellbook.") from e

        if spell_index is None:
            self._logger.error(f"Spell '{spell_name}' not found", "find_spell_id")
            raise ValueError(f"Spell '{spell_name}' not found in the spellbook.")

        spell = self._spellbook._find_spell(spell_index)
        if spell is None:
            self._logger.error(f"Spell '{spell_name}' not found for SpellIndex {spell_index}", "find_spell_id")
            raise ValueError(f"Spell '{spell_name}' not found in the spellbook.")

        return spell.spell_id


    def find_spell_key(self, spellframe: str, spell_name: str, binding_name: str) -> Optional[tuple]:
        """
        Public API

        Finds a spell's primary lookup key using its logical identifiers.

        The key is typically a tuple used for internal retrieval within the spellbook.

        Contract:
            - Treats a FALSY key as not-found and raises `ValueError`, so this never
              returns an empty key.
            - Like `find_spell_id`, it presents a missing spell as a caller-input
              error at the conduit boundary.

        Args:
            spellframe (str): The logical namespace or grouping label.
            spell_name (str): The name of the spell class or function.
            binding_name (str): The secondary key to distinguish the spell.

        Returns:
            Optional[tuple]: The spell's key (frame, name, binding_name) tuple.

        Raises:
            ValueError: If the spell is not found in the spellbook.
        """
        self.check_cleaned()
        spell_key = self._spellbook.find_spell_key(spellframe, spell_name, binding_name)
        if not spell_key:
            self._logger.error(f"Spell key for '{spell_name}' not found", "find_spell_key")
            raise ValueError(f"Spell '{spell_name}' not found in the spellbook.")
        return spell_key

    def _get_required_transaction_mediator(self) -> "TransactionMediator":
        """
        Internal

        Return the frame-owned live transaction mediator.

        Returns:
            TransactionMediator:
                Transaction mediator instance owned by the frame control plane.
        """
        return self._spellbook._get_required_transaction_mediator()

    def inspect_spell(
            self,
            spell: Any,
            aetheric_frame: str = "default",
    ) -> Optional[str]:
        """
        Public API

        Inspects any object to determine if it is a valid, registered spell in the Aether Registry.

        This method uses the Spellbook's internal reflection to identify the spell.

        Args:
            spell (Any): The class, function, or object instance to inspect.
            aetheric_frame (str): The Aetheric Frame to search within. Defaults to "default".

        Contract:
            - Delegates to the spellbook's frame-wide inspection, so it inherits
              that method's three-stage search and its habit of collapsing every
              failure into None.
            - A None result is therefore AMBIGUOUS between "not registered" and
              "lookup failed"; do not treat it as proof of absence.

        Threading:
            Takes no lock of its own. Until 0.2.8232 it held the conduit lock across
            the spellbook call, which reaches frame locks (`Aether._check_for_spell`),
            while frame teardown takes the frame lock and then each conduit's lock
            (`Conduit.permanent_cleanup`): the two could hang each other.
            (lock_residuals, 0.2.8232)

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. A teardown of this conduit racing the
            call is unsupported, as for every Conduit lookup.

        Raises:
            RuntimeError: If the conduit has been cleaned.

        Returns:
            Optional[str]: The SHA256 unique ID of the spell if found, otherwise None.
        """
        self.check_cleaned()
        return self._spellbook.inspect_spell(spell, aetheric_frame)

    def begin_transaction(
            self,
            transaction_type: Union[str, ChangeTransactionType],
            *,
            conduit_ids: Optional[Iterable[str]] = None,
            conduits: Optional[Iterable["Conduit"]] = None,
            scope_keys: Optional[Iterable[str]] = None,
            scope_hashes: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[Tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[Tuple[str, str, str]]] = None,
            metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Public API

        Begin a change-control transaction for this Conduit.

        Purpose:
            Admit a mutation request through the frame-owned transaction
            mediator and, for bind transactions, open the bind-family
            transaction window.
        Contract:
            - Only normal conduits may begin change-control transactions.
            - Admission is serialized by the mediator-owned change-control
              pipeline.
            - Bind transactions open the binding transaction window.
            - Link transactions must explicitly include the local conduit and peers.
            - Link and transfer transactions require dynamic mode.
        Args:
            transaction_type:
                A member, its exact name, or its historical lowercase value.
            conduit_ids:
                Optional list of conduits participating in non-link requests.
                Link transactions require explicit conduit objects.
            conduits:
                Optional list of conduit objects participating in the request.
                For link transactions, include the local conduit and peers.
            scope_keys:
                Optional normalized scope keys. These ARE the admission
                vocabulary: they become the request's scope claims, and the
                moded claim table acquires and arbitrates them.
            scope_hashes:
                Optional normalized scope hashes. ADVISORY IDENTITY ONLY - they
                carry NO claims and are NOT checked for conflicts. Their only
                reader is the retired `ChangeControlConflictManager`, which
                nothing calls. Supplying hashes declares no overlap and buys no
                isolation; use `scope_keys` to declare scope.
            binding_keys:
                Optional binding keys affected by the request.
            contract_keys:
                Optional contract keys affected by the request.
            metadata:
                Optional structured metadata for diagnostics.
        Returns:
            None.
        Raises:
            RuntimeError: If the Conduit is cleaned or not normal.
            RuntimeError: If change-control admission is denied.
            RuntimeError: If a link transaction omits required conduit objects.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.
        Threading:
            Uses the Spellbook lock for local state; orchestrator handles admission state.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("begin_transaction called when conduit is not normal", "begin_transaction")
            raise RuntimeError("Only normal conduits can start change transactions.")
        mediator = self._get_required_transaction_mediator()
        existing_request = mediator.get_active_request()

        request_type_value = ChangeTransactionType._comparison_token(transaction_type)

        dynamic_only = {
            "link",
            "transfer_ownership",
            "mutation",
            "cluster_link",
            "unlink",
        }
        if request_type_value in dynamic_only and not self.__dynamic_environment__:
            self._logger.error(
                "begin_transaction in non-dynamic env",
                "begin_transaction",
            )
            raise RuntimeError(
                "[CONDUIT] Change transactions require dynamic mode. "
                f"transaction_type='{request_type_value}'."
            )
        if self._transaction_blocked_for_current_posture(request_type_value):
            self._logger.error(
                "begin_transaction denied by current frame posture",
                "begin_transaction",
            )
            raise RuntimeError(
                "[CONDUIT] Change transaction is disabled for the current frame posture. "
                f"transaction_type='{request_type_value}'."
            )

        conduit_values: list[str] = []
        if conduits:
            for conduit in conduits:
                if not isinstance(conduit, Conduit):
                    self._logger.error(
                        "begin_transaction received non-conduit object",
                        "begin_transaction",
                    )
                    raise TypeError(
                        "conduits must contain Conduit-compatible objects."
                    )
                if conduit._id not in conduit_values:
                    conduit_values.append(conduit._id)

        if request_type_value == "link":
            if conduit_ids:
                for conduit_id in conduit_ids:
                    if conduit_id not in conduit_values:
                        conduit_values.append(conduit_id)
            link_metadata = dict(metadata) if metadata is not None else {}
            link_metadata.update({
                "origin_surface": "conduit.link",
                "conduit_ids": tuple(conduit_values),
                "scope_keys": tuple(scope_keys) if scope_keys is not None else tuple(),
                "scope_hashes": tuple(scope_hashes) if scope_hashes is not None else tuple(),
                "binding_keys": tuple(binding_keys) if binding_keys is not None else tuple(),
                "contract_keys": tuple(contract_keys) if contract_keys is not None else tuple(),
            })
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.LINK,
                metadata=link_metadata,
            )
            return
        if request_type_value == "unlink":
            if conduit_ids:
                for conduit_id in conduit_ids:
                    if conduit_id not in conduit_values:
                        conduit_values.append(conduit_id)
            unlink_metadata = dict(metadata) if metadata is not None else {}
            unlink_metadata.update({
                "origin_surface": "conduit.sever_link",
                "conduit_ids": tuple(conduit_values),
                "scope_keys": tuple(scope_keys) if scope_keys is not None else tuple(),
                "scope_hashes": tuple(scope_hashes) if scope_hashes is not None else tuple(),
                "binding_keys": tuple(binding_keys) if binding_keys is not None else tuple(),
                "contract_keys": tuple(contract_keys) if contract_keys is not None else tuple(),
            })
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.UNLINK,
                metadata=unlink_metadata,
            )
            return
        if request_type_value == "bind":
            self._spellbook.begin_transaction(
                ChangeTransactionType.BIND,
                conduit_id=self._id,
                scope_keys=scope_keys,
                scope_hashes=scope_hashes,
                binding_keys=binding_keys,
                metadata=metadata,
            )
            return
        if request_type_value == "transfer_ownership":
            transfer_metadata = dict(metadata) if metadata is not None else {}
            transfer_metadata.setdefault(
                "origin_surface",
                "conduit.transfer_spell_ownership",
            )
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.TRANSFER_OWNERSHIP,
                metadata=transfer_metadata,
            )
            return

        scope_values = list(scope_keys) if scope_keys else []
        base_scope = f"scope:conduit:{self._id}"
        if base_scope not in scope_values:
            scope_values.append(base_scope)
        if conduit_ids:
            for conduit_id in conduit_ids:
                if conduit_id not in conduit_values:
                    conduit_values.append(conduit_id)
        if self._id not in conduit_values:
            conduit_values.append(self._id)
        mediator.begin_transaction(
            identity=self._transaction_identity,
            transaction_type=transaction_type,
            existing_request_id=(
                existing_request.request_id
                if existing_request is not None
                else None
            ),
            initiator_conduit_id=self._id,
            spellbook_id=self._spellbook._id,
            conduit_ids=conduit_values,
            scope_keys=scope_values,
            scope_hashes=scope_hashes,
            binding_keys=binding_keys,
            contract_keys=contract_keys,
            metadata=metadata,
        )

    def end_transaction(
            self,
            transaction_type: Optional[Union[str, ChangeTransactionType]] = None,
            *,
            success: bool = True,
    ) -> None:
        """
        Public API

        End the active change-control transaction for this Conduit.

        Purpose:
            Finalize an admitted change-control request through the
            mediator-owned transaction pipeline.
        Contract:
            - Only normal conduits may end change-control transactions.
            - Raises if no change transaction is active.
            - `"bind"` ends the Book's bind window through the Book's typed
              bind end (`Spellbook.end_transaction(BIND)`), which compiles the
              window's late binds at its outermost end.
            - With no type (Settled Choice 7 of patch
              incidents_and_change_records_2026_12_15, 0.2.8335): when the
              thread's innermost session (`get_active_session`) is the Book's
              bind session - the session `begin_transaction("bind")` opened
              under the Book's identity, read with `get_session_for_identity`,
              the same object - the bind window ends exactly as `"bind"` ends
              it. Otherwise the thread's innermost frame ends through the
              mediator, as before. Until 0.2.8334 an untyped end of a bind
              window took that second path and skipped the Book's window end:
              its late binds were never compiled and stayed marked.
        Args:
            transaction_type:
                Optional transaction type assertion for safety checks.
            success:
                For every transaction but a bind window, False marks the ended frame failed (abort-only). For a
                bind window, typed or untyped, it is ignored: the Book's bind end decides from the error in flight
                (`Spellbook.end_transaction`), and nothing the window registered is undone; after a failed late
                window, run `validate_resolution()` once the fixed spells are bound (GitHub #209, 2026-12-20).
        Returns:
            None.
        Raises:
            RuntimeError: If the Conduit is cleaned or not normal.
            RuntimeError: If no change transaction is active.
            RuntimeError: If transaction_type does not match the active request.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.
            SpellbookValidationError: When a bind window - ended typed or
                untyped - late-bound a spell that fails its structural check
                at the window's outermost end; the spell stays bound and broken
                (the Book's bind end raises it).
        Threading:
            Uses the Spellbook lock for local state; orchestrator handles admission state.
            The session reads are of the calling thread's own transaction stack.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("end_transaction called when conduit is not normal", "end_transaction")
            raise RuntimeError("Only normal conduits can end change transactions.")
        if ChangeTransactionType._comparison_token(transaction_type) == "bind":
            self._spellbook.end_transaction(ChangeTransactionType.BIND, success=success)
            return
        mediator = self._get_required_transaction_mediator()
        if transaction_type is None:
            active_session = mediator.get_active_session()
            # The bind window a conduit opens runs under its Book's identity; an untyped end of it is that window's
            # end. Two Nones are not "the same session": with nothing open the mediator's end refuses as before.
            if active_session is not None and active_session is mediator.get_session_for_identity(
                identity=self._spellbook._transaction_identity,
                transaction_type=ChangeTransactionType.BIND,
            ):
                self._spellbook.end_transaction(ChangeTransactionType.BIND, success=success)
                return
        mediator.end_transaction(
            expected_type=transaction_type,
            success=success,
        )

    @contextmanager
    def transaction(
            self,
            transaction_type: Union[str, ChangeTransactionType],
            *,
            conduit_ids: Optional[Iterable[str]] = None,
            conduits: Optional[Iterable["Conduit"]] = None,
            scope_keys: Optional[Iterable[str]] = None,
            scope_hashes: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[Tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[Tuple[str, str, str]]] = None,
            metadata: Optional[Dict[str, Any]] = None,
    ) -> Generator["Conduit", None, None]:
        """
        Public API

        Context-managed change-control transaction for this Conduit.

        Purpose:
            Provide a safe begin/end wrapper for change-control transactions.
        Contract:
            - Begins a change-control transaction on entry.
            - Ends the transaction on exit, even if an exception is raised.
              After an exception it ends as failed. That goes for an interrupt
              such as KeyboardInterrupt too, which then goes on (0.2.8357,
              GitHub #483; until then such a transaction stayed open).
            - Only normal conduits may enter this context.
            - Link transactions must explicitly include the local conduit and peers.
            - Link and transfer transactions require dynamic mode.
        Args:
            transaction_type:
                A member, its exact name, or its historical lowercase value.
            conduit_ids:
                Optional list of conduits participating in non-link requests.
                Link transactions require explicit conduit objects.
            conduits:
                Optional list of conduit objects participating in the request.
                For link transactions, include the local conduit and peers.
            scope_keys:
                Optional normalized scope keys. These ARE the admission
                vocabulary: they become the request's scope claims, and the
                moded claim table acquires and arbitrates them.
            scope_hashes:
                Optional normalized scope hashes. ADVISORY IDENTITY ONLY - they
                carry NO claims and are NOT checked for conflicts. Their only
                reader is the retired `ChangeControlConflictManager`, which
                nothing calls. Supplying hashes declares no overlap and buys no
                isolation; use `scope_keys` to declare scope.
            binding_keys:
                Optional binding keys affected by the request.
            contract_keys:
                Optional contract keys affected by the request.
            metadata:
                Optional structured metadata for diagnostics.
        Yields:
            Conduit: The current Conduit instance for the duration of the transaction context.
        Raises:
            RuntimeError: If the Conduit is cleaned or not normal.
            RuntimeError: If change-control admission is denied.
            RuntimeError: If a link transaction omits required conduit objects.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.

        Returns:
            Generator[Conduit, None, None]: A context manager yielding this conduit
                inside a held change-control transaction window.
        """
        self.check_cleaned()
        self.begin_transaction(
            transaction_type,
            conduit_ids=conduit_ids,
            conduits=conduits,
            scope_keys=scope_keys,
            scope_hashes=scope_hashes,
            binding_keys=binding_keys,
            contract_keys=contract_keys,
            metadata=metadata,
        )
        try:
            yield self
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            self.end_transaction(transaction_type=transaction_type, success=False)
            raise
        else:
            self.end_transaction(transaction_type=transaction_type, success=True)

    def add_bind_hooks(
            self,
            *,
            pre: Optional[Sequence[Callable[[Any], object]]] = None,
            activation: Optional[Sequence[Callable[[Spell], object]]] = None,
            post: Optional[Sequence[Callable[[Spell], object]]] = None,
    ) -> None:
        """
        Register bind lifecycle callbacks on this normal conduit's owning Spellbook.

        Purpose:
            Expose the same registration customization through the Conduit that
            already facades bind and bind_inactive, using one Book-owned registry.

        Contract:
            - Requires a live normal conduit. Lessers borrow a Book and cannot
              change its bind-hook policy through this facade.
            - Delegates unchanged to Spellbook.add_bind_hooks. Sequences append
              in order; all supplied callbacks are validated before mutation.
            - Pre receives the incoming reference and rejects by raising.
              Activation receives the actual newly constructed Spell; post
              receives the completed active or parked registration before outer
              transaction commit. Callback return values are ignored.
            - Updates affect subsequent binds through either the Book or Conduit;
              an in-flight bind retains its captured callback set.
            - Hook setup follows Book's live-update contract independently of
              configuration freeze. It does not enable binding when the frame's
              existing bind admission rules prohibit it.
            - Existing Conduit/Meld runtime hooks and per-Spell creation hooks
              remain separate. Recording and cleanup stay with the owning Book.

        Args:
            pre: Ordered synchronous reference-checking callbacks.
            activation: Ordered callbacks receiving the new Spell definition.
            post: Ordered callbacks receiving the completed binding.

        Threading:
            Adds no Conduit lock or transaction window around delegation. The
            Book/Bind owner coordinates registry updates and recording.

        Returns:
            None.

        Raises:
            RuntimeError: If the conduit is cleaned or is not normal.
            TypeError: If the owning Book rejects a non-callable callback.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("add_bind_hooks called when conduit is not normal", "add_bind_hooks")
            raise RuntimeError("Only normal conduits can configure Spellbook bind hooks.")
        self._spellbook.add_bind_hooks(pre=pre, activation=activation, post=post)

    def clear_bind_hooks(self) -> None:
        """
        Clear all bind lifecycle callbacks from this normal conduit's owning Book.

        Contract:
            - Requires a live normal conduit; lessers cannot clear the borrowed
              Book's registration policy.
            - Delegates to Spellbook.clear_bind_hooks. Future Book/Conduit binds
              see the empty registry; in-flight binds keep their captured set.
            - Leaves existing Spell creation hooks and Conduit/Meld runtime hooks
              unchanged. Does not dispose user callbacks or existing creations.
            - The Book refreshes recording markers where applicable. Setup and
              clearing do not change actual bind admission or frame posture.

        Threading:
            Delegates without an additional Conduit lock or transaction. Callback
            storage, synchronization and recording remain owned by Book/Bind.

        Returns:
            None.

        Raises:
            RuntimeError: If the conduit is cleaned or is not normal.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("clear_bind_hooks called when conduit is not normal", "clear_bind_hooks")
            raise RuntimeError("Only normal conduits can configure Spellbook bind hooks.")
        self._spellbook.clear_bind_hooks()

    def bind(
            self,
            *,
            spell: Any,
            existence: Union[str, Existence],
            permissions: str = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            profile: str = "general",
            resolvable: bool = True,
            block_index: bool = False,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]] = None,
            managed_spell_limit: Optional[int] = None,
            managed_spell_timeout_seconds: Optional[float] = None,
            managed_spell_reset_methods: Optional[Sequence[str]] = None,
            managed_spell_baseline_idle: Optional[int] = None,
            managed_spell_stretch_percent: Optional[int] = None,
            managed_spell_settle_time_seconds: Optional[float] = None,
            managed_spell_decay_percent_per_interval: Optional[int] = None,
            managed_spell_decay_interval_seconds: Optional[float] = None,
            **kwargs: Any,
    ) -> str:
        """
        Bind a spell into the Spellbook for future instantiation and dependency injection.

        Purpose:
            Register one class, function, lambda, or existing object through this
            conduit's Spellbook so later meld work can resolve it by spell identity,
            `(spellframe, binding_name)` lookup key, and lifecycle policy.

        Contract:
            - Only normal conduits may bind spells.
            - Requires an active binding transaction.
            - Delegates the actual bind pipeline to the owning Spellbook and returns
              the resulting `spell_id`.
            - Propagates lifecycle hooks only after validating that supplied hook values
              are callable.

        Permissions:
            - `read` lets other conduits consume the spell but not create new instances.
            - `create` lets other conduits consume and instantiate the spell.
            - `block` restricts access to the owning conduit.

        Lookup semantics:
            - `spellframe` provides the primary namespace or grouping key.
            - `binding_name` provides the secondary disambiguation key inside that
              frame.

        Optional lifecycle hooks (`**kwargs`):
            - `pre_hooks`
            - `activation_hooks`
            - `post_hooks`

        Args:
            spell (Any):
                The class, function, lambda, or existing object to register.
            existence (Existence):
                Lifecycle scope for the spell.
            permissions (str):
                Permission level exposed to other conduits (`read`, `create`, or
                `block`).
            spellframe:
                Logical interface, frame, or grouping key for the spell.
            binding_name:
                Secondary key used to distinguish this spell among others in the same
                frame.
            profile (str):
                Spell profile family to attach after bind completion.
            resolvable (bool):
                Native per-version resolution capability, forwarded unchanged to Spellbook.
                Defaults to True; False retains existing binding and lifetime rules.
            block_index (bool):
                Block the spell's SpellIndex from lending as it is bound (#569): no link gets any version of it until
                `unblock_spell_index`. Default False, forwarded to Spellbook.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]):
                Pool policy of an `Existence.managed_spell_quantity` binding (elastic by default),
                forwarded unchanged to Spellbook, which validates it with the other three.
            managed_spell_limit (Optional[int]):
                elastic: the most idle objects kept (default 256); limited_quantity and queue: the
                most objects alive at once (required).
            managed_spell_timeout_seconds (Optional[float]):
                queue only, required there: how long a lease waits for a release.
            managed_spell_reset_methods (Optional[Sequence[str]]):
                Zero-argument methods of the class run, in order, on every release. The managed
                options must stay None on any other existence.
            managed_spell_baseline_idle, managed_spell_stretch_percent, managed_spell_settle_time_seconds (Optional):
                elastic only (0.2.8322, GitHub #351): the pool's idle floor (0 to the limit; default min(20, limit)),
                stretch headroom percent (default 0) and pressure window in seconds (default 1800).
            managed_spell_decay_percent_per_interval, managed_spell_decay_interval_seconds (Optional):
                elastic only: decay percent per step (0 to 100; default 10) and decay interval in seconds (> 0; default
                600). For all five, None keeps the default; Bind refuses them on another mode or existence.
            **kwargs:
                Optional lifecycle hooks and related bind-time metadata.

        Returns:
            str:
                The unique SHA256 `spell_id` associated with the bound spell.

        Raises:
            RuntimeError:
                After the bind, when a conduit that borrows all from this one
                couldn't be given the spell; it stays bound.
            RuntimeError:
                If the conduit is cleaned, is not normal, no binding transaction is
                active, or the spell collides with an existing registry entry.
            TypeError:
                If invalid hook types or a non-bool resolvable value are provided, a managed
                option has the wrong type, or a managed binding targets a non-class.
            ValueError:
                If a managed option is malformed or set on another existence.

        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("bind called when conduit is not normal", "bind")
            raise RuntimeError("Only normal conduits can bind spells.")
        if self._bind_family_blocked_for_current_posture():
            self._logger.error("bind denied by current frame posture", "bind")
            raise RuntimeError(
                "[CONDUIT] Bind is disabled for the current frame posture."
            )
        # The bind transaction now lives entirely inside Spellbook.bind(), which
        # opens the single bind window and runs the registration under it. The
        # conduit delegates rather than opening its own window: the mediator
        # forbids a second nested transaction root on the same thread, and
        # bind() claims the bind embargo before taking any object lock, so the
        # embargo-then-lock order is preserved.
        return self._spellbook.bind(
            spell=spell,
            existence=existence,
            spellframe=spellframe,
            binding_name=binding_name,
            profile=profile,
            resolvable=resolvable,
            block_index=block_index,
            permissions=permissions,
            managed_spell_mode=managed_spell_mode,
            managed_spell_limit=managed_spell_limit,
            managed_spell_timeout_seconds=managed_spell_timeout_seconds,
            managed_spell_reset_methods=managed_spell_reset_methods,
            managed_spell_baseline_idle=managed_spell_baseline_idle,
            managed_spell_stretch_percent=managed_spell_stretch_percent,
            managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
            managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
            managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
            **kwargs,
        )

    def ensure_bound(
            self,
            *,
            spell: Any,
            existence: Union[str, Existence],
            permissions: str = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            profile: str = "general",
            resolvable: bool = True,
            block_index: bool = False,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]] = None,
            managed_spell_limit: Optional[int] = None,
            managed_spell_timeout_seconds: Optional[float] = None,
            managed_spell_reset_methods: Optional[Sequence[str]] = None,
            managed_spell_baseline_idle: Optional[int] = None,
            managed_spell_stretch_percent: Optional[int] = None,
            managed_spell_settle_time_seconds: Optional[float] = None,
            managed_spell_decay_percent_per_interval: Optional[int] = None,
            managed_spell_decay_interval_seconds: Optional[float] = None,
            **kwargs: Any,
    ) -> Tuple[str, bool]:
        """
        Public API

        Bind a spell through this conduit's Spellbook unless it is already registered, and say which happened.

        Purpose:
            The conduit door to `Spellbook.ensure_bound` (0.2.8325, GitHub #358), as `bind` is the door to
            `Spellbook.bind`: an agent working through a conduit binds an object, or learns it is already registered,
            in one step and without catching `SpellIdCollisionError`.

        Contract:
            - Refuses, before anything is read, what `bind` refuses: a cleaned conduit, a conduit that is not normal
              and a frame posture that refuses binding.
            - Otherwise returns `Spellbook.ensure_bound`'s answer with every argument passed unchanged:
              `(spell_id, True)` when the call bound `spell`, `(spell_id, False)` when it was already registered
              where `bind` would refuse it (see `Spellbook.ensure_bound` and `check_if_bound`).
            - Opens no window of its own: the Spellbook's call opens the bind window, as `bind` does.

        Threading:
            As `Spellbook.ensure_bound`: the test and the bind share one bind window, which every other bind of the
            Spellbook waits for.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            spell, existence, permissions, spellframe, binding_name, profile, resolvable, block_index:
                As for `bind`, forwarded unchanged; on an already registered spell they change nothing.
            managed_spell_mode, managed_spell_limit, managed_spell_timeout_seconds, managed_spell_reset_methods:
                As for `bind`: the settings of an `Existence.managed_spell_quantity` binding, forwarded unchanged.
            managed_spell_baseline_idle, managed_spell_stretch_percent, managed_spell_settle_time_seconds: As above.
            managed_spell_decay_percent_per_interval, managed_spell_decay_interval_seconds: As above.
            **kwargs:
                As for `bind`: lifecycle hooks and bind-time metadata (`disposal_method_names` among them), forwarded
                unchanged.

        Returns:
            Tuple[str, bool]: The spell_id `spell` is registered under, and True when this call registered it, False
            when it was already registered.

        Raises:
            RuntimeError: After a bind, when a conduit that borrows all from this one couldn't
                be given the spell; it stays bound.
            RuntimeError: The conduit is cleaned or not normal, or the frame posture refuses binding; or as
                `Spellbook.ensure_bound` raises it.
            ValueError, TypeError, HookExecutionError, SpellbookValidationError: As `Spellbook.ensure_bound` raises
                them.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("ensure_bound called when conduit is not normal", "ensure_bound")
            raise RuntimeError("Only normal conduits can bind spells.")
        if self._bind_family_blocked_for_current_posture():
            self._logger.error("ensure_bound denied by current frame posture", "ensure_bound")
            raise RuntimeError(
                "[CONDUIT] Bind is disabled for the current frame posture."
            )
        return self._spellbook.ensure_bound(
            spell=spell,
            existence=existence,
            permissions=permissions,
            spellframe=spellframe,
            binding_name=binding_name,
            profile=profile,
            resolvable=resolvable,
            block_index=block_index,
            managed_spell_mode=managed_spell_mode,
            managed_spell_limit=managed_spell_limit,
            managed_spell_timeout_seconds=managed_spell_timeout_seconds,
            managed_spell_reset_methods=managed_spell_reset_methods,
            managed_spell_baseline_idle=managed_spell_baseline_idle,
            managed_spell_stretch_percent=managed_spell_stretch_percent,
            managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
            managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
            managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
            **kwargs,
        )

    def check_if_bound(self, target: Any) -> bool:
        """
        Public API

        Return whether `target` is already registered where this conduit's Spellbook would refuse to bind it.

        Purpose:
            The conduit door to `Spellbook.check_if_bound` (0.2.8325, GitHub #358), so an agent holding any conduit
            can ask the registration question without reaching for its Spellbook.

        Contract:
            - Returns `Spellbook.check_if_bound(target)`: the duplicate spell-ID guard's own test, following the
              spell-id regime.
            - Answers from any live conduit, a lesser included: a lesser shares its root's Spellbook, and the question
              binds nothing.
            - Pure: registers, builds and mutates nothing.

        Threading:
            As `Spellbook.check_if_bound`: no lock, so a bind or a cleanup on another thread can change the answer
            right after it is read; `ensure_bound` binds unless registered in one step.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            target:
                The class, function or object to ask about.

        Returns:
            bool: True when `target` is registered where binding it would be refused.

        Raises:
            RuntimeError: The conduit, or its Spellbook, has been cleaned.
        """
        self.check_cleaned()
        return self._spellbook.check_if_bound(target)

    def bind_inactive(
            self,
            *,
            spell: Any,
            spell_index: Any,
            existence: Union[str, Existence],
            permissions: str = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            profile: str = "general",
            resolvable: bool = True,
            block_index: bool = False,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]] = None,
            managed_spell_limit: Optional[int] = None,
            managed_spell_timeout_seconds: Optional[float] = None,
            managed_spell_reset_methods: Optional[Sequence[str]] = None,
            managed_spell_baseline_idle: Optional[int] = None,
            managed_spell_stretch_percent: Optional[int] = None,
            managed_spell_settle_time_seconds: Optional[float] = None,
            managed_spell_decay_percent_per_interval: Optional[int] = None,
            managed_spell_decay_interval_seconds: Optional[float] = None,
            **kwargs: Any,
    ) -> str:
        """
        Public API

        Stage a spell as an INACTIVE member of an existing owned `spell_index`,
        off the resolution surface, for later activation via `notch_spell`.

        Purpose:
            Create a spell and park it as an inactive candidate on an existing
            index in one call, so a later notch can promote it. This is the
            index-aware sibling of `bind` (which always activates its spell on a
            freshly minted index).

        Contract:
            - Only available in a dynamic environment; raises otherwise.
            - Only normal conduits may stage spells.
            - Delegates to the owning Spellbook's `bind_inactive` surface.
            - EVERY VERSION OF AN INDEX IS BOUND THE WAY ITS FIRST VERSION WAS
              (2026-10-25): the same kind of spellframe (none, a string category, a
              Protocol) and the same address (spellframe and binding name,
              case-insensitive). Stage an edited class with the index's spellframe and
              binding_name; a renamed class or a new binding name is a new spell - bind
              it on its own. A version bound another way, or an index another
              Spellbook owns, is refused before anything is registered.
            - Change-control transaction admission for this staging op is owned by
              the conduit/mediator lane (wired separately); this facade performs
              the dynamic gate and delegation only, holding no transaction window.

        Args:
            spell (Any):
                The class, function, lambda, or existing object to register.
            spell_index (Any):
                The already-owned SpellIndex to attach the inactive spell to.
            existence (Union[str, Existence]):
                Lifecycle scope for the spell.
            permissions (str):
                Permission level exposed to other conduits (`read`, `create`, or
                `block`).
            spellframe (Any):
                Logical interface/frame grouping key for the spell.
            binding_name (Optional[str]):
                Secondary disambiguation key within the frame.
            profile (str):
                Spell profile family to attach after bind completion.
            resolvable (bool):
                Native capability of this parked version, forwarded unchanged to Spellbook.
                Defaults to True and is independent of active index selection.
            block_index (bool):
                Block the spell's SpellIndex from lending as it is bound (#569): no link gets any version of it until
                `unblock_spell_index`. Default False, forwarded to Spellbook.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]):
                Pool policy of an `Existence.managed_spell_quantity` binding (elastic by default),
                forwarded unchanged to Spellbook, which validates it with the other three.
            managed_spell_limit (Optional[int]):
                elastic: the most idle objects kept (default 256); limited_quantity and queue: the
                most objects alive at once (required).
            managed_spell_timeout_seconds (Optional[float]):
                queue only, required there: how long a lease waits for a release.
            managed_spell_reset_methods (Optional[Sequence[str]]):
                Zero-argument methods of the class run, in order, on every release. The managed
                options must stay None on any other existence.
                A parked managed version keeps its own options.
            managed_spell_baseline_idle, managed_spell_stretch_percent, managed_spell_settle_time_seconds (Optional):
                elastic only (0.2.8322, GitHub #351): the pool's idle floor (0 to the limit; default min(20, limit)),
                stretch headroom percent (default 0) and pressure window in seconds (default 1800).
            managed_spell_decay_percent_per_interval, managed_spell_decay_interval_seconds (Optional):
                elastic only: decay percent per step (0 to 100; default 10) and decay interval in seconds (> 0; default
                600). For all five, None keeps the default; Bind refuses them on another mode or existence.
            **kwargs:
                Optional lifecycle hooks (pre/activation/post).

        Returns:
            str:
                The SHA256 `spell_id` of the parked inactive spell.

        Raises:
            RuntimeError:
                A conduit that borrows all from this one couldn't be given the
                new version; it stays bound.
            RuntimeError:
                If the conduit is cleaned, is not normal, the dynamic environment
                is not enabled, or there is no owning Spellbook; from the Spellbook,
                if `spell_index` is another Spellbook's (nothing is registered).
            TypeError:
                If the target is a bool, a number, a text or bytes, resolvable is not a bool
                or Bind rejects the target (a managed option of the wrong type or a managed
                non-class included).
            ValueError:
                If the target is None, a managed option is malformed or set on another
                existence, or the version is bound another way than `spell_index`'s versions (the message
                names both bindings and the remedy; nothing is registered).
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("bind_inactive called when conduit is not normal", "bind_inactive")
            raise RuntimeError("Only normal conduits can bind spells.")
        if not self.__dynamic_environment__:
            self._logger.error("bind_inactive called in non-dynamic env", "bind_inactive")
            raise RuntimeError(
                "Dynamic environment is not enabled. bind_inactive requires dynamic mode."
            )
        if self._spellbook is None:
            raise RuntimeError("[CONDUIT] No owning Spellbook for bind_inactive.")
        new_spell_id = self._spellbook.bind_inactive(
            spell=spell,
            spell_index=spell_index,
            existence=existence,
            permissions=permissions,
            spellframe=spellframe,
            binding_name=binding_name,
            profile=profile,
            resolvable=resolvable,
            block_index=block_index,
            managed_spell_mode=managed_spell_mode,
            managed_spell_limit=managed_spell_limit,
            managed_spell_timeout_seconds=managed_spell_timeout_seconds,
            managed_spell_reset_methods=managed_spell_reset_methods,
            managed_spell_baseline_idle=managed_spell_baseline_idle,
            managed_spell_stretch_percent=managed_spell_stretch_percent,
            managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
            managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
            managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
            **kwargs,
        )
        # The Book tells the borrowers of the index of the new member (#572).
        return new_spell_id

    def scan(self, module: ModuleType) -> list[str]:
        """
        Public API

        Scan a module for `scan_bind`-decorated objects and bind them into this
        Conduit's Spellbook.

        This is a module-only scan: it does not traverse packages or import
        submodules. Any object marked with `scan_bind` must originate from the
        scanned module, otherwise the scan fails.

        If a binding transaction is already active on the owning Spellbook,
        this call reuses that transaction window. Otherwise the conduit opens
        and closes its own binding transaction around the scan so direct
        conduit-side scans remain transaction-correct.

        Contract:
            - NORMAL CONDUITS ONLY: a lesser or pooled conduit raises rather than
              scanning, checked before any posture rule.
            - Then posture-gated - refused when the frame disables the bind family,
              which includes post-conjure scanning on a non-dynamic frame.
            - Reuses an already-active binding transaction when one exists; otherwise
              opens and closes its own, so a direct conduit-side scan is always
              transaction-correct.
            - The scan's helper is cleaned up when the scan ends, also when it fails
              (0.2.8355, GitHub #489).

        Args:
            module (ModuleType): The module to scan for decorated spell targets.
        Returns:
            list[str]: Spell IDs bound during the scan, in module dict order.
        Raises:
            RuntimeError: After the scan's binds, when a conduit that borrows all from this one
                couldn't be given one of them; they stay bound.
            RuntimeError: If the Conduit is cleaned or not normal.
            RuntimeError: If an incompatible change transaction is already active.
            TypeError: If `module` is not a module or metadata is invalid.
            ValueError: If a decorated object is not owned by the module.
            RuntimeError: Propagated from Spellbook.bind on binding errors.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("scan called when conduit is not normal", "scan")
            raise RuntimeError("Only normal conduits can scan modules.")
        if self._bind_family_blocked_for_current_posture():
            self._logger.error("scan denied by current frame posture", "scan")
            raise RuntimeError(
                "[CONDUIT] Scan is disabled for the current frame posture."
            )
        with self.transaction(ChangeTransactionType.BIND):
            with self._lock:
                scanner = Scan(self._spellbook)
                try:
                    return scanner.scan_module(module)
                finally:
                    scanner.cleanup()


    def get_spell_permissions(self, spell_id: str) -> Optional[str]:
        """
        Public API

        Get the permissions for a spell by its spell_id, **within this conduit**.
        This returns the access level ("read", "create", "block") defined when the
        spell was bound.

        Contract:
            - LOCAL ONLY. It resolves through THIS conduit's spellbook
              (`Spellbook.find_spell_by_spell_id`), so a spell reachable by contract from a
              peer conduit is NOT found here.
            - EXACT: the spell_id names one spell, active or parked, and the answer is the
              permissions THAT spell was bound with. Until 0.2.8253 it matched by SpellIndex,
              and a parked spell_id answered the permissions of the spell its index had
              active.
            - Lock-free (0.2.8230): the lookup answers from the Book's id maps instead of
              walking its live index map under the conduit lock, which a concurrent bind
              or removal could resize mid-walk.
            - NEVER RETURNS None despite the `Optional[str]` annotation: a miss RAISES
              `RuntimeError`. Treat the annotation as wrong and the Raises block as
              authoritative.
            - Returns the permission enum's `.name` STRING, not the enum member.

        Args:
            spell_id (str): The spell_id (SHA256) of the spell, active or parked.

        Returns:
            Optional[str]: The permissions the spell was bound with.

        Raises:
            RuntimeError: If the spell with the given ID is not found in the spellbook.
        """
        self.check_cleaned()
        # Look the spell_id up in the Book's id maps: O(1), the exact spell, and no walk of the live
        # index map.
        target_spell: Optional[Spell] = self._spellbook.find_spell_by_spell_id(spell_id)

        if target_spell is not None:
            perms = target_spell.permissions.name
            return perms

        self._logger.error(f"Spell with ID {spell_id} not found", "get_spell_permissions")
        raise RuntimeError(f"Spell with ID {spell_id} not found in the spellbook.")

    # NOTE (2026-07-11): get_mutation_research() DELETED - the conduit door
    # was ruled out of the converged MR model (owner ruling: conduits and
    # frames carry no mutation dimension). REVERSED for conduits/spellbooks
    # only by owner ruling 2026-07-12 (patch
    # mutation_research_accessor_doors_2026_07_12): the door returns below
    # as a borrowed get-the-object property. Frames still carry no mutation
    # dimension; the Rift rooms remain the mediated agent surface.

    @property
    def mutation_research(self) -> MutationResearch:
        """
        Return the Aether-hosted MutationResearch WORLD root.

        Purpose:
            Accessor door (owner ruling 2026-07-12): hand back the one
            process-wide research root from the conduit, mirroring how
            this conduit already carries `_crystallizer` from its owning
            spellbook.

        Contract:
            - The reference is BORROWED and world-scoped: it is the exact
              object `Aether().mutation_research` returns, never a
              conduit-scoped view. This conduit never cleans it.
            - The door only returns the object. Activation, liveness, and
              recording gates are enforced by the root's own verbs; an
              inactive root refuses research work itself.
            - Bound once at `__init__` from the owning spellbook; lesser
              conduits share the same root through the shared book. The
              reference is deleted during cleanup.

        Returns:
            MutationResearch: The hosted mutation-research singleton root.

        Raises:
            RuntimeError: If the conduit has been cleaned.
        """
        self.check_cleaned()
        return self._mutation_research



    #endregion Spellbook Management API
    #region Cluster API
    def transfer_spell_ownership(
            self,
            *,
            spell: Union[Spell, str, SpellIndex],
            target_conduit: "Conduit",
            move_creations: bool = True,
            include_dependencies: bool = False,
            force_unshare: bool = True,
            invalidate_after_transfer: bool = True,
            mark_dependencies_dirty: bool = False,
    ) -> dict:
        """
        Public API (dynamic mode)

        Transfer stewardship of a spell to another conduit.

        Contract:
            - The spell's whole SpellIndex moves: the index, with its active and
              parked members, leaves this conduit's Spellbook and frame registry
              entry and joins the target's. The target becomes the spell's
              owner, so a `unique` instance lives in the target's store from
              then on, and this conduit can no longer meld the spell.
            - Existing instances follow `move_creations` (below). A transfer
              disposes nothing, with one exception: a managed pool that an
              earlier transfer left behind ends when its spell comes back, and
              its idle objects are disposed (the owner's decision, 2026-12-29).
            - A transfer hands over stewardship, not a working setup. The
              spells the transferred spell depends on stay with this conduit
              unless `include_dependencies` moves the direct ones, so the
              target can start out broken: a moved instance keeps the
              dependencies it was built with, and this conduit's teardown
              disposes the ones it owns while the moved instance still holds
              them. That is expected in a runtime agents iterate in. The
              target purges what it does not want, binds the dependencies it
              needs (a meld that must build the spell without them raises
              `UnresolvedInputError` naming each missing input) and melds its
              own version, while this conduit cleans up its own scope.
            - The lending rules move with the spell and its index, and a loan that a block
              holds back moves as held back (#569).
            - What borrowers get (#552, #557, #559). With `force_unshare=True`
              every loan made by hand ends: a version's, a parked version's and a
              loan of the whole index. With `force_unshare=False` each borrower
              holds it from the target afterward, with the same permission, over
              a link in the same direction; a borrower that the target couldn't
              lend to (a `block_all` target, or a link that the policies refuse)
              refuses the transfer before anything changes.
            - A cluster's loan follows the spell in both modes: the cluster lends
              it from the target when the target is a member, listing it as who
              shares it, and otherwise its members no longer have it. The report's
              `cluster_members_without_it` names those that don't have it; a
              member that the cluster can't lend to is named there and refuses
              nothing.
            - The target keeps no loan of its own spell, and the objects that
              borrowers built stay.
            - With `include_dependencies`, each direct dependency this conduit
              owns is transferred with the same options.
            - Source and target live in one aetheric frame. A transfer to a
              conduit of another frame is refused before anything starts, as a
              link across frames is (the owner's ruling, 2026-11-07: a frame is
              a world with its own addresses, links and contracts). Until
              0.2.8280 such a transfer ran: the target's Spellbook could hold
              two active spells at one address, and the source frame's address
              claim kept naming the moved spell, so no Book of that frame could
              bind the address again.
            - Uses the normal `TRANSFER_OWNERSHIP` transaction path before the
              existing `TransferOfOwnership` execution helper runs.
            - Keeps request planning and admission in the mediator/strategy
              layer while leaving the irreversible runtime move in the transfer
              helper for now.

        Args:
            spell: Spell object, spell_id, or SpellIndex to transfer.
            target_conduit: The conduit that will become the new steward.
            move_creations:
                True (the default since 0.2.8239): the instances this conduit's
                store holds for every member of the spell's index move into the
                target's store with the spell. A `unique` stays one object:
                whatever already holds it keeps the instance the target now
                serves. The `many` objects a moved holder was built with do not
                move: they stay recorded in the store that built them, which
                disposes them when it ends (the owner's decision, 2026-10-24;
                from 0.2.8238 to 0.2.8265 they moved with the holder). A moved
                object never replaces one of the target's own (the owner's
                decision, 2026-12-29). The target's `many` objects stay beside
                the arriving ones. Where both conduits have an object of their
                own and there is room for one, the transfer is refused: that's
                a `unique_per_conduit`, or a `unique` whose parked version was
                left behind by an earlier transfer.
                False: nothing moves. The active member's instances are taken
                out of this conduit's store and kept only until the transfer
                has finished (for its rollback); they are neither moved nor
                disposed, Melder stops tracking them, and the target builds its
                own on its next meld - for a `unique`, a second instance beside
                any that the application or other objects still hold. A managed
                spell can't be transferred like this while one of its objects
                is out, because that one could get into a pool that hasn't
                built it (the owner's decision, 2026-12-29).
                Either way, `unique_per_conduit_lineage` instances stay where
                they were resolved, and spellspace-local and cluster instances
                are not in this conduit's store, so a transfer never touches
                them.
            include_dependencies: If True, also transfer each direct dependency
                this conduit owns, with the same options, so the target
                receives those spells (and, with `move_creations`, their
                instances) instead of depending on this conduit for them.
            force_unshare: True (the default) ends every loan of the spell made by hand; False moves each to the
                target. What a cluster lends follows the spell in both modes (see above).
            invalidate_after_transfer: If True, mark the moved SpellIndex dirty after transfer.
            mark_dependencies_dirty: If True, mark the dependencies' indexes dirty (even if not moved).

        Returns:
            dict: Preflight summary of the transfer plan, with `cluster_members_without_it`: the conduit ids of the
            cluster members that don't have the spell from the new owner.

        Raises:
            RuntimeError: After a transfer to a conduit that others borrow all from, when
                one of them couldn't be given what moved; the transfer stands.
            RuntimeError: When this conduit is cleaned or not a normal root,
                when the frame posture disables ownership transfer, when the
                world is not dynamic, or when `target_conduit` belongs to
                another aetheric frame ("Cannot transfer spell ownership across
                different AethericFrames: <source> != <target>. ..."); when the
                target is cleaned, is a child conduit, or is this conduit
                itself; when an arriving object needs a place that the
                target's own object has, which names the ways out; with
                `move_creations=False`, when an object of a managed spell is
                still out, which says how many are and names the ways on; or,
                with `force_unshare=False`, when the target couldn't lend to a
                borrower, which names each and why. Each is raised before the
                transaction opens, so nothing has moved.
                Also when a meld on another thread takes such a place while the
                spell is moving: then the transfer is taken back, and both sides
                keep their own object.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("transfer_spell_ownership called when conduit is not normal", "transfer_spell_ownership")
            raise RuntimeError("Only normal conduits can transfer spell ownership.")
        if self._transaction_blocked_for_current_posture(
                "transfer_ownership",
        ):
            raise RuntimeError(
                "[CONDUIT] Ownership transfer is disabled for the current frame posture."
            )
        if not self.__dynamic_environment__:
            raise RuntimeError("Ownership transfer requires dynamic mode.")
        self._refuse_transfer_target(target_conduit)
        with self.transaction(
                ChangeTransactionType.TRANSFER_OWNERSHIP,
                metadata=self._build_transfer_transaction_metadata(
                    spell=spell,
                    target_conduit=target_conduit,
                    move_creations=move_creations,
                    include_dependencies=include_dependencies,
                    force_unshare=force_unshare,
                    invalidate_after_transfer=invalidate_after_transfer,
                    mark_dependencies_dirty=mark_dependencies_dirty,
                ),
        ):
            return self._conduit_ward._transfer_spell_ownership(
                spell=spell,
                target_conduit=target_conduit,
                move_creations=move_creations,
                include_dependencies=include_dependencies,
                force_unshare=force_unshare,
                invalidate_after_transfer=invalidate_after_transfer,
                mark_dependencies_dirty=mark_dependencies_dirty,
            )

    def _refuse_transfer_target(self, target_conduit: "Conduit") -> None:
        """
        Raise when a conduit can't become the owner of this conduit's spells.

        Contract:
            - The target has to be a live root in this conduit's aetheric frame, and another conduit than this one.
              Only a root owns spells: after a transfer to a child, nobody could meld the spell (GitHub #478).
            - Reads only, before the transaction and its preflight.

        Args:
            target_conduit: The conduit that was named as the new owner.

        Raises:
            RuntimeError: When the target is cleaned, is a child, is this conduit itself, or is in another frame.

        Returns:
            None.
        """
        target_conduit.check_cleaned()
        if target_conduit._conduit_state is not ConduitState.normal:
            self._logger.error(
                "transfer_spell_ownership: target conduit is not a root",
                "transfer_spell_ownership",
            )
            raise RuntimeError(
                f"Cannot transfer spell ownership to conduit '{target_conduit._id}': it's a child conduit, and only a "
                "root conduit owns spells. Transfer to the root of that conduit instead; its children can then meld "
                "the spell, too."
            )
        if target_conduit is self:
            raise RuntimeError(
                f"Cannot transfer spell ownership to conduit '{self._id}': it owns the spell already."
            )
        if target_conduit._aetheric_frame_name != self._aetheric_frame_name:
            # A frame is a world with its own addresses, links and contracts: a
            # spell's stewardship never crosses one, as a link never does
            # (`ConduitWard._link`). Refused before the transaction and its
            # preflight, which would read the target against a foreign frame.
            self._logger.error(
                "transfer_spell_ownership: target conduit is in a different aetheric frame",
                "transfer_spell_ownership",
            )
            raise RuntimeError(
                "Cannot transfer spell ownership across different AethericFrames: "
                f"{self._aetheric_frame_name} != {target_conduit._aetheric_frame_name}. "
                "An aetheric frame is a world with its own addresses, links and contracts, so a spell's "
                "stewardship moves only between conduits of one frame, as links do. To use the spell in "
                "the other frame, bind it in a Spellbook of that frame."
            )

    def _build_transfer_transaction_metadata(
            self,
            *,
            spell: Union[Spell, str, SpellIndex],
            target_conduit: "Conduit",
            move_creations: bool,
            include_dependencies: bool,
            force_unshare: bool,
            invalidate_after_transfer: bool,
            mark_dependencies_dirty: bool,
    ) -> Dict[str, object]:
        """
        Build transfer metadata + discover the affected footprint for one transfer.

        Purpose:
            The conduit owns the `TRANSFER_OWNERSHIP` transaction, so it also owns
            the domain footprint discovery: here (before the window opens) it
            resolves the live spell, runs the read-only `TransferOfOwnership`
            preflight, and collects every affected participant. The DevOps strategy
            then stays envelope-only and plans scopes purely from this metadata.

        Contract:
            - Resolves the live source spell and runs the read-only transfer
              preflight to discover the affected footprint (source, target,
              borrowers, and cluster members) on the domain side.
            - Stamps the footprint into metadata: participant_conduit_ids,
              affected_cluster_ids, affected_identity_keys, binding_keys, the
              source/target spellbook ids, and the preflight borrower/dependency
              summaries.
            - Preserves the exact transfer-option booleans supplied by the caller.
            - Raises when the caller supplies an unsupported spell handle or the
              source spell cannot be resolved on this conduit.

        Args:
            spell:
                Spell object, spell id string, or SpellIndex
                object being transferred.
            target_conduit:
                Conduit that should become the new owner.
            move_creations:
                Whether creation state should move to the target.
            include_dependencies:
                Whether the owned dependencies' indexes should also transfer.
            force_unshare:
                Whether borrower visibility should be stripped instead of
                repointed.
            invalidate_after_transfer:
                Whether the moved SpellIndex should remain gated/dirty afterward.
            mark_dependencies_dirty:
                Whether dependencies should be dirtied when they are not moved.

        Returns:
            Dict[str, object]:
                Transfer metadata, including the fully discovered affected
                footprint, for the (envelope-only) strategy layer.

        Threading:
            Runs before the `TRANSFER_OWNERSHIP` window opens. The preflight is
            read-only (`TransferOfOwnership._build_preflight_summary`) and does
            not mutate change-control, registry, or runtime state.
        """
        spell_id: Optional[str] = None
        spell_index_id: Optional[str] = None
        spell_obj: Optional[Spell] = None

        if isinstance(spell, str):
            spell_id = spell
        else:
            try:
                spell_id = spell.spell_id
                spell_index_id = spell.spell_index.id
                spell_obj = spell
            except AttributeError:
                try:
                    spell_index_id = spell.id
                    spell_id = spell.selected_spell_id
                except AttributeError as exc:
                    raise TypeError(
                        "spell must be a Spell-compatible object, SpellIndex-compatible "
                        "object, or spell_id string."
                    ) from exc

        if spell_obj is None:
            spell_obj = self._resolve_transfer_spell(
                spell_id=spell_id,
                spell_index_id=spell_index_id,
            )

        footprint = self._discover_transfer_footprint(
            spell_obj=spell_obj,
            target_conduit=target_conduit,
            move_creations=move_creations,
            include_dependencies=include_dependencies,
            force_unshare=force_unshare,
            invalidate_after_transfer=invalidate_after_transfer,
            mark_dependencies_dirty=mark_dependencies_dirty,
        )

        metadata: Dict[str, object] = {
            "origin_surface": "conduit.transfer_spell_ownership",
            "transfer_mode": "conduit_transfer_ownership",
            "source_conduit_id": self._id,
            "target_conduit_id": target_conduit._id,
            "spell_id": spell_obj.spell_id,
            "spell_index_id": spell_obj.spell_index.id,
            "binding_keys": (spell_obj.key,),
            "move_creations": move_creations,
            "include_dependencies": include_dependencies,
            "force_unshare": force_unshare,
            "invalidate_after_transfer": invalidate_after_transfer,
            "mark_dependencies_dirty": mark_dependencies_dirty,
            **footprint,
        }
        return metadata

    def _discover_transfer_footprint(
            self,
            *,
            spell_obj: "Spell",
            target_conduit: "Conduit",
            move_creations: bool,
            include_dependencies: bool,
            force_unshare: bool,
            invalidate_after_transfer: bool,
            mark_dependencies_dirty: bool,
    ) -> Dict[str, object]:
        """
        Discover the affected footprint of one ownership transfer (domain side).

        Purpose:
            Run the read-only `TransferOfOwnership` preflight and fold the source,
            target, borrowers, and cluster members into the participant + identity
            footprint that the (envelope-only) strategy plans scopes from. Kept out
            of `_build_transfer_transaction_metadata` to keep each method cohesive.

        Contract:
            - The preflight is read-only: it mutates no change-control, registry, or
              runtime state, and the helper is cleaned up on every exit path.
            - Refuses the transfer here, before its transaction opens, when an arriving
              object needs a place that is taken
              (`TransferOfOwnership.refuse_taken_places`), when a managed pool would
              stay behind while one of its objects is out
              (`TransferOfOwnership.refuse_while_objects_are_out`), or when the loans are
              kept and the target couldn't lend to a borrower
              (`TransferOfOwnership.refuse_unreachable_borrowers`).

        Args:
            spell_obj: The resolved live spell being transferred.
            target_conduit: The conduit that will become the new owner.
            move_creations:
                Whether creation state should move to the target.
            include_dependencies:
                Whether the owned dependencies' indexes should also transfer.
            force_unshare:
                Whether borrower visibility should be stripped instead of repointed.
            invalidate_after_transfer:
                Whether the moved SpellIndex should remain gated/dirty afterward.
            mark_dependencies_dirty:
                Whether dependencies should be dirtied when they are not moved.

        Returns:
            Dict[str, object]:
                The discovered footprint: participant_conduit_ids,
                affected_cluster_ids, affected_identity_keys, the source/target
                spellbook ids, and the preflight borrower/dependency summaries.

        Raises:
            RuntimeError: When a place at the target is taken, or when an object of a
                managed pool that would stay behind is out.
        """
        # Local import: TransferOfOwnership lives under the ward (below this module
        # in the import graph); a local import avoids a module-import cycle.
        from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import (
            TransferOfOwnership,
        )

        registry = self._aetheric_frame.devops_information_registry

        transfer_helper = TransferOfOwnership(
            source_conduit=self,
            target_conduit=target_conduit,
            spell=spell_obj,
            move_creations=move_creations,
            include_dependencies=include_dependencies,
            force_unshare=force_unshare,
            invalidate_after_transfer=invalidate_after_transfer,
            mark_dependencies_dirty=mark_dependencies_dirty,
        )
        try:
            transfer_helper.refuse_taken_places(spell_obj)
            transfer_helper.refuse_while_objects_are_out(spell_obj)
            transfer_helper.refuse_unreachable_borrowers(spell_obj)
            preflight_summary = transfer_helper._build_preflight_summary(spell_obj)
        finally:
            transfer_helper.cleanup()

        source_spellbook_id = self._resolve_spellbook_id_for_conduit(
            registry=registry,
            conduit=self,
        )
        target_spellbook_id = self._resolve_spellbook_id_for_conduit(
            registry=registry,
            conduit=target_conduit,
        )

        conduit_ids: Set[str] = {self._id, target_conduit._id}
        cluster_ids: Set[str] = set()
        affected_identity_keys: Set[Tuple[str, str]] = {
            ("conduit", self._id),
            ("conduit", target_conduit._id),
            ("conduit_ward", self._id),
            ("conduit_ward", target_conduit._id),
        }
        if source_spellbook_id is not None:
            affected_identity_keys.add(("spellbook", source_spellbook_id))
        if target_spellbook_id is not None:
            affected_identity_keys.add(("spellbook", target_spellbook_id))

        self._collect_cluster_memberships(
            registry=registry,
            conduit_id=self._id,
            conduit_ids=conduit_ids,
            cluster_ids=cluster_ids,
            affected_identity_keys=affected_identity_keys,
        )
        self._collect_cluster_memberships(
            registry=registry,
            conduit_id=target_conduit._id,
            conduit_ids=conduit_ids,
            cluster_ids=cluster_ids,
            affected_identity_keys=affected_identity_keys,
        )
        self._collect_borrower_participants(
            registry=registry,
            borrowers=preflight_summary["borrowers"],
            conduit_ids=conduit_ids,
            cluster_ids=cluster_ids,
            affected_identity_keys=affected_identity_keys,
        )

        return {
            "source_spellbook_id": source_spellbook_id,
            "target_spellbook_id": target_spellbook_id,
            "participant_conduit_ids": tuple(sorted(conduit_ids)),
            "affected_cluster_ids": tuple(sorted(cluster_ids)),
            "affected_identity_keys": tuple(sorted(affected_identity_keys)),
            "preflight_borrowers": tuple(
                sorted(self._normalize_borrower_metadata(preflight_summary["borrowers"]))
            ),
            "preflight_dependencies": tuple(preflight_summary["dependencies"]),
        }

    def _resolve_transfer_spell(
            self,
            *,
            spell_id: Optional[str],
            spell_index_id: Optional[str],
    ) -> "Spell":
        """
        Resolve the live spell being transferred from this (source) conduit.

        Purpose:
            Footprint discovery needs the live spell to run the read-only
            transfer preflight and to read its binding key. The source conduit
            owns the spell, so it is resolved directly here (domain side) rather
            than reached for by the DevOps strategy.

        Contract:
            - A transfer moves the whole index (`transfer_spell_ownership`), so the
              live spell is the one the index has active. A `spell_index_id`
              resolves through `get_spell_by_index_id`. A `spell_id` names one
              member and resolves in two explicit steps: the spell that owns it
              (`get_spell_by_spell_id`, active or parked), then the spell that
              member's index has active here (`get_spell_by_index_id`). For a spell
              this conduit owns that is the spell the spell_id lookup itself
              returned until 0.2.8253.

        Args:
            spell_id: The spell_id of a member of the index, if available.
            spell_index_id: Stable spell-index id, if available.

        Returns:
            Spell: The resolved live spell owned by this conduit.

        Raises:
            RuntimeError: If neither identifier resolves a local spell.
            ValueError: From `get_spell_by_spell_id`, when no conduit in the frame claims
                the spell_id.
        """
        resolved: Optional[Spell] = None
        if isinstance(spell_index_id, str) and spell_index_id.strip():
            resolved = self.get_spell_by_index_id(spell_index_id)
        if resolved is None and isinstance(spell_id, str) and spell_id.strip():
            # The spell_id lookup answers the member itself, a parked one included; the transfer
            # needs the spell its index has active, so ask the index, as the branch above does.
            member = self.get_spell_by_spell_id(spell_id, self._aetheric_frame_name)
            member_index = (
                member._spell_index_unless_cleaned() if member is not None else None
            )
            if member_index is not None:
                resolved = self.get_spell_by_index_id(member_index.id)
        if resolved is None:
            raise RuntimeError(
                "[CONDUIT] Transfer-ownership could not resolve the source spell on this conduit."
            )
        return resolved

    def _resolve_spellbook_id_for_conduit(
            self,
            *,
            registry: "DevopsInformationRegistry",
            conduit: "Conduit",
    ) -> Optional[str]:
        """
        Resolve the owning spellbook id for one conduit (registry-first).

        Args:
            registry: Frame-local topology registry for ownership lookups.
            conduit: Conduit whose owning spellbook should be resolved.

        Returns:
            Optional[str]: The owning spellbook id when available.
        """
        spellbook_id = registry.get_spellbook_for_conduit(conduit._id)
        if spellbook_id:
            return spellbook_id
        spellbook = conduit._spellbook
        if spellbook is None:
            return None
        return spellbook._id

    def _collect_cluster_memberships(
            self,
            *,
            registry: "DevopsInformationRegistry",
            conduit_id: str,
            conduit_ids: Set[str],
            cluster_ids: Set[str],
            affected_identity_keys: Set[Tuple[str, str]],
    ) -> None:
        """
        Fold one conduit's cluster memberships into the transfer footprint.

        Purpose:
            A transfer touches every cluster the source/target belong to (the
            shared roots ripple across members), so the affected footprint must
            include those clusters and their members.

        Args:
            registry: Frame-local topology registry.
            conduit_id: Conduit whose memberships are folded in.
            conduit_ids: Participant conduit-id set being accumulated.
            cluster_ids: Cluster-id set being accumulated.
            affected_identity_keys: Affected identity-key set being accumulated.
        """
        resolved_cluster_ids = registry.get_clusters_for_conduit(conduit_id)
        for cluster_id in resolved_cluster_ids:
            cluster_ids.add(cluster_id)
            affected_identity_keys.add(("conduit_cluster", cluster_id))
            cluster_object = registry.get_object(
                owner_kind="conduit_cluster",
                owner_id=cluster_id,
            )
            if cluster_object is None:
                continue
            conduit_ids.update(cluster_object.get_members())

    def _collect_borrower_participants(
            self,
            *,
            registry: "DevopsInformationRegistry",
            borrowers: Iterable[Dict[str, object]],
            conduit_ids: Set[str],
            cluster_ids: Set[str],
            affected_identity_keys: Set[Tuple[str, str]],
    ) -> None:
        """
        Fold borrower participants discovered during preflight into the footprint.

        Args:
            registry: Frame-local topology registry for spellbook ownership.
            borrowers: Borrower descriptors from the read-only transfer preflight.
            conduit_ids: Participant conduit-id set being accumulated.
            cluster_ids: Cluster-id set being accumulated.
            affected_identity_keys: Affected identity-key set being accumulated.
        """
        for borrower in borrowers:
            borrower_type = borrower.get("type")
            if borrower_type == "contract":
                borrower_conduit_id = borrower.get("borrower_conduit_id")
                if not isinstance(borrower_conduit_id, str) or not borrower_conduit_id:
                    continue
                conduit_ids.add(borrower_conduit_id)
                affected_identity_keys.add(("conduit", borrower_conduit_id))
                affected_identity_keys.add(("conduit_ward", borrower_conduit_id))
                borrower_spellbook_id = registry.get_spellbook_for_conduit(
                    borrower_conduit_id
                )
                if borrower_spellbook_id:
                    affected_identity_keys.add(("spellbook", borrower_spellbook_id))
            elif borrower_type == "cluster":
                cluster_id = borrower.get("cluster_id")
                if isinstance(cluster_id, str) and cluster_id:
                    cluster_ids.add(cluster_id)
                    affected_identity_keys.add(("conduit_cluster", cluster_id))
                member_conduit_ids = borrower.get("member_conduit_ids")
                if not isinstance(member_conduit_ids, tuple):
                    continue
                for member_id in member_conduit_ids:
                    if not isinstance(member_id, str) or not member_id:
                        continue
                    conduit_ids.add(member_id)
                    affected_identity_keys.add(("conduit", member_id))
                    affected_identity_keys.add(("conduit_ward", member_id))
                    member_spellbook_id = registry.get_spellbook_for_conduit(member_id)
                    if member_spellbook_id:
                        affected_identity_keys.add(("spellbook", member_spellbook_id))

    def _normalize_borrower_metadata(
            self,
            borrowers: Iterable[Dict[str, object]],
    ) -> Set[str]:
        """
        Build a lightweight, stable borrower summary for request metadata.

        Purpose:
            Keep request metadata descriptive without embedding the full mutable
            preflight payload.

        Args:
            borrowers: Borrower descriptors from the read-only transfer preflight.

        Returns:
            Set[str]: Stable string summaries of borrower participants.
        """
        normalized: Set[str] = set()
        for borrower in borrowers:
            borrower_type = borrower.get("type")
            if borrower_type == "contract":
                borrower_conduit_id = borrower.get("borrower_conduit_id")
                if isinstance(borrower_conduit_id, str) and borrower_conduit_id:
                    normalized.add(f"contract:{borrower_conduit_id}")
            elif borrower_type == "cluster":
                cluster_id = borrower.get("cluster_id")
                if isinstance(cluster_id, str) and cluster_id:
                    normalized.add(f"cluster:{cluster_id}")
        return normalized
    #endregion Cluster API
    #region Meld

    def enable_meld(self) -> None:
        """
        Public API

        Enable meld execution for this conduit lineage.

        Purpose:
            Release any blocked meld calls and allow new melds to proceed.

        Contract:
            - Delegates to the local CreationGate for this conduit.
            - Gate governance is provided by DevOps CreationGateController.

        Raises:
            RuntimeError: If the Conduit has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        self._creation_gate.open()

    def disable_meld(self) -> None:
        """
        Public API

        Disable meld execution for this conduit lineage.

        Purpose:
            Block meld calls until enable_meld() is invoked.

        Contract:
            - Delegates to the local CreationGate for this conduit.
            - Gate governance is provided by DevOps CreationGateController.

        Raises:
            RuntimeError: If the Conduit has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        self._creation_gate.close()

    def meld(
            self,
            spell: Optional[Union[str, object]] = None,
            *,
            spell_id: Optional[str] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
            override: Optional[Union[dict, list, tuple]] = None,
            spell_index_id: Optional[str] = None,
    ) -> Optional[Any]:
        """
        Public API

        Direct spell activation facade for this Conduit.

        At the Conduit boundary, `meld` supports multiple root entry modes.
        Callers may resolve by:

        - `spell` as a **string** (treated as a human SpellName), or
        - `spell` as a **spell object** (class/function/Protocol), or
        - `spell_id` as the canonical machine identity, or
        - `spell_index_id` as a SpellIndex's id, naming the version the
          index has active, or
        - `spellframe` as a **frame/protocol** (or string frame key), or
        - an explicit spellframe/binding address.

        Call shape:
            `spell` is the human-facing positional parameter. A string such as
            `"MyService"` resolves by logical SpellName. Machine callers use
            keyword-only `spell_id=...`, which is forwarded positionally into
            the internal door's existing ID fast lane.

        These inputs are normalized and delegated to the underlying `Meld`
        instance, which resolves a concrete spell_id via SpellInputUtils.

        Resolution, reuse, and lifecycle behavior are delegated to
        the underlying Meld instance.

        In dynamic mode, this method uses the Conduit's CreationGate to control
        meld entry and track active meld tickets. In automatic mode, meld
        bypasses gate checks for a minimal hot path.

        Gate/ticketing behavior (dynamic mode only):
            - If the gate is terminally closed, raises immediately.
            - If the gate is disabled, blocks until re-enabled, then re-checks closure.
            - Registers a meld ticket for the duration of the call so the gate
              can track active work and drain safely during shutdown.

        Contract:
            - HUMAN AND MACHINE IDENTITIES ARE DISTINCT: positional strings are
              logical SpellNames; opaque SHA identities use `spell_id=`. Concrete
              spell objects and spellframe/binding addresses remain supported.
            - `spell_id=` is forwarded directly into the internal positional ID
              fast lane and never enters human-name normalization.
            - On an automatic conduit an id meld (plain, or with a non-empty dict
              override) is served here from the meld door's fast-door entry when
              every fast-door guard holds (2026-09-26); results are identical to
              the door's, and any miss continues in the door's id lane. A plain
              id meld of an existing-object spell returns its bound object there
              without calling the existing-creation door.
            - On an automatic conduit a meld by registered name (`meld("Name")`)
              or by class (`meld(spell=Cls)`) with no `spellframe` or
              `binding_name` is served the same way from the door's name/class
              registry (2026-09-27), with the same guards and arms; the entry is
              minted by the door after one successful meld of that shape, so
              results, errors and lifetimes are the door's. A miss, an unhashable
              `spell`, an instance or a callable as `spell` continue in the door.
            - GATING IS MODE-DEPENDENT: in dynamic mode entry runs through the
              creation gate and is ticketed; in automatic mode the gate is BYPASSED
              entirely for a minimal hot path. The same call therefore has different
              concurrency behaviour per frame posture.
            - A DISABLED GATE BLOCKS rather than failing: the call waits until the
              gate is re-enabled and then re-checks closure. A TERMINALLY CLOSED gate
              raises immediately. Distinguish the two - one is back-pressure, the
              other is refusal.
            - Resolution, reuse and lifetime are delegated to the Meld runtime and
              governed by the spell's `Existence`, not by this call.
            - BY INDEX ID (2026-11-28, TASK-2026-11-28-meld_by_spell_index_id,
              GitHub #346): `spell_index_id=` names a SpellIndex - one this
              conduit's Spellbook owns with an active version, or borrows through
              an index link - and the Spellbook answers it with the spell_id of
              the version the index has active; the meld then runs as
              `meld(spell_id=<that id>, override=...)`, so its results, errors,
              lifetimes and hooks are the id form's and it follows a notch. In
              dynamic mode the creation-gate ticket is held from before that read
              until the meld returns, so a notch cannot move the index between
              them. A call without `spell_index_id` runs the code it ran before,
              but the keyword costs every call its default: about 6 to 11 ns a
              warm automatic meld, measured (the SPEED NOTE at the entry test,
              which also records the `specialized_meld` split that would win it
              back).

        Args:
            spell:
                Human-facing target. Strings are logical SpellNames; classes,
                functions, and Protocols participate in key normalization.
            spell_id:
                Optional canonical SHA256 machine identity. Mutually exclusive
                with `spell` and delegated directly to the internal ID lane.
            spell_index_id:
                Optional SpellIndex id (its ULID) naming the version the index
                has active. Takes no other selector (`spell`, `spell_id`,
                `spellframe`, `binding_name`); `override` applies as for an id
                meld.
            spellframe:
                Optional spellframe / protocol / string frame key used for
                resolution. If provided, it becomes the primary frame key.
            binding_name:
                Optional binding name (string) associated with the
                spell. Used as the binding key during resolution.
            override:
                Optional per-call override payload (dict / list / tuple)
                passed through to Meld.meld for constructor/factory
                argument overrides.
        Returns:
            Any:
                The resolved component instance (reused or newly
                created) as returned by Meld.meld.

        Raises:
            RuntimeError:
                - If the Conduit has been cleaned.
                - If the underlying Meld instance is missing.
                - If the CreationGate is closed.
            ValueError:
                - If none of `spell`, `spell_id`, or `spellframe` are provided.
                - If both `spell` and `spell_id` are provided.
                - If `spell_index_id` is given with another selector.
            TypeError:
                - If `spell_id` is not a string when provided.
                - If `spell_index_id` is not a string when provided.
                - If `binding_name` is not a string when provided.
            KeyError:
                Propagated from Meld.meld when a spell_id cannot be
                resolved - its text names the version's SpellIndex when the id
                is a parked version - and from the Spellbook when no index it
                owns with an active version, or borrows, has the
                `spell_index_id`.
            NotImplementedError:
                Propagated from Meld.meld for spell types or
                existence modes not yet implemented.
            HookExecutionError:
                Propagated from Meld.meld if hook execution fails.
        """
        if self._cleaned:
            self.check_cleaned()
        # A meld by index id (#346) resolves the index to its active spell_id and melds that in an id lane.
        # SPEED NOTE (2026-11-28; 3.14t, the GIL off; the owner accepted the cost): the keyword is not free for the
        # calls that leave it out. CPython fills every keyword-only parameter a call omits from `__kwdefaults__` by a
        # dict lookup, so adding `spell_index_id` made each warm automatic meld 6 to 11 ns slower - an A/B against
        # 0.2.8316, five alternating rounds, medians: `meld(spell_id=)` 252.9 -> 262.9 ns, `meld(Cls)` 239.2 ->
        # 249.9, `meld('Name')` 239.3 -> 248.5, a `many` by id 292.2 -> 298.4 - while dynamic melds stayed within
        # the run-to-run spread. To win it back and more, the machine identities `spell_id` and `spell_index_id`
        # could move out of `meld` into a `specialized_meld(*, spell_id=None, spell_index_id=None, override=None)`,
        # leaving `meld` with `spell`, `spellframe`, `binding_name` and `override`: on bare functions of those shapes
        # the split saved 10 to 16 ns a name or class call and 8 to 14 ns an id call, an estimated 12 to 22 ns in
        # the doors (twice the one keyword's measured cost). It changes the id form's call shape - `meld(spell_id=)`
        # is the machine path the docs and tests use - so it waits for the owner's word. `SpellSpace.meld` carries
        # the same keyword and the same cost.
        if spell_index_id is not None:
            return self._meld_by_spell_index_id(spell_index_id, spell, spell_id, spellframe, binding_name, override)

        meld_component = self._meld
        # Warm automatic lanes (id lane 2026-09-26, name/class lane 2026-09-27): on an automatic
        # conduit a meld by id, by registered name or by class reads the meld door's success-only
        # entry here - ids from `_fast_meld_doors`, names and classes from `_fast_input_doors` -
        # saving the door frame, the name/class -> id lookup and keyword marshaling on a hit (id:
        # solo meld 209 -> 111 ns; name: 453 -> ~200 ns prototyped, both on 3.14t). The guard
        # ladder and both arms mirror `ConduitMeld.meld` exactly (`Meld._fast_meld_doors` lists
        # every reader); only guard reads sit inside the AttributeError try, so a constructor's
        # own AttributeError is never swallowed. An id miss continues in the door's positional id
        # lane; a name/class miss and every other call shape keep the path below, and the door
        # mints the name/class entry on success.
        if spellframe is None and binding_name is None and not self.__dynamic_environment__:
            fast_entry = None
            if spell is None:
                if type(spell_id) is str:
                    fast_entry = meld_component._fast_meld_doors.get(spell_id)
            elif spell_id is None:
                try:
                    fast_entry = meld_component._fast_input_doors.get(spell)
                except TypeError:
                    # Unhashable `spell` (never minted): the door resolves it uncached.
                    fast_entry = None
            if fast_entry is not None:
                (
                    door_spell,
                    captured_context,
                    captured_epoch,
                    existing_object_entry,
                ) = fast_entry
                fast_executor = None
                try:
                    if (
                        not meld_component._meld_hooks
                        and door_spell._door_epoch == captured_epoch
                        and door_spell._creation_context is captured_context
                        and not meld_component._spellbook._spellbook_validation_required
                    ):
                        # Slots are read per hit: hydration swaps them in place.
                        if override is None:
                            fast_executor = captured_context._no_overrides_instance_executor
                        elif type(override) is dict and override:
                            fast_executor = captured_context._overrides_executor
                except AttributeError:
                    # Cleaned spell/context: guard miss; the door decides.
                    fast_executor = None
                if fast_executor is not None:
                    if override is None:
                        if existing_object_entry:
                            # Existing object (2026-09-26): its door's whole body is this
                            # read, so it is done here without the door frame.
                            instance = door_spell.user_created_object
                        else:
                            instance = fast_executor(meld_component)
                    else:
                        instance = fast_executor(meld_component, override)[0]
                    spellbook = meld_component._spellbook
                    if spellbook._cache_emit_required:
                        spellbook._emit_cache_file_if_required()
                    return instance
            if spell is None and type(spell_id) is str:
                if override is None:
                    return meld_component.meld(spell_id)
                return meld_component.meld(spell_id, spell_override=override)

        if spell is not None and spell_id is not None:
            raise ValueError("meld accepts either `spell` or `spell_id`, not both.")

        internal_spell = spell
        internal_spell_name = None
        if spell_id is not None:
            internal_spell = spell_id
        elif isinstance(spell, str):
            internal_spell = None
            internal_spell_name = spell

        if self.__dynamic_environment__:
            creation_gate = self._creation_gate

            # Ticket-first admission (drain-race fix 2026-07-12): the gate
            # verb acquires a VISIBLE ticket before validating state, so a
            # concurrent freeze-and-drain can never observe zero tickets
            # while this meld is between its check and its registration.
            # Raises the closed refusal itself; parks through temporary
            # freezes. On return this thread HOLDS the ticket.
            creation_gate.admit_ticket()
            # The note that `CreationGate.calling_thread_is_inside` looks for: this thread holds a ticket now.
            entered_gate = creation_gate
            try:
                # The internal door keeps its optimized positional ID spine;
                # the public facade has already separated human and machine inputs.
                return meld_component.meld(
                    internal_spell,
                    spell_name=internal_spell_name,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    spell_override=override,
                )
            finally:
                creation_gate.unregister_ticket()

        # The internal door keeps its optimized positional ID spine; the public
        # facade has already separated human and machine inputs.
        return meld_component.meld(
            internal_spell,
            spell_name=internal_spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
            spell_override=override,
        )

    def _meld_by_spell_index_id(
            self,
            spell_index_id: object,
            spell: Optional[object],
            spell_id: Optional[str],
            spellframe: Optional[object],
            binding_name: Optional[str],
            override: Optional[Union[dict, list, tuple]],
    ) -> Optional[Any]:
        """
        Internal

        Meld the version a SpellIndex has active, named by the index's id: `meld(spell_index_id=...)`.

        Purpose:
            The cold half of the index form (TASK-2026-11-28-meld_by_spell_index_id, GitHub #346), kept out of
            `meld` so its warm lanes carry only the keyword and its entry test (their measured cost is the SPEED
            NOTE in `meld`). The conduit's Spellbook answers the index id
            with the spell_id of the version the index has active (`Spellbook._selected_spell_id_for_index_id`),
            and the meld continues as a meld of that spell_id.

        Contract:
            - Refuses a call that gives `spell`, `spell_id`, `spellframe` or `binding_name` beside the index id
              (ValueError), or a non-str id (TypeError), before anything is read
              (`Meld._check_spell_index_id_call`).
            - Automatic conduit: reads the spell_id, then `meld(spell_id=..., override=...)` - the warm id lane,
              and on a miss the door's id lane.
            - Dynamic conduit: takes the creation-gate ticket before the read and holds it until the door's id
              lane returns, as a name meld holds it across its resolution; the id lane is called directly, since
              re-entering `meld` would take a second ticket.
            - Results, errors, lifetimes and hooks are the id lane's.

        Args:
            spell_index_id: The SpellIndex id (its ULID).
            spell: The `spell` the caller passed; refused unless None.
            spell_id: The `spell_id` the caller passed; refused unless None.
            spellframe: The `spellframe` the caller passed; refused unless None.
            binding_name: The `binding_name` the caller passed; refused unless None.
            override: Optional override payload, applied as for an id meld.

        Returns:
            Any: What a meld of the index's active spell_id returns.

        Raises:
            ValueError: If another selector is given with `spell_index_id`.
            TypeError: If `spell_index_id` is not a string.
            KeyError: If the Spellbook answers no index of that id; the id lane's KeyError otherwise.
            RuntimeError: If the creation gate is closed (dynamic); anything the id lane raises.

        Threading:
            Dynamic: one creation-gate ticket from before the read until the id lane returns - a notch drains the
            gate before it parks and promotes, so it cannot move the index between the read and the meld; the gate
            parks this call through a freeze and raises once closed. Automatic: no gate, as every automatic meld.
            The Spellbook's read takes no lock.
        """
        meld_component = self._meld
        meld_component._check_spell_index_id_call("meld", spell_index_id, spell, spell_id, spellframe, binding_name)
        if self.__dynamic_environment__:
            creation_gate = self._creation_gate
            creation_gate.admit_ticket()
            # The note that `CreationGate.calling_thread_is_inside` looks for: this thread holds a ticket now.
            entered_gate = creation_gate
            try:
                selected_spell_id = meld_component._spellbook._selected_spell_id_for_index_id(spell_index_id)
                if override is None:
                    return meld_component.meld(selected_spell_id)
                return meld_component.meld(selected_spell_id, spell_override=override)
            finally:
                creation_gate.unregister_ticket()
        selected_spell_id = meld_component._spellbook._selected_spell_id_for_index_id(spell_index_id)
        return self.meld(spell_id=selected_spell_id, override=override)

    # Machine identity remains explicit at the public boundary via `spell_id=`;
    # this facade forwards it positionally into the internal ID fast lane.

    def managed_spell_meld(
            self,
            spell: Optional[Union[str, object]] = None,
            *,
            spell_id: Optional[str] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
            override: Optional[Union[dict, list, tuple]] = None,
            spell_index_id: Optional[str] = None,
    ) -> ManagedSpellLease[Any]:
        """
        Public API

        Meld one managed spell and return its object as a lease that gives it back.

        Purpose:
            The meld-plus-release form of `Existence.managed_spell_quantity`
            (managed_spell_quantity S5, 2026-10-15):
            `with conduit.managed_spell_meld(Logger) as logger:` leases a pooled
            object and puts it back when the block exits, as
            `ReleaseManagedSpell().release(logger)` would.

        Contract:
            - Takes `meld`'s inputs - a SpellName string, a class, `spell_id=`,
              `spell_index_id=`, or a spellframe/binding address - and resolves
              the target as `meld` does: an index id names the version the index
              has active, through this conduit's Spellbook (#346). A target of
              any other existence is refused before anything is melded or leased.
            - The pool is the resolved version's pool in its owner root's store,
              read before the meld; a version with no owner store, or a store
              without that pool, is refused with the missing-pool error.
            - The object comes from a meld of the resolved version by id: an
              idle object, else one built into a place the pool reserves
              (limited_quantity and queue apply their mode there).
            - The lease releases once (`release()`, or the end of the `with`
              block, which never suppresses the block's exception). Nothing
              releases it otherwise: an object never released holds its place
              until its root is torn down.
            - With `override`, keys on the managed spell's own parameters build
              a fresh object the pool never counted; the lease still puts it
              into the pool when released, as releasing any object of the class
              does.

        Args:
            spell:
                A SpellName string, or the managed class.
            spell_id:
                The managed version id; exclusive with `spell`.
            spellframe:
                Optional spellframe used for resolution.
            binding_name:
                Optional binding name used for resolution.
            override:
                Optional override payload passed to the meld.
            spell_index_id:
                Optional SpellIndex id naming the version the index has active;
                takes no other selector.

        Returns:
            ManagedSpellLease:
                The leased object (`.object`, or the `with` target) and its pool.

        Raises:
            ValueError:
                When both `spell` and `spell_id` are given, `spell_index_id` is
                given with another selector, no identity is given, or the target
                is not `Existence.managed_spell_quantity`.
            TypeError:
                When `spell_id` or `spell_index_id` is not a string.
            KeyError:
                When no spell resolves, or no index of the Spellbook has the
                `spell_index_id`.
            MeldExecutionError:
                When the version has no pool to lease from; the pool's
                ManagedSpellExhaustedError (limited_quantity at its limit, queue
                at its timeout); anything the meld raises.
            RuntimeError:
                When the conduit is cleaned, or the pool was torn down with its
                root.
        """
        if self._cleaned:
            self.check_cleaned()
        if spell_index_id is not None:
            # By index id (#346): the Spellbook answers the index's active spell_id, which resolves as a spell_id.
            self._meld._check_spell_index_id_call(
                "managed_spell_meld", spell_index_id, spell, spell_id, spellframe, binding_name
            )
            spell_id = self._meld._spellbook._selected_spell_id_for_index_id(spell_index_id)
        if spell is not None and spell_id is not None:
            raise ValueError("managed_spell_meld accepts either `spell` or `spell_id`, not both.")
        if spell_id is not None and type(spell_id) is not str:
            raise TypeError(f"managed_spell_meld `spell_id` must be a string; got {type(spell_id).__name__}.")
        internal_spell = spell
        internal_spell_name = None
        if spell_id is not None:
            internal_spell = spell_id
        elif isinstance(spell, str):
            internal_spell = None
            internal_spell_name = spell
        target = self._meld._resolve_spell(
            spell=internal_spell,
            spell_name=internal_spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
        )
        existence = target.existence
        if existence is not Existence.managed_spell_quantity:
            raise ValueError(
                f"managed_spell_meld leases a managed spell; '{target.spell_name}' is {existence.name}. "
                "Meld it with meld(), or bind it with existence=Existence.managed_spell_quantity."
            )
        try:
            pool = target._owner_creations.get_managed_quantity(target.spell_id)
        except AttributeError:
            # No owner store (the version was never stamped), or a store retired with its root.
            pool = None
        if pool is None:
            # Imported here, as the other cold-path imports of this module are:
            # the lowering's helpers own the one missing-pool message.
            from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.site_plan_lowering import (
                SitePlanRuntimeHelpers,
            )

            SitePlanRuntimeHelpers.raise_missing_managed_pool(target)
        obj = self.meld(spell_id=target.spell_id, override=override)
        return ManagedSpellLease(obj, pool)

    def purge(
            self,
            spell: Optional[Union[str, object]] = None,
            *,
            spell_id: Optional[str] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
            purge_all: bool = True,
    ) -> int:
        """
        Purge a registered target's retained creations through this conduit.

        Purpose:
            Expose targeted disposal without ending the conduit or removing the
            binding. Identity normalization mirrors this facade's meld method.

        Contract:
            - Delegates discovery and authority to the owned ConduitMeld door.
            - Many and per-conduit creations are local. Unique requires the
              binding owner, lineage the lineage root, and cluster its leader.
            - Never redirects into an active SpellSpace; use that space's purge.
            - Preserves the binding, compiled context, conduit and pools.
            - A spell_id reaches any version this conduit can see - its Book's own
              or a borrowed copy, active or parked - so a version a notch parked is
              purged without a notch back; every other selector names the version
              an index has active, as meld does.

        Args:
            spell:
                Logical name, class/function reference or application instance.
                An instance is inspected for its class before ordinary lookup.
                The original reference is retained for single-object removal.
            spell_id:
                A version's spell_id, mutually exclusive with spell. It names
                exactly that version - active or parked, this conduit's Book's own
                or a borrowed copy - and its entries in the authorized store.
            spellframe:
                Optional frame/type used by ordinary binding discovery.
            binding_name:
                Optional named binding within the selected frame.
            purge_all:
                True removes all retained target entries. False requires an
                instance as spell and removes only that object from the store.

        Returns:
            int:
                Removed creation count; zero when no matching entry is retained
                in the authorized store. Untracked many results cannot be purged.

        Raises:
            ValueError:
                If selectors conflict, no target is supplied, or single-object
                removal is requested without an instance.
            KeyError:
                If no version this conduit can see carries the spell_id, or normal
                meld discovery cannot find the binding.
            RuntimeError:
                If cleaned, the cluster is inert, this conduit lacks authority, or a
                `unique` version has no owner store.
            TypeError:
                If purge_all is not a bool.
            ExceptionGroup:
                Disposal failures after selected entries have been removed.

        Threading / Concurrency:
            Creations coordinates removal with the existing creation writer
            locks and runs disposal after releasing them. This call does not
            drain in-flight resolution or perform an ownership transaction.

        Lifecycle / Cleanup:
            Existing application references remain valid Python references;
            they are not rewritten or revoked. Supplied objects also remain on
            their registration. Scope ownership must remain live for this call.
        """
        self.check_cleaned()
        if spell is not None and spell_id is not None:
            raise ValueError("purge accepts either `spell` or `spell_id`, not both.")
        internal_spell = spell
        internal_spell_name = None
        if spell_id is not None:
            internal_spell = spell_id
        elif isinstance(spell, str):
            internal_spell = None
            internal_spell_name = spell
        return self._meld.purge(
            internal_spell,
            spell_name=internal_spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
            purge_all=purge_all,
        )

    def meld_existing_spell(
            self,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[Union[str, object]] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
    ) -> Any:
        """
        Public API

        Return an already-existing live object for one resolved spell.

        Purpose:
            Expose the cold-path reuse-only runtime operation without adding
            branches to the hot `meld(...)` path.

        Contract:
            - The pre-resolved counterpart to `meld`: it skips input normalization
              because the spell is already identified, and is the path used when a
              caller already holds the object.
            - Shares `meld`'s gate behaviour exactly - ticketed through the creation
              gate in dynamic mode, bypassed in automatic mode - so the same
              blocking-versus-raising distinction applies.

        Args:
            spell_name:
                Logical spell name (string). When provided without an explicit
                `spell` or `spellframe`, this is treated as the name-based key
                for resolution.
            spell:
                Primary spell identifier as spell id string or spell object.
            spellframe:
                Optional spellframe / protocol / string frame key used for
                resolution.
            binding_name:
                Optional binding name associated with the spell.

        Returns:
            Any: Existing live runtime object for the resolved spell.

        Raises:
            RuntimeError:
                - If the Conduit has been cleaned.
                - If the underlying `Meld` instance is missing.
                - If the CreationGate is closed.
            ValueError:
                If the resolved spell is not currently live.
            RuntimeError:
                If the lifecycle does not support deterministic
                existing-object retrieval.
        """
        self.check_cleaned()

        meld_component = self._meld

        if self.__dynamic_environment__:
            creation_gate = self._creation_gate

            # Ticket-first admission (drain-race fix 2026-07-12): visible
            # ticket before state validation - see CreationGate.admit_ticket.
            creation_gate.admit_ticket()
            # The note that `CreationGate.calling_thread_is_inside` looks for: this thread holds a ticket now.
            entered_gate = creation_gate
            try:
                return meld_component.meld_existing_spell(
                    spell_name=spell_name,
                    spell=spell,
                    spellframe=spellframe,
                    binding_name=binding_name,
                )
            finally:
                creation_gate.unregister_ticket()

        return meld_component.meld_existing_spell(
            spell_name=spell_name,
            spell=spell,
            spellframe=spellframe,
            binding_name=binding_name,
        )

    def has_live_creation(
            self,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[Union[str, object]] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
    ) -> bool:
        """
        Public API

        Resolve a spell through the same identity path as `meld(...)`, but
        only report whether a live creation already exists.

        Purpose:
            Provide one no-create runtime probe that later static-access code
            can use to decide whether an object is already available without
            entering the meld creation path.

        Contract:
            - Mirrors the root identity inputs accepted by `meld(...)`, with one
              difference: a spell_id given as `spell` names exactly that version,
              active or parked, this conduit's Book's own or a borrowed copy, so a
              version a notch parked is answered for without a notch back.
            - Delegates all lookup and existence semantics to the owned
              `Meld` instance.
            - Never creates, registers, links, or mutates objects.
            - Does not interact with the dynamic creation gate, because the
              method is observational only.

        Args:
            spell_name:
                Optional logical spell name for name-based resolution.
            spell:
                Optional spell id string or spell object used for resolution.
            spellframe:
                Optional spellframe / protocol / frame key used for
                resolution.
            binding_name:
                Optional binding name used for lookup-key resolution.

        Returns:
            bool: True when the resolved spell already has a live creation in
            the relevant runtime scope.

        Raises:
            RuntimeError:
                If the Conduit has been cleaned or the underlying `Meld`
                instance is unavailable, or if the spell must be built from a
                spellspace, so that no store of this conduit can answer.
            ValueError:
                If none of `spell_name`, `spell`, or `spellframe` are
                provided.
            KeyError:
                Propagated from `Meld` when a spell cannot be resolved: for a
                spell_id, when no version this conduit can see carries it.
        """
        self.check_cleaned()
        meld_component = self._meld
        if meld_component is None:
            raise RuntimeError("Meld component is unavailable.")
        return meld_component.has_live_creation(
            spell_name=spell_name,
            spell=spell,
            spellframe=spellframe,
            binding_name=binding_name,
        )

    def describe_live_creation_status(
            self,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[Union[str, object]] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Public API

        Resolve a spell through the same identity path as `meld(...)`, but
        return structured live-creation status for this conduit context.

        Purpose:
            Provide a richer diagnostic/runtime query surface over the same
            no-create probe used by `has_live_creation(...)`.

        Contract:
            - Mirrors the root identity inputs accepted by `meld(...)`, with one
              difference: a spell_id given as `spell` names exactly that version,
              active or parked, this conduit's Book's own or a borrowed copy, and
              the payload's `spell_id` is that version's.
            - Delegates all lookup and existence semantics to the owned
              `Meld` instance.
            - Never creates, registers, links, or mutates objects.
            - Reports the query as scoped to this conduit context.

        Args:
            spell_name:
                Optional logical spell name for name-based resolution.
            spell:
                Optional spell id string or spell object used for resolution.
            spellframe:
                Optional spellframe / protocol / frame key used for
                resolution.
            binding_name:
                Optional binding name used for lookup-key resolution.

        Returns:
            Dict[str, Any]: Structured live-creation status payload.

        Raises:
            RuntimeError:
                If the Conduit has been cleaned or the underlying `Meld`
                instance is unavailable, or if the spell must be built from a
                spellspace, so that no store of this conduit can answer.
            ValueError:
                If none of `spell_name`, `spell`, or `spellframe` are
                provided.
            KeyError:
                Propagated from `Meld` when a spell cannot be resolved: for a
                spell_id, when no version this conduit can see carries it.
        """
        self.check_cleaned()
        meld_component = self._meld
        if meld_component is None:
            raise RuntimeError("Meld component is unavailable.")
        return meld_component.describe_live_creation_status(
            spell_name=spell_name,
            spell=spell,
            spellframe=spellframe,
            binding_name=binding_name,
        )

    def describe_spells_in_conduit(self) -> list[dict[str, Any]]:
        """
        Public API

        Return a user-facing dump of spell targeting details visible through
        this conduit's Spellbook.

        Purpose:
            Expose the Spellbook-owned ACL-authoring dump on the conduit
            surface so advanced Rift and conduit users can inspect the visible
            spell set without reaching into the Spellbook directly.

        Contract:
            - Delegates to the owned `Spellbook`.
            - Returns detached dictionaries only.
            - Does not create, mutate, or resolve objects.

        Returns:
            list[dict[str, Any]]:
                Spell targeting details currently visible through this
                conduit's Spellbook.

        Raises:
            RuntimeError:
                If the Conduit has been cleaned or the underlying Spellbook is
                unavailable.
        """
        self.check_cleaned()
        spellbook = self._spellbook
        if spellbook is None:
            raise RuntimeError("Spellbook is unavailable.")
        return spellbook.describe_spells_in_spellbook()



    #endregion Meld
    #region Conduit Ward API
    def link(self, target_conduit: "Conduit") -> bool:
        """
        Public API

        Attempts to establish a link between this Conduit and a `target_conduit`.

        Linking is only allowed if the world is in dynamic mode. This process initiates a contract
        relationship between the two conduits based on the current policy.

        Admission:
            The link is admitted through the frame-owned change-control
            transaction mediator as a self-admitted `link` transaction (the
            same shape `sever_link` uses for `unlink`): the transaction is
            started before the ward mutation, the ward mutation runs inside
            the transaction window under the conduit lock, and the
            transaction ends with `success=False` when the mutation raises.

        On success, the following hook will be fired on this Conduit (if configured):

            - "on_conduit_post_link(self, target_conduit)"

        Contract:
            - NORMAL CONDUITS ONLY and DYNAMIC MODE ONLY; both are refused before any
              transaction is opened.
            - THE CHEAP GUARDS RUN BEFORE ADMISSION - self-link, lesser target, and
              cross-frame target are all rejected before the transaction starts, so
              an invalid link never consumes a transaction window.
            - Self-admitted `link` transaction, the same shape `sever_link` uses for
              `unlink`: started before the ward mutation, the mutation runs inside the
              window under the conduit lock, and the transaction ends with
              `success=False` if the mutation raises.
            - Fires `on_conduit_post_link` only on success.

        Args:
            target_conduit (Conduit): The target Conduit to link to.

        Returns:
            bool: True if the linking process succeeds.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If dynamic environment is not enabled.
            RuntimeError: If change-control admission is denied by the mediator.
            TypeError: If `target_conduit` is not an `Conduit` instance.
            RuntimeError: If the target conduit does not have a valid creation context.
            RuntimeError: If linking this conduit to itself (guarded before
                transaction admission; the link strategy requires two
                distinct participants).
            RuntimeError: If the target is a lesser conduit (guarded before
                transaction admission; lineage attachment is not a peer link).
            RuntimeError: If the target conduit belongs to a different `AethericFrame`.
        """
        self.check_cleaned()
        if self._conduit_state is not ConduitState.normal:
            self._logger.error("link called when conduit is not normal", "link")
            raise RuntimeError("Only normal conduits can manage link services.")
        if self._transaction_blocked_for_current_posture(
                "link",
        ):
            self._logger.error("link denied by current frame posture", "link")
            raise RuntimeError(
                "[CONDUIT] Linking is disabled for the current frame posture."
            )
        if not self.__dynamic_environment__:
            self._logger.error("link in non-dynamic env", "link")
            raise RuntimeError("Dynamic environment is not enabled. Cannot manage link services.")
        if not isinstance(target_conduit, Conduit):
            self._logger.error("link target not Conduit-compatible", "link")
            raise TypeError(f"Expected Conduit-compatible object, got {type(target_conduit).__name__}")
        if not target_conduit._id:
            self._logger.error("link target has no valid creation context", "link")
            raise RuntimeError("Target conduit does not have a valid creation context.")
        # Identity guardrails fire BEFORE transaction admission: the link
        # strategy requires two DISTINCT participant conduits, so a
        # self-link can never be admitted and would otherwise surface as an
        # admission-plane error instead of this guardrail; a lesser target
        # would open a pointless transaction window just to be refused by
        # the ward. The ward re-checks both at the mutation site.
        if target_conduit._id == self._id:
            self._logger.error("link: self-link attempt", "link")
            raise RuntimeError("Cannot link a conduit to itself.")
        if target_conduit._conduit_state is ConduitState.lesser:
            self._logger.error("link: target is lesser conduit", "link")
            raise RuntimeError(
                "Cannot link to a lesser conduit. Use _link_lesser_conduit instead."
            )

        with self.transaction(ChangeTransactionType.LINK, conduits=[self, target_conduit]):
            with self._lock:
                linked = self._conduit_ward._link(target_conduit)

        if linked:
            # Fire post-link hook with both ends of the relationship.
            if (
                (self._local_conduit_hooks and self._local_conduit_hooks.get("on_conduit_post_link"))
                or (self._conduit_hooks and self._conduit_hooks.get("on_conduit_post_link"))
            ):
                self._fire_conduit_hooks(
                    "on_conduit_post_link",
                    self,
                    target_conduit,
                )
            self._publish_conduit_record_to_nexus()
            if (
                target_conduit._nexus_publish_enabled
                and target_conduit._conduit_state is ConduitState.normal
            ):
                target_conduit._nexus._publish_conduit_record(target_conduit)
            # Record: the initiator's outbound topology changed; re-emit
            # its twin so link_targets carries the new edge, and record the
            # freshly created (or re-found) contract relationship itself.
            self._emit_conduit_twin()
            if self._crystallizer.activated:
                self._emit_contract_record_for(target_conduit)

        return linked

    def notch_spell(
            self,
            *,
            spell_index: Any,
            spell: Any = None,
            spell_id: Optional[str] = None,
            change_reason: SpellStateChangeReason = SpellStateChangeReason.selected_different_spell,
            validate: bool = True,
    ) -> Any:
        """
        Public API

        Conduit facade for a SpellIndex notch: make one version of an index its
        active (resolvable) member. This conduit admits the `notch` change-control
        transaction and the owning Spellbook makes the switch inside the held window.

        Purpose:
            Promote a staged version - the notch in stage -> notch -> meld - or go back
            to a parked one. Name it by `spell_id`, the spell_id `bind` or
            `bind_inactive` returned, or by its Spell object.

        Contract:
            - DYNAMIC MODE ONLY; refused on an automatic frame.
            - EXACTLY ONE TARGET: `spell_id` or `spell`. A `spell_id` is resolved inside
              this call to the exact spell this conduit's Spellbook owns, active or parked -
              the spell `get_spell_by_spell_id` returns for it (until 0.2.8253
              `get_spell_by_id` answered a parked spell_id with the index's ACTIVE spell).
            - THE TARGET IS CHECKED before the transaction starts and again inside the
              held window: it must be a version this conduit's Spellbook owns and a member
              of `spell_index`. The second check runs under the notch seal (the Spellbook
              and its conduits claimed EXCLUSIVE), so no other index operation admitted
              through the mediator can move the target between that check and the switch.
              `cleanup_spell` takes no transaction, so the Spellbook's seam checks the target
              once more under its own lock and refuses one disposed, moved or being disposed
              meanwhile (0.2.8285, TASK-2026-10-16-notch_seam_checks_incoming_before_parking;
              corrected 2026-11-08: this said no other index operation could move it). A
              refused call changes nothing.
            - REPOINTS THE ACTIVE MEMBER of an existing index - it does not create, bind or
              remove anything. The previous member stays in the index, parked, and a
              notch back by its spell_id restores it.
            - Notching to the index's active version is a no-op: nothing moves and no
              borrower is touched.
            - A VERSION THAT FAILS ITS STRUCTURAL CHECK STAYS ACTIVE AND BROKEN (0.2.8334,
              C15 of GitHub #209; the owner's direction of 2026-12-13): with `validate`
              True, the default, the version is checked (phases 1-4) inside the held
              window once it is active - every time, fresh, whatever it remembers (the
              owner's direction of 2026-12-14; until then only a version never compiled
              was checked) - while the frozen creation gates keep every other meld of the
              sealed conduits waiting. When the check fails, nothing is undone: the
              version stays active, claimed, routed and published for this conduit's
              Spellbook, the borrowers follow it, the notch is journaled and commits, and
              then this call raises SpellbookValidationError naming the version to notch
              back to. The version's melds raise that error too; notching back restores
              the version it replaced. Mapping a change ahead and rolling it back is the
              caller's job. From 0.2.8262 to 0.2.8333 such a notch was refused with
              nothing moved (2026-10-19).
            - WITH `validate=False` THE NOTCH RUNS NO PHASES 1-4, neither at the notch nor
              at its commit (the commit validator compiles nothing for a notch since
              0.2.8334): the version is active unchecked, its lineage gated as after any
              notch, so its first meld - or `validate_resolution()` - checks it, and this
              call never raises for a broken version. For a caller that notches several
              times and validates once, or activates a version it knows is broken to
              salvage it.
            - A NOTCH NEVER MOVES THE INDEX'S ADDRESS (2026-10-25): every version of an
              index is bound at the index's address, so the switch moves the address's
              claim from the outgoing version to the incoming one. An address another
              spell holds - another index's active version of this Spellbook (a version
              split off with `remove_from_spell_index` while its source still serves the
              address) or another Spellbook's spell - refuses the notch with a
              RuntimeError naming the holder, before anything moves.
            - Inside the window, after the switch and the check (design 2, 0.2.8275;
              corrected 2026-12-13: this said after the window), every linked peer parks its
              copy of the outgoing version, a peer holding a parked copy of the incoming
              version (a grant of that version) has it made active again, and index-link
              borrowers move to the new one. The consumers of every copy that changed are
              marked and revalidate at their next meld; objects already built keep what they
              were built with (rule 2, 2026-10-16). A fan-out that fails aborts the window:
              the switch and the fan-out are undone and the error is raised as it is.
            - The default `change_reason` is `selected_different_spell`, which records
              an ordinary selection rather than a mutation. Pass a mutation reason
              explicitly when that is what happened, because this default will
              otherwise misattribute the change in the state history.
            - Admitted as a `notch` change-control transaction by this conduit, so it
              participates in change control rather than bypassing it.
            - RECORDED (0.2.8335, patch incidents_and_change_records_2026_12_15): the
              transaction's metadata carries `change_reason` as its str value, which the
              notch's change record keeps as `why`, and the NOTCH request id is handed to
              the Spellbook as the notch's change id, which the incident it opens carries -
              `validation_required` for a version that passed its check or ran none,
              `spell_broken` for one that failed it (a Nexus room's `devops_list_incidents`).

        Args:
            spell_index: The SpellIndex whose active member is switched.
            spell: The spell to make active, as a Spell object; exclusive with `spell_id`.
            spell_id: The spell_id of the spell to make active, as `bind` or
                `bind_inactive` returned it; exclusive with `spell`.
            change_reason: Why the active member was repointed; defaults to
                `selected_different_spell` (general selection, not a mutation).
            validate: Whether the notch checks the version it makes active (phases 1-4,
                fresh) and raises after the commit when it is broken; True by default.
                False runs no check (the owner's direction of 2026-12-14).

        Returns:
            Any: The now-active Spell, as `spell` or `spell_id` named it.

        Raises:
            SpellbookValidationError: When the version fails its structural check, raised after
                the notch has committed: the version is active and broken for this Spellbook
                and its borrowers. The first line says so and names the version to notch back
                to (or that the index had no active version before it); the validation report
                follows.
            ValueError: When both or neither of `spell` and `spell_id` are given; when the
                spell is not owned by this conduit's Spellbook (a spell_id nothing here
                bound, a disposed spell, another Book's spell); when it belongs to another
                SpellIndex.
            TypeError: When `spell_id` is not a string, or a string is given as `spell`; when
                `validate` is not a bool. Each before anything starts.
            RuntimeError: If the Conduit is cleaned, the frame is not dynamic, or the
                Conduit has no owning Spellbook; when another spell holds the index's
                address (the message names its spell_id and the remedy; nothing moved);
                when it is called from inside a meld that it has to wait for, by a
                constructor, a factory or a hook - at once, with nothing changed
                (0.2.8357, GitHub #473; until then it failed after 30 seconds);
                and whatever the transaction or the switch raises, including a reversal
                of an aborted notch that fails (a Melder bug; the message names both
                versions). After the notch has committed, when MutationResearch refused
                to record it: the version is active, the borrowers have followed, and
                the message says so, why, and what to do (0.2.8367, GitHub #402; until
                then the borrowers were moved back, and neither side could meld it).
            BaseException: An error the borrower fan-out raises, one that keeps the check
                from running, or an interrupt such as KeyboardInterrupt (0.2.8357, GitHub #483),
                as it is, after the notch and the fan-out were undone.

        Example:
            # ReportService edited: the same class name and binding as the index's versions.
            id_v2 = conduit.bind_inactive(spell=ReportService, spell_index=index, existence="unique")
            conduit.notch_spell(spell_index=index, spell_id=id_v2)
            conduit.meld(spell_id=id_v2)    # the edited ReportService
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            self._logger.error(
                "notch_spell called in non-dynamic env",
                "notch_spell",
            )
            raise RuntimeError(
                "Dynamic environment is not enabled. SpellIndex notch requires dynamic mode."
            )
        if self._spellbook is None:
            raise RuntimeError("[CONDUIT] No owning Spellbook for notch_spell.")
        if not isinstance(validate, bool):
            raise TypeError(
                f"notch_spell(validate=...) takes a bool; got {type(validate).__name__}. Pass True to check the "
                "version the notch makes active (the default) or False to leave the check to its first meld."
            )
        # Resolve the target - by spell_id or by object - and check it before anything starts.
        # The resolved Spell is rebound to `spell`, so everything below reads one object
        # whichever form named it.
        spell = self._resolve_notch_target(spell_index=spell_index, spell=spell, spell_id=spell_id)
        mediator = self._get_required_transaction_mediator()
        metadata: Dict[str, Any] = {
            "origin_surface": "conduit.notch_spell",
            "spellbook_id": self._spellbook._id,
            "owner_conduit_id": self._id,
            "spell_index_id": spell_index._id,
            "spell_id": spell.spell_id,
            "binding_key": spell._key,
            # The caller's reason, as its str value: the notch's change record carries it as `why` (0.2.8335).
            "change_reason": str(change_reason),
            # Runtime-freeze facade (patch notch_conduit_gate_freeze_2026_07_12,
            # unelect precedent): the notch strategy's on_start quiesces the
            # sealed conduits' CreationGates through this DevOps facade so no
            # in-flight meld/validator can straddle the active-member repoint;
            # on_end reopens on every exit path via root finalize.
            "conduit_lineage_gate_ops": (
                self._aetheric_frame.dev_ops_manager.conduit_lineage_gate_ops
            ),
            # Design 2: the lineage roots of the peers the borrower fan-out walks join the
            # notch's seal and freeze, so each of them is parked while it is moved.
            "linked_root_conduit_ids": tuple(sorted(
                {
                    peer._root_conduit_id
                    for peer in (self._conduit_ward._get_links() if self._conduit_ward is not None else ())
                    if peer is not None and peer is not self
                }
            )),
        }
        # From inside a meld of one of these lineages, the notch would wait for itself. This comes before the claims of
        # another change can keep it waiting (0.2.8357, GitHub #473).
        metadata["conduit_lineage_gate_ops"].refuse_calling_thread_inside(
            (self._id, *metadata["linked_root_conduit_ids"])
        )
        # The index's current active member is the outgoing spell. The conduit
        # admits the notch (it owns the change-control envelope); the owning
        # spellbook performs the local switch inside the held window; then this
        # conduit -- the only thing that knows about links -- walks its peers so
        # each borrower's spellbook parks its now-stale borrowed copy and makes a
        # parked copy of the incoming version active again.
        outgoing_id = spell_index.selected_spell_id
        # The NOTCH session: its request id is the notch's change id, which the Book's notch incident carries.
        session = mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.NOTCH,
            metadata=metadata,
        )
        # Design 2 (TASK-2026-10-16-order_inflight_borrower_melds_against_notch_fanout): the
        # borrower fan-out runs INSIDE the transaction window, as `_notch_spell`'s after-switch
        # hook, while every linked lineage's CreationGate is parked - a borrower meld cannot run
        # between the park and the reactivation. A fan-out error undoes the whole notch: the
        # Spellbook reverts its switch, then `_undo_borrower_fan_out` moves the borrowers back.
        fan_out_started = [False]

        def _fan_out_to_borrowers() -> None:
            fan_out_started[0] = True
            self._deactivate_borrowed_spell(outgoing_id)
            # Outgoing first, so no peer holds two active copies under one key. A version
            # grant parked by an earlier notch away comes back here (D3, 2026-10-16); the
            # peer Book's reactivation marks the copy's consumers for revalidation.
            self._activate_borrowed_spell(spell.spell_id)
            # Index-link receivers follow the index's selected spell: move their subscription head
            # to the new active member (park old, activate new) via the ward.
            self._conduit_ward._emit_index_notch(spell_index, outgoing_id, spell.spell_id)

        fan_out = outgoing_id is not None and outgoing_id != spell.spell_id
        try:
            # Check the target again under the notch seal: an index operation that ran
            # between the check above and admission may have moved it, and none can run
            # from here to the switch.
            self._owned_notch_target(spell_index=spell_index, spell_id=spell.spell_id, spell=spell)
            # A borrower fan-out that fails, or a check that cannot run, raises here with the switch
            # already undone by the Spellbook; the transaction then ends as failed (design 2). A version
            # that fails its structural check does not raise here: the notch stands and the check's
            # report comes back (C15 of GitHub #209, 0.2.8334; from 2026-10-19 to 0.2.8333 it raised
            # here with the switch undone).
            check_error = self._spellbook._notch_spell(
                spell_index=spell_index,
                spell=spell,
                change_reason=change_reason,
                after_switch=_fan_out_to_borrowers if fan_out else None,
                validate=validate,
                change_id=session.request.request_id,
            )
        except BaseException:
            # An interrupt undoes the notch as any error does, and goes on (0.2.8357, GitHub #483).
            try:
                if fan_out_started[0]:
                    self._undo_borrower_fan_out(spell_index, outgoing_id, spell.spell_id)
            finally:
                mediator.end_transaction(expected_type="notch", success=False)
            raise
        mediator.end_transaction(expected_type="notch", success=True)
        if check_error is not None:
            # The notch has committed with its version active and broken: tell the caller, who
            # notches back to the version it replaced or fixes the cause. Or MutationResearch has
            # no record of it (0.2.8367, GitHub #402), and the caller records it once the cause is gone.
            raise check_error
        return spell

    def _resolve_notch_target(
            self,
            *,
            spell_index: SpellIndex,
            spell: Optional[Spell],
            spell_id: Optional[str],
    ) -> Spell:
        """
        Internal

        Resolve the spell `notch_spell` was asked to make active, and check it.

        Contract:
            - The argument rules of `_check_spell_argument`: exactly one of `spell` and
              `spell_id`; a `spell_id` is a str, and a str is never taken as `spell`.
            - The spell is resolved and checked by `_owned_notch_target`: through the
              owning Spellbook's `_get_owned_spell` - the exact owned spell, active or
              parked, read under the Book lock; `find_spell_by_spell_id` gives the same
              answer without the lock (until 0.2.8253 its predecessor `find_spell_by_id`
              answered a parked spell_id with the index's active spell).
            - Reads only: nothing is started or changed, so a refusal leaves the world as
              it was.

        Args:
            spell_index: The index the caller asked to notch.
            spell: The spell as a Spell object, or None.
            spell_id: Its spell_id, or None.

        Returns:
            Spell: The owned spell to make active.

        Raises:
            ValueError: Both or neither given; a spell this conduit's Spellbook does not
                own; a spell of another index.
            TypeError: A `spell_id` that is not a str; a str given as `spell`.
        """
        target_id = self._check_spell_argument(verb="notch_spell", spell=spell, spell_id=spell_id)
        return self._owned_notch_target(spell_index=spell_index, spell_id=target_id, spell=spell)

    def _owned_notch_target(
            self,
            *,
            spell_index: SpellIndex,
            spell_id: str,
            spell: Optional[Spell],
    ) -> Spell:
        """
        Internal

        Return the spell `spell_id` names if this conduit's Spellbook owns it and it
        belongs to `spell_index`; refuse it otherwise.

        Contract:
            - Ownership first: the Spellbook's `_get_owned_spell(spell_id)` must return a
              spell, and, when `spell` was given, that very object (a disposed or rebound
              spell, or another Book's Spell, is not owned). A cleaned Spell keeps its
              `spell_id`, so it is refused here before its deleted `spell_index` is read.
            - Membership second: the spell's `spell_index` must be `spell_index` - the
              check `remove_from_spell_index`'s seam makes. A spell of another index
              would otherwise be filed under its own index while this one is repointed.
            - Called by `notch_spell` before the transaction starts and again inside the
              held window, where the notch seal keeps every other index operation out.

        Args:
            spell_index: The index the caller asked to notch.
            spell_id: The spell_id to check.
            spell: The Spell object the caller gave, or None when it named its spell_id.

        Returns:
            Spell: The owned spell.

        Raises:
            ValueError: The spell is not owned by this conduit's Spellbook, or belongs to
                another SpellIndex; the message names its spell_id and the remedy.

        Threading:
            `_get_owned_spell` takes the Spellbook lock alone and releases it; the identity
            reads take no lock.
        """
        owned = self._spellbook._get_owned_spell(spell_id)
        if owned is None or (spell is not None and owned is not spell):
            raise ValueError(
                f"notch_spell: spell_id {spell_id!r} is not owned by this conduit's Spellbook. "
                "Notch it through the conduit of the Spellbook that owns it, or stage the class "
                "on this index with bind_inactive(spell_index=...), which returns the spell_id to pass."
            )
        if owned.spell_index is not spell_index:
            raise ValueError(
                f"notch_spell: spell_id {spell_id!r} belongs to another SpellIndex, not the one "
                f"passed. Pass its own index - conduit.get_spell_by_spell_id({spell_id!r})"
                ".spell_index - or move it onto this index with add_to_spell_index first."
            )
        return owned

    def _check_spell_argument(
            self,
            *,
            verb: str,
            spell: Optional[Spell],
            spell_id: Optional[str],
    ) -> str:
        """
        Internal

        Check how a SpellIndex verb or `cleanup_spell` was told which spell to act on -
        `spell` or `spell_id` - and return the spell_id to resolve.

        Contract:
            - Exactly one of `spell` and `spell_id`. A `spell_id` must be a str, and a str
              is never taken as `spell` (a spell_id goes in `spell_id=`).
            - Reads only: the Spellbook is not asked and nothing is started or changed,
              so a refusal leaves the world as it was.
            - Shared by `notch_spell`, `add_to_spell_index`, `remove_from_spell_index` and,
              since 0.2.8332, `cleanup_spell`; each message names the verb that was called.

        Args:
            verb: The public verb being called, named in the messages.
            spell: The spell as a Spell object, or None.
            spell_id: Its spell_id, or None.

        Returns:
            str: `spell_id` when it was given, otherwise `spell.spell_id`.

        Raises:
            ValueError: Both or neither given.
            TypeError: A `spell_id` that is not a str; a str given as `spell`.
        """
        if spell is not None and spell_id is not None:
            raise ValueError(f"{verb} accepts either `spell` or `spell_id`, not both.")
        if spell is None and spell_id is None:
            raise ValueError(
                f"{verb} needs a spell: pass spell_id=<the spell_id bind or bind_inactive "
                "returned>, or spell=<its Spell object>."
            )
        if spell_id is not None:
            if type(spell_id) is not str:
                raise TypeError(f"{verb} `spell_id` must be a string; got {type(spell_id).__name__}.")
            return spell_id
        if isinstance(spell, str):
            raise TypeError(
                f"{verb} `spell` takes a Spell object; to name a spell by its spell_id, pass "
                f"spell_id={spell!r}."
            )
        return spell.spell_id

    def _owned_spell_by_id(self, *, verb: str, spell_id: str) -> Spell:
        """
        Internal

        Return the spell this conduit's Spellbook owns under `spell_id`, active or parked.

        Contract:
            - Resolves through the Spellbook's `_get_owned_spell` - the exact owned spell,
              read under the Book lock; `find_spell_by_spell_id` gives the same answer
              without the lock (until 0.2.8253 its predecessor `find_spell_by_id` answered a
              parked spell_id with the index's active spell).
            - Reads only; a refusal starts nothing.

        Args:
            verb: The public verb being called, named in the message.
            spell_id: The spell_id to resolve.

        Returns:
            Spell: The owned spell.

        Raises:
            ValueError: This conduit's Spellbook owns no spell under `spell_id` (an unknown
                or disposed spell_id, or one another Spellbook bound); the message names it
                and the remedy.

        Threading:
            `_get_owned_spell` takes the Spellbook lock alone and releases it.
        """
        owned = self._spellbook._get_owned_spell(spell_id)
        if owned is None:
            raise ValueError(
                f"{verb}: spell_id {spell_id!r} is not owned by this conduit's Spellbook. "
                f"Call {verb} through the conduit of the Spellbook that owns it."
            )
        return owned

    def _resolve_spell_to_move(
            self,
            *,
            verb: str,
            spell: Optional[Spell],
            spell_id: Optional[str],
    ) -> Spell:
        """
        Internal

        Resolve the spell `add_to_spell_index` or `remove_from_spell_index` was asked to
        move, or - since 0.2.8332 - the one `cleanup_spell` was asked to dispose.

        Contract:
            - The argument rules of `_check_spell_argument`.
            - A `spell_id` resolves through `_owned_spell_by_id`; a `spell` is returned as
              given, and the Spellbook checks it as it always has (owned, parked, a member
              of the source index for a move; owned and not yet disposed for a disposal).
            - Reads only; a refusal starts nothing.

        Args:
            verb: The public verb being called, named in the messages.
            spell: The spell as a Spell object, or None.
            spell_id: Its spell_id, or None.

        Returns:
            Spell: The spell to move.

        Raises:
            ValueError: Both or neither given; a `spell_id` this conduit's Spellbook does
                not own.
            TypeError: A `spell_id` that is not a str; a str given as `spell`.
        """
        target_id = self._check_spell_argument(verb=verb, spell=spell, spell_id=spell_id)
        if spell is None:
            # The argument check refused neither-given, so a spell_id was given.
            return self._owned_spell_by_id(verb=verb, spell_id=target_id)
        return spell

    def add_to_spell_index(
            self,
            *,
            spell: Any = None,
            spell_id: Optional[str] = None,
            target_index: Any,
    ) -> Any:
        """
        Public API

        Conduit facade for moving a parked spell onto another SpellIndex of this
        conduit's Spellbook. This conduit admits the `add_to_index` change-control
        transaction and the owning Spellbook moves the spell inside the held window.

        Purpose:
            Move a staged (parked) spell into another SpellIndex, ahead of a notch to
            it there. Name it by `spell_id`, the spell_id `bind` or `bind_inactive`
            returned, or by its Spell object.

        Contract:
            - DYNAMIC MODE ONLY; refused on an automatic frame with a logged
              `RuntimeError`.
            - EXACTLY ONE SPELL: `spell_id` or `spell`. A `spell_id` is resolved inside
              this call to the exact spell this conduit's Spellbook owns, active or parked -
              the spell `get_spell_by_spell_id` returns for it (until 0.2.8253
              `get_spell_by_id` answered a parked spell_id with the index's active spell).
            - ONLY A PARKED SPELL MOVES: the Spellbook refuses an active spell (notch away
              from it first), a spell it does not own, and a `target_index` it does not own.
            - ONLY A SPELL BOUND THE WAY THE TARGET'S VERSIONS ARE MOVES (2026-10-25): every
              version of an index is bound the way its first version was, so a spell bound
              with another kind of spellframe or at another address is refused
              (ValueError) before anything moves. A version split off with
              `remove_from_spell_index` keeps its binding and can be moved back.
            - Adds a version to the index WITHOUT making it active - selection is a
              separate `notch_spell` step, so adding is safe to do ahead of a switch.
            - The spell leaves its current index, and an index the move empties is
              destroyed. Inside the window, after the move, index-link borrowers gain
              the member on the target and lose it on the source (or drop the
              destroyed index), so a borrower's unlink waits for that (GitHub #623).
            - The version takes the target index's lending rule; a rule said about the
              version itself goes with it (#569).

        Args:
            spell: The parked spell to move, as a Spell object; exclusive with `spell_id`.
            spell_id: The spell_id of the parked spell to move, as `bind` or
                `bind_inactive` returned it; exclusive with `spell`.
            target_index: The index to move it onto.

        Returns:
            Any: The moved Spell (the owning Spellbook's result).

        Raises:
            RuntimeError: After the move, when a conduit that borrows all from this one
                couldn't be given the version; the move stands.
            ValueError: When both or neither of `spell` and `spell_id` are given, or when
                this conduit's Spellbook owns no spell under `spell_id`; nothing is started.
            TypeError: When `spell_id` is not a string, or a string is given as `spell`.
            RuntimeError: If the Conduit is cleaned, the frame is not dynamic, or the
                Conduit has no owning Spellbook; from the Spellbook, if the spell is not
                owned there, is active, or `target_index` is not an index it owns.
            ValueError: From the Spellbook, inside the window, if the spell is bound
                another way than `target_index`'s versions; nothing moves.

        Example:
            # A version split off into an index of its own moves back into its index:
            conduit.remove_from_spell_index(spell_id=id_v2, source_index=index)
            conduit.add_to_spell_index(spell_id=id_v2, target_index=index)
            conduit.notch_spell(spell_index=index, spell_id=id_v2)
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            self._logger.error(
                "add_to_spell_index called in non-dynamic env",
                "add_to_spell_index",
            )
            raise RuntimeError(
                "Dynamic environment is not enabled. add_to_spell_index requires dynamic mode."
            )
        if self._spellbook is None:
            raise RuntimeError("[CONDUIT] No owning Spellbook for add_to_spell_index.")
        # Resolve the spell - by spell_id or by object - before anything starts; everything
        # below reads the resolved Spell.
        spell = self._resolve_spell_to_move(verb="add_to_spell_index", spell=spell, spell_id=spell_id)
        mediator = self._get_required_transaction_mediator()
        metadata: Dict[str, Any] = {
            "origin_surface": "conduit.add_to_spell_index",
            "spellbook_id": self._spellbook._id,
            "source_spellbook_id": self._spellbook._id,
            "target_spellbook_id": self._spellbook._id,
            "owner_conduit_id": self._id,
            "source_conduit_id": self._id,
            "target_conduit_id": self._id,
            "spell_id": spell.spell_id,
            "spell_index_id": target_index._id,
            "binding_key": spell._key,
        }
        # Capture the source index BEFORE the move: the seam repoints
        # spell.spell_index to the target and destroys the source if it empties.
        source_index = spell.spell_index
        source_id = source_index.id
        moved_spell_id = spell.spell_id
        source_will_empty = source_index.is_sole_member(moved_spell_id)
        source_members = source_index.spells_in_index() if source_will_empty else set()
        refused: Optional[RuntimeError] = None
        mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.ADD_TO_INDEX,
            metadata=metadata,
        )
        try:
            result = self._spellbook._add_to_spell_index(spell=spell, target_index=target_index)
            # Eager index-link maintenance on BOTH sides. Source loses the member -> drop
            # its per-member contract, or destroy the source's whole index-link if the move
            # emptied it. Then the target gains it -> issue its per-member contract on every
            # target index-link. The source goes first: a borrower of both, as borrow all
            # is (#565), holds one loan per version, which the removal would take back.
            # Inside the transaction, so that a borrower's unlink, which claims this conduit,
            # waits until the move is handed over (#623).
            try:
                if source_id != target_index.id:
                    if source_will_empty:
                        self._conduit_ward._emit_index_destroy(source_id, source_members)
                    else:
                        self._conduit_ward._emit_index_member_removed(source_id, moved_spell_id)
                self._conduit_ward._emit_index_member_added(target_index, moved_spell_id)
            except RuntimeError as error:
                # A borrower couldn't be given it. The move stands, so the transaction ends as
                # one that did, and the error goes on after it.
                refused = error
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            mediator.end_transaction(expected_type="add_to_index", success=False)
            raise
        mediator.end_transaction(expected_type="add_to_index", success=True)
        if refused is not None:
            raise refused
        return result

    def remove_from_spell_index(
            self,
            *,
            spell: Any = None,
            spell_id: Optional[str] = None,
            source_index: Any,
    ) -> Any:
        """
        Public API

        Conduit facade for separating a parked spell out of its index into a fresh
        one. This conduit admits the `remove_from_index` change-control transaction
        and the owning Spellbook splits the spell out inside the held window.

        Purpose:
            Take a staged (parked) spell out of its SpellIndex, into an index of its
            own. Name it by `spell_id`, the spell_id `bind` or `bind_inactive` returned,
            or by its Spell object.

        Contract:
            - DYNAMIC MODE ONLY; refused on an automatic frame with a logged
              `RuntimeError`.
            - EXACTLY ONE SPELL: `spell_id` or `spell`, resolved as `add_to_spell_index`
              resolves it.
            - ONLY A PARKED MEMBER IS SPLIT OUT: the Spellbook refuses an active spell
              (notch away from it first, so the selection never names a non-member), a
              spell it does not own, a spell that is not a member of `source_index`, and
              the index's only member (`cleanup_spell` disposes that).
            - The spell becomes the only member of a fresh index and stays parked; the
              source keeps its other members and its selection, and nothing is destroyed.
              After the window, index-link borrowers drop the member.
            - The new index keeps the source index's lending rule, so a split never opens
              a blocked version (#569).

        Args:
            spell: The parked spell to split out, as a Spell object; exclusive with
                `spell_id`.
            spell_id: The spell_id of the parked spell to split out, as `bind` or
                `bind_inactive` returned it; exclusive with `spell`.
            source_index: The index the spell belongs to.

        Returns:
            Any: The separated Spell (the owning Spellbook's result).

        Raises:
            RuntimeError: After the split, when a conduit that borrows all from this one
                couldn't be given the new index; the split stands.
            ValueError: When both or neither of `spell` and `spell_id` are given, or when
                this conduit's Spellbook owns no spell under `spell_id`; nothing is started.
            TypeError: When `spell_id` is not a string, or a string is given as `spell`.
            RuntimeError: If the Conduit is cleaned, the frame is not dynamic, or the
                Conduit has no owning Spellbook; from the Spellbook, if the spell is not
                owned there, is active, is not a member of `source_index`, or is its only
                member.
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            self._logger.error(
                "remove_from_spell_index called in non-dynamic env",
                "remove_from_spell_index",
            )
            raise RuntimeError(
                "Dynamic environment is not enabled. remove_from_spell_index requires dynamic mode."
            )
        if self._spellbook is None:
            raise RuntimeError("[CONDUIT] No owning Spellbook for remove_from_spell_index.")
        # Resolve the spell - by spell_id or by object - before anything starts.
        spell = self._resolve_spell_to_move(verb="remove_from_spell_index", spell=spell, spell_id=spell_id)
        mediator = self._get_required_transaction_mediator()
        metadata: Dict[str, Any] = {
            "origin_surface": "conduit.remove_from_spell_index",
            "spellbook_id": self._spellbook._id,
            "source_spellbook_id": self._spellbook._id,
            "owner_conduit_id": self._id,
            "source_conduit_id": self._id,
            "spell_id": spell.spell_id,
            "spell_index_id": source_index._id,
            "binding_key": spell._key,
        }
        mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.REMOVE_FROM_INDEX,
            metadata=metadata,
        )
        try:
            result = self._spellbook._remove_from_spell_index(spell=spell, source_index=source_index)
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            mediator.end_transaction(expected_type="remove_from_index", success=False)
            raise
        mediator.end_transaction(expected_type="remove_from_index", success=True)
        # Index-link receivers drop the removed member's per-member spell contract.
        self._conduit_ward._emit_index_member_removed(source_index.id, spell.spell_id)
        return result

    def cleanup_spell(self, *, spell: Optional[Spell] = None, spell_id: Optional[str] = None) -> None:
        """
        Public API

        Conduit facade for fully disposing an owned spell: the agents' way into
        the spell-cleanup route (spell_cleanup_route_2026_11_30, 0.2.8318). The
        owning Spellbook decides the disposal, every contract that holds the
        version drops it, then the Spellbook disposes it: it removes the spell
        from every resolution surface, destroys its index if it was the sole
        member - its frame registration, lineage state and creation gate with
        it, while the frame keeps its link to the Book's spell ids - and tears
        the spell object down; when the index was destroyed, its index-link
        borrowers drop their subscription to it.

        Name the version by its Spell object (`spell`) or by its spell_id
        (`spell_id`) - the spell_id `bind` or `bind_inactive` returned, or one a
        failed ownership transfer's incident lists under
        `details["left_in_target"]` - exactly one of the two (0.2.8332).

        Contract:
            - EXACTLY ONE SPELL, resolved as the index moves resolve theirs
              (`_resolve_spell_to_move`: `_check_spell_argument`, then
              `_owned_spell_by_id` for a spell_id), after the frame checks below
              and before anything else: a `spell_id` names the version this
              conduit's Spellbook owns under it, active or parked; a `spell` is
              handed on as given and the Spellbook checks it. A refused argument
              reads and changes nothing. Until 0.2.8332 `spell` was the only
              form, typed `Any`, and a spell_id given as `spell` failed inside
              the Spellbook with a bare AttributeError (the owner's go of
              2026-12-13, with C11 of GitHub #209).
            - CONTRACTS FIRST, THEN THE DISPOSAL (the owner's order, 2026-10-19):
              after the Spellbook's locked decision and before it disposes
              anything, every contract of the Book's root conduit that holds the
              version - an index link's member Detail or a version grant - drops
              it, with the borrower's entry, active or parked, and its borrowed
              id (`ConduitWard._emit_spell_disposed`). No borrower is left
              holding a version its lender disposed, nor a cleaned Spell.
              (cleanup_releases_contracts_2026_10_19, 0.2.8261)
            - The contracts live on the Book's root conduit, so a call through a
              lesser conduit of its lineage reaches them too; the Spellbook's own
              `cleanup_spell` - the Book's way in - comes here once the Book has
              conjured, and so does a direct `Spell.cleanup()` of a live spell,
              through it (since 0.2.8318).
            - The Spellbook decides, under its own lock, whether the disposal
              destroys the spell's index, and reports the destroyed index's id;
              the destroy is emitted to index-link borrowers exactly then, after
              the disposal and with no member id, the version having left every
              contract already (an index is destroyed only when the spell was its
              sole member). Nothing about the spell's index or its activity is
              read here before that decision; a `spell_id` is only looked up in
              the Book's maps.
            - A refused call (see Raises) changes no contract.
            - DYNAMIC MODE ONLY, AND ONLY WHERE A SPELL CAN BE BOUND (the
              owner's decisions, 2026-11-30): an automatic frame retires no
              spell one at a time, and neither does a dynamic frame that refuses
              a bind after conjure (`disable_bind`, or
              `disable_all_transactions_after_conjure`); their spells are
              cleaned only by the root conduit's teardown, so the call is
              refused before anything is read or changed. Until 0.2.8318 an
              automatic frame's active spell failed later, at its invalidation,
              a direct `Spell.cleanup()` removed it, and the bind flags did not
              apply (spell_cleanup_route_2026_11_30).
            - Not admitted through a transaction (no cleanup strategy exists), so
              a link or grant of the same version that lands between the release
              and the disposal is not ordered against it.
            - AN INCIDENT FOR EACH CLASS THAT TAKES IT (GitHub #387): once the
              active version is removed, each class built directly with it, in
              any Book, gets a `validation_required` incident naming it, with
              this call's change id; its next passing check resolves it.
            - ONE CHANGE RECORD PER CALL THAT REACHED THE DISPOSAL (0.2.8335,
              patch incidents_and_change_records_2026_12_15): since no transaction
              records it, the call writes its own `ChangeRecord` to the frame's
              ChangeControlManager (`_record_cleanup_change`) - change id "op-"
              plus a uuid4 hex, type `cleanup_spell`, outcome `committed` when the
              disposal and the destroy emission returned, `failed` when either
              raised (their error then propagates unchanged), the index id only
              when the index was destroyed. A call refused before its target
              resolved (see Raises) writes none. What the record names is read
              before the disposal, so a call that waited through its root's
              teardown still writes it and returns for the spell the teardown
              cleaned.

        Args:
            spell: The owned version to dispose, as its Spell object; exclusive
                with `spell_id`.
            spell_id: The spell_id of the owned version to dispose, active or
                parked; exclusive with `spell`.

        Raises:
            ValueError: When both or neither of `spell` and `spell_id` are given,
                or when this conduit's Spellbook owns no spell under `spell_id`
                (an unknown or disposed spell_id, or another Book's); nothing is
                read or changed.
            TypeError: When `spell_id` is not a string, or a string is given as
                `spell` (the message names `spell_id=` with it); nothing is read
                or changed.
            RuntimeError: If the Conduit is cleaned or has no owning Spellbook.
            RuntimeError: In an automatic frame ("Dynamic environment is not
                enabled. cleanup_spell requires dynamic mode: ..."), or in one
                that refuses a bind after conjure ("cleanup_spell is disabled
                for the current frame posture: ..."); nothing changes.
            RuntimeError: If the spell has already been disposed, is being disposed
                by another call, is not owned by the owning Spellbook, or is the
                active member of a multi-member index (raised by
                `Spellbook._dispose_spell` before any contract changes).
            RuntimeError: From the release, if a borrower's Book holds no entry
                for the version under a lender-side Detail; nothing is disposed,
                and a retry repeats the release.
            RuntimeError: If the change record cannot be written after the
                disposal (the frame's ChangeControlManager cleaned); with a
                disposal error in flight it is chained over that error.

        Threading:
            Takes no lock of its own. The Spellbook takes the Book lock and the
            spell's own lock (never nested) and runs the release with neither
            held; the release and the destroy emission walk the root ward's
            contracts under the ward lock (ward -> contract -> borrower Book), so
            a concurrent link or sever of the root waits for them.
            (cross_object_lock_gaps, 0.2.8231)
            Of two calls for one spell that overlap, the Spellbook lets the first
            dispose it and refuses the second, so each contract drops the version
            once and the destroy is emitted once. (lock_residuals, 0.2.8232)
            A `spell_id` is looked up under the Book lock, released before the
            Spellbook takes it again for its decision; a version another call
            disposes in between is refused there as already disposed, as a
            Spell object disposed meanwhile is.
            The call waits for checks that are already running in the frame: for
            a `validate_resolution()` before the spell leaves the lists, and for
            the checks of binds, first melds and notches before the spell is
            taken apart. It waits ten seconds at most, and then goes on with a
            warning in the log. Nobody waits for this call. (0.2.8351, GitHub
            #391)

        Returns:
            None.
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            # An automatic frame's spells go only with its root conduit's teardown, as late binding is disabled
            # there too (the owner's decision, 2026-11-30; spell_cleanup_route_2026_11_30).
            self._logger.error(
                "cleanup_spell called in non-dynamic env",
                "cleanup_spell",
            )
            raise RuntimeError(
                "Dynamic environment is not enabled. cleanup_spell requires dynamic mode: an automatic frame's "
                "spells are cleaned only by its root conduit's teardown."
            )
        if self._spellbook is None:
            raise RuntimeError("[CONDUIT] No owning Spellbook for cleanup_spell.")
        # Cleanup follows binding: a dynamic frame that refuses a bind after conjure refuses this too (the owner's
        # decision, 2026-11-30).
        self._spellbook._refuse_spell_cleanup_where_bind_is_refused()
        # Resolve the version - by spell_id or by object - as the index moves do, before anything else is read
        # (the owner's go of 2026-12-13; 0.2.8332).
        spell = self._resolve_spell_to_move(verb="cleanup_spell", spell=spell, spell_id=spell_id)
        # The Book's root conduit holds the contracts; a lesser conduit's own ward holds none
        # (cleanup_releases_contracts_2026_10_19, 0.2.8261).
        ward = self._spellbook._conduit._conduit_ward
        # This call's own change record (0.2.8335, patch incidents_and_change_records_2026_12_15): `cleanup_spell`
        # runs no transaction, so the mediator writes none for it. Request ids are "tx-" + a uuid4 hex; an operation
        # outside the mediator is "op-" + one. The outcome stays `failed` unless the disposal and the destroy
        # emission both return; a refusal above wrote nothing, as an admission refused before its session does.
        # Everything the record names but the outcome and the index is read here, before the disposal: a root
        # teardown that lands while the disposal waits for the Book lock cleans this conduit's identity and deletes
        # its fields, and the call still returns for the spell the teardown cleaned (direct_spell_cleanup_lock_order),
        # so the record is written from these values, through the writer read now.
        record_change = self._aetheric_frame.dev_ops_manager.change_control_manager.record_change
        identity = self._transaction_identity
        initiator_kind = identity.owner_kind if identity is not None else None
        initiator_id = identity.owner_id if identity is not None else None
        spellbook_id = self._spellbook._id
        conduit_id = self._id
        operation_id = "op-" + uuid.uuid4().hex
        outcome = ChangeRecord.OUTCOME_FAILED
        destroyed_index_id: Optional[str] = None
        try:
            # The Spellbook's own locked decision says whether the index went with the spell; the old unlocked
            # pre-read of spell.spell_index here raised AttributeError for a disposed spell and could disagree with
            # what the Spellbook then did (cross_object_lock_gaps, 0.2.8231). Between that decision and the
            # disposal the Book hands the version to `release_contracts`, so every contract drops it while it is
            # still live (the owner's order, 2026-10-19: contracts first, then the cleanup).
            destroyed_index_id = self._spellbook._dispose_spell(
                spell, release_contracts=ward._emit_spell_disposed, change_id=operation_id,
            )
            # A destroyed SpellIndex shared by index link must be dropped on its receivers so they
            # do not keep a subscription to a dead index. Its member already left every contract, so no member id.
            if destroyed_index_id is not None:
                ward._emit_index_destroy(destroyed_index_id, ())
            outcome = ChangeRecord.OUTCOME_COMMITTED
        finally:
            # A Spell keeps its spell_id after its cleanup, so it is read here, after the disposal.
            self._record_cleanup_change(
                record_change,
                operation_id=operation_id,
                initiator_kind=initiator_kind,
                initiator_id=initiator_id,
                spellbook_id=spellbook_id,
                conduit_id=conduit_id,
                spell_id=spell.spell_id,
                destroyed_index_id=destroyed_index_id,
                outcome=outcome,
            )

    @staticmethod
    def _record_cleanup_change(
            record_change: Callable[[ChangeRecord], None],
            *,
            operation_id: str,
            initiator_kind: Optional[str],
            initiator_id: Optional[str],
            spellbook_id: str,
            conduit_id: str,
            spell_id: str,
            destroyed_index_id: Optional[str],
            outcome: str,
    ) -> None:
        """
        Internal

        Write `cleanup_spell`'s own change record through the frame's ChangeControlManager writer.

        Purpose:
            Every change leaves one record (architecture Invariant 6 of patch
            incidents_and_change_records_2026_12_15); `cleanup_spell` stays outside the TransactionMediator (the
            owner, 2026-12-12), so it writes the record the mediator writes for a root transaction.

        Contract:
            - One `ChangeRecord`: `change_id` the operation id, `change_type` `cleanup_spell`, the initiator (this
              conduit's transaction identity's `owner_kind` and `owner_id`; both None for a lesser conduit, which has
              no identity), the Book, this conduit, the spell id, the index id only when the disposal destroyed the
              index, no `why` (the verb takes no reason), the outcome, and `time.time()`.
            - Reads nothing of the conduit: `cleanup_spell` read every value and the writer
              (`ChangeControlManager.record_change`, reached through the frame's DevOps plane) before the disposal,
              so a root teardown that landed meanwhile and deleted the conduit's fields cannot stop the record.

        Args:
            record_change: The frame ChangeControlManager's bound `record_change`, read before the disposal.
            operation_id: "op-" plus a uuid4 hex.
            initiator_kind: The conduit identity's `owner_kind`, or None.
            initiator_id: The conduit identity's `owner_id`, or None.
            spellbook_id: The conduit's Book id.
            conduit_id: The conduit's id.
            spell_id: The disposed version's spell id.
            destroyed_index_id: The index the disposal destroyed, or None.
            outcome: `ChangeRecord.OUTCOME_COMMITTED` or `OUTCOME_FAILED`.

        Returns:
            None.

        Raises:
            RuntimeError: If the frame's ChangeControlManager has been cleaned; it propagates from `cleanup_spell`,
                after the disposal.
            TypeError: A record field of the wrong type (`ChangeRecord.__post_init__`) - a Melder bug.
            ValueError: An empty id or an unknown outcome (`ChangeRecord.__post_init__`) - a Melder bug.
        """
        record_change(ChangeRecord(
            change_id=operation_id,
            change_type=ChangeRecord.TYPE_CLEANUP_SPELL,
            initiator_kind=initiator_kind,
            initiator_id=initiator_id,
            spellbook_id=spellbook_id,
            conduit_ids=(conduit_id,),
            spell_id=spell_id,
            spell_index_id=destroyed_index_id,
            why=None,
            outcome=outcome,
            recorded_at=time.time(),
        ))

    def _undo_borrower_fan_out(self, spell_index: SpellIndex, outgoing_id: str, incoming_id: str) -> None:
        """
        Move this lender's borrowers back to the outgoing version after a failed notch (design 2).

        Contract:
            - Runs inside the notch's transaction window, after `Spellbook._notch_spell` has reverted
              the lender's switch: the ward emission back to the outgoing version first (it reads the
              lender's active member, now the outgoing one), then every peer's incoming member
              deactivated and outgoing member reactivated - both no-ops on a peer already in that state.
            - An error here is a Melder bug: RuntimeError naming the index, chained to its cause.

        Args:
            spell_index: The notched index.
            outgoing_id: The version the notch moved away from (restored).
            incoming_id: The version the failed notch moved to.

        Returns:
            None.
        """
        try:
            self._conduit_ward._emit_index_notch(spell_index, incoming_id, outgoing_id)
            self._deactivate_borrowed_spell(incoming_id)
            self._activate_borrowed_spell(outgoing_id)
        except Exception as error:
            raise RuntimeError(
                f"notch_spell could not move the borrowers of index {spell_index.id} back to spell_id "
                f"{outgoing_id} after a failed borrower fan-out: {error}. Borrowers may hold the refused "
                "version. This is a Melder bug; please report it with this message."
            ) from error

    def _deactivate_borrowed_spell(self, spell_id: str) -> None:
        """
        Internal

        Owner-side borrower fan-out: walk this conduit's active links and park every
        peer's contracted copy of `spell_id`. When this conduit notches an index, the
        outgoing spell's borrowed copies must go inactive in each linked peer.

        Link knowledge lives here, not in the spellbook: this conduit finds the peers
        through its ward (`_get_links()`) and tells each peer's spellbook to manage its
        own contracted maps via `_inactivate_contract_spell`. The per-peer call is
        idempotent (the spellbook no-ops when it is not holding the spell), so a peer
        that never borrowed `spell_id` is simply skipped.

        Args:
            spell_id (str): Version id of the spell whose borrowed copies to park.

        Returns:
            None.
        """
        self.check_cleaned()
        ward = self._conduit_ward
        if ward is None:
            return
        owner_id = self._id
        for peer in ward._get_links():
            peer_spellbook = peer._spellbook
            if peer_spellbook is None:
                continue
            peer_spellbook._inactivate_contract_spell(owner_id, spell_id)

    def _activate_borrowed_spell(self, spell_id: str) -> None:
        """
        Internal

        Owner-side borrower fan-out, the mirror of `_deactivate_borrowed_spell`: walk
        this conduit's active links and make every peer's PARKED contracted copy of
        `spell_id` active again. When this conduit notches an index back to a version a
        peer was granted (`add_spell_to_contract`, a version grant), the copy the notch
        away parked becomes that peer's active copy once more (D3, 2026-10-16); a grant
        of a version that was parked when it was made becomes active the same way.

        Contract:
            - `notch_spell` calls it after the notch transaction and after the
              deactivate fan-out, so a peer never holds two active copies under one key.
            - The per-peer call (`Spellbook._activate_contract_spell`) is idempotent: a
              no-op for a peer holding no parked copy of `spell_id`, so a peer that never
              borrowed the version, or already holds it active, is untouched.
            - The reactivation is the peer Book's `_reactivate_contracted_spell`, which
              marks the consumers of the copy's key `gated` + `contract_unvalidated`
              (rule 2): their next meld revalidates and rebuilds against the copy.
              Objects already built are untouched.
            - An index-link receiver holding a parked copy of `spell_id` gets it back
              here; `ConduitWard._emit_index_notch` then finds it active, the end state
              that emission reached on its own before.

        Threading:
            Takes no lock of its own. The ward's link listing (`_get_links`) holds the
            ward lock for the read only; each peer Book takes its own lock inside the call
            and releases it before the mark, as in the deactivate fan-out.

        Args:
            spell_id (str): Version id of the spell whose parked borrowed copies to make
                active again (the notch's incoming version).

        Returns:
            None.

        Raises:
            RuntimeError: If this conduit, or a linked peer's Spellbook, has been cleaned.
        """
        self.check_cleaned()
        owner_id = self._id
        for peer in self._conduit_ward._get_links():
            peer._spellbook._activate_contract_spell(owner_id, spell_id)

    def sever_link(self, target_conduit: "Conduit") -> bool:
        """
        Public API

        Sever the link and the corresponding spell contracts between this Conduit and its target Conduit.

        This method validates the link's existence, ensures it can be severed according to policy,
        and removes the link and all contracted spells. This is intended for public use to dissolve a relationship.

        Afterwards, what either side built from what came over the link and keeps stays usable, and nothing new is
        built from it. A class that takes it through a `SpellContract` raises until it's lent again.
        See `ConduitWard`, "What a borrower keeps when a loan ends".

        On success, the following hook will be fired on this Conduit (if configured):

            - "on_conduit_post_unlink(self, target_conduit)"

        Args:
            target_conduit (Conduit): The target Conduit whose link to sever.

        Returns:
            bool: True if the link was successfully severed.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If dynamic environment is not enabled.
        """
        self.check_cleaned()
        if self._transaction_blocked_for_current_posture(
                "link",
        ):
            self._logger.error(
                "sever_link denied by current frame posture",
                "sever_link",
            )
            raise RuntimeError(
                "[CONDUIT] Linking is disabled for the current frame posture."
            )
        if not self.__dynamic_environment__:
            self._logger.error("sever_link in non-dynamic env", "sever_link")
            raise RuntimeError("Dynamic environment is not enabled. Cannot manage link services.")

        with self.transaction(ChangeTransactionType.UNLINK, conduits=[self, target_conduit]):
            with self._lock:
                unlinked = self._conduit_ward._sever_link(target_conduit)

        if unlinked:
            # Fire post-unlink hook with both ends of the relationship.
            if self._conduit_hooks or self._local_conduit_hooks:
                self._fire_conduit_hooks(
                    "on_conduit_post_unlink",
                    self,
                    target_conduit,
                )
            self._publish_conduit_record_to_nexus()
            if (
                target_conduit._nexus_publish_enabled
                and target_conduit._conduit_state is ConduitState.normal
            ):
                target_conduit._nexus._publish_conduit_record(target_conduit)

        return unlinked

    def get_links(self) -> list["Conduit"]:
        """
        Public API

        Returns a list of all active peer links associated with this conduit.

        This list excludes links to lesser (child) conduits.

        Returns:
            list: A list of the linked conduit instances.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If dynamic environment is not enabled.
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            self._logger.error("get_links in non-dynamic env", "get_links")
            raise RuntimeError("Dynamic environment is not enabled. Cannot manage link services.")
        with self._lock:
            return self._conduit_ward._get_links()

    def get_lesser_conduit(self, conduit_id: str) -> Optional["Conduit"]:
        """
        Internal

        Returns a specific lesser conduit (child) linked to this conduit by its ID.

        Args:
            conduit_id (str): The ID of the lesser conduit to retrieve.

        Returns:
            Optional["Conduit"]: The linked lesser conduit if found, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._conduit_ward._get_lesser_conduit(conduit_id)


    def get_initiated_conduit(self, conduit_id: str) -> Optional["Conduit"]:
        """
        Public API

        Retrieves the conduit that this conduit has initiated a contract *toward*.

        This method uses the internal index to resolve an outbound connection,
        where this conduit was the **initiator** of the contract.

        Args:
            conduit_id (str): The ID of the target conduit this conduit linked to.

        Returns:
            Optional[Conduit]: The target conduit if the link exists, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._conduit_ward._get_initiated_conduit(conduit_id)


    def get_provider_conduit(self, conduit_id: str) -> Optional["Conduit"]:
        """
        Public API

        Retrieves the conduit that initiated a contract *to this* conduit.

        This method uses the internal index to resolve an inbound connection,
        where another conduit linked to this one as the **provider**.

        Args:
            conduit_id (str): The ID of the source conduit that linked to this one.

        Returns:
            Optional[Conduit]: The source conduit if the link exists, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._conduit_ward._get_provider_conduit(conduit_id)


    def get_initiated_conduits(self) -> list["Conduit"]:
        """
        Public API

        Returns a list of all conduits that this conduit has initiated contracts toward (outbound links).

        This is useful for understanding the dependencies and relationships initiated by this conduit.

        Returns:
            list[Conduit]: A list of conduits this conduit linked to.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._conduit_ward._get_initiated_conduits()

    def get_provider_conduits(self) -> list["Conduit"]:
        """
        Public API

        Returns a list of all conduits that have initiated contracts to this conduit (inbound links).

        These are the conduits that depend on this one for contracted spells.

        Returns:
            list[Conduit]: A list of conduits that have linked to this conduit as the provider.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._conduit_ward._get_provider_conduits()

    def cleanup_lesser_conduits(self) -> None:
        """
        Public API

        Cleans up all lesser conduits (children) linked to this conduit.

        This prevents further operations on lesser conduits and is typically used when the parent
        is cleaning or undergoing a major state change (e.g., upgrade).

        Raises:
            RuntimeError: If the Conduit is cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        self._conduit_ward.cleanup_all_lesser_conduits()

    #endregion Conduit Ward API
    #region Conduit Resolution Validation API
    def get_resolution_state(self) -> Optional[ConduitResolutionState]:
        """
        Public API

        Return the per-conduit resolution state for this conduit.

        Purpose:
            Provide access to conduit-scoped Phase 5-7 validity and diagnostics
            after linking/contracting without running validation.
        Contract:
            - Does not run validation or mutate any state.
            - For lesser conduits, uses the root conduit id.
            - Returns None when no resolution state has been recorded yet.
        Returns:
            ConduitResolutionState | None:
                The resolution state for this conduit (or its root), if present.
        Raises:
            RuntimeError: If the conduit is cleaned or the root conduit is unavailable.
            RuntimeError: If the Spellbook is not available on this conduit.
        Threading:
            Uses the conduit lock to resolve lineage/root identity. The returned
            state is owned by SpellSystemStates and provides its own locking.
        """
        self.check_cleaned()

        with self._lock:
            conduit_id = self._id
            if self._conduit_state is ConduitState.lesser:
                if self._conduit_ward is None:
                    self._logger.error(
                        "Root conduit is not set for this lineage.",
                        "get_resolution_state",
                    )
                    raise RuntimeError("Root conduit is not set for this lineage.")
                root_conduit = self._conduit_ward.root_conduit
                if root_conduit is None:
                    raise RuntimeError("Root conduit is not set for this lineage.")
                conduit_id = root_conduit._id

            spellbook = self._spellbook
            if spellbook is None:
                self._logger.error(
                    "Spellbook is not available for this conduit.",
                    "get_resolution_state",
                )
                raise RuntimeError("Spellbook is not available for this conduit.")
            spell_system_states = spellbook._spell_system_states

        if spell_system_states is None:
            return None

        return spell_system_states.get_conduit_resolution_state(conduit_id)

    def validate_resolution(self, *, refresh_structural: bool = True) -> Optional[ConduitResolutionState]:
        """
        Public API

        Check every class of this conduit's Book that is marked or broken, then return the conduit's state.

        Purpose:
            An explicit check after changes (binds, notches, cleanups, transfers, links, contracts), so callers,
            including AI users, can see what is broken before they use it.

        Contract:
            - Runs inside the Book's `VALIDATE` transaction where the frame lets the Book change, so it waits for
              conjure, binds, notches, transfers and another check of the Book, and they wait for it (GitHub #531).
            - Checks each class that a change marked or an earlier check refused, what it is built on first, one at
              a time, each held as a meld holds it; melds of other classes go on. A class that is neither is left
              alone, and in an automatic frame, where nothing can change, that is every class.
            - With `refresh_structural`, each of those classes runs its structural phases again first; without it,
              only its resolution phases.
            - Each class's verdicts and reasons are its own; a failing class doesn't refuse the healthy ones.
            - Each class is resolved in this conduit's Book, so what a borrower lacks is found. What stands on a class
              found structurally broken is marked for its next meld or check (GitHub #535).
            - The conduit's state keeps the findings of this run and those of the classes it didn't check.
            - A class that another thread is still late-binding, and a class that would be built on one, is passed
              over: that bind checks it.
            - A class that a cleanup or a lender's shutdown ends while the check is on it is left out: the check starts
              over on what is left (GitHub #596).
            - In a dynamic frame each refused class records its incidents as a meld records them, and the broken ones
              are recorded as found by "validate_resolution".

        Args:
            refresh_structural:
                Whether to re-run structural validation (phases 1-4) for the classes checked. Defaults to True.

        Returns:
            ConduitResolutionState | None:
                The resolution state for this conduit (or its root), if present.

        Raises:
            RuntimeError: If the conduit is cleaned, the root conduit, Spellbook or SpellSystemStates are
                unavailable, or the mediator can't admit the check within its wait.
            SpellbookValidationError:
                After every class has been checked, when any of them failed: a single cause's own error, or one report
                of every cause; classes refused only for what they are built on are named in a note.

        Threading:
            Resolves conduit identity under the conduit lock and checks outside it. The run is registered as a check
            of the whole Book, so a `cleanup_spell` that starts meanwhile waits for its end (0.2.8351, GitHub #391).
        """
        self.check_cleaned()

        with self._lock:
            conduit_id = self._id
            if self._conduit_state is ConduitState.lesser:
                if self._conduit_ward is None:
                    self._logger.error(
                        "Root conduit is not set for this lineage.",
                        "validate_resolution",
                    )
                    raise RuntimeError("Root conduit is not set for this lineage.")
                root_conduit = self._conduit_ward.root_conduit
                if root_conduit is None:
                    raise RuntimeError("Root conduit is not set for this lineage.")
                conduit_id = root_conduit._id

            spellbook = self._spellbook
            if spellbook is None:
                self._logger.error(
                    "Spellbook is not available for this conduit.",
                    "validate_resolution",
                )
                raise RuntimeError("Spellbook is not available for this conduit.")
            spell_system_states = spellbook._spell_system_states

        if spell_system_states is None:
            self._logger.error(
                "SpellSystemStates is not available for this conduit.",
                "validate_resolution",
            )
            raise RuntimeError("SpellSystemStates is not available for this conduit.")

        with spellbook._check_window():
            with spellbook._aetheric_frame._running_checks.registered(whole_book=True):
                self._check_what_stays(spellbook, conduit_id, refresh_structural)

        return spell_system_states.get_conduit_resolution_state(conduit_id)

    def _judge_loans(self) -> None:
        """
        Internal

        Judge the classes this root's Book borrowed and has no valid verdict for, each as its first meld would, so that
        a loan nobody melded doesn't keep the Book's flag up (GitHub #592).

        Contract:
            - Only borrowed classes: the Book's own are judged by its binds, melds and checks.
            - Only a class that is compiled, with what it is built on, all of which this Book holds. Judging compiles no
              structure, so a class that a change left to recompile, as during a load or after a notch with
              `validate=False`, is judged by its first meld. So is a class built with a part that only its lender has:
              a check of this Book judges that against this Book, and reports it as before.
            - Each class runs what a meld of it runs before it builds (`Meld._ensure_lineage_resolvable`, and for a
              class that owes a deferred compile, that lane and the gate once more), so its verdict is the one a meld
              would publish, judged against its lender's Book. Nothing is built.
            - Dependencies first, under this Book held as a check holds it and each lender's Book shared, so that a
              change of either waits. A cleanup or a shutdown, which take no transaction, waits for it as for a check.
            - Raises nothing for a class that fails: a refusal is recorded as a meld records it (the reasons, and in a
              dynamic frame the incident) and the class's meld raises it; a pass that fails is logged and the class
              stays owed; a class that leaves the Book meanwhile is left alone, as is one whose lender's Book isn't
              held because it moved there while this call waited.

        Returns:
            None.

        Raises:
            RuntimeError: When the mediator can't admit the window within its wait, or a loan that is still held fails
                with an error that judging doesn't explain.

        Threading:
            Called with no claim and no lock held, after the change that lent has committed.
        """
        if self._cleaned:
            return
        spellbook = self._spellbook
        # Read once: a shutdown can end this Book while the window waits to be admitted.
        running_checks = spellbook._aetheric_frame._running_checks
        lenders = self._lenders_of_owed_loans(spellbook, running_checks)
        if not lenders:
            return
        with spellbook._check_window(lender_spellbook_ids=tuple(sorted(lenders))):
            self._judge_owed_loans(spellbook, running_checks, lenders)

    def _lenders_of_owed_loans(self, spellbook: Spellbook, running_checks: RunningChecks) -> FrozenSet[str]:
        """
        Internal

        Name the Books whose classes this root's Book borrowed and owes a check, read where no cleanup takes one.

        Args:
            spellbook: This conduit's Book.
            running_checks: The frame's running checks, read before a shutdown could end the Book.

        Returns:
            FrozenSet[str]: The lenders' Book ids; empty when nothing is owed or this root has ended.

        Threading:
            Counted as a running check while it reads, so a cleanup of a loan waits (GitHub #391).
        """
        with running_checks.registered(whole_book=True):
            if self._cleaned:
                return frozenset()
            return frozenset(
                spell._spellbook._id
                for spell in self._classes_owed_a_check(spellbook, self._id, borrowed_only=True)
                if spell._spellbook is not None
            )

    def _judge_owed_loans(self, spellbook: Spellbook, running_checks: RunningChecks,
                          lenders: FrozenSet[str]) -> None:
        """
        Internal

        Judge the owed loans of the held lenders, what each is built on first.

        Args:
            spellbook: This conduit's Book.
            running_checks: The frame's running checks.
            lenders: The ids of the lenders' Books that the caller's window holds.

        Returns:
            None.

        Raises:
            RuntimeError, AttributeError: As `_judge_loan` raises.

        Threading:
            The caller holds the window; counted as a running check, so that a cleanup waits.
        """
        with running_checks.registered(whole_book=True):
            if self._cleaned:
                return
            # Read anew: what left the Book while the window waited isn't judged.
            loans = self._classes_owed_a_check(spellbook, self._id, borrowed_only=True)
            for spell in self._in_dependency_order(loans):
                lender = spell._spellbook
                if lender is not None and lender._id in lenders:
                    self._judge_loan(spellbook, spell)

    def _judge_loan(self, spellbook: Spellbook, spell: Spell) -> None:
        """
        Internal

        Run what a meld of a borrowed class runs before it builds it, and keep every failure to its verdict.

        Args:
            spellbook: This conduit's Book.
            spell: The borrowed class.

        Returns:
            None.

        Raises:
            AttributeError, RuntimeError: When judging fails while the class is still held.

        Threading:
            The caller holds the window and the running check of `_judge_loans`; the meld's gates take the class's own
            holds.
        """
        # A shutdown of this root takes no transaction, and ends the Book that the loans are read from.
        if self._cleaned or spell.cleaned or spellbook._spell_id_pool.get(spell.spell_id) is not spell:
            return
        try:
            if not self._meld._ready_to_judge(spell, spellbook):
                return
            self._meld._ensure_lineage_resolvable(spell)
            if spell.resolution_required:
                # The deferred compile publishes no verdict: the gate does, as at the class's second meld.
                self._meld._ensure_runtime_resolution_ready(spell)
                self._meld._ensure_lineage_resolvable(spell)
        except SpellbookValidationError:
            # Recorded as a first meld records it; the class's meld raises it.
            return
        except PhaseExecutionError as error:
            self._logger.warning(
                f"A borrowed class couldn't be judged; its first meld judges it: {error}", "_judge_loan",
            )
        except MeldExecutionError as error:
            # Another thread's late bind hasn't finished: it marks what takes it once it has.
            if not error.late_bind_open:
                raise
        except (AttributeError, RuntimeError):
            # A shutdown or a cut link takes no transaction: a root that ended or a class that left is owed nothing.
            if not self._cleaned and not spell.cleaned and spellbook._spell_id_pool.get(spell.spell_id) is spell:
                raise

    def _check_what_stays(self, spellbook: Spellbook, conduit_id: str, refresh_structural: bool) -> None:
        """
        Internal

        Run the check, and start it over on what is left when it fails on a class that has left the Book meanwhile.

        Purpose:
            A cleanup and a lender's shutdown take no transaction. A shutdown waits at most one second for a running
            check (GitHub #415), so a longer check can meet a class that its lender has just ended and fail on a field
            that is gone (GitHub #596).

        Contract:
            - An `AttributeError` or `RuntimeError` is raised as it is when no class has left the Book since the attempt
              began; otherwise the check runs again over the classes still in view.
            - Each new attempt needs a class to have left, so it ends.

        Args:
            spellbook: This conduit's Book.
            conduit_id: The root conduit whose verdicts are written.
            refresh_structural: Whether each class of this Book runs its structural phases again first.

        Raises:
            SpellbookValidationError: When any class fails (`_check_marked_classes`).
        """
        while True:
            # A copy made in one step: cleanups and shutdowns change the pool without waiting for this check.
            seen = spellbook._spell_id_pool.copy()
            try:
                self._check_marked_classes(spellbook, conduit_id, refresh_structural)
                return
            except (AttributeError, RuntimeError):
                if seen.keys() <= spellbook._spell_id_pool.keys():
                    raise

    def _check_marked_classes(self, spellbook: Spellbook, conduit_id: str, refresh_structural: bool) -> None:
        """
        Internal

        Check the classes owed a check, what each is built on first, and raise one error for what failed.

        Contract:
            - Each class goes through the meld's own gates (`Meld._check_for_validation`), so it is judged as a meld
              judges it, resolved in this conduit's Book.
            - A class that reaches another thread's open late bind is passed over, still owed: the bind checks its
              own classes and marks what takes them once it has (GitHub #531).
            - The conduit keeps this run's findings, and those of the classes it didn't check.
            - With `refresh_structural`, what stands on a structurally broken class of this Book is marked before the
              classes are chosen, and again after a failure, as the whole Book's check marked it (GitHub #535).
            - In a dynamic frame the failures open their incidents before the error is raised.

        Args:
            spellbook: This conduit's Book.
            conduit_id: The root conduit whose verdicts are written.
            refresh_structural: Whether each class of this Book runs its structural phases again first.

        Raises:
            SpellbookValidationError: When any class failed (`_refusal_of_check`).
        """
        spell_system_states = spellbook._spell_system_states
        broken_before = spellbook._invalid_index_ids() if refresh_structural else []
        spell_system_states.mark_dependents_for_revalidation(broken_before)
        resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
        previous = [] if resolution_state is None else resolution_state.copy_diagnostics()
        found: Dict[str, List[SystemDiagnostic]] = {}
        try:
            failures = self._check_owed_classes(spellbook, conduit_id, refresh_structural, found)
            if found:
                self._keep_findings(spellbook, conduit_id, previous, found)
            if not failures:
                return
            if refresh_structural:
                # Until what stands on a class found broken is checked again, it would still build from its old plan.
                spell_system_states.mark_dependents_for_revalidation(broken_before + spellbook._invalid_index_ids())
            refusal = self._refusal_of_check(failures, found)
            if self.__dynamic_environment__:
                cause_ids = {spell.spell_id for spell in refusal.broken_spells}
                built_on = [spell for spell, _error, _restated in failures if spell.spell_id not in cause_ids]
                self._record_broken_spells(refusal, conduit_id, findings=found, built_on=built_on)
            raise refusal
        finally:
            for diagnostic in previous + [copy for copies in found.values() for copy in copies]:
                diagnostic.cleanup()

    def _check_owed_classes(self, spellbook: Spellbook, conduit_id: str, refresh_structural: bool,
                            found: Dict[str, List[SystemDiagnostic]],
                            ) -> List[Tuple[Spell, SpellbookValidationError, bool]]:
        """
        Internal

        Run the meld's gates over every class owed a check, dependencies first, and collect what failed.

        Contract:
            - In a dynamic frame a class that a failed check finds a fault in is checked too when no change marked it,
              so that the fault is recorded as that class's own (#529), and a class that fails only for classes that
              failed is marked as built on them.

        Args:
            spellbook: This conduit's Book.
            conduit_id: The root conduit whose verdicts are written.
            refresh_structural: Whether each class of this Book runs its structural phases again first.
            found: Filled with each judged class's spell_id and copies of what its pass recorded.

        Returns:
            List[Tuple[Spell, SpellbookValidationError, bool]]: Each failed class, its error, and whether it is only
            refused for what it is built on (it restates a broken dependency, or every fault found is of a class that
            failed).

        Raises:
            MeldExecutionError: A refusal other than another thread's open late bind.
        """
        failures: List[Tuple[Spell, SpellbookValidationError, bool]] = []
        pending = self._in_dependency_order(self._classes_owed_a_check(spellbook, conduit_id))
        queued = {spell.spell_id for spell in pending}
        # The list grows while it's walked: a cause that no change marked is checked after the classes that named it.
        for spell in pending:
            try:
                self._meld._check_for_validation(spell, spellbook, refresh_structural=refresh_structural)
            except SpellbookValidationError as error:
                diagnostics = self._meld._recorded_diagnostics(spell, conduit_id)
                failures.append((spell, error, self._meld._restates_broken_dependency(spell, diagnostics)))
                if self.__dynamic_environment__:
                    pending.extend(self._causes_to_check(spellbook, spell, diagnostics, queued))
            except MeldExecutionError as error:
                # A class built on a late bind that hasn't finished is left as it is: the bind checks itself, and
                # marks what takes it once it has (GitHub #531).
                if not error.late_bind_open:
                    raise
                continue
            resolution_state = spellbook._spell_system_states.get_conduit_resolution_state(conduit_id)
            found[spell.spell_id] = [] if resolution_state is None else resolution_state.copy_diagnostics()
        return self._marked_as_built_on(failures, found) if self.__dynamic_environment__ else failures

    @staticmethod
    def _causes_to_check(spellbook: Spellbook, spell: Spell, diagnostics: Sequence[SystemDiagnostic],
                         queued: Set[str]) -> List[Spell]:
        """
        Internal

        Name the classes a failed check found a fault in that the check hasn't queued yet (#529).

        Args:
            spellbook: This conduit's Book.
            spell: The class that failed.
            diagnostics: What its check recorded.
            queued: The spell_ids queued already; the ones returned are added.

        Returns:
            List[Spell]: The active, resolvable causes this Book holds, in the order the findings name them, apart from
            one that this thread is inside a meld of: its check would wait for that very meld (#473).
        """
        _own_fault, cause_ids = IncidentManager.fault_sources(spell.spell_id, diagnostics)
        causes: List[Spell] = []
        for cause_id in cause_ids:
            cause = spellbook._spell_id_pool.get(cause_id)
            if (cause is None or cause_id in queued or cause.cleaned or not cause.resolvable
                    or cause.spell_index.selected_spell_id != cause_id):
                continue
            if cause._creation_gate is not None and cause._creation_gate.calling_thread_is_inside():
                continue
            queued.add(cause_id)
            causes.append(cause)
        return causes

    @staticmethod
    def _marked_as_built_on(failures: List[Tuple[Spell, SpellbookValidationError, bool]],
                            found: Dict[str, List[SystemDiagnostic]],
                            ) -> List[Tuple[Spell, SpellbookValidationError, bool]]:
        """
        Internal

        Mark each failed class whose only faults are of classes that failed as refused for what it is built on (#529).

        Args:
            failures: Each failed class, its error, and whether it only restates a broken dependency.
            found: The findings of each judged class, by spell_id.

        Returns:
            List[Tuple[Spell, SpellbookValidationError, bool]]: The failures, marked.
        """
        failed_ids = {spell.spell_id for spell, _error, _restated in failures}
        marked: List[Tuple[Spell, SpellbookValidationError, bool]] = []
        for spell, error, restated in failures:
            own_fault, cause_ids = IncidentManager.fault_sources(spell.spell_id, found.get(spell.spell_id, ()))
            built_on = bool(cause_ids) and not own_fault and failed_ids.issuperset(cause_ids)
            marked.append((spell, error, restated or built_on))
        return marked

    @staticmethod
    def _keep_findings(spellbook: Spellbook, conduit_id: str, previous: List[SystemDiagnostic],
                       found: Dict[str, List[SystemDiagnostic]]) -> None:
        """
        Internal

        Keep on the conduit's state what this check found, beside the findings of the classes it didn't check.

        Args:
            spellbook: This conduit's Book.
            conduit_id: The root conduit whose state holds the findings.
            previous: The findings before this check.
            found: What this check's passes recorded, by the spell_id judged; older findings of those are dropped.
        """
        kept: Dict[Tuple[str, Optional[str], Optional[str], str], SystemDiagnostic] = {}
        for diagnostic in previous:
            about = diagnostic.spell_id or diagnostic.root_id
            if about not in found and (about is None or about in spellbook._spell_id_pool):
                kept[(diagnostic.code, diagnostic.spell_id, diagnostic.root_id, diagnostic.message)] = diagnostic
        for diagnostic in (copy for copies in found.values() for copy in copies):
            kept[(diagnostic.code, diagnostic.spell_id, diagnostic.root_id, diagnostic.message)] = diagnostic
        spellbook._spell_system_states.record_conduit_diagnostics(conduit_id, list(kept.values()))

    @staticmethod
    def _refusal_of_check(failures: List[Tuple[Spell, SpellbookValidationError, bool]],
                          found: Dict[str, List[SystemDiagnostic]]) -> SpellbookValidationError:
        """
        Internal

        Make the one error of a check from its failures: the causes' own errors, and what stands on them.

        Contract:
            - A class refused only for what it is built on (it restates a broken dependency, or every fault found is
              of a class that failed) isn't a cause; when every failure is, all count as causes.
            - One cause raises its own error unchanged; several raise one report of them all, from their findings.
            - The classes refused for what they are built on are named in one more note.

        Args:
            failures: Each failed class, its error, and whether it only restates a broken dependency.
            found: The findings of each judged class, by spell_id.

        Returns:
            SpellbookValidationError: The error to raise.
        """
        causes = [(spell, error) for spell, error, restated in failures if not restated]
        if not causes:
            causes = [(spell, error) for spell, error, _restated in failures]
        if len(causes) == 1:
            refusal = causes[0][1]
        else:
            # Each finding once: a class's pass records those of the classes it is built on, too.
            findings = {(diagnostic.code, diagnostic.spell_id, diagnostic.root_id, diagnostic.message): diagnostic
                        for spell, _error in causes for diagnostic in found.get(spell.spell_id, ())}
            refusal = SpellbookValidationError([spell for spell, _error in causes],
                                               system_diagnostics=list(findings.values()) or None)
        cause_ids = {spell.spell_id for spell, _error in causes}
        dependents = sorted(spell.spell_name for spell, _error, _restated in failures
                            if spell.spell_id not in cause_ids)
        if dependents:
            refusal.add_note(f"Also refused, for what they are built on: {', '.join(dependents)}.")
        return refusal

    def _classes_owed_a_check(self, spellbook: Spellbook, conduit_id: str, *,
                              borrowed_only: bool = False) -> List[Spell]:
        """
        Internal

        Return the classes of the Book whose structure or verdict for the conduit isn't valid.

        Args:
            spellbook: This conduit's Book.
            conduit_id: The root conduit whose verdicts are read.
            borrowed_only: True to leave out the classes this Book owns.

        Returns:
            List[Spell]: The active, resolvable classes that a change marked or a check refused, apart from those
            another thread is still late-binding: their own bind checks them.
        """
        resolution_state = spellbook._spell_system_states.get_conduit_resolution_state(conduit_id)
        owed: List[Spell] = []
        # Another thread's open late binds, marked before their class is published (`register_index`).
        late_binding = spellbook._spell_system_states.late_bind_thread_ids
        this_thread = threading.get_ident()
        # A copy: a cleanup takes its spell off the pool without waiting for this Book's transaction.
        for spell in list(spellbook._spell_id_pool.values()):
            if spell.cleaned or not spell.resolvable or spell.spell_index.selected_spell_id != spell.spell_id:
                continue
            if late_binding and late_binding.get(spell.spell_id, this_thread) != this_thread:
                continue
            if borrowed_only and spell._spellbook is spellbook:
                continue
            state = spell.system_state
            # Either level of the conduit's verdicts that isn't valid keeps the Book's flag up, whichever a meld
            # reads for this class.
            marks = () if resolution_state is None else (resolution_state.get_spell_validity(spell.spell_id),
                                                         resolution_state.get_root_validity(spell.spell_id))
            if (state is None or state.validity is not SpellValidity.valid
                    or self._meld._get_resolution_validity(spell, resolution_state) is not SpellValidity.valid
                    or any(mark is not None and mark is not SpellValidity.valid for mark in marks)):
                owed.append(spell)
        return owed

    @staticmethod
    def _in_dependency_order(spells: List[Spell]) -> List[Spell]:
        """
        Internal

        Order classes so that each comes after those of them that it is built on.

        Args:
            spells: The classes.

        Returns:
            List[Spell]: The same classes, dependencies first; classes that need each other keep a walk's order.
        """
        by_id = {spell.spell_id: spell for spell in spells}
        ordered: List[Spell] = []
        seen: Set[str] = set()
        for first in by_id:
            stack: List[Tuple[str, bool]] = [(first, False)]
            while stack:
                spell_id, ready = stack.pop()
                if ready:
                    ordered.append(by_id[spell_id])
                    continue
                if spell_id in seen or spell_id not in by_id:
                    continue
                seen.add(spell_id)
                stack.append((spell_id, True))
                stack.extend((dependency, False) for dependency in (by_id[spell_id].dependencies or ()))
        return ordered

    def _record_broken_spells(self, error: SpellbookValidationError, conduit_id: str,
                              findings: Optional[Mapping[str, Sequence[SystemDiagnostic]]] = None,
                              built_on: Sequence[Spell] = ()) -> None:
        """
        Internal

        Record what `validate_resolution()`'s failures found: each spell of its error - the causes - as its lineage's
        `spell_broken` incident (producer P7 of patch incidents_and_change_records_2026_12_15, lifecycle P), and each
        class refused only for what it is built on as pointing to its cause's (GitHub #529, D25).

        Contract:
            - Dependencies first. A spell whose findings show no fault of its own but a fault of another class
              (`IncidentManager.fault_sources`) becomes `impacted_by_dependency` under that class's `spell_broken`
              incident (`open_impacted_by_dependency_incident`), found by "validate_resolution".
            - Otherwise, for each spell of `error.broken_spells`, the protocol's steps 1-4: the pin - its lineage's
              owner Book (`SpellSystemStates.owner_spellbook_id`) or, when the registry records no owner, the spell's
              own Book (`spell._spellbook.id`), never nothing (melder_0's ruling of 2026-12-15, the rule of every
              producer); the dependents - the registry's read-only walk (`dependents_of`), in sorted index-id order,
              each paired with its owner Book or, with none recorded, the pinned Book, and kept only when
              `RiskManager.lineage_has_open_reason(that Book, lineage)` holds;
              `IncidentManager.open_broken_spell_incident` with the summary "'<name>' (spell_id <id>) is broken:
              validate_resolution() found it failing its check; <the gate's tail>"
              (`Meld.BROKEN_SPELL_TAIL`, Settled Choice 11), the root cause from
              `IncidentManager.root_cause_of(spell)` (its Phase-4 errors, else the findings of its pass), no change
              id, found by
              "validate_resolution" and `conduit_ids=(conduit_id,)`; then the post-open check - when the lineage has
              no open reason left in that Book, the IncidentManager is told it settled there.
            - A class of `built_on` with no incident to point to records nothing (C4).
            - A borrowed class refused only for parts this Book lacks records nothing: the fault is the borrower's,
              and nothing opens on the lender's class (D99).
            - Best-effort per spell (Invariant 9): a failure of one spell's steps becomes one note on `error`, "The
              incident for '<name>' (spell_id <id>) could not be recorded: <type>: <message>", and the next spell is
              still recorded. Nothing is raised; the caller re-raises `error` itself, with no first line added (Scope
              7 gives that to the meld's errors only).
            - Called only in a dynamic frame (Invariant 7).

        Args:
            error: The check's SpellbookValidationError; its spells, the causes, are recorded and it takes the notes.
            conduit_id: The resolution conduit `validate_resolution()` ran for (the root's for a lesser conduit).
            findings: What each judged class's pass recorded, by spell_id, for the root cause; None when there is none.
            built_on: The failed classes refused only for what they are built on.

        Returns:
            None.

        Threading:
            Holds no conduit lock and no spell's. Each open takes the IncidentManager's leaf lock; the registry and
            RiskManager reads take their own locks.
        """
        cause_ids_of_error = {spell.spell_id for spell in error.broken_spells}
        for spell in self._in_dependency_order(list(error.broken_spells) + list(built_on)):
            try:
                spell_system_states = spell._spell_system_states
                lineage_id = spell.spell_index.id
                # Pinned to the lineage's owner Book, or - when the registry records no owner - to the spell's own
                # Book, so no incident is lost (melder_0's ruling of 2026-12-15; every producer follows it).
                owner_id = spell_system_states.owner_spellbook_id(lineage_id)
                spellbook_id = owner_id if owner_id is not None else spell._spellbook.id
                diagnostics = () if findings is None else findings.get(spell.spell_id, ())
                if spell._spellbook is not self._spellbook and IncidentManager.only_visibility_gaps(diagnostics):
                    continue
                dev_ops_manager = self._aetheric_frame.dev_ops_manager
                incident_manager = dev_ops_manager.incident_manager
                risk_manager = dev_ops_manager.risk_manager
                own_fault, cause_ids = IncidentManager.fault_sources(spell.spell_id, diagnostics)
                if cause_ids and not own_fault and incident_manager.open_impacted_by_dependency_incident(
                        spellbook_id=spellbook_id, spell_index_id=lineage_id,
                        causes=self._meld._cause_keys(cause_ids), change_id=None,
                        found_by=IncidentManager.FOUND_BY_VALIDATE_RESOLUTION, conduit_ids=(conduit_id,),
                ) is not None:
                    continue
                if spell.spell_id not in cause_ids_of_error:
                    continue
                dependents: List[Tuple[str, str]] = []
                for dependent_id in sorted(spell_system_states.dependents_of((lineage_id,))):
                    dependent_owner_id = spell_system_states.owner_spellbook_id(dependent_id)
                    dependent_book_id = dependent_owner_id if dependent_owner_id is not None else spellbook_id
                    if risk_manager.lineage_has_open_reason(dependent_book_id, dependent_id):
                        dependents.append((dependent_book_id, dependent_id))
                root_cause_code, root_cause_details = IncidentManager.root_cause_of(
                    spell, diagnostics=diagnostics,
                    failure_code=IncidentManager.CAUSE_RESOLUTION_NOT_VALID if diagnostics else None,
                )
                incident_manager.open_broken_spell_incident(
                    spellbook_id=spellbook_id,
                    spell_index_id=lineage_id,
                    spell_id=spell.spell_id,
                    spell_name=spell.spell_name,
                    summary=(
                        f"'{spell.spell_name}' (spell_id {spell.spell_id}) is broken: validate_resolution() found it "
                        f"failing its check; {ConduitMeld.BROKEN_SPELL_TAIL}"
                    ),
                    root_cause_code=root_cause_code,
                    root_cause_details=root_cause_details,
                    change_id=None,
                    found_by=IncidentManager.FOUND_BY_VALIDATE_RESOLUTION,
                    conduit_ids=(conduit_id,),
                    dependents=dependents,
                )
                # The post-open check: a settlement announced between the run and the open is applied now.
                if not risk_manager.lineage_has_open_reason(spellbook_id, lineage_id):
                    incident_manager.on_lineage_settled(
                        spellbook_id, lineage_id, RiskManager.LINEAGE_SETTLED_VALIDATED,
                    )
            except Exception as recording_error:  # best-effort (Invariant 9): `validate_resolution` re-raises `error`
                error.add_note(
                    f"The incident for '{spell.spell_name}' (spell_id {spell.spell_id}) could not be recorded: "
                    f"{type(recording_error).__name__}: {recording_error}"
                )

    def _list_incidents(self, status: Optional[IncidentStatus]) -> Tuple[IncidentRecord, ...]:
        """
        Internal

        Return the incidents melder recorded for this conduit's Spellbook, as detached, read-only records.

        Purpose:
            The DevOps door behind a Nexus room's `devops_list_incidents` (GitHub #380, patch
            devops_room_commands_2026_12_17; the public `list_incidents` from 0.2.8335 until then). In a dynamic
            frame melder records an incident when a check finds a spell broken (`spell_broken`), when a spell is
            broken only because one it depends on is (`impacted_by_dependency`, pointing at its root through
            `root_incident_id`), and when a notch or a late bind made a version active that still owes its full
            check, or `cleanup_spell` removed a class that it takes (`validation_required`), plus a failed ownership
            transfer's incidents. Melder opens and resolves them.

        Contract:
            - The records of the incidents pinned to this conduit's Book (`self._spellbook._id`, read at the call),
              from the frame's IncidentManager. A lesser conduit lists its root's Book; a conduit upgraded to normal
              lists its new Book's. A structural incident is pinned to the Book that owns its lineage, so a borrower
              does not list it for a lender's spell; a full check that fails at resolution is pinned to the Book of
              the conduit whose check failed, so a borrower lists its own failure of a lender's spell.
            - Order: open, then acknowledged, suppressed and resolved; opening order within each (incident ids
              `inc-N` are sequential).
            - Each record is an `IncidentRecord`, a frozen value copy (module
              `melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record`): a later change to the incident
              does not reach a record already returned.
            - Only the latest 256 resolved incidents of the frame are kept; unresolved ones are always listed.
            - A read with no dynamic check: an automatic frame records no incident, so it lists none.
            - `status` is already checked by the caller (`RiftDevOpsSystem.list_incidents`): None for every status,
              or the one `IncidentStatus` member to list.

        Args:
            status: The one status to list, or None for all.

        Returns:
            Tuple[IncidentRecord, ...]: The Book's incident records, in the order above; empty when it has none.

        Raises:
            RuntimeError: If the conduit has been cleaned - before anything is read - or its frame has.

        Threading:
            Takes the IncidentManager's lock alone, for one consistent read; no conduit lock.
        """
        self.check_cleaned()
        return self._aetheric_frame.dev_ops_manager.incident_manager.list_records(
            spellbook_id=self._spellbook._id,
            status=status,
        )

    def _validate_pending(self, spell_ids: Optional[Sequence[str]]) -> Tuple[str, ...]:
        """
        Internal

        Run, in one call, the full checks that notches, late binds and cleanups left owed in this conduit's Spellbook.

        Purpose:
            The DevOps door behind `devops_validate_pending` in Nexus capability and codegen rooms (GitHub #380, patch
            devops_room_commands_2026_12_17; the public `validate_pending` from 0.2.8335 until then). A notch or a
            late bind makes a version active that still owes its full check - every phase, as a meld runs them - and
            records it as a `validation_required` incident, which holds the Book's flag up (patch
            incidents_and_change_records_2026_12_15, Scope 4 and Settled Choice 13); `cleanup_spell` records one for
            each class that takes what it removed (GitHub #387). The version's next direct meld runs that check; this
            runs the owed checks of a whole batch at once - after 7 to 10 notches, or a group notch - and settles what
            passes. The check stays here, beside this conduit's Meld and creation gate.

        Contract:
            - `spell_ids` is already checked by the caller (`RiftDevOpsSystem.validate_pending`): None, or a sequence
              (a list or tuple) of non-empty spell ids.
            - The batch: the active version of each lineage with an unresolved `validation_required` incident pinned
              to this conduit's Book, in record order - open, acknowledged and suppressed alike. A lineage that left
              the Book is skipped, and so is a resolvable=False version: every meld door refuses it first and it owes
              no full check.
            - `spell_ids` narrows the batch to the lineages whose active version in the Book one of the ids names; an
              id not active here, or whose lineage has nothing pending, is neither checked nor returned.
            - Each check, one at a time, through this conduit's own Meld: the gate as a meld calls it
              (`_ensure_lineage_resolvable` - the structural rerun, the stale-dependency catch-up and the resolution
              step, each under the spell's rebuild window and lock), the deferred lane when the spell is flagged
              `resolution_required`, then the full target pass whatever the verdicts read
              (`Meld._run_full_target_pass`), which also clears the version a direct meld cannot: one with no Phase-5
              root blueprint of its own whose spell-level verdict a consumer's pass already stamped valid. A spell
              whose verdict was owed runs the target pass twice; accepted on this manual path. Nothing is built: no
              context is read and no executor runs.
            - A passing check records nothing: its verdicts settle the lineage and the RiskManager's announcement
              resolves the incident "validated"; the flag drops once nothing else holds it. A failing check is
              recorded by the gate's producer - the incident converts into `spell_broken` in place, keeping its change
              id; a failure that only restates a broken dependency keeps its `validation_required` incident, which
              the dependency's own incident explains - and the batch goes on.
            - Returns the spell ids that passed, in order. When any failed, raises one SpellbookValidationError after
              checking the rest: it names every failed spell, its first line counts them, and each failed spell's own
              error message (its incident line and report) is one note on it.
            - Any other error - a late-bind refusal, a dirty root (MeldExecutionError), a cleaned object - propagates
              at once, after its check's ticket is released; the spells after it stay pending.
            - A check: it runs no transaction and writes no change record.
            - An automatic frame records no incident: returns () without reading anything.

        Args:
            spell_ids: The spell ids whose lineages to check, or None for every pending lineage.

        Returns:
            Tuple[str, ...]: The spell ids of the versions whose full check passed, in check order.

        Raises:
            RuntimeError: If the conduit has been cleaned, or its creation gate is closed (the meld's refusal).
            SpellbookValidationError: After the whole batch, when at least one full check failed.
            MeldExecutionError: At once, when a check meets a late bind of another thread or a dirty root.

        Threading:
            Holds no conduit lock. Each check holds one ticket of this conduit's creation gate, as a meld does: a
            notch's window, which freezes the gate, waits for it, and it waits out a freeze. Concurrent checks of
            one spell serialize on its rebuild window and lock.
        """
        self.check_cleaned()
        if not self.__dynamic_environment__:
            return ()
        targets = self._pending_validation_targets(spell_ids)
        passed: List[str] = []
        failed: List[Tuple[Spell, SpellbookValidationError]] = []
        for spell in targets:
            # The meld's admission: waits out a notch's frozen gate and raises the closed refusal.
            self._creation_gate.admit_ticket()
            # The note that `CreationGate.calling_thread_is_inside` looks for: this thread holds a ticket now.
            entered_gate = self._creation_gate
            try:
                # A meld calls the gate only while the Book's flag is up; an open incident holds the flag up, so
                # calling it here is the same call.
                self._meld._ensure_lineage_resolvable(spell)
                if spell.resolution_required:
                    self._meld._ensure_runtime_resolution_ready(spell)
                self._meld._run_full_target_pass(spell)
                passed.append(spell.spell_id)
            except SpellbookValidationError as error:
                # The gate's producer has recorded the failure (P3-P5); the rest of the batch is still checked.
                failed.append((spell, error))
            finally:
                self._creation_gate.unregister_ticket()
                # The ticket is back, and the next round has to wait like anybody else.
                del entered_gate
        if failed:
            batch_error = SpellbookValidationError(
                [spell for spell, _error in failed],
                preface=(
                    f"devops_validate_pending: {len(failed)} of {len(targets)} pending spells failed their full "
                    "check; each failure's own error is a note below, and devops_list_incidents shows what melder "
                    "recorded for it."
                ),
            )
            for _failed_spell, own_error in failed:
                batch_error.add_note(str(own_error))
            raise batch_error
        return tuple(passed)

    def _pending_validation_targets(self, spell_ids: Optional[Sequence[str]]) -> List[Spell]:
        """
        Internal

        Return the versions `_validate_pending` checks: the active version of each lineage with an unresolved
        `validation_required` incident pinned to this conduit's Book.

        Contract:
            - Reads the Book's records through the frame's IncidentManager (`list_records`), in their order; keeps the
              `validation_required` ones that are not resolved.
            - With `spell_ids`, keeps only the lineages of the ids the Book's active map (`_spells_by_id`) holds; an
              id it does not hold names nothing.
            - Resolves each lineage to its active version through the Book (`get_spell_by_index_id`); a lineage that
              left the Book (None) and a resolvable=False version are dropped.
            - Reads only.

        Args:
            spell_ids: The checked argument of `_validate_pending`, or None.

        Returns:
            List[Spell]: The versions to check, in record order.

        Raises:
            RuntimeError: If the frame, the IncidentManager or a version read has been cleaned.
        """
        records = self._aetheric_frame.dev_ops_manager.incident_manager.list_records(
            spellbook_id=self._spellbook._id,
        )
        wanted: Optional[Set[str]] = None
        if spell_ids is not None:
            wanted = set()
            for spell_id in spell_ids:
                active = self._spellbook._spells_by_id.get(spell_id)
                if active is not None:
                    wanted.add(active.spell_index.id)
        targets: List[Spell] = []
        for record in records:
            if record.kind != IncidentManager.KIND_VALIDATION_REQUIRED or record.status == IncidentStatus.resolved:
                continue
            if wanted is not None and record.spell_index_id not in wanted:
                continue
            spell = self.get_spell_by_index_id(record.spell_index_id)
            if spell is None or not spell.resolvable:
                continue
            targets.append(spell)
        return targets

    #endregion Conduit Resolution Validation API
    #region Spell Contracting API
    def _qualify_contracts(self) -> None:
        """
        Internal

        Performs checks to ensure the conduit is in a state capable of managing spell contracts.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If the Conduit is not a 'normal' conduit.
            RuntimeError: If dynamic environment is not enabled.
        """

        if self._conduit_state != ConduitState.normal:
            self._logger.error("_qualify_contracts: not normal state", "_qualify_contracts")
            raise RuntimeError("Only normal conduits can create spell contracts.")
        if not self.__dynamic_environment__:
            self._logger.error("_qualify_contracts: non-dynamic env", "_qualify_contracts")
            raise RuntimeError("Dynamic environment is not enabled. Cannot interact with spell contracts.")

    def _resolve_contract_peer_ids(
            self,
            *,
            conduit: Optional["Conduit"],
            conduit_id: Optional[str],
            allow_all_links: bool,
    ) -> Tuple[str, ...]:
        """
        Internal

        Resolve peer conduit ids for contract gating.

        Purpose:
            Normalize the peer conduit targets used to validate a link
            transaction before contract mutation.
        Contract:
            - Returns a tuple of peer conduit ids to require in the active
              link transaction.
            - Raises if no peer is supplied and allow_all_links is False.
            - When allow_all_links is True, returns all currently linked peers.
        Args:
            conduit:
                Optional peer conduit instance.
            conduit_id:
                Optional peer conduit id.
            allow_all_links:
                When True, fall back to all current linked peers.
        Returns:
            Tuple[str, ...]:
                Peer conduit ids to validate in the active link transaction.
        Raises:
            RuntimeError: If no peer can be resolved and allow_all_links is False.
        Threading:
            Reads linked peers via ConduitWard which guards its state.
        """
        if conduit is not None:
            return (conduit._id,)
        if conduit_id is not None:
            return (conduit_id,)
        if not allow_all_links:
            raise RuntimeError(
                "[CONDUIT] Contract mutation requires a target conduit or conduit_id."
            )
        peers = self._conduit_ward._get_links()
        peer_ids = {peer._id for peer in peers if peer is not None}
        return tuple(peer_ids)

    def _require_link_transaction_for_contract(
            self,
            *,
            conduit: Optional["Conduit"],
            conduit_id: Optional[str],
            allow_all_links: bool,
    ) -> None:
        """
        Internal

        Require an active link change transaction for contract mutations.

        Purpose:
            Ensure contract mutations are performed only under a validated
            link transaction that names all participating conduits.
        Contract:
            - Requires an active change transaction of a link-pattern type
              (`link`, `cluster_link`, `cluster_join`, or `cluster_leave`), since
              cluster membership entry/exit shares/unshares contracts under a
              single transaction that seals every involved conduit.
            - The active request must include this conduit id and the peer
              conduit ids in its conduit_ids list.
            - Raises with a descriptive error if the requirement is not met.
        Args:
            conduit:
                Optional peer conduit instance supplied to the contract call.
            conduit_id:
                Optional peer conduit id supplied to the contract call.
            allow_all_links:
                When True, allows peer resolution from all current links.
        Returns:
            None.
        Raises:
            RuntimeError: If no change transaction is active.
            RuntimeError: If the active transaction is not a link transaction.
            RuntimeError: If required conduit ids are missing from the transaction.
            RuntimeError: If the spellbook is unavailable.
        Threading:
            Reads the active request under the Spellbook lock.
        """
        spellbook = self._spellbook
        if spellbook is None:
            self._logger.error(
                "Spellbook unavailable for contract transaction check",
                "_require_link_transaction_for_contract",
            )
            raise RuntimeError("[CONDUIT] Spellbook is not available for contract operations.")

        mediator = spellbook._get_required_transaction_mediator()
        request = mediator.get_active_request()

        if request is None:
            self._logger.error(
                "Contract mutation requires active link transaction",
                "_require_link_transaction_for_contract",
            )
            raise RuntimeError(
                "[CONDUIT] Contract mutation requires an active link transaction. "
                "Call begin_transaction('link') on the borrower and include both "
                "borrower and peer conduits."
            )
        if ChangeTransactionType._comparison_token(request.request_type) not in (
                "link",
                "cluster_link",
                "cluster_join",
                "cluster_leave",
        ):
            self._logger.error(
                "Contract mutation requires link transaction",
                "_require_link_transaction_for_contract",
            )
            raise RuntimeError(
                "[CONDUIT] Active change transaction is not a link transaction."
            )

        required_ids = self._resolve_contract_peer_ids(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=allow_all_links,
        )
        missing: list[str] = []
        if self._id not in request.conduit_ids:
            missing.append(self._id)
        for peer_id in required_ids:
            if peer_id not in request.conduit_ids:
                missing.append(peer_id)

        if missing:
            unique_missing = sorted(set(missing))
            self._logger.error(
                f"Link transaction missing conduit ids: {unique_missing}",
                "_require_link_transaction_for_contract",
            )
            raise RuntimeError(
                "[CONDUIT] Link transaction missing conduit ids required for contract mutation. "
                f"Missing={unique_missing}. Pass conduits including borrower and peer "
                "to begin_transaction('link')."
            )



    def add_spell_to_contract(
            self,
            *,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            root_spell_id: Optional[str] = None,
            link_dependencies: Optional[bool] = None,
    ) -> Optional[bool]:
        """
        Public API

        Establishes a single spell contract between this conduit and another target conduit.

        This allows one conduit to borrow or grant a specific spell, identified either by object or ID,
        to/from a peer conduit. The contract defines the permissions under which the spell can be used.

        You must provide either a `spell` object or a `spell_id`. The target conduit must be specified
        either directly or resolved via its ID and aetheric frame. Contract mutations require an
        active link transaction that includes both conduits.

        Args:
            spell (Spell, optional): The spell object to contract.
            spell_id (str, optional): The unique ID of the spell to contract.
            conduit (Conduit, optional): The target conduit to contract with.
            conduit_id (str, optional): The str of the target conduit (used if `conduit` is not provided).
            permissions (str): The permission level granted for this spell (default is "create").
            aetheric_frame (str): Optional frame override used to locate the target conduit.
            reason (DetailReason): The reason for the contract (default is DetailReason.manual).
            link_dependencies (Optional[bool]): Whether to borrow the parts along, which a borrowed class builds with
                (GitHub #602). None (default): the parts this conduit doesn't hold are brought, and one it holds
                already stays as it is, whatever its permission. True: the same, and a part held with another
                permission refuses the borrow. False: the class alone, so a meld needs its parts borrowed or passed by
                name.
            root_spell_id (str, optional): The root spell id for this contract (default is None).

        Returns:
            bool | None: True if the contract was created, False otherwise. None if an internal error occurs.

        Raises:
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            RuntimeError: If no active link transaction is present for this contract mutation.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        return self._add_spell_to_contract(
            spell=spell,
            spell_id=spell_id,
            conduit=conduit,
            conduit_id=conduit_id,
            permissions=permissions,
            aetheric_frame=aetheric_frame,
            reason=reason,
            root_spell_id=root_spell_id,
            link_dependencies=link_dependencies,
        )

    def _add_spell_to_contract(
            self,
            *,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            root_spell_id: Optional[str] = None,
            link_dependencies: Optional[bool] = False,
    ) -> Optional[bool]:
        """
        Internal
        Lend one spell over a link: what `add_spell_to_contract` does, without the frame's contract switch.

        Contract:
            - For Melder's own lending, a cluster's shares and a load, which `disable_contract_mutation`
              doesn't refuse (0.2.8371, GitHub #482). The program's calls go through the public method.
            - Everything else is as there: it joins the active link or cluster transaction, or opens one of
              its own, records the contract and fires the created hook.

        Args:
            spell, spell_id, conduit, conduit_id, permissions, aetheric_frame, reason, root_spell_id,
            link_dependencies: As for `add_spell_to_contract`; Melder's own callers say which, False when left out.

        Raises:
            RuntimeError: As for `add_spell_to_contract`.

        Returns:
            Optional[bool]: As for `add_spell_to_contract`.
        """
        self._qualify_contracts()
        mediator = self._get_required_transaction_mediator()
        reuse_active_transaction = mediator.get_active_request() is not None
        if reuse_active_transaction:
            # Inside an existing link/cluster/transfer window: validate it seals the
            # contract surface (both conduits), then run the add inside that window.
            self._require_link_transaction_for_contract(
                conduit=conduit,
                conduit_id=conduit_id,
                allow_all_links=False,
            )
        else:
            # Standalone: self-admit a dedicated add_spell_to_contract transaction
            # that seals the borrower + provider conduits (and their wards).
            peer_conduit = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame,
            )
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.ADD_SPELL_OR_INDEX_TO_CONTRACT,
                metadata={
                    "origin_surface": "conduit.add_spell_to_contract",
                    "spellbook_id": self._spellbook._id if self._spellbook is not None else None,
                    "owner_conduit_id": self._id,
                    "peer_conduit_id": peer_conduit._id if peer_conduit is not None else conduit_id,
                    "spell_id": spell.spell_id if spell is not None else spell_id,
                    "binding_key": spell._key if spell is not None else None,
                },
            )

        try:
            result = self._conduit_ward._add_spell_to_contract(
                spell=spell,
                spell_id=spell_id,
                conduit=conduit,
                conduit_id=conduit_id,
                permissions=permissions,
                aetheric_frame=aetheric_frame,
                reason=reason,
                root_spell_id=root_spell_id,
                link_dependencies=link_dependencies,
            )

            if self._crystallizer.activated:
                record_peer = self._resolve_peer_conduit_for_contract_hooks(
                    conduit, conduit_id, aetheric_frame
                )
                if record_peer is not None:
                    self._emit_contract_record_for(record_peer)

            if result and (
                (self._local_conduit_hooks and self._local_conduit_hooks.get("on_contract_created"))
                or (self._conduit_hooks and self._conduit_hooks.get("on_contract_created"))
            ):
                peer = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
                if peer is not None:
                    self._fire_conduit_hooks(
                        "on_contract_created",
                        self,
                        peer,
                    )
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            if not reuse_active_transaction:
                mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=False)
            raise
        if not reuse_active_transaction:
            mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=True)

        return result



    def add_index_to_contract(
            self,
            *,
            index: Any,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            link_dependencies: Optional[bool] = None,
    ) -> bool:
        """
        Public API

        Link a whole SpellIndex into a contract with a target conduit, so the
        borrower follows the index's active (selected) member rather than a
        captured version, admitted as an `add_spell_or_index_to_contract`
        change-control transaction. The index counterpart of
        `add_spell_to_contract`.

        Contract:
            - Reuses an active link/cluster/transfer window when one is already
              open (so the cluster and transfer flows are unaffected); otherwise
              self-admits a dedicated add_spell_or_index_to_contract transaction
              that seals the borrower + provider conduits (and their wards)
              EXCLUSIVE for the duration.
            - The index link itself runs inside the held window via the
              Conduit-owned `_conduit_ward._add_index_to_contract` seam.

        Args:
            index: The owned SpellIndex to share.
            conduit / conduit_id: The target (owner/provider) conduit.
            permissions: Permission to grant (default "create").
            aetheric_frame: Frame override used to locate the target conduit.
            reason: Why this index contract exists.
            link_dependencies: Whether to borrow along the parts of the version that the index has active, which a
                borrowed class builds with (GitHub #602). None (default): those this conduit doesn't hold are brought,
                and one it holds already stays as it is, whatever its permission. True: the same, and a part held with
                another permission refuses the link. False: the index alone. A part that is blocked, or can't be
                lent, refuses the link. A notch brings the new version and not its parts.

        Returns:
            bool: True if the index link was created.

        Raises:
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If contract qualification fails (cleaned / not normal /
                not dynamic), or -- when reusing an existing window -- no active
                link transaction is present.
        Threading:
            The transaction embargo is acquired before the ward lock, so a
            concurrent bind/link cannot deadlock the add.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        mediator = self._get_required_transaction_mediator()
        reuse_active_transaction = mediator.get_active_request() is not None
        if reuse_active_transaction:
            self._require_link_transaction_for_contract(
                conduit=conduit,
                conduit_id=conduit_id,
                allow_all_links=False,
            )
        else:
            peer_conduit = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame,
            )
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.ADD_SPELL_OR_INDEX_TO_CONTRACT,
                metadata={
                    "origin_surface": "conduit.add_index_to_contract",
                    "spellbook_id": self._spellbook._id if self._spellbook is not None else None,
                    "owner_conduit_id": self._id,
                    "peer_conduit_id": peer_conduit._id if peer_conduit is not None else conduit_id,
                    "index_id": index.id,
                },
            )

        try:
            result = self._conduit_ward._add_index_to_contract(
                index=index,
                conduit=conduit,
                conduit_id=conduit_id,
                permissions=permissions,
                aetheric_frame=aetheric_frame,
                reason=reason,
                link_dependencies=link_dependencies,
            )

            if self._crystallizer.activated:
                record_peer = self._resolve_peer_conduit_for_contract_hooks(
                    conduit, conduit_id, aetheric_frame
                )
                if record_peer is not None:
                    self._emit_contract_record_for(record_peer)
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            if not reuse_active_transaction:
                mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=False)
            raise
        if not reuse_active_transaction:
            mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=True)

        return result

    def borrow_all_indexes(
            self,
            *,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
    ) -> bool:
        """
        Borrow all from a conduit this one is linked to, by SpellIndex (#565): the way for general use.

        Every SpellIndex that the lender owns is borrowed with each of its versions, and so is what it gets later: a
        bind after conjure, `bind_inactive`, a transfer in. The borrower follows the lender's notches and index
        moves. Each spell comes with `permissions`, or with its own when that is lower; a blocked spell never
        comes (#569). A borrowed SpellIndex whose active version may not go
        holds nothing active until an allowed one is. Borrow all is recorded on the link and saved with the world.

        Args:
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            permissions: `create` (the default) or `read`.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True, also when it was on already with the same permission.

        Raises:
            RuntimeError: Without a link to the lender; for `block`; when it is on with another permission; when the
                frame disables contract mutation; or when one loan fails, and then borrow all stays off.

        Threading:
            Runs as a link transaction (`add_spell_or_index_to_contract`), joining an active one. A bind of the
            lender beside it arrives exactly once.

        Lifecycle:
            `stop_borrowing_all` takes back what borrow all alone brought; what was borrowed by hand stays. The
            link's end takes back every loan. While it is on, single loans from that lender can't be given back.
        """
        return self._borrow_all(
            BorrowAllWay.indexes, "conduit.borrow_all_indexes", conduit=conduit, conduit_id=conduit_id,
            permissions=permissions, aetheric_frame=aetheric_frame,
        )

    def borrow_all_spell_ids(
            self,
            *,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
    ) -> bool:
        """
        Borrow all from a conduit this one is linked to, each version by its spell_id (#565).

        Every version that the lender owns is borrowed, active or parked, and so is what it gets later: a bind after
        conjure, a `bind_inactive`, a transfer in. A borrowed version is melded only while it is the lender's active
        one, and a notch switches between the held copies. What is held stays held when a version moves between
        indexes. Permissions, `block`, saving and ending are as `borrow_all_indexes`.

        Args:
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            permissions: `create` (the default) or `read`.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True, also when it was on already with the same permission.

        Raises:
            RuntimeError: As `borrow_all_indexes`.

        Threading:
            As `borrow_all_indexes`.
        """
        return self._borrow_all(
            BorrowAllWay.spell_ids, "conduit.borrow_all_spell_ids", conduit=conduit, conduit_id=conduit_id,
            permissions=permissions, aetheric_frame=aetheric_frame,
        )

    def stop_borrowing_all(
            self,
            *,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> bool:
        """
        Stop borrowing all from a lender, both ways, and give back what only borrow all brought (#565).

        A loan asked by hand, and a version that a hand-borrowed SpellIndex holds, stays. The link stays.

        What this conduit built from the given-back spells and keeps stays usable, and nothing new is built from them.
        A class that takes one through a `SpellContract` raises until it's lent again.
        See `ConduitWard`, "What a borrower keeps when a loan ends".

        Args:
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True when borrow all was on; False when it was off already.

        Raises:
            RuntimeError: Without a link to the lender, or when the frame disables contract mutation.

        Threading:
            Runs as a link transaction (`remove_spell_or_index_from_contract`), joining an active one. Fires
            `on_contract_removed` when something was on.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        mediator = self._get_required_transaction_mediator()
        reuse_active_transaction = mediator.get_active_request() is not None
        peer_conduit = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
        if reuse_active_transaction:
            self._require_link_transaction_for_contract(conduit=conduit, conduit_id=conduit_id, allow_all_links=False)
        else:
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.REMOVE_SPELL_OR_INDEX_FROM_CONTRACT,
                metadata={
                    "origin_surface": "conduit.stop_borrowing_all",
                    "spellbook_id": self._spellbook._id if self._spellbook is not None else None,
                    "owner_conduit_id": self._id,
                    "peer_conduit_id": peer_conduit._id if peer_conduit is not None else conduit_id,
                },
            )
        try:
            stopped = self._conduit_ward._stop_borrowing_all(
                conduit=conduit, conduit_id=conduit_id, aetheric_frame=aetheric_frame,
            )
        except BaseException:
            if not reuse_active_transaction:
                mediator.end_transaction(expected_type="remove_spell_or_index_from_contract", success=False)
            raise
        if not reuse_active_transaction:
            mediator.end_transaction(expected_type="remove_spell_or_index_from_contract", success=True)
        if stopped and peer_conduit is not None and (self._conduit_hooks or self._local_conduit_hooks):
            self._fire_conduit_hooks("on_contract_removed", self, peer_conduit)
        return stopped

    def block_spells(self, *, spell_ids: Sequence[str]) -> bool:
        """
        Public API

        Block these spells: no link gets them, from now on (#569, D94).

        Every borrower that holds one loses the use of it at once; the loan stays, and `unblock_spells` gives it
        back. A version that is blocked is never lent, not even by a `whitelist_all` conduit. Nothing changes for
        this conduit's own melds.

        Args:
            spell_ids: Versions this conduit owns, by their spell_id.

        Returns:
            bool: True.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.block_spells", spell_ids, LendingRule.blocked,
            apply=True, whole_index=False,
        )

    def unblock_spells(self, *, spell_ids: Sequence[str]) -> bool:
        """
        Public API

        Take the block off these spells.

        Every borrower that had one has it again by itself, and it's lent to whoever is owed it now. A spell bound
        with `permissions="block"` can't be unblocked.

        Args:
            spell_ids: Versions this conduit owns, by their spell_id.

        Returns:
            bool: True when a block was taken off.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.unblock_spells", spell_ids, LendingRule.blocked,
            apply=False, whole_index=False,
        )

    def block_spell_index(self, *, spell_id: str) -> bool:
        """
        Public API

        Block a whole SpellIndex, every version in it, also one added later (#569).

        As `block_spells`, for every version. A version's own whitelist beats it.

        Args:
            spell_id: Any version of the SpellIndex, by its spell_id.

        Returns:
            bool: True.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.block_spell_index", [spell_id], LendingRule.blocked,
            apply=True, whole_index=True,
        )

    def unblock_spell_index(self, *, spell_id: str) -> bool:
        """
        Public API

        Take the block off a whole SpellIndex.

        As `unblock_spells`, for every version the index holds; a version's own block stays.

        Args:
            spell_id: Any version of the SpellIndex, by its spell_id.

        Returns:
            bool: True when a block was taken off.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.unblock_spell_index", [spell_id], LendingRule.blocked,
            apply=False, whole_index=True,
        )

    def whitelist_spells(self, *, spell_ids: Sequence[str]) -> bool:
        """
        Public API

        Whitelist these spells: lent even under `block_all`, which can then be linked for them (#569).

        Under another policy this changes nothing until the policy is `block_all`. A blocked spell can't be
        whitelisted.

        Args:
            spell_ids: Versions this conduit owns, by their spell_id.

        Returns:
            bool: True.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.whitelist_spells", spell_ids, LendingRule.whitelisted,
            apply=True, whole_index=False,
        )

    def unwhitelist_spells(self, *, spell_ids: Sequence[str]) -> bool:
        """
        Public API

        Take these spells off the whitelist.

        Under `block_all`, borrowers lose the use of them at once; the loans stay.

        Args:
            spell_ids: Versions this conduit owns, by their spell_id.

        Returns:
            bool: True when a whitelist was taken off.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.unwhitelist_spells", spell_ids, LendingRule.whitelisted,
            apply=False, whole_index=False,
        )

    def whitelist_spell_index(self, *, spell_id: str) -> bool:
        """
        Public API

        Whitelist a whole SpellIndex, every version in it (#569).

        As `whitelist_spells`, for every version the index holds, also one added later.

        Args:
            spell_id: Any version of the SpellIndex, by its spell_id.

        Returns:
            bool: True.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.whitelist_spell_index", [spell_id], LendingRule.whitelisted,
            apply=True, whole_index=True,
        )

    def unwhitelist_spell_index(self, *, spell_id: str) -> bool:
        """
        Public API

        Take a whole SpellIndex off the whitelist.

        As `unwhitelist_spells`, for every version; a version's own whitelist stays.

        Args:
            spell_id: Any version of the SpellIndex, by its spell_id.

        Returns:
            bool: True when a whitelist was taken off.

        Raises:
            RuntimeError: When a spell isn't owned here, the change isn't allowed, the frame disables contract
                mutation or the conduit isn't a normal dynamic one; nothing changes then. When a borrower can't be
                given a copy back or lent a spell, after the change stands.

        Threading:
            Runs as its own `CHANGE_LENDING` transaction, which seals this conduit and every one linked to it.
        """
        return self._change_lending(
            "conduit.unwhitelist_spell_index", [spell_id], LendingRule.whitelisted,
            apply=False, whole_index=True,
        )

    def _change_lending(
            self, origin_surface: str, spell_ids: Sequence[str], rule: LendingRule, *, apply: bool, whole_index: bool,
    ) -> bool:
        """
        Internal

        Make one lending change inside its transaction, then lend what the change opened and let the cluster share it.

        Args:
            origin_surface: The public call, for the transaction's metadata.
            spell_ids: The named versions.
            rule: The rule said or taken off.
            apply: True to say it, False to take it off.
            whole_index: Whether it goes on their indexes.

        Returns:
            bool: As the public call says.

        Raises:
            RuntimeError: As the public calls say.
            TypeError: When `spell_ids` is one string rather than a list of them.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        if isinstance(spell_ids, str):
            raise TypeError("Give the spell ids as a list, not one string.")
        mediator = self._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.CHANGE_LENDING,
            metadata={
                "origin_surface": origin_surface,
                "spellbook_id": self._spellbook._id,
                "owner_conduit_id": self._id,
                "linked_conduit_ids": tuple(peer._id for peer in self._conduit_ward._get_links()),
            },
        )
        try:
            changed, reached = self._conduit_ward._set_lending_rule(
                list(spell_ids), rule, apply=apply, whole_index=whole_index,
            )
        except BaseException:
            mediator.end_transaction(expected_type="change_lending", success=False)
            raise
        mediator.end_transaction(expected_type="change_lending", success=True)
        # An unblock or a whitelist opens what may now be lent: to borrowers of the index and of all, and a cluster.
        opened = changed and (apply == (rule is LendingRule.whitelisted))
        if opened and reached:
            self._conduit_ward._lend_what_is_owed(reached)
            cloud = self.get_conduit_cloud()
            if cloud.get_clusters_for_conduit(self._id):
                cloud.refresh_cluster_shares_for_conduit(self)
        return True if apply else changed

    def _borrow_all(
            self,
            way: BorrowAllWay,
            origin_surface: str,
            *,
            conduit: Optional["Conduit"],
            conduit_id: Optional[str],
            permissions: str,
            aetheric_frame: str,
    ) -> bool:
        """
        Internal

        Switch borrow all on inside a link transaction (`ConduitWard._borrow_all`, which records it).

        Args:
            way: The way.
            origin_surface: The public call, for the transaction's metadata.
            conduit: The lender, or `conduit_id`.
            conduit_id: The lender's id.
            permissions: What each loan asks for.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True.

        Raises:
            RuntimeError: As `borrow_all_indexes`.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        mediator = self._get_required_transaction_mediator()
        reuse_active_transaction = mediator.get_active_request() is not None
        if reuse_active_transaction:
            self._require_link_transaction_for_contract(conduit=conduit, conduit_id=conduit_id, allow_all_links=False)
        else:
            peer_conduit = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.ADD_SPELL_OR_INDEX_TO_CONTRACT,
                metadata={
                    "origin_surface": origin_surface,
                    "spellbook_id": self._spellbook._id if self._spellbook is not None else None,
                    "owner_conduit_id": self._id,
                    "peer_conduit_id": peer_conduit._id if peer_conduit is not None else conduit_id,
                },
            )
        try:
            result = self._conduit_ward._borrow_all(
                way, conduit=conduit, conduit_id=conduit_id, permissions=permissions, aetheric_frame=aetheric_frame,
            )
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            if not reuse_active_transaction:
                mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=False)
            raise
        if not reuse_active_transaction:
            mediator.end_transaction(expected_type="add_spell_or_index_to_contract", success=True)
        return result

    def remove_index_from_contract(
            self,
            *,
            index_id: str,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> None:
        """
        Public API

        Release a whole SpellIndex-link from the contract with a target conduit and
        untrack the index on the borrower, admitted as a
        `remove_spell_or_index_from_contract` change-control transaction. The
        reverse of `add_index_to_contract`.

        Contract:
            - Reuses an active link/cluster/transfer window when one is already
              open (so the cluster and transfer flows are unaffected); otherwise
              self-admits a dedicated remove_spell_or_index_from_contract
              transaction that seals the borrower + provider conduits (and their
              wards) EXCLUSIVE for the duration.
            - The untrack itself runs inside the held window via the Conduit-owned
              `_conduit_ward._remove_index_from_contract` seam.
            - A version that something else brought too (a borrow by hand, a dependency, a cluster's share) stays
              and ends its own way (GitHub #606).
            - What this conduit built from the index's spells and keeps stays usable, also through a `SpellContract`;
              nothing new is built from them. See `ConduitWard`, "What a borrower keeps when a loan ends".

        Args:
            index_id: Stable id of the linked index to release.
            conduit / conduit_id: The target (owner/provider) conduit.
            aetheric_frame: Frame override used to locate the target conduit.

        Raises:
            RuntimeError: While this conduit borrows all from that lender; call
                `stop_borrowing_all` first (#565).
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If contract qualification fails (cleaned / not normal /
                not dynamic), or -- when reusing an existing window -- no active
                link transaction is present.
        Threading:
            The transaction embargo is acquired before the ward lock, matching the
            add-side ordering, so a concurrent bind/link cannot deadlock the
            removal.

        Returns:
            None.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        self._conduit_ward._refuse_while_borrowing_all(
            conduit=conduit, conduit_id=conduit_id, aetheric_frame=aetheric_frame,
        )
        mediator = self._get_required_transaction_mediator()
        reuse_active_transaction = mediator.get_active_request() is not None
        if reuse_active_transaction:
            self._require_link_transaction_for_contract(
                conduit=conduit,
                conduit_id=conduit_id,
                allow_all_links=False,
            )
        else:
            peer_conduit = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame,
            )
            mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.REMOVE_SPELL_OR_INDEX_FROM_CONTRACT,
                metadata={
                    "origin_surface": "conduit.remove_index_from_contract",
                    "spellbook_id": self._spellbook._id if self._spellbook is not None else None,
                    "owner_conduit_id": self._id,
                    "peer_conduit_id": peer_conduit._id if peer_conduit is not None else conduit_id,
                    "index_id": index_id,
                },
            )

        try:
            self._conduit_ward._remove_index_from_contract(
                index_id=index_id,
                conduit=conduit,
                conduit_id=conduit_id,
                aetheric_frame=aetheric_frame,
            )

            if self._crystallizer.activated:
                record_peer = self._resolve_peer_conduit_for_contract_hooks(
                    conduit, conduit_id, aetheric_frame
                )
                if record_peer is not None:
                    self._emit_contract_record_for(record_peer)
        except BaseException:
            # An interrupt ends the change as well, and goes on (0.2.8357, GitHub #483).
            if not reuse_active_transaction:
                mediator.end_transaction(expected_type="remove_spell_or_index_from_contract", success=False)
            raise
        if not reuse_active_transaction:
            mediator.end_transaction(expected_type="remove_spell_or_index_from_contract", success=True)

    def add_spells_to_contract(
            self,
            spell_ids: list[str],
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            link_dependencies: Optional[bool] = None,
    ) -> Dict[str, bool]:
        """
        Public API

        Establishes multiple spell contracts with another conduit in a single operation.

        Allows you to bulk-grant or bulk-borrow spells by specifying a list of spell IDs. Each spell
        will be contracted using the same permission level.

        Args:
            spell_ids (list[str]): List of spell IDs to contract.
            conduit (Conduit, optional): The target conduit to contract with.
            conduit_id (str, optional): The id of the target conduit (used if `conduit` is not provided).
            permissions (str): The permission level granted for all spells (default is "create").
            aetheric_frame (str): Optional frame override used to locate the target conduit.
            reason (DetailReason): The reason for the contract (default is DetailReason.manual).
            link_dependencies (Optional[bool]): Whether to borrow the parts along, which a borrowed class builds with
                (GitHub #602). None (default): the parts this conduit doesn't hold are brought, and one it holds
                already stays as it is, whatever its permission. True: the same, and a part held with another
                permission refuses the borrow. False: the class alone, so a meld needs its parts borrowed or passed by
                name.

        Returns:
            Dict: Dictionary of `spell_id` -> success boolean for each attempted contract.

        Raises:
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            RuntimeError: If no active link transaction is present for this contract mutation.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        self._require_link_transaction_for_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=False,
        )

        report = self._conduit_ward._add_spells_to_contract(
            spell_ids=spell_ids,
            conduit=conduit,
            conduit_id=conduit_id,
            permissions=permissions,
            aetheric_frame=aetheric_frame,
            reason=reason,
            link_dependencies=link_dependencies,
        )

        if self._crystallizer.activated:
            record_peer = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame
            )
            if record_peer is not None:
                self._emit_contract_record_for(record_peer)

        normalized: dict[str, bool] = {}
        if isinstance(report, dict):
            success_values = report.get("success")
            failed_values = report.get("failed")
            if isinstance(success_values, list) and isinstance(failed_values, dict):
                for current_spell_id in success_values:
                    normalized[current_spell_id] = True
                for current_spell_id in failed_values.keys():
                    normalized.setdefault(current_spell_id, False)
            else:
                normalized = {spell_id: bool(value) for spell_id, value in report.items()}

        # Fire hook only if at least one contract addition succeeded.
        if normalized and any(value is True for value in normalized.values()) and (
            (self._local_conduit_hooks and self._local_conduit_hooks.get("on_contract_created"))
            or (self._conduit_hooks and self._conduit_hooks.get("on_contract_created"))
        ):
            peer = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
            if peer is not None:
                self._fire_conduit_hooks(
                    "on_contract_created",
                    self,
                    peer,
                )

        return normalized


    def remove_spell_from_contract(
            self,
            *,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            root_spell_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> Optional[bool]:
        """
        Public API

        Removes a single spell contract between this conduit and another.

        Either the `spell` or `spell_id` can be provided to specify the contract to dissolve.
        Once removed, the spell is no longer accessible across the link.

        What this conduit built from the spell and keeps stays usable, and nothing new is built from it. A class that
        takes it through a `SpellContract` raises until it's lent again.
        See `ConduitWard`, "What a borrower keeps when a loan ends".

        Args:
            spell (Spell, optional): The spell object to remove.
            spell_id (str, optional): The unique ID of the spell to remove.
            conduit (Conduit, optional): The target conduit involved in the contract.
            conduit_id (str, optional): id of the target conduit (used if `conduit` not provided).
            aetheric_frame (str): Optional frame override to resolve the target conduit.

        Returns:
            bool | None: True if the spell was successfully removed from the contract, False otherwise. None if an internal error occurs.

        Raises:
            RuntimeError: While this conduit borrows all from that lender; call
                `stop_borrowing_all` first (#565).
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            RuntimeError: If no active link transaction is present for this contract mutation.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        self._conduit_ward._refuse_while_borrowing_all(
            conduit=conduit, conduit_id=conduit_id, aetheric_frame=aetheric_frame,
        )
        self._require_link_transaction_for_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=False,
        )

        result = self._conduit_ward._remove_spell_from_contract(
            spell=spell,
            spell_id=spell_id,
            conduit=conduit,
            conduit_id=conduit_id,
            root_spell_id=root_spell_id,
            aetheric_frame=aetheric_frame,
        )

        if self._crystallizer.activated:
            record_peer = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame
            )
            if record_peer is not None:
                self._emit_contract_record_for(record_peer)

        if result:
            peer = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
            if peer is not None and (self._conduit_hooks or self._local_conduit_hooks):
                self._fire_conduit_hooks(
                    "on_contract_removed",
                    self,
                    peer,
                )

        return result

    def remove_spells_from_contract(
            self,
            *,
            spell_ids: Optional[list[str]] = None,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            root_spell_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> Dict[str, bool]:
        """
        Public API

        Removes multiple spells from an existing contract with a target conduit.

        Useful for bulk cleanup or revocation when retiring behaviors or permissions.

        Args:
            spell_ids (list[str], optional): List of spell IDs to remove.
            conduit (Conduit, optional): Target conduit object.
            conduit_id (str, optional): str of target conduit (used if `conduit` is not provided).
            aetheric_frame (str): Optional frame override.
            root_spell_id (str, optional): str of root spell ID (used if `conduit` is not provided).

        Returns:
            dict: Dictionary of `spell_id` -> success boolean for each removal attempt.

        Raises:
            RuntimeError: While this conduit borrows all from that lender; call
                `stop_borrowing_all` first (#565).
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            RuntimeError: If no active link transaction is present for this contract mutation.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        self._conduit_ward._refuse_while_borrowing_all(
            conduit=conduit, conduit_id=conduit_id, aetheric_frame=aetheric_frame,
        )
        self._require_link_transaction_for_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=False,
        )

        report = self._conduit_ward._remove_spells_from_contract(
            spell_ids=spell_ids,
            conduit=conduit,
            conduit_id=conduit_id,
            root_spell_id=root_spell_id,
            aetheric_frame=aetheric_frame,
        )

        if self._crystallizer.activated:
            record_peer = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame
            )
            if record_peer is not None:
                self._emit_contract_record_for(record_peer)

        normalized: dict[str, bool] = {}
        if isinstance(report, dict):
            success_values = report.get("success")
            failed_values = report.get("failed")
            if isinstance(success_values, list) and isinstance(failed_values, dict):
                for current_spell_id in success_values:
                    normalized[current_spell_id] = True
                for current_spell_id in failed_values.keys():
                    normalized.setdefault(current_spell_id, False)
            else:
                normalized = {spell_id: bool(value) for spell_id, value in report.items()}

        if normalized and any(value is True for value in normalized.values()):
            peer = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
            if peer is not None and (self._conduit_hooks or self._local_conduit_hooks):
                self._fire_conduit_hooks(
                    "on_contract_removed",
                    self,
                    peer,
                )

        return normalized

    def remove_root_from_contracts(self, *, root_spell_id: str, conduit: Optional["Conduit"] = None,
                                   conduit_id: Optional[str] = None, aetheric_frame: str = "default") -> dict:
        """
        Public API

        Removes a root spell_id (and any dependency Details attributed to it) from one
        contract or all contracts. Orphaned Details trigger contracted spell removal.
        A link that this empties is severed only when nobody holds it: not one made
        with `link()`, nor one between two members of a cluster (GitHub #598).

        Contract mutations require an active link transaction that includes the
        borrower and the peer conduits involved in the contract cleanup.

        Contract:
            - REQUIRES AN ACTIVE LINK TRANSACTION; it is not a bare mutation. The
              transaction requirement is checked before anything is removed.
            - Qualifies contracts first, so the removal operates on a settled view
              rather than a stale one.
            - Removes the ROOT spell from contracts and returns a report of what was
              actually removed - read it rather than assuming a full sweep.
            - What this conduit built from the released spells and keeps stays usable, also through a
              `SpellContract`; nothing new is built from them. See `ConduitWard`, "What a borrower keeps when a loan
              ends".

        Threading:
            Serialized by the surrounding link transaction.

        Lifecycle / Cleanup:
            Guarded via the contract-qualification path.

        Raises:
            RuntimeError: If the frame disables contract mutation (`disable_contract_mutation`).
            RuntimeError: If no suitable link transaction is active.

        Returns:
            dict: Per-peer removal outcome keyed by contract, describing what was
                untracked on each side.

        Args:
            root_spell_id:
                The root spell whose contracted details should be untracked across
                every peer contract this conduit participates in.
        """
        self._qualify_contracts()
        self._refuse_disabled_contract_mutation()
        return self._remove_root_from_contracts(
            root_spell_id=root_spell_id,
            conduit=conduit,
            conduit_id=conduit_id,
            aetheric_frame=aetheric_frame,
        )

    def _remove_root_from_contracts(self, *, root_spell_id: str, conduit: Optional["Conduit"] = None,
                                   conduit_id: Optional[str] = None, aetheric_frame: str = "default") -> dict:
        """
        Internal
        Take a root and its dependencies back out of contracts: what `remove_root_from_contracts` does,
        without the frame's contract switch.

        Contract:
            - For Melder's own changes, a cluster taking back what it lent, which `disable_contract_mutation`
              doesn't refuse (0.2.8371, GitHub #482).
            - Needs an active link or cluster transaction, as the public method does.

        Args:
            root_spell_id, conduit, conduit_id, aetheric_frame: As for `remove_root_from_contracts`.

        Raises:
            RuntimeError: As for `remove_root_from_contracts`.

        Returns:
            dict: As for `remove_root_from_contracts`.
        """
        self._qualify_contracts()
        self._require_link_transaction_for_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=True,
        )
        removal_report = self._conduit_ward._remove_root_from_contracts(
            root_spell_id=root_spell_id,
            conduit=conduit,
            conduit_id=conduit_id,
            aetheric_frame=aetheric_frame,
        )
        if self._crystallizer.activated:
            record_peer = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame
            )
            if record_peer is not None:
                self._emit_contract_record_for(record_peer)
        return removal_report

    def add_spell_to_contract_with_dependencies(
            self,
            *,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
    ) -> Optional[bool]:
        """
        Public API helper

        Adds a spell to a contract and automatically links its dependencies
        (recursively) using the same permission level (downgraded to read when needed).

        Contract:
            - CONVENIENCE WRAPPER over `add_spell_to_contract(...)` that stamps
              `DetailReason.root`, marking the spell as a deliberately contracted
              ROOT rather than something pulled in as a dependency.
            - It adds no logic of its own; every gate, transaction requirement and
              raise belongs to the wrapped call.
            - The reason stamp is what later lets contract reports tell roots apart
              from dependency-driven entries.

        Threading:
            Inherited from `add_spell_to_contract(...)`.

        Lifecycle / Cleanup:
            Inherited from `add_spell_to_contract(...)`.

        Raises:
            RuntimeError: Propagated from `add_spell_to_contract(...)`.

        Returns:
            Optional[bool]: True when the spell and its dependency closure were added,
                False when refused, None when there was no contract to act on.

        Args:
            spell:
                The spell (one version) to grant across the existing contract.
            peer_conduit:
                The borrowing peer that should gain access.
        """
        return self.add_spell_to_contract(
            spell=spell,
            spell_id=spell_id,
            conduit=conduit,
            conduit_id=conduit_id,
            permissions=permissions,
            aetheric_frame=aetheric_frame,
            reason=DetailReason.root,
            root_spell_id=spell_id,
            link_dependencies=True,
        )


    def _remove_all_spells_from_contract(
            self,
            *,
            conduit: Optional["Conduit"] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> Optional[bool]:
        """
        Public API

        Dissolves **all** spell contracts between this conduit and the specified target.

        All borrowed and granted spells in the active contract will be severed, effectively
        resetting the spell relationship between the two conduits.

        Args:
            conduit (Conduit, optional): Target conduit object.
            conduit_id (str, optional): str of target conduit (used if `conduit` is not provided).
            aetheric_frame (str): Optional frame override.

        Returns:
            bool | None: True if all spells were successfully removed, False otherwise. None if an internal error occurs.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            RuntimeError: If no active link transaction is present for this contract mutation.
        """
        self._qualify_contracts()
        self._require_link_transaction_for_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            allow_all_links=False,
        )

        result = self._conduit_ward._remove_all_spells_from_contract(
            conduit=conduit,
            conduit_id=conduit_id,
            aetheric_frame=aetheric_frame,
        )

        if self._crystallizer.activated:
            record_peer = self._resolve_peer_conduit_for_contract_hooks(
                conduit, conduit_id, aetheric_frame
            )
            if record_peer is not None:
                self._emit_contract_record_for(record_peer)

        if result:
            peer = self._resolve_peer_conduit_for_contract_hooks(conduit, conduit_id, aetheric_frame)
            if peer is not None and (self._conduit_hooks or self._local_conduit_hooks):
                self._fire_conduit_hooks(
                    "on_contract_removed",
                    self,
                    peer,
                )

        return result

    def get_all_spells_in_contracts(self, validate: bool = True) -> Optional[dict[str, list[Tuple[str, Spell]]]]:
        """
        Public API

        Retrieves every spell version that other conduits lend to this one through its contracts.

        Walks all current spell contracts and collects one row for each borrowed version: its spell_id and the
        borrowed Spell of exactly that version, active or parked (GitHub #558). A parked one can be listed and
        looked up, and meld refuses it. A link to a whole index lends every version of it. A loan that its lender's
        block holds back isn't listed (#569). Optionally validates contracts before collecting data.

        Args:
            validate (bool): If True, performs contract consistency validation before returning data.

        Returns:
            Optional[dict[str, list[Tuple[str, Spell]]]]: Dictionary mapping peer conduit ids to lists of (spell_id, Spell) tuples,
            or None if no contracts exist.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            TypeError: If `validate` is not a boolean.
        """
        self._qualify_contracts()
        if not isinstance(validate, bool):
            self._logger.error("validate must be bool", "get_all_spells_in_contracts")
            raise TypeError(f"Expected validate to be a boolean, got {type(validate).__name__}")
        return self._conduit_ward._get_all_spells_in_contracts(validate=validate)

    def get_spell_in_contracts(self, spell_id: str) -> Optional[tuple[str, Spell]]:
        """
        Public API

        Searches all known contracts to find the origin of a specific contracted spell.

        Looks for a specific spell by ID and returns the str of the conduit it's contracted from
        along with the spell object, if found. The answer is exactly the version the id names, active or
        parked, never another version of its index (GitHub #558); meld refuses a parked one.

        Args:
            spell_id (str): The unique ID of the spell.

        Returns:
            Optional[tuple[str, Spell]]: Tuple of (`conduit_id`, `spell`) if found, otherwise None.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            TypeError: If `spell_id` is not a string.
        """
        self._qualify_contracts()
        if not isinstance(spell_id, str):
            self._logger.error("spell_id must be str", "get_spell_in_contracts")
            raise TypeError(f"Expected spell_id to be a string, got {type(spell_id).__name__}")
        return self._conduit_ward._get_spell_in_contracts(spell_id)

    def get_spells_in_contract_by_conduit(self, conduit_id: str) -> Optional[dict[str, list[tuple[str, Spell]]]]:
        """
        Public API

        Retrieves all spell contracts associated with a specific peer conduit, identified by id.

        Returns a detailed list of all spells that this conduit currently accesses or has granted
        through its relationship with the specified peer. Each row is one version, with the Spell of exactly
        that version: a borrowed one that is parked is listed too (GitHub #558).

        Args:
            conduit_id (str): id of the target peer conduit.

        Returns:
            dict[str, list[tuple[str, Spell]]] | None: Dictionary of `spell_id` -> (`spell_id`, `Spell`) tuples or None
            if not found. If a contract exists but has no spells, inbound/outbound lists are empty.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            TypeError: If `conduit_id` is not a str.
        """
        self._qualify_contracts()
        if not isinstance(conduit_id, str):
            self._logger.error("conduit_id must be id", "get_spells_in_contract_by_conduit")
            raise TypeError(f"Expected conduit_id to be a id, got {type(conduit_id).__name__}")
        return self._conduit_ward._get_spells_in_contract_by_conduit(conduit_id)

    def get_spells_in_contract_by_conduit_name(self, conduit_name: str) -> Optional[dict[str, list[tuple[str, Spell]]]]:
        """
        Public API

        Retrieves all spell contracts associated with a peer conduit identified by name.

        Performs resolution using a human-readable name instead of str.

        Args:
            conduit_name (str): Name of the peer conduit.

        Returns:
            dict[str, list[tuple[str, Spell]]] | None: Dictionary of `spell_id` -> (`spell_id`, `Spell`) tuples or None if not found.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
            TypeError: If `conduit_name` is not a string.
        """
        self._qualify_contracts()
        if not isinstance(conduit_name, str):
            self._logger.error("conduit_name must be str", "get_spells_in_contract_by_conduit_name")
            raise TypeError(f"Expected conduit_name to be a string, got {type(conduit_name).__name__}")
        return self._conduit_ward._get_spells_in_contract_by_conduit_name(conduit_name)


    def get_contracted_conduits(self) -> Optional[list[Tuple[str, "Conduit"]]]:
        """
        Public API

        Lists all conduits that have an active spell contract with this conduit.

        Each returned conduit represents a peer in the current dynamic spell network.

        Returns:
            list[Tuple[str, Conduit]] | None: List of (`conduit_id`, `Conduit`) tuples, or None if no contracts exist.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
        """
        self._qualify_contracts()
        return self._conduit_ward._get_contracted_conduits()

    def snapshot_state(self) -> Dict[str, Any]:
        """
        Public API

        Build a read-only snapshot of Conduit state.

        Purpose:
            Provide a stable view of conduit metadata and Spellbook registries
            for diagnostics while transactions may be in-flight.
        Contract:
            - Returns detached copies of metadata and Spellbook snapshot data.
            - Includes a snapshot id for observability.
        Returns:
            Dict[str, Any]:
                Snapshot payload with conduit metadata and Spellbook snapshot.
        Raises:
            RuntimeError: If the Conduit has been cleaned.
        Threading:
            Acquires the Conduit lock while copying local metadata, then
            snapshots the Spellbook outside the lock.
        """
        self.check_cleaned()
        snapshot_id = IDBuilder.create_id()
        captured_at_ms = int(time.time() * 1000.0)

        with self._lock:
            conduit_id = self._id
            conduit_name = self._name
            conduit_state = str(self._conduit_state)
            dynamic_environment = self.__dynamic_environment__
            aetheric_frame = self._aetheric_frame_name
            spellbook = self._spellbook

        spellbook_snapshot = None
        if spellbook is not None:
            spellbook_snapshot = spellbook.snapshot_state()

        return {
            "snapshot_id": snapshot_id,
            "captured_at_ms": captured_at_ms,
            "conduit_id": conduit_id,
            "conduit_name": conduit_name,
            "conduit_state": conduit_state,
            "dynamic_environment": dynamic_environment,
            "aetheric_frame": aetheric_frame,
            "spellbook_snapshot": spellbook_snapshot,
        }

    def _describe_contract(self, conduit_id: str) -> dict:
        """
        Public API

        Produces a detailed diagnostic summary of a contract established with a specific conduit.

        This method inspects the contract associated with the provided `conduit_id` and returns metadata
        including the peer conduit's name, the number of active spells involved, and permission levels.
        Primarily used for debugging, introspection, and UI inspection tools.

        Args:
            conduit_id (str): str of the peer conduit whose contract you wish to examine.

        Returns:
            dict: Dictionary containing contract metadata, including a list of spells and their permissions.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
        """
        self._qualify_contracts()
        return self._conduit_ward._describe_contract(conduit_id)

    def validate_contracts_and_define(self) -> dict[str, bool]:
        """
        Public API

        Validates all known contracts attached to this conduit and confirms mutual agreement and consistency.

        This performs a deep validation pass, ensuring both sides list the same spells, permissions are symmetrical,
        and all referenced spells are valid.

        Returns:
            dict[str, bool]: Dictionary mapping contract ids to validation results:
                 - True: Contract is valid and consistent
                 - False: Contract is malformed or inconsistent

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
        """
        self._qualify_contracts()
        return self._conduit_ward._validate_contracts_and_define()


    def validate_received_contracts(self) -> bool:
        """
        Public API

        Performs a high-level validation check across all contracts involving this conduit.

        Aggregates the results of `_validate_contracts_and_define` to determine whether every connected
        contract is structurally valid and symmetrical.

        Returns:
            bool: True if all active contracts pass validation, False otherwise.

        Raises:
            RuntimeError: If the Conduit fails contract qualification checks (cleaned, not normal, not dynamic).
        """
        self._qualify_contracts()
        return self._conduit_ward._validate_received_contracts()


    #endregion Spell Contracting API


    #region Hooks
    def _resolve_peer_conduit_for_contract_hooks(
            self,
            conduit: Optional["Conduit"],
            conduit_id: Optional[str],
            aetheric_frame: str,
    ) -> Optional["Conduit"]:
        """
        Internal

        Resolve the peer conduit instance for contract-related hooks.

        This helper normalizes the two input forms:

            - Direct `conduit` instance, or
            - `conduit_id` + `aetheric_frame`

        so that hooks can always receive a concrete Conduit object when
        possible.

        Args:
            conduit (Conduit | None):
                Optional direct conduit instance supplied by the caller.
            conduit_id (str | None):
                Optional conduit id, used when `conduit` is not provided.
            aetheric_frame (str):
                Frame hint; "default" means this Conduit's own frame.

        Returns:
            Optional[Conduit]:
                The resolved peer conduit, or None if it cannot be resolved.
        """
        if conduit is not None:
            return conduit

        if conduit_id is None:
            return None

        frame = self._aetheric_frame_name if aetheric_frame == "default" else aetheric_frame
        if frame != self._aetheric_frame_name:
            return None
        try:
            return self._aetheric_frame._conduit_cloud.get_conduit_by_id(
                conduit_id
            )
        except Exception:
            # Hooks are advisory; failure to resolve a peer must not
            # break the primary contract APIs.
            return None

    def _fire_conduit_hooks(self, hook_name: str, *conduits: "Conduit") -> None:
        """
        Internal

        Invoke all local Conduit hooks registered under hook_name, if any.

        This uses the hook map localized into this Conduit via
        :meth:`_ensure_local_conduit_hooks`, assembled per hook name by
        :meth:`_collect_conduit_hook_chain`. The contract is intentionally
        narrow and stable:

            - Shared lineage hooks run before local conduit hooks.
            - All hooks are plain callables.
            - They are invoked as: hook(*conduits)
            - Each element in conduits MUST be a Conduit instance.
            - Exceptions are logged and suppressed so hooks cannot
              destabilize core lifecycle behavior.

        Typical patterns:

            - on_conduit_pre_created(parent)
            - on_conduit_activated(new_conduit)
            - on_conduit_post_created(parent, new_conduit)
            - on_conduit_cleanup_start(conduit)
            - on_conduit_cleanup_complete(conduit)

        Args:
            hook_name (str):
                The canonical hook name to invoke
                (e.g., "on_conduit_pre_created", "on_conduit_post_created").
            *conduits:
                One or more Conduit instances passed directly to each hook.
        """
        hook_chain = self._collect_conduit_hook_chain(hook_name)
        if not hook_chain:
            return

        for hook in hook_chain:
            try:
                hook(*conduits)
            except Exception as e:
                # Hooks are advisory; they must not break Conduit behavior.
                self._logger.error(
                    f"Error while executing hook '{hook_name}': {e}",
                    "_fire_conduit_hooks",
                    exc_info=True,
                )


#endregion Hooks
#endregion Conduit
