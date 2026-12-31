import threading
import time
from collections.abc import Generator, Iterable, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from types import MappingProxyType, ModuleType, TracebackType
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Collection,
    Optional,
    Tuple,
    Union,
)

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.aetheric_frame_configuration import (
    AethericFrameConfiguration,
)

# Melder Imports
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.devops_identity import (
    DevopsIdentity,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import (
    SpellStateChangeReason,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import (
    SpellValidity,
)
from melder.aether.conduit.conduit_ward.permissions.lending_rule import LendingRule
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.bind.scan import Scan
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.bind_window import BindWindow
from melder.aether.spellbook.configuration.spellbook_configuration import (
    SpellbookConfiguration,
)
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_3 import CompilerPhase3
from melder.aether.spellbook.spellbook_creation_system import SpellbookCreationSystem
from melder.nexus.nexus import Nexus
from melder.utilities.caching_system.caching_system import CachingSystem
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.general_helpers import EnumHelpers, SpellInputUtils
from melder.utilities.helpers.id_builder import IDBuilder
from melder.utilities.helpers.init_helpers import InitHelpers
from melder.utilities.synchronization.creation_gate import CreationGate
from melder.utilities.synchronization.phase_scheduler import PhaseScheduler
from melder.utilities.synchronization.running_checks import RunningChecks

if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
        TransactionMediator,
    )
    from melder.aether.aetheric_frame.dev_ops.dev_ops_manager import DevOpsManager
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
    from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import (
        SpellSystemStates,
    )
    from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellLocalTopology
    from melder.crystallizer.crystallizer import Crystallizer
    from melder.mutation_research.mutation_research import MutationResearch
    from melder.utilities.logger.safe_logger import SafeLogger
    from melder.utilities.synchronization.creation_gate_controller import CreationGateController
    from melder.utilities.synchronization.unit_of_work import UnitOfWork

#region Spellbook

class Spellbook(Cleanable):
    """
    Public API

    The `Spellbook` is the primary local authority for spell binding, spell
    lookup, configuration ownership, and conduit conjuration inside one
    aetheric frame. It is the object users interact with when they register
    spells, freeze configuration, begin binding transactions, and conjure the
    conduit that will execute against those registrations.

    Contract:
    - Owns the local spell registries, lookup maps, contracted-spell mirrors,
      version caches, validation system, and frame-local configuration state
      for one spellbook instance.
    - Coordinates with the shared `Aether` for frame creation, frame-level
      configuration sharing, and system-state services.
    - Admits binding and contract changes through explicit transaction windows
      rather than allowing uncontrolled registry mutation.
    - Supports exactly one conjured conduit per spellbook instance.
    - Becomes unusable after cleanup completes.

    Warning about `aetheric_frame`:
    - `aetheric_frame` is not a cosmetic namespace. Using it joins this
      Spellbook to shared frame-level configuration and visibility state inside
      Aether.
    - Reusing a frame means sharing spell visibility, configuration posture,
      and change-control surfaces with other participants in that frame.
    - Use the default frame only when the shared scope is intentional.

    Responsibilities:
    - Hold and register local spells through `bind()` and `scan()`.
    - Maintain local and contracted spell lookup surfaces.
    - Freeze and bind configuration into Aether at the correct lifecycle point.
    - Conjure and own the runtime `Conduit` for this spellbook.
    - Coordinate change-control, staged binding metadata, and contracted link state.

    Args:
        aetheric_frame (str, optional):
            Shared frame name used to bind this Spellbook to one Aether frame.
            Defaults to `"default"`. If the frame does not exist yet, Spellbook
            creates it.
        configuration (Optional[SpellbookConfiguration]):
            Optional pre-configured configuration instance to reuse for this
            frame.

    Threading / Concurrency:
        - Creates an internal `RLock` and uses it to guard registry mutation,
          cleanup staging, and transaction-sensitive local state.
        - Relies on Aether and downstream managers for cross-object coordination.

    Lifecycle / Cleanup:
        - This object owns local registries, contracted registries, validators, configuration,
          and logging.
        - It borrows the `Aether` that was live when it was built, and keeps that one. After
          `Aether().cleanup()`, the next Spellbook belongs to the next `Aether`, and an older
          one never reaches into it.
        - Cleanup is staged so component teardown happens under the lock first
          and high-level references are dropped afterward.

    Notes:
        - SpellbookConfiguration is locked automatically once the spellbook crosses into
          the conjured runtime path.
        - Frame-wide rich Spellbook configuration reuse is explicit and only
          occurs when the frame posture permits it and a shared rich config
          object already exists on the frame.

    Registration:
        MELDER KERNEL - guarded. The user DRIVES a Spellbook through its public API
        (bind/scan/conjure plus the transaction-backed SpellIndex verbs) but can never
        `bind()` the Spellbook itself. `access = "public"` reflects that hands-on
        driving.

    Subsystem Context:
        The primary front door of the `aether/spellbook` binding surface. It
        owns the local spell registries and O(1) spell-id maps, runs the
        SpellCompiler phase pipeline through `PhaseScheduler`, and conjures
        exactly ONE `Conduit` per instance. `bind()` reflects a user object into
        a `SpellIndex` (stable ULID identity + active selected spell) plus a
        `Spell` (the bind-time metadata record), and it delegates the
        conjure-only orchestration - hook flow, the `check_system_state`
        policy/posture gate, conduit-ownership stamping - to
        `SpellbookCreationSystem`. `Existence` / `SpellType` /
        `SpellbookConfiguration` are the value and policy surfaces it binds
        against.

    System Context:
        The Spellbook layer of the canonical boot order
        `Aether|AetherUtilitySystem -> Crystallizer -> MutationResearch ->
        Nexus -> AethericFrame -> Spellbook -> Conduit|Ward`. It runs AFTER a
        frame exists and BEFORE/DURING conjure, which is why joining a frame is a
        real coupling rather than a cosmetic namespace (see the aetheric_frame
        warning above): reusing a frame shares spell visibility, configuration
        posture, and change-control surfaces with every other participant. The
        `Spell` it produces is the unit of currency every downstream layer keys
        on - the SpellCompiler phases, SpellSystemStates validity, ChangeControl
        dirty-roots, and Meld resolution all resolve through it.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. The binding authority. Call bind(...)/scan(...) to register, then
        conjure(...) exactly once to build the root Conduit. Owns the APPLIED SEAMS of the
        transaction-backed SpellIndex verbs - _apply_notch, _apply_add_to_index,
        _apply_remove_from_index - which run inside the held change-control window. The
        PUBLIC verbs are on Conduit (notch_spell, add_to_spell_index,
        remove_from_spell_index): the Conduit admits the transaction because it owns the
        SpellIndex, and Spellbook applies the membership change because it owns the index
        maps. Neither half is callable on its own.
    """
    __slots__ = Cleanable.__slots__ + [
        "__dict__",
        "__weakref__",
        "_aether",
        "_aetheric_frame_name",
        "_aetheric_frame",
        "_aetheric_frame_configuration",
        "_bind",
        "_bind_windows",
        "_block_all_spells",
        "_conduit",
        "_configuration",
        "_configuration_locked",
        "_binds_before_configuration_count",
        "_conjure_dynamic_hint",
        "_conjured",
        "_cache_emit_required",
        "_caching_enabled",
        "_caching_system",
        "_contracted_spells",
        "_contracted_spells_by_id",
        "_contracted_spell_ids",
        "_contracted_indexes",
        "_held_back_contracted_spells",
        "_id",
        "_lock",
        "_logger",
        "_lookup_contracted_spells",
        "_nexus",
        "_nexus_publish_enabled",
        "_lookup_spells",
        "_phase_scheduler",
        "_phase_run_lock",
        "_spell_id_pool",
        "_spell_system_states",
        "_spell_ids",
        "_spell_id_registry",
        "_spell_indexes_by_id",
        "_spellbook_validation_required",
        "_spells",
        "_spells_by_id",
        "_transaction_identity",
        "_whitelist_all_spells",
        "_crystallizer",
        "_mutation_research",
    ]

    def __init__(self, aetheric_frame: str = "default", configuration: Optional[SpellbookConfiguration] = None,
                 logger: Optional[Any] = None):
        """
        Public API

        Initialize a Spellbook with configuration, logging, and spell registries.

        Purpose:
            Provide the primary binding and conjure surface for a single aetheric
            frame and initialize all internal registries needed for spell binding
            and contract management.

        Contract:
            - Takes the live Aether first, and keeps it (0.2.8352, GitHub #496). Until 0.2.8351, the class held
              the one from the import. So once somebody had cleaned that one up, no Spellbook could be built
              any more in that process.
            - Initializes local and contracted spell registries and lookup maps.
            - Initializes spell_id maps for O(1) resolution by current version id.
            - Attaches to an Aether frame and configures logging.
            - Seeds its own Bind registry once from the selected configuration.
              Later Book hook changes never alter configuration or sibling Books.
            - Publishes its DevOps identity only after initialization succeeds;
              a rejected configuration cannot leave a half-constructed Book registered.

        Args:
            aetheric_frame (str):
                Frame name to bind this Spellbook to.
            configuration (Optional[SpellbookConfiguration]):
                Optional configuration to reuse for the frame.
            logger (Optional[Any]):
                Optional logger instance or factory output.

        Raises:
            TypeError: If aetheric_frame is not a string.

        Threading:
            - Creates an internal RLock for subsequent synchronized operations.

        Lifecycle:
            - Owned registries are cleared and nulled during cleanup.

        Returns:
            None.
        """
        super().__init__()

        # Internal state
        self._lock: threading.RLock = threading.RLock()
        self._id: str = IDBuilder.create_id()
        # Borrowed, and never cleaned here: the Aether that is live now, and this Book's from here on. It comes
        # first, because `Nexus()` only answers once an Aether has made it, and after `Aether().cleanup()` this Book
        # can be the first one to ask for a new Aether.
        self._aether: Aether = Aether()
        self._nexus: Nexus = Nexus()
        self._conjured = False
        self._cache_emit_required: bool = False
        self._caching_enabled: bool = False
        self._caching_system: Optional[CachingSystem] = None
        # Bind-window bookkeeping, one record per window (0.2.8335, C16 of GitHub #209): request id of the window's
        # root bind session -> its BindWindow, created at the window's start (`begin_transaction`) and popped at its
        # outermost end (`_finish_bind_window`); read and written under the Book lock. A record holds the spells its
        # window staged and the late binds it registered after conjure, marked in SpellSystemStates, in bind order
        # (#330, 2026-11-23). The compile after the window's commit reads its own record
        # (`_compile_committed_late_binds`, #362, 2026-12-09), and the window's end clears exactly its marks and
        # closes its reason in the RiskManager (`_end_bind_window`), which held `_spellbook_validation_required` up
        # while the window was open. Until 0.2.8334 three Book-level collections held this state - the frame keys,
        # the staged spells and the late binds, which pinned the flag up while not empty - and another thread's
        # window start could empty them under a window still finishing (C16). Until 0.2.8328 three more collections
        # recorded what a refused window's undo had to take back; the undo is retired, and they with it.
        self._bind_windows: dict[str, BindWindow] = {}
        # Spellbook-owned persistent phase scheduler (lazy), borrowed by every
        # conjure phase group and lazy revalidation run. Created on first phase
        # run and cleaned once in Spellbook cleanup; its worker pool serves
        # conjure only, which ends it when it finishes (GitHub #622).
        self._phase_scheduler: Optional[PhaseScheduler] = None
        # Serializes phase RUNS on the shared persistent scheduler: the
        # per-run phase registry is scheduler state, so concurrent meld-time
        # revalidations (which do not hold the Spellbook lock) must not
        # interleave register/run/clear cycles. RLock so a thread that
        # already owns a run can re-enter (conjure runs structural then
        # resolution back-to-back). Runs must never be initiated from inside
        # a phase unit (worker thread) - that would deadlock against the
        # owning control thread.
        self._phase_run_lock: threading.RLock = threading.RLock()
        self._conduit: Optional[Conduit] = None
        self._nexus_publish_enabled: bool = False
        self._aetheric_frame_name: str = aetheric_frame
        if not isinstance(self._aetheric_frame_name, str):
            raise TypeError(f"aetheric_frame must be a string, got {type(self._aetheric_frame_name).__name__}")
        self._aetheric_frame = self._aether._ensure_frame(self._aetheric_frame_name)
        # Borrowed: the frame's spell-id registry, the one this Book claims every spell_id it binds in and releases
        # every one it gives up from (0.2.8327, GitHub #361). The Aether's under process-wide unique spell ids, the
        # frame's own under per-frame ones; never cleaned here.
        self._spell_id_registry: SpellIdRegistry = self._aetheric_frame.spell_id_registry
        self._crystallizer: Crystallizer = self._aetheric_frame._crystallizer
        # Borrowed world-root reference (owner ruling 2026-07-12): bound at
        # init exactly like `_crystallizer` above. The Aether builds that root
        # with itself (owner ruling 2026-08-03). `Aether.mutation_research`
        # RAISES for a cleaned root - a cleaned MR root under a live Aether
        # therefore fail-fasts Spellbook construction by design.
        self._mutation_research: MutationResearch = self._aether.mutation_research
        self._transaction_identity: DevopsIdentity = DevopsIdentity(
            owner_kind="spellbook",
            owner_id=self._id,
            aetheric_frame_name=self._aetheric_frame_name,
            metadata={
                "conjured": False,
                "conduit_id": None,
            },
            available_transactions=(
                "bind",
                "scan",
                "conjure",
                "validate",
            ),
        )
        # SpellbookConfiguration state
        self._configuration_locked: bool = False
        self._binds_before_configuration_count: int = 0
        self._conjure_dynamic_hint: Optional[bool] = None
        self._configuration: Optional[SpellbookConfiguration] = configuration
        self._aetheric_frame_configuration: Optional[AethericFrameConfiguration] = None
        # Temporary logger for configuration init; will be replaced in _initialize_logging.
        self._logger: SafeLogger = InitHelpers.resolve_safe_logger(None)
        self._initialize_aetheric_frame_configuration()
        self._initialize_configuration()
        self._caching_enabled = self._resolve_system_caching_enabled()

        # Logger setup
        self._initialize_logging(logger)

        # ACTIVE resolution surface — a spell is PULLED from all of these on inactivate
        self._spells: dict[SpellIndex, Spell] = {}          # ACTIVE: index -> active spell (cold meld resolves here)
        # ACTIVE: index id -> SpellIndex, exactly the keys of `_spells`, written beside every `_spells` write; a meld by
        # spell_index_id reads it (`_selected_spell_id_for_index_id`; TASK-2026-11-28-meld_by_spell_index_id, #346).
        self._spell_indexes_by_id: dict[str, SpellIndex] = {}
        self._lookup_spells: dict[tuple, SpellIndex] = {}   # ACTIVE: spell._key (frame_key,bind_key) -> index (binding lookup)
        self._spells_by_id: dict[str, Spell] = {}           # ACTIVE: spell_id -> active spell (meld-by-id)
        self._spell_id_pool: dict[str, Spell] = {}          # ACTIVE: spell_id -> active spell (warm pool)

        # EXISTENCE — all owned ids (active ∪ inactive); KEPT on inactivate, dropped only on full unregister.
        # Mirrored by `_spell_id_registry`: an id is here exactly while the registry names this Book its owner
        # (GitHub #361). The Nexus snapshot and bind_inactive's ownership check read it.
        self._spell_ids: set[str] = set()                   # ALL owned ids
        self._inactive_spells: dict[str, Spell] = {}  # INACTIVE owned: spell_id -> parked spell (off resolution; repopulates the 7 active maps on notch-back)
        # DISPOSAL IN FLIGHT: ids `cleanup_spell` is disposing right now, read and written only under `_lock`, so a
        # second disposal of the same spell refuses instead of repeating the first (lock_residuals, 0.2.8232).
        self._disposing_spell_ids: set[str] = set()

        # Contracted (borrowed, keyed by peer conduit id) — same split
        self._contracted_spells: dict[str, dict[SpellIndex, Spell]] = {}        # ACTIVE: conduit -> {index -> active borrowed spell}
        self._lookup_contracted_spells: dict[str, dict[tuple, SpellIndex]] = {} # ACTIVE: conduit -> {signature -> index}
        self._contracted_spells_by_id: dict[str, dict[str, Spell]] = {}         # ACTIVE: conduit -> {spell_id -> active borrowed spell}
        self._contracted_spell_ids: dict[str, set[str]] = {}                    # ALL borrowed ids per conduit (existence; contracted twin of _spell_ids)
        self._inactive_contracted_spells: dict[str, dict[str, Spell]] = {}  # INACTIVE borrowed: conduit_id -> {spell_id -> parked borrowed spell}
        # Borrowed copies that the lender blocks now (#569): conduit_id -> {spell_id -> spell}. Out of every lookup;
        # the loan stands, and the unblock puts the copy back (`_give_back_contracted_spell`).
        self._held_back_contracted_spells: dict[str, dict[str, Spell]] = {}
        self._contracted_indexes: dict[str, SpellIndex] = {}  # CONTRACTED INDEXES: index_id -> the contracted SpellIndex (concrete target; ward owns the per-peer relationship)

        # Spell States System
        self._spell_system_states: SpellSystemStates = self._aether._get_spell_system_states(aetheric_frame)
        # Validation gate used by Meld to skip safety checks when risk is zero.
        self._spellbook_validation_required: bool = True

        # Binding system
        self._bind: Bind = Bind(
            self,
            initial_hooks=self._configuration.get_bind_hooks(),
            installed_packages=self._aether._installed_packages,
        )

        # Publish only the completed Book; configuration refusal leaves no live
        # registry reference to an object whose remaining fields never initialized.
        self._transaction_identity.attach_registry(
            self._aetheric_frame.devops_information_registry,
            object_ref=self,
        )
        self._refresh_devops_identity_state()

    #region Disposal

    def cleanup(self) -> None:
        """
        Public API

        Release the Spellbook's owned runtime state and permanently retire it.

        Contract:
            - Idempotent: repeated calls are safe after `_cleaned` flips.
            - Performs component cleanup under the Spellbook lock first, then
              clears high-level references outside the lock.
            - Best-effort child cleanup: downstream cleanup failures are logged
              and teardown continues where possible.
            - After cleanup completes, local registries, configuration,
              validators, conduit references, and logger references are no
              longer usable.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._cleanup_components()

        self._cleanup_core()


    # -------------------------
    # Phase 1: Components (under lock)
    # -------------------------

    def _cleanup_components(self) -> None:
        """
        Internal

        Clean up owned registries and component references under the Spellbook lock.

        Contract:
            - Cleans local spells and SpellIndex instances, the parked
              versions and the indexes only they hold included
              (`_cleanup_spells`).
            - Clears and nulls owned and contracted registries, lookup maps,
              version caches, spell_id maps, the index-id map
              (`_spell_indexes_by_id`, with `_spells`), and the in-flight
              disposal marks.
            - Cleans every bind-window record still held - a window whose
              session never ended - then deletes the map (0.2.8335). Its
              reason leaves with the conduit's RiskManager bucket, unregistered
              first, and its late-bind marks with the lineages
              `_cleanup_spells` unregisters.
            - Releases every spell_id this Book still owns from the spell-id
              registry before dropping the owned-id set, then drops its
              borrowed reference to the registry (0.2.8327, GitHub #361).
            - Cleans local rich configuration only when it is not the
              frame-owned shared configuration object.
            - Cleans validation subsystems.
            - Retires the owned Bind and releases its registration callbacks
              before recording/configuration references are removed.
        """
        self._bind.cleanup()
        if self._conduit is not None:
            self._unregister_conduit_from_risk_manager(self._conduit._id)
        # 0) Stop the persistent phase-worker pool before registries die so
        # no in-flight phase unit can observe a half-torn Spellbook. A pool
        # still running here (conjure ends its own, GitHub #622) is
        # sentinelled and joined now.
        if self._phase_scheduler is not None:
            try:
                self._phase_scheduler.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning phase scheduler: {e}",
                    "_cleanup_components",
                    exc_info=True,
                )
        del self._phase_scheduler
        del self._phase_run_lock
        # True book death: this spellbook's ENTIRE record subtree (book
        # twin + conduit twin(s) + all spell custody) leaves the record so
        # restore never rebuilds a dead book's world. Root-conduit teardown
        # and direct cleanup both arrive here; lesser conduits never do.
        if self._crystallizer.activated:
            self._crystallizer.emit_spellbook_removed(self._id)
        self._remove_spells_from_nexus()
        # 1) Clean ONLY local spells (not contracted)
        self._cleanup_spells()

        try:
            self._spells.clear()
            self._spell_indexes_by_id.clear()
            self._inactive_spells.clear()
        except Exception as e:
            self._logger.error(f"Error clearing _spells: {e}", "_cleanup_components", exc_info=True)
        del self._spells
        del self._spell_indexes_by_id
        del self._inactive_spells

        try:
            self._spells_by_id.clear()
        except Exception as e:
            self._logger.error(f"Error clearing _spells_by_id: {e}", "_cleanup_components", exc_info=True)
        del self._spells_by_id

        try:
            self._spell_id_pool.clear()
        except Exception as e:
            self._logger.error(f"Error clearing _spell_id_pool: {e}", "_cleanup_components", exc_info=True)
        del self._spell_id_pool

        # 2) Clean lookup/contracted maps and local maps
        # Release this spellbook's framewide signature claims before dropping the
        # local lookup (best-effort; the frame may already be tearing down).
        try:
            for lookup_key in self._lookup_spells:
                self._aetheric_frame.release_lookup(lookup_key)
        except Exception as e:
            self._logger.error(f"Error releasing framewide lookups: {e}", "_cleanup_components", exc_info=True)
        try:
            self._lookup_spells.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _lookup_spells: {e}", "_cleanup_components", exc_info=True)
        del self._lookup_spells

        try:
            self._contracted_spells.clear()
            self._inactive_contracted_spells.clear()
            self._held_back_contracted_spells.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _contracted_spells: {e}", "_cleanup_components", exc_info=True)
        del self._contracted_spells
        del self._inactive_contracted_spells
        del self._held_back_contracted_spells

        try:
            self._contracted_spells_by_id.clear()
        except Exception as e:
            self._logger.error(
                f"Error cleaning _contracted_spells_by_id: {e}",
                "_cleanup_components",
                exc_info=True,
            )
        del self._contracted_spells_by_id

        try:
            self._lookup_contracted_spells.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _lookup_contracted_spells: {e}", "_cleanup_components", exc_info=True)
        del self._lookup_contracted_spells

        # 3) cleanup configuration
        try:
            configuration = self._configuration
            if (
                    configuration is not None
                    and not self._is_frame_owned_shared_configuration(configuration)
            ):
                configuration.cleanup()
        except Exception as e:
            self._logger.error(f"Error cleaning configuration: {e}", "_cleanup_components", exc_info=True)
        del self._configuration
        if self._caching_system is not None:
            try:
                self._caching_system.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning caching system: {e}",
                    "_cleanup_components",
                    exc_info=True,
                )
        del self._caching_system
        del self._cache_emit_required
        del self._caching_enabled
        del self._crystallizer
        del self._mutation_research
        self._aetheric_frame_configuration = None

        # Every spell_id this Book still owns leaves the spell-id registry with it, so another Book can bind the
        # object (0.2.8327, GitHub #361). A release from a registry its frame or Aether already cleaned is a no-op.
        try:
            for spell_id in self._spell_ids:
                self._spell_id_registry.release(spell_id, self)
            self._spell_ids.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _spell_ids: {e}", "_cleanup_components", exc_info=True)
        del self._spell_ids
        del self._spell_id_registry

        try:
            self._contracted_spell_ids.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _contracted_spell_ids: {e}", "_cleanup_components", exc_info=True)
        del self._contracted_spell_ids

        try:
            self._contracted_indexes.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _contracted_indexes: {e}", "_cleanup_components", exc_info=True)
        del self._contracted_indexes

        try:
            self._disposing_spell_ids.clear()
        except Exception as e:
            self._logger.error(f"Error cleaning _disposing_spell_ids: {e}", "_cleanup_components", exc_info=True)
        del self._disposing_spell_ids

        # A bind window whose session never ended still holds its record here (0.2.8335): the record is cleaned with
        # the Book. Its reason went with the conduit's RiskManager bucket above, its marks with the lineages.
        for window in self._bind_windows.values():
            window.cleanup()
        self._bind_windows.clear()
        del self._bind_windows

    def _cleanup_spells(self) -> None:
        """
        Internal

        Clean up local spell objects and unregister their spell indexes.

        Contract:
            - Unregisters each local SpellIndex entry from SpellSystemStates.
            - Cleans Spell and SpellIndex instances (best-effort).
            - Then retires every parked version (`_inactive_spells`) with the
              local teardown the parked branch of `_dispose_spell` runs
              (`_spellbook_cleanup` set, then `Spell.cleanup()`), and cleans
              every index only parked versions hold - one
              `remove_from_spell_index` minted; a shared index was cleaned with
              its active member above. A parked version holds no lineage
              registration, resolution-map entry or frame lookup of its own, and
              the root's teardown has already unregistered its index from the
              frame (`_unregister_conduit_spells_from_aether`), so nothing else
              is owed. (book_teardown_parked, 0.2.8260)
            - Every index it ends - an active member's, and every index only
              parked versions hold - takes its creation gate with it: the gate
              registered under the index's id with the frame's controller is
              unregistered and cleaned (`_release_unwound_gate`), as
              `_destroy_spell_index` does for one lineage end. Until 0.2.8331 the
              gates stayed registered until the frame was torn down, one per
              index of every torn-down root (C10 of GitHub #209). The root's
              teardown has already closed them and waited for the melds inside
              (`Conduit._close_gates_for_teardown`); an unconjured Book has no
              conduit and registered no gate.
            - Logs cleanup errors and continues.

        Threading:
            Runs under the Spellbook lock (`_cleanup_components`); each spell's
            and each index's lock is taken under it, the order the active loop
            and conjure's ownership stamping already take.

        Returns:
            None.
        """
        # The gates the owner stamps registered for this Book's indexes live in its root conduit's controller, the
        # frame's; each index this teardown ends releases its gate (C10 of GitHub #209, 0.2.8331).
        gate_controller = self._conduit._creation_gate_controller if self._conduit is not None else None
        for spell_index, spell in self._spells.items():
            try:
                spell_index_label = spell_index.id
            except Exception:
                spell_index_label = f"<spell-index:{id(spell_index)}>"
            try:
                self._spell_system_states.unregister_index(spell_index)
            except Exception as e:
                self._logger.error(
                    f"Error unregistering spell index '{spell_index_label}': {e}",
                    "_cleanup_spells",
                    exc_info=True,
                )
            if gate_controller is not None:
                self._release_index_gate_for_teardown(gate_controller, spell_index_label)
            try:
                spell._spellbook_cleanup = True
                spell.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning spell '{spell_index_label}': {e}",
                    "_cleanup_spells",
                    exc_info=True,
                )
            try:
                spell_index.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning spell index '{spell_index_label}': {e}",
                    "_cleanup_spells",
                    exc_info=True,
                )
        # Parked versions and the indexes only they hold (book_teardown_parked, 0.2.8260). The loop above reaches an
        # index through its active member, so until 0.2.8260 a parked version - on a shared index, or alone in one
        # `remove_from_spell_index` minted - stayed uncleaned, and its direct `cleanup()` then routed to this
        # torn-down Book and raised. Each version's index is read while the version is live, then the version is
        # retired locally; an index no active member holds is cleaned after its versions.
        parked_only_indexes: dict[str, SpellIndex] = {}
        for spell_id, spell in self._inactive_spells.items():
            try:
                parked_index = spell.spell_index
                if parked_index not in self._spells:
                    parked_only_indexes[parked_index.id] = parked_index
                spell._spellbook_cleanup = True
                spell.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning parked spell '{spell_id}': {e}",
                    "_cleanup_spells",
                    exc_info=True,
                )
        for index_id, parked_index in parked_only_indexes.items():
            if gate_controller is not None:
                self._release_index_gate_for_teardown(gate_controller, index_id)
            try:
                parked_index.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning parked-only spell index '{index_id}': {e}",
                    "_cleanup_spells",
                    exc_info=True,
                )

    def _release_index_gate_for_teardown(self, gate_controller: CreationGateController, index_id: str) -> None:
        """
        Internal

        Release the creation gate of one index the Book's teardown ends, logging a failure instead of raising.

        Contract:
            - Runs `_release_unwound_gate` - unregister the gate from the frame's controller, then clean it; a no-op
              when no gate is registered under `index_id`, as in an automatic world (C10 of GitHub #209, 0.2.8331).
            - Best effort, as every step of `_cleanup_spells` is: an error is logged at ERROR and the teardown goes
              on, so one index cannot keep the others' gates registered.

        Args:
            gate_controller: The frame's CreationGateController, reached through the Book's root conduit.
            index_id: The id of the index being ended.

        Returns:
            None.

        Threading:
            Called under the Book lock by `_cleanup_spells`; the controller's registry takes no lock and the gate only
            its own, and neither takes a Book lock, so no lock-order edge is added.
        """
        try:
            Spellbook._release_unwound_gate(gate_controller, index_id)
        except Exception as e:
            self._logger.error(
                f"Error releasing the creation gate of spell index '{index_id}': {e}",
                "_cleanup_spells",
                exc_info=True,
            )

    def _own_spell_index_ids(self) -> tuple[str, ...]:
        """
        Internal

        The ids of every index this Book's own versions belong to: its active members' indexes and its parked
        versions' indexes, an index only parked versions hold included.

        Contract:
            - Contracted copies of another Book's versions are not included: their indexes are the lender's, and a
              borrower's teardown must leave the lender's gates open.
            - Read under the Book lock, so no disposal can pop a parked version - and delete its fields - while its
              index is read (`Spell.cleanup` deletes them only after that pop, under this lock).
            - The root's teardown closes these indexes' creation gates first (`Conduit._close_gates_for_teardown`;
              C10 of GitHub #209, 0.2.8331).

        Returns:
            tuple[str, ...]: The index ids, each once, in no particular order.

        Raises:
            RuntimeError: If this Spellbook has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            index_ids = {spell_index.id for spell_index in self._spells}
            index_ids.update(spell.spell_index.id for spell in self._inactive_spells.values())
        return tuple(index_ids)

    def _cleanup_and_remove_spell(self, spell: Union[Spell, str], *, wait_until: Optional[float] = None) -> None:
        """
        Internal

        Retire an ACTIVE version that is the last of its lineage: the step of
        the spell-cleanup route that ends a lineage whose last version is
        active.

        Purpose:
            Take the version off every Spellbook, frame, Nexus and risk surface,
            end its index through `_destroy_spell_index` - the one routine every
            lineage end runs - and only then tear the version down.

        Contract:
            - Private since 0.2.8318 (the public `cleanup_and_remove_spell`
              until then): spells are retired through `cleanup_spell` - the
              Book's way in, through the root conduit's `cleanup_spell` once
              conjured - which releases the version's contracts, tells
              index-link borrowers and invalidates the version before it calls
              this from `_dispose_spell`; a direct `Spell.cleanup()` enters the
              same route (spell_cleanup_route_2026_11_30).
            - Accepts either a live `Spell` or its current `spell_id`, of a
              version this Book owns as active.
            - Refuses the active member of an index that also holds parked
              versions (`SpellIndex.is_sole_member` False) before anything is
              unregistered, and changes nothing. `_dispose_spell` refuses it
              first, so the route never meets this refusal; it guards the step's
              own invariant. Book teardown and the parked disposal never reach
              this method.
            - The order: the spell's crystal leaves the record, the RiskManager
              entry goes (best effort, when conjured), the owned id maps and the
              Nexus record go (`_unregister_owned_spell_id`), the index ends in
              `_destroy_spell_index` (the Book maps, the frame's address claim,
              the index's frame registration - the frame's link to this Book's
              spell ids stays -, the lineage state, the wait for the checks that
              may still hold the spell, the index's creation gate, the index
              crystal, the index), and the spell's local teardown runs
              last. Until 0.2.8318 this method removed the index from the frame
              with the root-wide verb, which dropped the frame's link to the
              Book's spell ids with the Book's last index, and left the index's
              gate registered.

        Args:
            spell:
                Live local spell instance or current versioned `spell_id`.
            wait_until:
                The moment until which the call may wait for running checks
                (`RunningChecks.deadline()`), or None to take one of its own.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the spell is not found locally or is not owned by this
                Spellbook.
            RuntimeError:
                If the spell is the active member of an index that also holds
                parked versions; nothing changes. Notch the index to one of
                them, dispose them with `cleanup_spell`, or move them out with
                `remove_from_spell_index` first.
            RuntimeError:
                If this Spellbook has been cleaned - including one torn down
                while the call waited for its lock, unless that teardown cleaned
                the Spell given (then the call returns).

        Threading:
            Resolves the spell, refuses an active member whose index holds
            parked versions (the index's membership is read under the index
            lock inside the Spellbook lock - Spellbook -> index, the order
            `_dispose_spell` takes, so no new edge) and emits the spell's
            removal under the Spellbook lock; releases it for the risk-manager
            call; takes it again to drop the id maps (the Nexus record is
            removed after); `_destroy_spell_index` takes it once more for the
            Book maps and then the frame and gate-controller calls alone; and
            the spell is cleaned last, holding no Spellbook or frame lock. A
            direct `Spell.cleanup()` reaches the route outside its spell lock
            (0.2.8233), so Book teardown and conjure's ownership stamping, which
            take spell locks under the Spellbook lock, never wait on a removal
            that waits on them. A call that passes `check_cleaned()` and then
            waits for the lock while the Book is torn down re-checks under it:
            teardown cleaned every active spell, so a Spell it cleaned returns
            and anything else raises the cleaned-Book error. A teardown that
            starts after the first locked section is not ordered against the
            rest of the removal (callers quiesce removals before tearing a Book
            down). (direct_spell_cleanup_lock_order, 0.2.8233)
        """
        self.check_cleaned()
        target_spell: Optional[Spell]
        target_spell_id: str
        with self._lock:
            if self._cleaned:
                # Torn down while this call waited for the lock: the maps below are gone. Book teardown cleaned every
                # active spell, so a Spell it cleaned has nothing left to remove; anything else gets the error a call
                # made after the teardown gets (direct_spell_cleanup_lock_order, 0.2.8233).
                if not isinstance(spell, str) and spell._cleaned:
                    return
                self.check_cleaned()
            if isinstance(spell, str):
                target_spell_id = spell
                target_spell = self._spells_by_id.get(target_spell_id)
            else:
                target_spell_id = spell.spell_id
                target_spell = self._spells_by_id.get(target_spell_id)

            if target_spell is None:
                raise RuntimeError("Spellbook could not resolve the requested local spell.")
            if not isinstance(spell, str) and target_spell is not spell:
                raise RuntimeError("Spellbook can only remove the exact local spell instance.")
            if target_spell._cleaned:
                return

            target_spell_index = target_spell.spell_index
            # The active member of an index that still holds parked versions is refused, as cleanup_spell refuses
            # it: removing it here would clean the index under those versions, where no later call reaches them.
            # Book teardown and the parked disposal never route here - they set _spellbook_cleanup first - and since
            # 0.2.8318 the route's `_dispose_spell` refuses it before calling here, so this guards the step's own
            # invariant (direct_cleanup_refusal, 0.2.8256; spell_cleanup_route_2026_11_30).
            if not target_spell_index.is_sole_member(target_spell_id):
                refusal = (
                    f"Spellbook cannot remove spell {target_spell_id}: it is the active member of a multi-member "
                    f"index, and disposing it would leave the index's parked versions without an active one. Notch "
                    f"the index to one of them, dispose them with cleanup_spell, or move them out with "
                    f"remove_from_spell_index first."
                )
                self._logger.error(refusal, "_cleanup_and_remove_spell", exc_info=True)
                raise RuntimeError(refusal)
            target_lookup_key = target_spell.key
            owner_conduit_id = target_spell._owner_conduit_id

            # True removal: custody leaves the record entirely (both
            # locations) so restore never rebuilds a shed spell. The index's
            # membership twin leaves the record with the index, in
            # `_destroy_spell_index` below.
            if self._crystallizer.activated:
                self._crystallizer.emit_spell_removed(
                    target_spell_id, frame_name=self._aetheric_frame_name
                )

        if self._conjured and owner_conduit_id:
            self._unregister_spell_with_risk_manager(owner_conduit_id, target_spell)

        self._unregister_owned_spell_id(target_spell_id, target_spell)
        # Announced while the class is still whole, so what waits for its names is judged anew (GitHub #531).
        self._mark_for_change(departed=[target_spell])

        # The lineage ends in `_destroy_spell_index`, the routine every lineage end runs
        # (spell_cleanup_route_2026_11_30, 0.2.8318): the Book maps; the FRAMEWIDE binding-signature claim, released
        # BY SPELL_ID - popping `_lookup_spells` clears only this Book's local map, the frame's LookupContainer would
        # otherwise keep the signature mapped to the destroyed id and refuse a later bind under it
        # (`lookup_container.py:18-20`: "a spellbook cleaning up must release its keys"), and
        # `release_lookup_by_spell_id`, unlike `release_lookup` by key, releases only a claim this spell holds; the
        # index's frame registration through the single-index verb, so the frame keeps its link to this Book's
        # spell ids (until 0.2.8318 the root-wide verb dropped it with the Book's last index - C1 of #209); the
        # lineage state; the index's creation gate (left registered until 0.2.8318 - C2); the index crystal; and
        # the index. The spell's local teardown runs after, last.
        self._destroy_spell_index(
            target_spell_index,
            spell_id=target_spell_id,
            binding_key=target_lookup_key,
            owner_conduit_id=owner_conduit_id,
            wait_until=wait_until if wait_until is not None else RunningChecks.deadline(),
        )

        target_spell._spellbook_cleanup = True
        target_spell.cleanup()


    # -------------------------
    # Phase 2: Core teardown (after lock)
    # -------------------------

    def _cleanup_core(self) -> None:
        """Drop high-level references after owned children are cleaned, with logging last."""

        # Drop high-level refs (no try/catch for simple reference deletion).
        del self._bind
        del self._aetheric_frame_name
        del self._aetheric_frame
        del self._id
        del self._conduit
        del self._conjured
        self._transaction_identity.cleanup()
        del self._transaction_identity
        del self._spell_system_states
        del self._configuration_locked
        del self._binds_before_configuration_count
        del self._conjure_dynamic_hint
        del self._spellbook_validation_required
        del self._nexus_publish_enabled
        del self._nexus
        del self._aether
        self._crystallizer = None
        self._mutation_research = None

        try:
            if hasattr(self._logger, "cleanup"):
                self._logger.cleanup()
        except Exception as e:
            self._logger.error(f"Error during logger cleanup: {e}", "_cleanup_core", exc_info=True)
        del self._logger


    #endregion Disposal
    #region Context Manager
    def __enter__(self) -> Spellbook:
        """
        Enter the Spellbook lock context and return `self`.

        Purpose:
            Allow internal multistep operations to hold the Spellbook lock
            across a controlled block without exposing `_lock` directly.

        Returns:
            Spellbook:
                This Spellbook instance while the lock is held.
        """
        self.check_cleaned()
        self._lock.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Exit the Spellbook lock context.

        Contract:
            - Releases unconditionally, including when the block raised. Exception
              arguments are accepted and IGNORED, so no exception is suppressed here.
            - Exactly one release per `__enter__`; the lock is reentrant, so nested
              `with` blocks are legal and each level must exit.

        Threading:
            Releases the spellbook lock acquired by `__enter__`.

        Lifecycle / Cleanup:
            Performs no cleaned-state check - it is purely the unlock half.

        Raises:
            RuntimeError: If called without a matching `__enter__` on this thread.

        Returns:
            None.
        """
        self._lock.release()

    #endregion Context Manager

    def _refresh_local_spell_ids(self) -> None:
        """
        Internal

        Rebuilds the owned-id cache (`_spell_ids`) as the union of the active
        id-pool keys (`_spells_by_id`) and the inactive parking-lot keys
        (`_inactive_spells`) -- every owned spell id, active or inactive.

        O(1)-amortized delta-sync against those live keyviews (no nested rebuild
        over index members); the sole consumer is the Nexus snapshot.

        Contract:
            - Keeps the spell-id registry equal to the set (0.2.8327, GitHub #361):
              a stale id is dropped and released; a missing id is claimed first and
              added only when this Book holds it - one another Book holds is logged
              at ERROR and left out, because it is that Book's.
        """
        with self._lock:
            if self._spell_ids is None or self._spells_by_id is None or self._inactive_spells is None:
                return

            # O(1)-amortized: owned id set == active id-pool keys + inactive parking-lot keys.
            # Delta-sync against those live keyviews instead of a nested rebuild over index members.
            target = self._spells_by_id.keys() | self._inactive_spells.keys()
            for spell_id in self._spell_ids - target:   # drop what is stale
                self._spell_ids.discard(spell_id)
                self._spell_id_registry.release(spell_id, self)
            for spell_id in target - self._spell_ids:   # add what is missing, once this Book holds it
                holder = self._spell_id_registry.claim(spell_id, self)
                if holder is not None and holder is not self:
                    self._logger.error(
                        f"Owned spell_id {spell_id} is registered to another Spellbook; it is left out of this "
                        "Spellbook's owned ids.",
                        "_refresh_local_spell_ids",
                    )
                    continue
                self._spell_ids.add(spell_id)

    def _refresh_contracted_spell_ids(self) -> None:
        """
        Internal

        Rebuilds the per-conduit contracted version caches (`_contracted_spell_ids`)
        from the current `_contracted_spells` structure.

        After this runs:
            - Each conduit_id in `_contracted_spells` will have a corresponding
              ConcurrentSet[str] in `_contracted_spell_ids` containing all
              version IDs (SHA256) for that conduit’s spells.
        """
        with self._lock:
            if self._contracted_spells is None or self._contracted_spell_ids is None:
                return

            # Blow away old caches and rebuild them from scratch
            self._contracted_spell_ids.clear()

            for conduit_id, spell_map in self._contracted_spells.items():
                conduit_spell_ids = set[str]()
                for spell_index in spell_map.keys():
                    # A locked copy: a lender's cleanup_spell takes no transaction, and may change the index while
                    # this walks it (GitHub #627).
                    member_ids = spell_index.spells_in_index()
                    if not member_ids:
                        continue
                    for member_id in member_ids:
                        conduit_spell_ids.add(member_id)
                self._contracted_spell_ids[conduit_id] = conduit_spell_ids


    def _refresh_all_spell_ids(self) -> None:
        """
        Internal

        Convenience method to refresh both local and contracted
        spell version caches in one call.
        """
        self._refresh_local_spell_ids()
        self._refresh_contracted_spell_ids()

    def _get_required_conduit_surface(self) -> Conduit:
        """
        Return the live-conjured conduit surface or raise.
        """
        conduit = self._conduit
        if conduit is None:
            raise RuntimeError("Spellbook requires a live conjured conduit.")
        return conduit

    def _get_required_configuration(self) -> SpellbookConfiguration:
        """
        Return the live spellbook configuration or raise.
        """
        configuration = self._configuration
        if configuration is None:
            raise RuntimeError("Spellbook configuration is unavailable.")
        return configuration

    def _resolve_system_caching_enabled(self) -> bool:
        """
        Internal

        Return the authoritative caching posture for this Spellbook's frame.

        Contract:
            - Caching is owned entirely by the frame: both the toggle
              (`system_caching_enabled`) and the cache root path live on the
              `AethericFrameConfiguration`.

        Returns:
            bool: True when caching is enabled for this Spellbook's frame.
        """
        frame_configuration = self._aetheric_frame_configuration
        return (
            frame_configuration is not None
            and frame_configuration.system_caching_enabled
        )

    def _system_caching_enabled_in_aether(self) -> bool:
        """
        Internal

        Return whether this Spellbook currently treats system caching as enabled
        and mirror that onto the spell-level cache posture flag.

        Returns:
            bool:
                True when caching is enabled for this Spellbook's frame.
        """
        self._caching_enabled = self._resolve_system_caching_enabled()
        return self._caching_enabled

    def _get_or_create_caching_system(
            self,
            conduit_name: Optional[str] = None,
    ) -> CachingSystem:
        """
        Internal

        Lazily resolve the Spellbook-owned conduit cache utility.

        Purpose:
            Build the cache utility only when:
            - the Aether root config explicitly enables caching, and
            - this Spellbook already owns a root conduit.

        Contract:
            - Reuses the same utility instance after first creation.
            - The Aether's `StorageFolders` say where the plans lie: in the cache
              folder of this version and installed copy, and there in the folder
              that the frame's `system_cache_root_path` names (0.2.8354, GitHub
              #488). The first Spellbook of a new version deletes the caches of
              older ones that way, unless the import has done it.
            - Assumes the caller already proved:
              - root caching is enabled, and
              - the Spellbook owns a root conduit.

        Returns:
            CachingSystem:
                The Spellbook-owned cache utility.
        """
        with self._lock:
            caching_system = self._caching_system
            if caching_system is not None:
                return caching_system
            if conduit_name is None:
                conduit_name = self._conduit._name
            caching_system = CachingSystem(
                frame_name=self._aetheric_frame_name,
                conduit_name=conduit_name,
                cache_root_path=(
                    self._aether.storage_folders.open_cache_folder()
                    / self._aetheric_frame_configuration.system_cache_root_path
                ),
                logger=self._logger,
            )
            self._caching_system = caching_system
            return caching_system

    def _emit_spell_cache(
            self,
            spell: Spell,
    ) -> bool:
        """
        Internal

        Emit one spell's current cache payload into the Spellbook-owned cache.

        Purpose:
            Keep cache-file ownership on Spellbook while allowing public
            spell-facing callers to delegate the actual write here.

        Contract:
            - Returns early when the spell cache policy bit is disabled.
            - Requires the spell to belong to this Spellbook.
            - Stages the current phase-11 artifact cache payload.
            - Hands the payload to the Spellbook-owned `CachingSystem`.
            - Every constructed spell's payload is replayable (2026-09-26): rows
              carry contract override payload entries as scalars or as phase-9
              references resolved against the live descriptor at hydration, so
              no emission gate refuses a plan here any more (the option-B gate
              of task 4 is retired).

        Args:
            spell:
                Spell whose current runtime payload should be emitted.

        Returns:
            bool:
                True when a payload was emitted, otherwise False.
        """
        if not spell._caching_enabled:
            return False
        if spell._spellbook is not self:
            raise RuntimeError(
                "Spell cache emission requires the spell to belong to this Spellbook."
            )
        caching_system = self._get_or_create_caching_system()
        if caching_system.has_spell_payload(spell.spell_id):
            return False
        try:
            artifact = spell._compiler_artifact
            if (
                    artifact is None
                    or artifact._spell_codegen_creation is None
            ):
                return False
            from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.manifest_creation_cache import (
                MANIFEST_METADATA_KEY,
            )
            from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.manifest_creation_cache import (
                build_package as build_manifest_package,
            )
            if (
                    artifact._spell_codegen_creation.metadata.get(
                        MANIFEST_METADATA_KEY
                    )
                    is None
            ):
                # Every codegen family publishes a manifest; the legacy
                # non-manifest codec is retired (2026-09-26), so a creation
                # without one has no cache payload.
                return False
            # The manifest already IS the cache payload, so export is a
            # metadata read instead of a full both-lane recompile.
            spell_payload = build_manifest_package(spell)
        except Exception as exc:
            if self._logger is not None:
                self._logger.error(
                    f"Failed to stage cache payload for spell_id={spell.spell_id}: {exc}",
                    "_emit_spell_cache",
                    exc_info=True,
                )
            return False
        caching_system.upsert_spell_payload(spell.spell_id, spell_payload)
        self._cache_emit_required = True
        return True

    def _emit_cache_file_if_required(self) -> bool:
        """
        Internal

        Emit the Spellbook-owned cache file only when this operation staged new
        cache into the in-memory bundle.

        Purpose:
            Keep cache persistence on top-level operation boundaries instead of
            forcing synchronous file writes from the publish hot path.

        Contract:
            - Returns early when no new cache was staged since the last emit.
            - Emits at most once per staged operation window: the flag is
              cleared under the Book lock before the save.
            - A save the operating system refuses is not an error (the bundle
              is an accelerator): `CachingSystem.emit()` logs it and returns
              False, the flag stays cleared - no meld retries the save or
              waits on it - and the payloads stay staged in memory, so the
              next staging or conjure saves them. Every meld door calls this
              after building its object, so a refused save never fails a
              meld.
            - Any other exception from the save restores the emit-required
              flag, so a later caller can retry, and propagates: it would be
              a Melder defect, not an I/O refusal.

        Returns:
            bool:
                True when the cache file was written; False when nothing was
                staged since the last save or the operating system refused the
                save.
        """
        # Lock-free fast path: this runs on every meld, and the flag is False
        # for all but the one meld that follows fresh cache staging. A stale
        # read here only delays the emit to the next meld boundary; the locked
        # re-check below keeps the actual emit single-shot.
        if not self._cache_emit_required:
            return False
        with self._lock:
            if not self._cache_emit_required:
                return False
            self._cache_emit_required = False
        try:
            return self._get_or_create_caching_system().emit()
        except Exception:
            with self._lock:
                self._cache_emit_required = True
            raise

    def _emit_cache_file(self, spell: Spell) -> bool:
        """
        Internal

        Emit the Spellbook-owned cache file for the current in-memory cache state.

        Purpose:
            Keep cache-file ownership on Spellbook while allowing spell-facing
            callers to force a file emit through a Spellbook-controlled seam.

        Contract:
            - Returns early when the spell cache policy bit is disabled.
            - Requires the spell to belong to this Spellbook.
            - Saves the current `CachingSystem` in-memory state through
              `_emit_cache_file_if_required`, so it writes only when cache was
              staged since the last save, and a save the operating system
              refuses returns False (logged by the cache utility) instead of
              raising.

        Args:
            spell:
                Spell requesting the Spellbook-owned cache file emit.

        Returns:
            bool:
                True when the cache file was written; False when caching is
                off for the spell, nothing was staged since the last save, or
                the save was refused.

        Raises:
            RuntimeError:
                If the spell does not belong to this Spellbook.
        """
        if not spell._caching_enabled:
            return False
        if spell._spellbook is not self:
            raise RuntimeError(
                "Spell cache-file emission requires the spell to belong to this Spellbook."
            )
        return self._emit_cache_file_if_required()

    def _register_owned_spell_id(self, spell_id: str, spell: Spell) -> None:
        """
        Internal

        Register the current spell_id mapping for an owned spell.

        Purpose:
            Provide O(1) lookup by the current version id for owned spells.

        Contract:
            - Only the current version id is stored in the map.
            - Raises if the id is mapped to a different spell.

        Args:
            spell_id (str): Current version id for the spell.
            spell (Spell): Owned spell instance.

        Raises:
            RuntimeError: If the Spellbook is cleaned or the map is missing.
            RuntimeError: If the id already maps to a different spell.

        Threading:
            - Acquires the Spellbook lock.
        """
        with self._lock:
            existing = self._spells_by_id.get(spell_id)
            if existing is not None and existing is not spell:
                self._logger.error(
                    f"spell_id collision for owned spell_id={spell_id}",
                    "_register_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"spell_id collision for owned spell_id={spell_id}")
            self._spells_by_id[spell_id] = spell
            existing_pool = self._spell_id_pool.get(spell_id)
            if existing_pool is not None and existing_pool is not spell:
                self._logger.error(
                    f"spell_id collision for spell_id_pool spell_id={spell_id}",
                    "_register_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"spell_id collision for spell_id_pool spell_id={spell_id}")
            self._spell_id_pool[spell_id] = spell

    def _update_owned_spell_id(self, old_id: str, new_id: str, spell: Spell) -> None:
        """
        Internal

        Update the owned spell_id map entry after a SpellIndex version change.

        Contract:
            - Removes the old id mapping and registers the new id mapping.
            - Adds the new id to the local version cache.

        Args:
            old_id (str): Previous version id for the spell index.
            new_id (str): New version id for the spell index.
            spell (Spell): Owned spell instance.

        Raises:
            RuntimeError: If the map is missing or does not contain the old id.
            RuntimeError: If the new id collides with another spell.

        Threading:
            - Acquires the Spellbook lock.
        """
        if old_id == new_id:
            return
        with self._lock:
            if self._spells_by_id is None:
                self._logger.error("Owned spell_id map is not available.", "_update_owned_spell_id")
                raise RuntimeError("Owned spell_id map is not available.")
            existing_old = self._spells_by_id.get(old_id)
            if existing_old is None:
                self._logger.error(
                    f"Owned spell_id not found for update (old_id={old_id}).",
                    "_update_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id not found for update (old_id={old_id}).")
            if existing_old is not spell:
                self._logger.error(
                    f"Owned spell_id mapped to a different spell (old_id={old_id}).",
                    "_update_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id mapped to a different spell (old_id={old_id}).")
            existing_new = self._spells_by_id.get(new_id)
            if existing_new is not None and existing_new is not spell:
                self._logger.error(
                    f"Owned spell_id collision for new_id={new_id}",
                    "_update_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id collision for new_id={new_id}")

            self._spells_by_id.pop(old_id, None)
            self._spells_by_id[new_id] = spell
            self._spell_id_pool.pop(old_id, None)
            existing_pool = self._spell_id_pool.get(new_id)
            if existing_pool is not None and existing_pool is not spell:
                self._logger.error(
                    f"spell_id collision for spell_id_pool new_id={new_id}",
                    "_update_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"spell_id collision for spell_id_pool new_id={new_id}")
            self._spell_id_pool[new_id] = spell
            if self._spell_ids is not None:
                self._spell_ids.add(new_id)
        self._replace_spell_record_in_nexus(old_id, spell)

    def _unregister_owned_spell_id(self, spell_id: str, spell: Spell) -> None:
        """
        Internal

        Remove an owned spell_id mapping for the given spell.

        Purpose:
            Keep owned spell_id lookups and the spell_id_pool consistent when
            a locally owned spell is removed or transferred.
        Contract:
            - Removes the spell_id from `_spells_by_id` when present.
            - Removes the spell_id from `_spell_id_pool` when present.
            - Raises if the spell_id maps to a different spell in either map.
            - Drops the id from the owned-id set and releases it from the spell-id
              registry, so another Book can bind the object (0.2.8327, GitHub #361).
              A transfer moves the registry entry to its target first, so the
              release finds another holder there and leaves it.
        Args:
            spell_id (str): Current version id for the spell.
            spell (Spell): Owned spell instance being removed.
        Raises:
            RuntimeError: If the owned id map is missing.
            RuntimeError: If the spell_id maps to a different spell.
        Threading:
            - Acquires the Spellbook lock.
        """
        with self._lock:
            existing = self._spells_by_id.get(spell_id)
            if existing is not None and existing is not spell:
                self._logger.error(
                    f"Owned spell_id mapped to a different spell (spell_id={spell_id}).",
                    "_unregister_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Owned spell_id mapped to a different spell (spell_id={spell_id})."
                )
            self._spells_by_id.pop(spell_id, None)

            existing_pool = self._spell_id_pool.get(spell_id)
            if existing_pool is not None and existing_pool is not spell:
                self._logger.error(
                    f"spell_id_pool mapped to a different spell (spell_id={spell_id}).",
                    "_unregister_owned_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"spell_id_pool mapped to a different spell (spell_id={spell_id})."
                )
            self._spell_id_pool.pop(spell_id, None)
            self._spell_ids.discard(spell_id)
            self._spell_id_registry.release(spell_id, self)
        if self._nexus_publish_enabled:
            self._nexus._remove_spell_record(
                self._id,
                spell_id,
                self._aetheric_frame_name,
            )

    def _register_contracted_spell_id(self, conduit_id: str, spell_id: str, spell: Spell) -> None:
        """
        Internal

        Register the current spell_id mapping for a contracted spell.

        Purpose:
            Provide O(1) lookup by the current version id for contracted spells.

        Contract:
            - Mapping is stored under the given conduit_id.
            - Raises if the id is mapped to a different spell.

        Args:
            conduit_id (str): Peer conduit id that owns the contract.
            spell_id (str): Current version id for the spell.
            spell (Spell): Contracted spell instance.

        Raises:
            RuntimeError: If the contracted map is missing.
            RuntimeError: If the id already maps to a different spell.

        Threading:
            - Acquires the Spellbook lock.
        """
        with self._lock:
            if self._contracted_spells_by_id is None:
                self._logger.error("Contracted spell_id map is not available.", "_register_contracted_spell_id")
                raise RuntimeError("Contracted spell_id map is not available.")
            spell_map = self._contracted_spells_by_id.get(conduit_id)
            if spell_map is None:
                self._logger.error(
                    f"Contracted spell_id map missing for conduit_id={conduit_id}",
                    "_register_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id map missing for conduit_id={conduit_id}")
            existing = spell_map.get(spell_id)
            if existing is not None and existing is not spell:
                self._logger.error(
                    f"Contracted spell_id collision for conduit_id={conduit_id}, spell_id={spell_id}",
                    "_register_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Contracted spell_id collision for conduit_id={conduit_id}, spell_id={spell_id}"
                )
            spell_map[spell_id] = spell
            existing_pool = self._spell_id_pool.get(spell_id)
            if existing_pool is not None and existing_pool is not spell:
                self._logger.error(
                    f"Contracted spell_id collision for spell_id_pool spell_id={spell_id}",
                    "_register_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id collision for spell_id_pool spell_id={spell_id}")
            self._spell_id_pool[spell_id] = spell

    def _update_contracted_spell_id(
            self,
            conduit_id: str,
            old_id: str,
            new_id: str,
            spell: Spell,
    ) -> None:
        """
        Internal

        Update the contracted spell_id map entry after a SpellIndex version change.

        Contract:
            - Removes the old id mapping and registers the new id mapping.
            - Adds the new id to the per-conduit version cache.

        Args:
            conduit_id (str): Peer conduit id that owns the contract.
            old_id (str): The previous version id for the spell index.
            new_id (str): New version id for the spell index.
            spell (Spell): Contracted spell instance.

        Raises:
            RuntimeError: If the map is missing or does not contain the old id.
            RuntimeError: If the new id collides with another spell.

        Threading:
            - Acquires the Spellbook lock.
        """
        if old_id == new_id:
            return
        with self._lock:
            if self._contracted_spells_by_id is None:
                self._logger.error("Contracted spell_id map is not available.", "_update_contracted_spell_id")
                raise RuntimeError("Contracted spell_id map is not available.")
            spell_map = self._contracted_spells_by_id.get(conduit_id)
            if spell_map is None:
                self._logger.error(
                    f"Contracted spell_id map missing for conduit_id={conduit_id}",
                    "_update_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id map missing for conduit_id={conduit_id}")
            existing_old = spell_map.get(old_id)
            if existing_old is None:
                self._logger.error(
                    f"Contracted spell_id not found for update (old_id={old_id}).",
                    "_update_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id not found for update (old_id={old_id}).")
            if existing_old is not spell:
                self._logger.error(
                    f"Contracted spell_id mapped to a different spell (old_id={old_id}).",
                    "_update_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id mapped to a different spell (old_id={old_id}).")
            existing_new = spell_map.get(new_id)
            if existing_new is not None and existing_new is not spell:
                self._logger.error(
                    f"Contracted spell_id collision for new_id={new_id}",
                    "_update_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id collision for new_id={new_id}")

            spell_map.pop(old_id, None)
            spell_map[new_id] = spell
            self._spell_id_pool.pop(old_id, None)
            existing_pool = self._spell_id_pool.get(new_id)
            if existing_pool is not None and existing_pool is not spell:
                self._logger.error(
                    f"Contracted spell_id collision for spell_id_pool new_id={new_id}",
                    "_update_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id collision for spell_id_pool new_id={new_id}")
            self._spell_id_pool[new_id] = spell
            if self._contracted_spell_ids is not None:
                conduit_spell_ids = self._contracted_spell_ids.get(conduit_id)
                if conduit_spell_ids is None:
                    self._logger.error(
                        f"Contracted version cache missing for conduit_id={conduit_id}",
                        "_update_contracted_spell_id",
                        exc_info=True,
                    )
                    raise RuntimeError(f"Contracted version cache missing for conduit_id={conduit_id}")
                conduit_spell_ids.add(new_id)

    def _unregister_contracted_spell_id(self, conduit_id: str, spell_id: str, spell: Spell) -> None:
        """
        Internal

        Remove a contracted spell_id mapping for the given conduit.

        Args:
            conduit_id (str): Peer conduit id that owns the contract.
            spell_id (str): Current version id for the spell.
            spell (Spell): Contracted spell instance.

        Raises:
            RuntimeError: If the map is missing or does not contain the id.

        Threading:
            - Acquires the Spellbook lock.
        """
        with self._lock:
            if self._contracted_spells_by_id is None:
                self._logger.error("Contracted spell_id map is not available.", "_unregister_contracted_spell_id")
                raise RuntimeError("Contracted spell_id map is not available.")
            spell_map = self._contracted_spells_by_id.get(conduit_id)
            if spell_map is None:
                self._logger.error(
                    f"Contracted spell_id map missing for conduit_id={conduit_id}",
                    "_unregister_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id map missing for conduit_id={conduit_id}")
            existing = spell_map.get(spell_id)
            if existing is None:
                self._logger.error(
                    f"Contracted spell_id not found for removal (spell_id={spell_id}).",
                    "_unregister_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id not found for removal (spell_id={spell_id}).")
            if existing is not spell:
                self._logger.error(
                    f"Contracted spell_id mapped to a different spell (spell_id={spell_id}).",
                    "_unregister_contracted_spell_id",
                    exc_info=True,
                )
                raise RuntimeError(f"Contracted spell_id mapped to a different spell (spell_id={spell_id}).")
            spell_map.pop(spell_id, None)
            self._spell_id_pool.pop(spell_id, None)

    def _deactivate_owned_spell(self, spell: Spell) -> None:
        """
        Internal

        Park an active owned spell, pulling it off the active resolution surface.

        Contract:
            - The spell must be the active owned spell for its id (present in
              `_spells_by_id`); otherwise raises.
            - Pulls the spell from the four active owned maps (`_spells`,
              `_lookup_spells`, `_spells_by_id`, `_spell_id_pool`), its index
              from the index-id map beside `_spells` (`_spell_indexes_by_id`),
              and parks it in `_inactive_spells`.
            - Leaves `_spell_ids` untouched: existence is kept across the
              inactive window; only a full unregister drops the id.
            - Does not touch the SpellIndex or the framewide lookup; the caller
              (mediator-admitted notch/structural transaction) wires those.

        Args:
            spell (Spell): The active owned spell to park.

        Returns:
            None.

        Raises:
            RuntimeError: If the spell is not the active owned spell for its id.

        Threading:
            - Acquires the Spellbook lock; the admitting transaction serializes
              the wider operation.
        """
        spell_id = spell.spell_id
        spell_index = spell.spell_index
        binding_key = spell._key
        with self._lock:
            existing = self._spells_by_id.get(spell_id)
            if existing is None:
                self._logger.error(
                    f"Owned spell_id not active for deactivation (spell_id={spell_id}).",
                    "_deactivate_owned_spell",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id not active for deactivation (spell_id={spell_id}).")
            if existing is not spell:
                self._logger.error(
                    f"Owned spell_id mapped to a different spell (spell_id={spell_id}).",
                    "_deactivate_owned_spell",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id mapped to a different spell (spell_id={spell_id}).")
            self._spells.pop(spell_index, None)
            self._spell_indexes_by_id.pop(spell_index.id, None)
            self._lookup_spells.pop(binding_key, None)
            self._spells_by_id.pop(spell_id, None)
            self._spell_id_pool.pop(spell_id, None)
            self._inactive_spells[spell_id] = spell
            spell._active = False
        # Mirror the park into the record (and, knob-gated, the module
        # world): the crystal moves to the inactive location exactly as
        # this spell just moved to _inactive_spells.
        if self._crystallizer.activated:
            self._crystallizer.emit_spell_activity(
                spell_id, active=False, frame_name=self._aetheric_frame_name
            )

    def _reactivate_owned_spell(self, spell: Spell) -> None:
        """
        Internal

        Restore a parked owned spell to the active resolution surface.

        Contract:
            - The spell must be parked for its id (present in
              `_inactive_spells`); otherwise raises.
            - Removes the spell from `_inactive_spells` and repopulates the four
              active owned maps (`_spells`, `_lookup_spells`, `_spells_by_id`,
              `_spell_id_pool`) and the index-id map beside `_spells`
              (`_spell_indexes_by_id`).
            - `_spell_ids` already carries the id (existence was kept on park).
            - Does not touch the SpellIndex or the framewide lookup.

        Args:
            spell (Spell): The parked owned spell to reactivate.

        Returns:
            None.

        Raises:
            RuntimeError: If the spell is not the parked owned spell for its id.

        Threading:
            - Acquires the Spellbook lock; the admitting transaction serializes
              the wider operation.
        """
        spell_id = spell.spell_id
        spell_index = spell.spell_index
        binding_key = spell._key
        with self._lock:
            parked = self._inactive_spells.get(spell_id)
            if parked is None:
                self._logger.error(
                    f"Owned spell_id not parked for reactivation (spell_id={spell_id}).",
                    "_reactivate_owned_spell",
                    exc_info=True,
                )
                raise RuntimeError(f"Owned spell_id not parked for reactivation (spell_id={spell_id}).")
            if parked is not spell:
                self._logger.error(
                    f"Parked owned spell_id mapped to a different spell (spell_id={spell_id}).",
                    "_reactivate_owned_spell",
                    exc_info=True,
                )
                raise RuntimeError(f"Parked owned spell_id mapped to a different spell (spell_id={spell_id}).")
            self._inactive_spells.pop(spell_id, None)
            self._spells[spell_index] = spell
            self._spell_indexes_by_id[spell_index.id] = spell_index
            self._lookup_spells[binding_key] = spell_index
            self._spells_by_id[spell_id] = spell
            self._spell_id_pool[spell_id] = spell
            spell._active = True
        # Mirror the promotion into the record (re-publishing the spell's
        # synthetic root module if it was unpublished while parked).
        if self._crystallizer.activated:
            self._crystallizer.emit_spell_activity(
                spell_id, active=True, frame_name=self._aetheric_frame_name
            )

    def _deactivate_contracted_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Internal

        Park an active contracted (borrowed) spell for one peer conduit.

        Contract:
            - The spell must be the active contracted spell for its id under
              `conduit_id` (present in `_contracted_spells_by_id[conduit_id]`);
              otherwise raises.
            - Pulls the spell from the three active contracted maps for the
              conduit (`_contracted_spells`, `_lookup_contracted_spells`,
              `_contracted_spells_by_id`) and from the shared `_spell_id_pool`,
              and parks it in `_inactive_contracted_spells`.
            - Leaves `_contracted_spell_ids[conduit_id]` untouched: borrowed
              existence is kept across the inactive window.
            - Does not touch the SpellIndex or the framewide lookup.
            - Once the Book has conjured, marks the Book's SpellContract
              consumers of the copy's key for revalidation after releasing the
              lock (`_mark_contract_dependents_dirty`; rule 2 of
              contract_recheck_on_notch_2026_10_16): their next meld rechecks
              the provider. Mark only.

        Args:
            conduit_id (str): Peer conduit id that owns the contract.
            spell (Spell): The active borrowed spell to park.

        Returns:
            None.

        Raises:
            RuntimeError: If the spell is not the active contracted spell for
                its id under `conduit_id`.
            Exception: Whatever the registry's mark raises, logged; the park
                stays published.

        Threading:
            - Acquires the Spellbook lock; the admitting transaction serializes
              the wider operation. The consumer mark runs after the lock is
              released and takes only the registry lock.
        """
        spell_id = spell.spell_id
        spell_index = spell.spell_index
        binding_key = spell._key
        with self._lock:
            active_by_id = self._contracted_spells_by_id.get(conduit_id)
            existing = active_by_id.get(spell_id) if active_by_id is not None else None
            if existing is None:
                self._logger.error(
                    f"Contracted spell_id not active for deactivation (conduit_id={conduit_id}, spell_id={spell_id}).",
                    "_deactivate_contracted_spell",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Contracted spell_id not active for deactivation (conduit_id={conduit_id}, spell_id={spell_id})."
                )
            if existing is not spell:
                self._logger.error(
                    f"Contracted spell_id mapped to a different spell (conduit_id={conduit_id}, spell_id={spell_id}).",
                    "_deactivate_contracted_spell",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Contracted spell_id mapped to a different spell (conduit_id={conduit_id}, spell_id={spell_id})."
                )
            self._contracted_spells[conduit_id].pop(spell_index, None)
            self._lookup_contracted_spells[conduit_id].pop(binding_key, None)
            active_by_id.pop(spell_id, None)
            self._spell_id_pool.pop(spell_id, None)
            parked = self._inactive_contracted_spells.get(conduit_id)
            if parked is None:
                parked = {}
                self._inactive_contracted_spells[conduit_id] = parked
            parked[spell_id] = spell
            conjured = self._conjured
        # Rule 2: the copy this key's consumers resolved is parked - they recheck at their next meld.
        if conjured:
            self._mark_contract_dependents_dirty({binding_key})

        self._mark_for_change(departed=[spell])

    def _reactivate_contracted_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Internal

        Restore a parked contracted (borrowed) spell for one peer conduit.

        Contract:
            - The spell must be parked for its id under `conduit_id` (present in
              `_inactive_contracted_spells[conduit_id]`); otherwise raises.
            - Removes the spell from `_inactive_contracted_spells` and
              repopulates the three active contracted maps for the conduit plus
              the shared `_spell_id_pool`.
            - `_contracted_spell_ids[conduit_id]` already carries the id
              (existence was kept on park).
            - Assumes the conduit's contract maps are live (park never drops the
              conduit sub-dicts); does not touch the SpellIndex or framewide
              lookup.
            - Once the Book has conjured, first announces the copy's frame key -
              and, for a copy bound under a spellframe or a binding name, its
              class's type key (`CompilerPhase3._hidden_type_key`) - to the
              Book's collection-dependent watchers after releasing the lock
              (`_mark_collection_dependents_dirty`), as `_add_contracted_spell`
              does for a new copy (0.2.8336, C14 of GitHub #209). A consumer
              that Phase 4 refused while the copy was parked waits under those
              keys, not as a SpellContract consumer of the copy, so until
              0.2.8336 the rule-2 mark below missed it and it kept its "nothing
              registered provides it" refusal while a consumer bound fresh
              resolved the copy.
            - Once the Book has conjured, then marks the Book's SpellContract
              consumers of the copy's key for revalidation after releasing the
              lock (`_mark_contract_dependents_dirty`; rule 2): their next meld
              builds against the copy now active. Mark only.
            - Once the Book has conjured, then registers the copy now active with
              the RiskManager for the Book's root conduit
              (`_register_spell_with_risk_manager`), as `_add_contracted_spell`
              does for a first copy and `_apply_notch` for a lender's own
              promotion (0.2.8333, C9 of GitHub #209; the owner's go of
              2026-12-13). The RiskManager reads this conduit's verdict for the
              version now active - `unknown` for a version it never compiled,
              such as one its lender staged after conjure and notched to - so the
              Book's validation flag goes up and the next meld compiles the
              version through the meld-time gate. Until 0.2.8333 nothing was
              registered here: the flag stayed down once the notch's own check
              left the index valid, and every meld of the copy raised
              RuntimeError ("Cannot build CreationContext before
              spell_codegen_creation exists.") until the lender melded it.

        Args:
            conduit_id (str): Peer conduit id that owns the contract.
            spell (Spell): The parked borrowed spell to reactivate.

        Returns:
            None.

        Raises:
            RuntimeError: If the spell is not the parked contracted spell for
                its id under `conduit_id`.
            Exception: Whatever a registry mark raises, logged; the
                reactivation stays published.

        Threading:
            - Acquires the Spellbook lock; the admitting transaction serializes
              the wider operation. The consumer marks run after the lock is
              released and take only the registry lock; the RiskManager
              registration runs after them and takes only the RiskManager's
              lock, its failure logged by the helper with the reactivation kept.
        """
        spell_id = spell.spell_id
        spell_index = spell.spell_index
        binding_key = spell._key
        frame_key = spell.key[0]
        # A framed copy's class name: its class consumers wait under it, as for an added copy (2026-11-07).
        type_key = CompilerPhase3._hidden_type_key(spell)
        with self._lock:
            parked_map = self._inactive_contracted_spells.get(conduit_id)
            existing = parked_map.get(spell_id) if parked_map is not None else None
            if existing is None:
                self._logger.error(
                    f"Contracted spell_id not parked for reactivation (conduit_id={conduit_id}, spell_id={spell_id}).",
                    "_reactivate_contracted_spell",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Contracted spell_id not parked for reactivation (conduit_id={conduit_id}, spell_id={spell_id})."
                )
            if existing is not spell:
                self._logger.error(
                    f"Parked contracted spell_id mapped to a different spell (conduit_id={conduit_id}, spell_id={spell_id}).",
                    "_reactivate_contracted_spell",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"Parked contracted spell_id mapped to a different spell (conduit_id={conduit_id}, spell_id={spell_id})."
                )
            parked_map.pop(spell_id, None)
            self._contracted_spells[conduit_id][spell_index] = spell
            self._lookup_contracted_spells[conduit_id][binding_key] = spell_index
            self._contracted_spells_by_id[conduit_id][spell_id] = spell
            self._spell_id_pool[spell_id] = spell
            conjured = self._conjured
        # A consumer refused while the copy was parked waits under its frame key (and a framed copy's type key), not as
        # a contract consumer: announce them as `_add_contracted_spell` does (C14 of GitHub #209, 0.2.8336).
        if conjured and frame_key:
            self._mark_collection_dependents_dirty(
                {frame_key} if type_key is None else {frame_key, type_key}, borrowed_copy=True,
            )
        # Rule 2: this key's consumers resolve the reactivated copy now - they rebuild at their next meld.
        if conjured:
            self._mark_contract_dependents_dirty({binding_key})
        # The copy now active may be a version this Book's conduit never compiled (its lender staged it after conjure
        # and notched to it): register it as a first copy is, so the Book's flag reads that conduit's verdict and the
        # next meld compiles it through the gate (C9 of GitHub #209, 0.2.8333).
        if conjured and self._conduit is not None:
            self._register_spell_with_risk_manager(self._conduit._id, spell)

        self._mark_for_change(arrived=[spell])
        self._judge_loans_after_commit()

    def _inactivate_contract_spell(self, conduit_id: str, spell_id: str) -> None:
        """
        Internal

        Park THIS spellbook's active borrowed copy of `spell_id` for one peer
        conduit, if it is currently active. Idempotent: a no-op when the spell is
        not an active contracted spell for `conduit_id` (already inactive, or never
        borrowed). Resolves the local contracted copy by id and delegates the map
        work to `_deactivate_contracted_spell`.

        This method manages only this spellbook's own contracted maps; it has no
        knowledge of links or conduits beyond the `conduit_id` key. The owning
        Conduit walks the links and calls this on each borrower's spellbook.

        Args:
            conduit_id (str): Peer (owner) conduit id keying the contracted bucket.
            spell_id (str): Version id of the borrowed spell to deactivate.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            active_by_id = self._contracted_spells_by_id.get(conduit_id)
            spell = active_by_id.get(spell_id) if active_by_id is not None else None
        if spell is None:
            return
        self._deactivate_contracted_spell(conduit_id, spell)

    def _activate_contract_spell(self, conduit_id: str, spell_id: str) -> None:
        """
        Internal

        Restore THIS spellbook's parked borrowed copy of `spell_id` for one peer
        conduit, if it is currently parked. Idempotent: a no-op when the spell is
        not parked for `conduit_id`. Resolves the local parked copy by id and
        delegates the map work to `_reactivate_contracted_spell`.

        This method manages only this spellbook's own contracted maps; it has no
        knowledge of links or conduits beyond the `conduit_id` key.

        Args:
            conduit_id (str): Peer (owner) conduit id keying the contracted bucket.
            spell_id (str): Version id of the borrowed spell to reactivate.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            parked = self._inactive_contracted_spells.get(conduit_id)
            spell = parked.get(spell_id) if parked is not None else None
        if spell is None:
            return
        self._reactivate_contracted_spell(conduit_id, spell)

    def _ensure_contracted_active(self, spell: Spell, conduit_id: str) -> None:
        """
        Internal

        Ensure `spell` is the ACTIVE contracted (borrowed) spell for `conduit_id`,
        contracting it eagerly if this spellbook does not hold it yet. This is the
        eager "follow" used when an owner notches a SpellIndex this borrower holds through an
        index link to a version this borrower has not seen:
            - already active for this conduit -> no-op.
            - parked inactive for this conduit -> reactivate it.
            - not held at all -> add it as a fresh active contracted copy.

        Idempotent and link-agnostic (takes only a Spell + conduit_id).

        Args:
            spell (Spell): The owner's spell object (the new active member) to make
                this spellbook's active borrowed copy.
            conduit_id (str): Peer (owner) conduit id keying the contracted bucket.

        Returns:
            None.
        """
        self.check_cleaned()
        spell_id = spell.spell_id
        with self._lock:
            active_by_id = self._contracted_spells_by_id.get(conduit_id)
            if active_by_id is not None and spell_id in active_by_id:
                return
            parked = self._inactive_contracted_spells.get(conduit_id)
            is_parked = parked is not None and spell_id in parked
        if is_parked:
            self._reactivate_contracted_spell(conduit_id, spell)
        else:
            self._add_contracted_spell(spell, conduit_id)

    #region Logging

    def _initialize_logging(self, logger: Optional[Any]) -> None:
        """
        Internal

        Establish the Spellbook logger through the hosted utility system.

        Priority:
            1) Explicit logger arg
            2) AetherUtilitySystem channel logger
            3) Silent no-op logger
        """
        try:
            if logger is not None:
                self._logger = InitHelpers.resolve_safe_logger(logger)
            else:
                self._logger = InitHelpers.resolve_channel_logger(
                    self,
                    groups=["spellbook", "lifecycle"],
                    system_groups=["spellbook", "aether"],
                    props={"aether_frame": self._aetheric_frame_name},
                    channels="system",
                )
        except Exception as e:
            # fallback to silent logger if anything blows up
            self._logger = InitHelpers.resolve_safe_logger(None)
            self._logger.error(f"Failed to initialize logger: {e}", "_initialize_logging", exc_info=True)

    #endregion Logging
    #region Properties

    @property
    def id(self) -> str:
        """
        Public API

        Return this spellbook's generated ownership id.

        Purpose:
            The id is the stamp the rest of the system uses to say "this
            spellbook owns that thing". Spell indexes record it as their
            `owner_spellbook_id`, transaction scope keys and the
            `spellbook:<id>` initiator string are derived from it, and
            crystallizer removal events carry it.

        Contract:
            - Generated once by `IDBuilder` during `__init__` and never
              reassigned; stable for the object's whole life.
            - Not derived from the frame name. Two spellbooks on the same
              aetheric frame have different ids, and a book produced by
              `create_new_preset_spellbook()` does NOT inherit its source's id.
            - Identifies the BOOK, not its contents. It does not change when
              spells are bound, removed, or grafted.

        Threading:
            Unsynchronized read of a write-once slot; safe from any thread
            while the spellbook is live.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`, so this raises after cleanup rather
            than returning a stale id - the slot itself is deleted during core
            teardown.

        Returns:
            str:
                This Spellbook's unique identifier.

        Raises:
            RuntimeError: If the spellbook has already been cleaned.
        """
        self.check_cleaned()
        return self._id

    @property
    def spells(self) -> Mapping[SpellIndex, Spell]:
        """
        Public API

        Return a read-only view of the local spells registered in this
        Spellbook.

        Contract:
            - Exposes a `MappingProxyType` wrapper over the local spell map.
            - Supports safe introspection without allowing direct registry
              mutation.

        Returns:
            Mapping[SpellIndex, Spell]:
                Immutable map of local `SpellIndex` keys to spell
                objects.
        """
        self.check_cleaned()
        spells_view: Mapping[SpellIndex, Spell] = MappingProxyType(self._spells)
        return spells_view

    @property
    def contracted_spells(self) -> Mapping[str, Mapping[SpellIndex, Spell]]:
        """
        Public API

        Return a per-conduit read-only view of all borrowed spells.

        Contract:
            - Outer keys are peer conduit identifiers.
            - Each value is an immutable spell map for that peer conduit.

        Returns:
            Mapping[str, Mapping[SpellIndex, Spell]]:
                Immutable map of peer conduit id to immutable borrowed-spell
                map.
        """
        self.check_cleaned()
        contracted_views: dict[str, Mapping[SpellIndex, Spell]] = {
            conduit_id: MappingProxyType(dict(spells))
            for conduit_id, spells in self._contracted_spells.items()
        }
        contracted_spells_view: Mapping[str, Mapping[SpellIndex, Spell]] = (
            MappingProxyType(contracted_views)
        )
        return contracted_spells_view

    def snapshot_state(self) -> dict[str, Any]:
        """
        Public API

        Build a read-only snapshot of the Spellbook state.

        Purpose:
            Provide a stable view of local and contracted spell registries while
            transactions may be in-flight.
        Contract:
            - Returns detached copies of internal maps; mutating the snapshot
              does not affect the Spellbook registries.
            - Includes a snapshot id for observability.
        Returns:
            Dict[str, Any]:
                Snapshot payload with local and contracted spell maps, lookup maps,
                and version caches.
        Raises:
            RuntimeError: If the Spellbook has been cleaned.
        Threading:
            Acquires the Spellbook lock while copying state.
        """
        self.check_cleaned()
        snapshot_id = IDBuilder.create_id()
        captured_at_ms = int(time.time() * 1000.0)

        with self._lock:
            local_spells = dict(self._spells) if self._spells is not None else {}
            lookup_spells = dict(self._lookup_spells) if self._lookup_spells is not None else {}
            spell_ids = set(self._spell_ids) if self._spell_ids is not None else set()

            contracted_spells: dict[str, dict[SpellIndex, Spell]] = {}
            if self._contracted_spells is not None:
                for conduit_id, spells in self._contracted_spells.items():
                    contracted_spells[conduit_id] = dict(spells)

            lookup_contracted_spells: dict[str, dict[tuple[str, str], SpellIndex]] = {}
            if self._lookup_contracted_spells is not None:
                for conduit_id, lookup_map in self._lookup_contracted_spells.items():
                    lookup_contracted_spells[conduit_id] = dict(lookup_map)

            contracted_spell_ids: dict[str, set[str]] = {}
            if self._contracted_spell_ids is not None:
                for conduit_id, conduit_spell_ids in self._contracted_spell_ids.items():
                    contracted_spell_ids[conduit_id] = set(conduit_spell_ids)

        return {
            "snapshot_id": snapshot_id,
            "captured_at_ms": captured_at_ms,
            "spellbook_id": self._id,
            "aetheric_frame": self._aetheric_frame_name,
            "local_spells": local_spells,
            "lookup_spells": lookup_spells,
            "spell_ids": spell_ids,
            "contracted_spells": contracted_spells,
            "lookup_contracted_spells": lookup_contracted_spells,
            "contracted_spell_ids": contracted_spell_ids,
        }

    #endregion Properties

    #region Core Methods
    #region General Methods
    def find_spell_by_spell_id(self, spell_id: str) -> Optional[Spell]:
        """
        Public API

        Return the spell this Spellbook owns under `spell_id`, or None.

        Purpose:
            Look a spell up by its spell_id - the SHA256 `bind` and
            `bind_inactive` return - and answer with exactly the spell bound
            under it, active or parked. A spell_id and a SpellIndex are separate
            things (owner ruling, 2026-10-17): the spell an index has active is a
            lookup by the index's id (`get_spell_by_index_id`), never the answer
            to a spell_id.

        Contract:
            - Returns the Spell whose `spell_id` is the argument: the active
              version from `_spells_by_id`, else the parked version from
              `_inactive_spells`. Never another version of its index, and never
              the spell the index has active in its place.
            - Searches THIS spellbook's registry only. Spells reachable through
              contracted conduits or through other books in the frame are not
              consulted; `inspect_spell` is the frame-wide search.
            - Answers from the Book's two id maps and never walks a live map.
              Every owned version is a key of one of them: bind publishes an
              active version to `_spells_by_id`; `bind_inactive` and a notch
              park a version in `_inactive_spells`; index moves and parked
              disposal keep that map in step; an ownership transfer migrates
              every version of the index.
            - O(1): at most two dict reads.
            - Returns None on a miss. This is deliberately unlike the
              `find_spell_index` / `find_spell_key` siblings, which raise on a
              miss; a None here means "this Book owns no spell under this
              spell_id", not "lookup failed".
            - Pure lookup: creates, registers, and mutates nothing.
            - Until 0.2.8253 this was `find_spell_by_id`, which answered a
              parked spell_id with the spell its index had active.

        Threading:
            Does not acquire `self._lock`, by design: conjure holds that lock
            while it waits on phase workers and runs conduit hooks, and both can
            call this lookup from another thread. Each map read is one atomic
            dict operation and no live map is iterated, so a concurrent bind,
            removal, notch, index move or transfer can never make this raise or
            skip a registered spell. A notch, and a transfer between its flip
            and its inactive-member migration, move spell_ids between the maps
            in steps; a lookup that lands between two steps answers None for
            that spell_id, so answers are not linearized against writers.
            The returned `Spell` is a borrowed reference, not a lease: a
            concurrent removal, notch or transfer can retire or move it after
            this returns. A parked version disposed while the lookup runs is
            returned as it was read, or missed once its spell_id has left the
            map; the lookup never raises for it.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            spell_id:
                The spell_id of the spell, active or parked.

        Returns:
            Optional[Spell]:
                The spell bound under `spell_id`, or None when this Book owns no
                spell under it.

        Raises:
            RuntimeError: If the spellbook has already been cleaned.
        """
        self.check_cleaned()
        # The active version: one atomic read of the active spell_id map.
        spell = self._spells_by_id.get(spell_id)
        if spell is not None:
            return spell
        # A parked version - staged by bind_inactive or parked by a notch - is the answer itself. Its
        # index is not consulted: the spell the index has active is a lookup by index id
        # (get_spell_by_index_id), not by spell_id. Until 0.2.8253 this branch returned that spell.
        return self._inactive_spells.get(spell_id)

    def registered_spell_id(self, target: Any) -> Optional[str]:
        """
        Public API

        Return the spell_id under which `target` is already registered where `bind` would refuse it, or None.

        Purpose:
            Ask, before binding, whether `bind(target)` or `bind_inactive(target)` would be refused with
            `SpellIdCollisionError`, without registering anything. A caller can branch on the answer and still catch
            the error for a registration that lands between the question and its bind (GitHub #356).

        Contract:
            - Derives the spell_id bind would give `target` (`Bind.spell_id_inspector`: the SHA256 of its code, the
              same whatever binding it is bound with) and returns it when the duplicate spell-ID guard would refuse
              it - a Spellbook owns a version under it, active or parked, in this Book's uniqueness scope: the
              process by default, this Book's frame under per-frame spell ids. Returns None otherwise.
            - Reads the guard's own test (`_spell_id_registered`), so the answer is not None exactly when `bind` and
              `bind_inactive` would raise `SpellIdCollisionError` at the moment of the read. None does not promise a
              bind succeeds: bind still runs its other checks (the internal-registration guard, admission, the
              binding rules of an index).
            - Another Book's spell counts from its bind, conjured or not: every Book claims its spell_ids in the
              spell-id registry as it binds (0.2.8327, GitHub #361; until then only once that Book was conjured).
              After `cleanup_spell` retires a version, or its Book is cleaned up, its spell_id answers None again.
            - Pure: registers, builds and mutates nothing; the spell_id digest is built and cleaned per call.

        Threading:
            Does not acquire `self._lock`, like `find_spell_by_spell_id`: one lock-free read of the spell-id
            registry. A bind or a cleanup on another thread can change the answer right after it is read, so the
            guard's refusal stays the authority.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            target:
                The class, function or object to ask about.

        Returns:
            Optional[str]: The spell_id `target` is registered under, or None.

        Raises:
            RuntimeError: This Spellbook has been cleaned.
        """
        self.check_cleaned()
        spell_id = Bind.spell_id_inspector(target, self._aether._installed_packages)
        return spell_id if self._spell_id_registered(spell_id) else None

    def check_if_bound(self, target: Any) -> bool:
        """
        Public API

        Return whether `target` is already registered where `bind` would refuse it.

        Purpose:
            The registration question as a bool (0.2.8325, GitHub #358): True exactly when
            `registered_spell_id(target)` returns a spell_id - when `bind(target)` would raise
            `SpellIdCollisionError` and `ensure_bound(target)` would return `(spell_id, False)`.

        Contract:
            - `registered_spell_id(target) is not None`, so it reads the duplicate spell-ID guard's own test and
              follows the spell-id regime: a version any Spellbook of this Book's uniqueness scope owns, active or
              parked - every frame of the process under process-wide spell ids (`process_wide_unique_spell_ids`),
              this Book's frame under per-frame ones.
            - Another Book's spell counts from its bind, conjured or not (0.2.8327, GitHub #361); a version retired
              by `cleanup_spell`, or held by a Book that is cleaned up, stops counting.
            - Pure: registers, builds and mutates nothing.

        Threading:
            As `registered_spell_id`: no Book lock, so a bind or a cleanup on another thread can change the answer
            right after it is read. To bind an object unless it is registered, in one step, use `ensure_bound`.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            target:
                The class, function or object to ask about.

        Returns:
            bool: True when `target` is registered where `bind` would refuse it.

        Raises:
            RuntimeError: This Spellbook has been cleaned.
        """
        return self.registered_spell_id(target) is not None

    def _spell_id_registered(self, spell_id: str) -> bool:
        """
        Internal

        Whether `spell_id` is taken where a bind would collide with it.

        Contract:
            - The test the duplicate spell-ID guard's claim makes: `bind` and `bind_inactive` raise
              `SpellIdCollisionError` exactly when the id has an owner in the spell-id registry as they claim it, and
              `registered_spell_id`, `check_if_bound` and `ensure_bound`'s first check answer from this read, so the
              question and the refusal never disagree at the moment they read (GitHub #356).
            - True when a Spellbook of this Book's uniqueness scope owns a version under it, active or parked, this
              Book included - every frame of the process under the default regime, this Book's frame under per-frame
              spell ids (`SpellIdRegistry.owner_of`). Until 0.2.8327 it read this Book's owned-id set and
              `Aether._check_for_spell`, which saw another Book's ids only once that Book was conjured (GitHub #361).
            - Pure read: registers nothing.

        Threading:
            Takes no lock: one dict read of the spell-id registry.

        Args:
            spell_id: A spell_id.

        Returns:
            bool: True when an object with this spell_id would be refused as already registered.
        """
        return self._spell_id_registry.owner_of(spell_id) is not None

    def get_spell_permissions(self, spell_index: SpellIndex) -> Optional[str]:
        """
        Public API

        Read the capability ceiling recorded for the active spell of one LOCAL SpellIndex.

        Purpose:
            Report what this Spellbook is willing to expose for a SpellIndex it OWNS, which is
            the upper bound any contract can grant a peer.

        Contract:
            - LOCAL ONLY. Contracted (borrowed) indexes are not searched, so a SpellIndex
              this book borrows raises rather than reporting the lender's permission. That
              is deliberate: the ceiling belongs to the owner, not the borrower.
            - Returns the enum's NAME as a string, not the `Permissions` member. Compare
              against `Permissions.create.name`, or convert with
              `EnumHelpers.convert_enum_and_check(...)`, rather than comparing to the enum
              directly.
            - NEVER RETURNS None. Despite the `Optional[str]` annotation, the outcomes are
              a name or a raised `RuntimeError`.
            - This is the SPELL-side ceiling. A contract may grant less, never more - see
              `Permissions` for how the ward applies it.

        Args:
            spell_index:
                The SpellIndex whose active spell's permissions are read.

        Returns:
            str:
                One of `"read"`, `"create"`, or `"block"`.

        Raises:
            RuntimeError:
                If no LOCAL spell is registered for the given index.

        Threading:
            Takes no lock of its own; it delegates to the internal spell lookup.
        """
        spell = self._find_spell(spell_index)
        if spell:
            return spell.permissions.name
        self._logger.error(
            f"Spell with index {spell_index} not found in the spellbook.",
            "get_spell_permissions",
            exc_info=True,
        )
        raise RuntimeError(f"Spell with index {spell_index} not found in the spellbook.")

    def _find_spell(self, spell_index: SpellIndex) -> Optional[Spell]:
        """
        Internal

        Locates a **local** spell by its `SpellIndex`.

        Args:
            spell_index:
                The SpellIndex of the spell to find.

        Returns:
            Optional[Spell]:
                The spell object if found, else `None`.
        """
        with self._lock:
            spell = self._spells.get(spell_index, None)
        return spell

    def _find_contracted_spell(self, spell_index: SpellIndex) -> Optional[Spell]:
        """
        Internal

        Locates a contracted spell by its unique ID by searching across all peer contracts.

        Args:
            spell_index (SpellIndex): The ID of the contracted spell to find.

        Returns:
            Optional[Spell]: The spell object if found.

        Raises:
            RuntimeError: If the contracted spell with the given ID is not found.
        """
        with self._lock:
            for contracted_spells in self._contracted_spells.values():
                if spell_index in contracted_spells:
                    return contracted_spells[spell_index]
            self._logger.error(f"Contracted spell with ID {spell_index} not found.", "_find_contracted_spell", exc_info=True)
        raise RuntimeError(f"Contracted spell with ID {spell_index} not found in the spellbook.")

    def _find_spell_index_by_index_id(
            self,
            spell_index_id: str,
    ) -> Optional[SpellIndex]:
        """
        Internal

        Locate a **local** SpellIndex by its stable index id.

        Args:
            spell_index_id:
                Stable SpellIndex id (ULID) to resolve.

        Returns:
            Optional[SpellIndex]:
                Matching local SpellIndex when found, else "None".
        """
        with self._lock:
            for spell_index in self._spells.keys():
                if spell_index.id == spell_index_id:
                    return spell_index
        return None

    def _find_contracted_spell_index_by_index_id(
            self,
            spell_index_id: str,
    ) -> Optional[SpellIndex]:
        """
        Internal

        Locate a contracted SpellIndex by its stable index id.

        Args:
            spell_index_id:
                Stable SpellIndex id (ULID) to resolve.

        Returns:
            Optional[SpellIndex]:
                Matching contracted SpellIndex when found, else "None".
        """
        with self._lock:
            for contracted_spells in self._contracted_spells.values():
                for spell_index in contracted_spells.keys():
                    if spell_index.id == spell_index_id:
                        return spell_index
        return None

    def get_spell_by_index_id(
            self,
            spell_index_id: str,
    ) -> Optional[Spell]:
        """
        Public API

        Resolve a spell by its stable SpellIndex id.

        Purpose:
            Provide a runtime lookup path keyed by the stable SpellIndex identity
            (`spell_index_id`) rather than the current version id (`spell_id`).

        Contract:
            - Searches local SpellIndex attachments first, then contracted ones.
            - Once the matching `SpellIndex` object is found, resolves the
              spell directly through the existing index-based helpers instead of
              bouncing back through a second spell-id lookup.
            - Returns "None" when no matching SpellIndex exists.

        Args:
            spell_index_id:
                Stable SpellIndex id (ULID) to resolve.

        Returns:
            Optional[Spell]:
                Matching local or contracted spell when found, else "None".
        """
        self.check_cleaned()
        local_spell_index = self._find_spell_index_by_index_id(spell_index_id)
        if local_spell_index is not None:
            return self._find_spell(local_spell_index)
        contracted_spell_index = self._find_contracted_spell_index_by_index_id(
            spell_index_id
        )
        if contracted_spell_index is not None:
            return self._find_contracted_spell(contracted_spell_index)
        return None

    def _selected_spell_id_for_index_id(self, spell_index_id: str) -> str:
        """
        Internal

        Answer a SpellIndex id with the spell_id of the version that index has active.

        Purpose:
            The Spellbook's half of a meld by index id - `Conduit.meld`, `SpellSpace.meld` and
            `Conduit.managed_spell_meld` with `spell_index_id=` (TASK-2026-11-28-meld_by_spell_index_id, GitHub
            #346). A Spellbook owns its indexes, so it answers the index id; the door then melds the returned
            spell_id in its id lane, so a meld by index id builds the version the index has active and follows a
            notch.

        Contract:
            - Reads `_spell_indexes_by_id` - the indexes this Book owns and has an active version of, exactly the
              keys of `_spells` - then `_contracted_indexes`, the indexes it borrows through an index link
              (`add_index_to_contract`), and returns the index's `selected_spell_id`.
            - A version grant (`add_spell_to_contract`) shares one version, not its index, so a granted version's
              index is not answered here; meld that version by its spell_id.
            - An id neither map holds raises KeyError (`_unknown_spell_index_id_error`): an unknown or foreign
              index, or one holding only this Book's parked versions, which the text names.
            - Pure lookup: builds, registers and mutates nothing.

        Args:
            spell_index_id: The SpellIndex id (its ULID).

        Returns:
            str: The spell_id of the version the index has active.

        Raises:
            KeyError: If no index this Book owns with an active version, or borrows, has the id.
            RuntimeError: If this Spellbook has been cleaned.

        Threading:
            Lock-free: one `dict.get` on each map, as the meld doors read `_spells_by_id`. Every writer of
            `_spell_indexes_by_id` holds the Book lock and writes it beside `_spells`, and the borrowed map is
            written under the Book lock too. `Conduit.meld` on a dynamic conduit reads it under the conduit's
            creation-gate ticket, which a notch drains before its park and promotion; elsewhere - an automatic
            conduit, a SpellSpace, `managed_spell_meld` - a read racing that park and promotion can miss the index
            for that moment, as a name meld racing it misses its address.

        Lifecycle / Cleanup:
            A cleaned Spellbook raises its cleaned RuntimeError.
        """
        if self._cleaned:
            self.check_cleaned()
        spell_index = self._spell_indexes_by_id.get(spell_index_id)
        if spell_index is None:
            spell_index = self._contracted_indexes.get(spell_index_id)
            if spell_index is None:
                raise self._unknown_spell_index_id_error(spell_index_id)
        return spell_index.selected_spell_id

    def _unknown_spell_index_id_error(self, spell_index_id: str) -> KeyError:
        """
        Internal

        Build the KeyError for an index id this Spellbook cannot meld, naming what it holds of that index.

        Contract:
            - When this Book's parked versions belong to an index of that id - an index `remove_from_spell_index`
              minted, which holds no active version until a notch - the text names them and the way to make one
              active: "[MELD] SpellIndex <id> has no active version to meld: it holds only parked versions of this
              Spellbook (...)".
            - Otherwise "[MELD] No SpellIndex found with spell_index_id: <id>." followed by what an index id may
              name and the remedy.
            - Returns the error; the caller raises it. Mutates nothing.

        Args:
            spell_index_id: The index id `_selected_spell_id_for_index_id` could not answer.

        Returns:
            KeyError: The error to raise.

        Threading:
            Runs on the error path only. Walks a one-call snapshot of `_inactive_spells` (`list(...)`, exact under
            concurrent writers) and reads each parked version's index under that version's own lock
            (`Spell._spell_index_unless_cleaned`), holding no other lock.
        """
        parked: list[str] = []
        for spell in list(self._inactive_spells.values()):
            spell_index = spell._spell_index_unless_cleaned()
            if spell_index is not None and spell_index.id == spell_index_id:
                parked.append(f"'{spell.spell_name}' (spell_id {spell.spell_id})")
        if parked:
            return KeyError(
                f"[MELD] SpellIndex {spell_index_id} has no active version to meld: it holds only parked versions of "
                f"this Spellbook ({', '.join(parked)}), and a meld builds only an active version. Notch one of them "
                "active first - while another spell holds the index's address, move the version into that spell's "
                "index with add_to_spell_index and notch it there - then meld by that index's spell_index_id."
            )
        return KeyError(
            f"[MELD] No SpellIndex found with spell_index_id: {spell_index_id}. A meld by spell_index_id names an "
            "index this conduit's Spellbook owns, or borrows through an index link (add_index_to_contract), that has "
            "an active version: pass the id of such an index (spell.spell_index.id of one of its versions), or meld "
            "a version by its spell_id."
        )

    def _find_spell_count(self) -> int:
        """
        Internal

        Returns the total number of locally registered spells.

        Returns:
            int: The count of local spells.
        """
        with self._lock:
            count = len(self._spells) if self._spells else 0
        return count

    def _find_contracted_spell_count(self) -> int:
        """
        Internal

        Returns the number of peer conduits this spellbook currently has contracts with.

        Returns:
            int: The number of active contract links.
        """
        with self._lock:
            count = len(self._contracted_spells) if self._contracted_spells else 0
        return count


    def find_spell_index(self, spellframe: str, spell_name: str, binding_name: str) -> Optional[SpellIndex]:
        """
        Public API

        Resolve the `SpellIndex` behind one logical spell address.

        Purpose:
            Turn the human-facing `(spellframe, spell_name, binding_name)` address into the
            durable SpellIndex, so callers can follow its selected spell rather than pinning
            whichever version happens to be selected right now.

        Contract:
            - Searches LOCAL spells first, then every contracted (borrowed) spellbook map.
              A borrowed SpellIndex is therefore resolvable through the borrower's own book.
            - The three inputs are normalized into one lookup key before matching, so
              casing differences in the binding name do not change the result.
            - NEVER RETURNS None. Despite the `Optional[SpellIndex]` annotation, the only
              outcomes are a `SpellIndex` or a raised `RuntimeError`. Do not write a
              `is None` branch against this method - it is unreachable.

        Args:
            spellframe:
                Logical namespace or grouping label the spell was bound under.
            spell_name:
                Name of the bound class or function.
            binding_name:
                Secondary key distinguishing several providers of the same frame.

        Returns:
            SpellIndex:
                The SpellIndex of the addressed spell. The returned index is the
                stable identity - its `selected_spell_id` may move underneath you when the
                owner notches, which is the intended way to follow the index's selected spell.

        Raises:
            RuntimeError: If the address matches neither a local nor a contracted spell.

        Threading:
            Takes the Spellbook lock for the lookup and RELEASES it before raising, so the
            failure path does not hold the lock while unwinding.
        """
        self.check_cleaned()
        with self._lock:
            key = self._make_spell_key(spellframe, spell_name, binding_name)
            if key in self._lookup_spells:
                return self._lookup_spells[key]
            for contracted_spells in self._lookup_contracted_spells.values():
                if key in contracted_spells:
                    return contracted_spells[key]
            self._logger.error("Spell not found in the spellbook.", "find_spell_id", exc_info=True)
        raise RuntimeError("Spell not found in the spellbook.")

    def _make_spell_key(
            self,
            spellframe: Any,
            spell_name: str,
            binding_name: Optional[str],
    ) -> tuple[str, str]:
        """
        Internal

        Creates a normalized key for spell lookups.

        Args:
            spellframe (Any): The logical frame / spellframe value.
            spell_name (str): The primary name.
            binding_name (Optional[str]): Optional binding name.

        Returns:
            tuple[str, str]: (frame_or_name, binding_name_or_default)
        """
        frame_key, bind_key = SpellInputUtils.make_spell_key_from_parts(
            spellframe=spellframe,
            spell_name=spell_name,
            binding_name=binding_name,
        )
        return frame_key, bind_key

    def _assert_lookup_key_available(
            self,
            *,
            lookup_key: tuple[str, str],
            spell_index: SpellIndex,
            context: str,
            check_local: bool = True,
            check_contracted: bool = True,
    ) -> None:
        """
        Internal

        Purpose:
            Guard against duplicate binding keys across selected local/contracted maps.
        Contract:
            - Raises RuntimeError if the lookup key is already mapped to a different
              SpellIndex in local or contracted lookup maps when those checks are enabled.
            - Allows the lookup key when it maps to the same SpellIndex (idempotent).
        Args:
            lookup_key: Normalized (frame_key, binding_key) tuple for the spell.
            spell_index: SpellIndex surface associated with the incoming spell.
            context: Method name used for logging/error context.
            check_local: If True, enforce uniqueness against local bindings.
            check_contracted: If True, enforce uniqueness against contracted bindings.
        Returns:
            None.
        Raises:
            RuntimeError: If the lookup key is already bound to another spell.
        """
        if check_local:
            existing_local = self._lookup_spells.get(lookup_key)
            if existing_local is not None and existing_local is not spell_index:
                frame_key, bind_key = lookup_key
                message = (
                    "Spell binding key collision detected in local registry. "
                    f"frame_key='{frame_key}', binding_name='{bind_key}'. "
                    "Use a distinct spellframe or binding_name to disambiguate."
                )
                self._logger.error(message, context, exc_info=True)
                raise RuntimeError(message)

        if check_contracted:
            for conduit_id, lookup_map in self._lookup_contracted_spells.items():
                existing_contracted = lookup_map.get(lookup_key)
                if existing_contracted is None or existing_contracted is spell_index:
                    continue
                frame_key, bind_key = lookup_key
                message = (
                    "Spell binding key collision detected in contracted registry. "
                    f"frame_key='{frame_key}', binding_name='{bind_key}', "
                    f"conduit_id='{conduit_id}'. Use a distinct spellframe or binding_name "
                    "to disambiguate."
                )
                self._logger.error(message, context, exc_info=True)
                raise RuntimeError(message)

    def find_spell_key(self, spellframe: str, spell_name: str, binding_name: str) -> Optional[tuple]:
        """
        Public API

        Confirm that one logical spell address is resolvable, returning its lookup key.

        Purpose:
            An EXISTENCE PROBE, not a derivation. The key is built from the three inputs
            before any lookup, so the returned value is fully determined by the arguments -
            what the call actually tells you is that a spell is registered under it.

        Contract:
            - Searches LOCAL spells first, then every contracted (borrowed) map.
            - The returned key is the SAME key constructed from the arguments; nothing is
              read out of the registry into it. Call this to answer "is this address
              bound?", not to discover an address you did not already have.
            - NEVER RETURNS None. Despite the `Optional[tuple]` annotation, the outcomes
              are a key or a raised `RuntimeError`.
            - Use `find_spell_index(...)` instead when you want the SpellIndex itself; that is
              the call that returns information you did not already hold.

        Args:
            spellframe:
                Logical namespace or grouping label the spell was bound under.
            spell_name:
                Name of the bound class or function.
            binding_name:
                Secondary key distinguishing several providers of the same frame.

        Returns:
            tuple:
                The normalized lookup key, shaped `(frame_or_name, binding_name_or_default)`.

        Raises:
            RuntimeError: If the address matches neither a local nor a contracted spell.

        Threading:
            Takes the Spellbook lock for the lookup and, unlike `find_spell_index`, raises
            while still HOLDING it.
        """
        self.check_cleaned()
        with self._lock:
            key = self._make_spell_key(spellframe, spell_name, binding_name)
            if key in self._lookup_spells:
                return key
            for contracted_spells in self._lookup_contracted_spells.values():
                if key in contracted_spells:
                    return key
            self._logger.error("Spell key not found in the spellbook.", "find_spell_key", exc_info=True)
            raise RuntimeError("Spell key not found in the spellbook.")


    def inspect_spell(
            self,
            spell: Any,
            aetheric_frame: str = "default",
    ) -> Optional[str]:
        """
        Public API

        Resolve a live object back to its registered spell id, if the Aether knows it.

        Purpose:
            Answer "is this object bound, and under what id?" starting from the object
            itself rather than from an id or a lookup key.

        Contract:
            - Resolution is a THREE-STAGE search, in this order:
              1. IDENTITY against this Spellbook's own spells - each candidate is compared
                 with `is` on both `spell` and `user_created_object`, so an
                 existing-creation binding is findable by the very instance the caller
                 handed to `bind(...)`.
              2. IDENTITY frame-wide - every other conduit's Spellbook in the named frame
                 is walked, which is what keeps foreign spells (cluster shares, dynamic-link
                 providers) inspectable by object.
              3. CODE fallback - only if identity found nothing, the id is
                 re-derived from the object alone.
            - Stage 3 matches exactly: a spell_id is the SHA256 of the registered object's
              code (an existing object's class code plus its data) with nothing from the
              bind call, so the id re-derived from the object equals the id recorded at bind
              while the object's code and data are unchanged. Identity runs first: it is
              cheaper, and it still finds an object whose data changed after bind.
            - Every stage confirms the candidate id against the Aether registry before
              returning it; a spell known locally but absent from the registry returns None.
            - THIS METHOD NEVER RAISES. Every exception is caught, logged, and converted to
              None - including a `KeyError` for an unknown `aetheric_frame` name. A None
              result is therefore ambiguous: not registered, OR inspection failed. Check the
              log when the distinction matters.

        Args:
            spell:
                The object to resolve - a class, function, or live instance.
            aetheric_frame:
                Frame whose registry is consulted and whose conduits are walked in stage 2.
                Defaults to the lazily created "default" frame.

        Returns:
            Optional[str]:
                The registered spell id (SHA256) when the object resolves AND the Aether
                confirms it, otherwise None. See the contract above - None does not prove
                the object is unbound.

        Threading:
            Holds this Spellbook's lock only while stage 1 walks this Spellbook's own
            spells, the lock bind and removal write them under. Stage 2, stage 3 and
            every registry confirmation run with no lock held here: the Aether and
            frame reads take frame locks, and frame teardown takes this Spellbook's
            lock under its frame lock, so holding it through them could hang
            against a racing frame teardown (until 0.2.8232 it was held for the
            whole search). Stage 2 walks a one-call copy of the frame's conduit map,
            which root registration and removal write under the frame lock, and a
            one-call copy of each other Spellbook's spell map (0.2.8230); a conduit
            or spell added or removed during the walk may be missed or still seen.
            (lock_residuals, 0.2.8232) The walk is registered as a running check of
            that frame, so no spell in it is taken apart before it ends. Until
            0.2.8350 a cleanup on another thread made it answer None for a spell
            that was there (GitHub #391).
        """
        try:
            # A spell_id is the object's code (SpellCodeDigest), so the id
            # re-derived from the object matches its registered binding
            # exactly while its code and data are what they were at bind.
            # Resolve by object identity against this Spellbook's
            # registered spells first - cheaper, and it still finds an
            # object whose data changed after bind - then frame-wide by
            # identity, and only then by the re-derived id (stage 3),
            # which the Aether registry confirms like the other stages.
            # Only this walk holds this Spellbook's lock, the lock its writers hold: the confirmation and the stages
            # below take frame locks, and frame teardown takes this lock under its frame lock
            # (lock_residuals, 0.2.8232).
            matched = False
            candidate_spell_id: Optional[str] = None
            with self._lock:
                for candidate_spell in self._spells.values():
                    if (
                            candidate_spell.spell is spell
                            or candidate_spell.user_created_object is spell
                    ):
                        candidate_spell_id = candidate_spell.spell_index.selected_spell_id
                        matched = True
                        break
            if matched:
                found = self._aether._check_for_spell(
                    candidate_spell_id,
                    aetheric_frame,
                )
                return candidate_spell_id if found else None
            # Frame-wide object inspection: walk the frame's registered
            # conduits' spellbooks so foreign spells (cluster shares,
            # dynamic-link providers) are found by object identity too,
            # before stage 3 re-derives the id from the object's code
            # (an existing object whose data changed misses there).
            if aetheric_frame != "default":
                frame = self._aether._aetheric_frames[aetheric_frame]
            else:
                frame = self._aether._ensure_default_frame()
            # Root registration and removal write the frame's conduit map under the frame lock, which is not held
            # here: walk a one-call snapshot (lock_residuals, 0.2.8232).
            with frame._running_checks.registered():
                for frame_conduit in list(frame._conduits.values()):
                    conduit_spellbook = frame_conduit._spellbook
                    if conduit_spellbook is None or conduit_spellbook is self:
                        continue
                    # Another Book's map, read without that Book's lock: walk a one-call snapshot.
                    for candidate_spell in list(conduit_spellbook._spells.values()):
                        if (
                                candidate_spell.spell is spell
                                or candidate_spell.user_created_object is spell
                        ):
                            candidate_spell_id = (
                                candidate_spell.spell_index.selected_spell_id
                            )
                            found = self._aether._check_for_spell(
                                candidate_spell_id,
                                aetheric_frame,
                            )
                            return candidate_spell_id if found else None
            spell_id = self._bind.spell_id_inspector(spell, self._aether._installed_packages)
            found = self._aether._check_for_spell(spell_id, aetheric_frame)
            return spell_id if found else None
        except Exception as e:
            self._logger.error(f"Failed to inspect spell: {e}", "inspect_spell", exc_info=True)
            return None

    def _register_conduit_spells_in_aether(self, conduit_id: str) -> None:
        """
        Internal

        Register this Spellbook's local spell indices in Aether for one conduit.

        Contract:
            - Registers the indexes only: this Book's spell_ids were claimed in the
              spell-id registry as it bound them, before conjure too. Until 0.2.8327
              this call also handed the frame a link to the owned-id set, so the ids
              reached the frame only here (GitHub #361).

        Args:
            conduit_id:
                Conduit id that should own these local spell indices in the
                shared Aether registry.

        Returns:
            None.
        """
        with self._lock:
            spell_set = set(self._spells.keys())
        self._aether._add_spells_to_aether(
            conduit_id,
            spell_set,
            self._aetheric_frame_name,
        )

    def _unregister_conduit_spells_from_aether(self, conduit_id: str) -> None:
        """
        Internal

        Drop the root conduit's whole entry from this Book's frame at the root's teardown.

        Contract:
            - Drops the root's SpellIndex set and its link to this Book's spell
              ids together (`AethericFrame.unregister_conduit_spells`), whatever
              the set still holds, so the frame keeps no entry for the torn-down
              root. The root's teardown is the only caller.
            - Until 0.2.8318 it removed only the indexes this Book listed - its
              active spells' and, since 0.2.8259 (minted_index_registry), those
              only parked versions hold - and skipped the call when it listed
              none, so a root whose Book held no index kept an empty set and the
              link past its teardown (spell_cleanup_route_2026_11_30).

        Args:
            conduit_id:
                Id of the root conduit being torn down.

        Returns:
            None.

        Threading:
            Reads no Book state, so it takes no Book lock; the frame removal
            takes the frame lock alone.
        """
        self._aether._remove_spells_from_aether(conduit_id, self._aetheric_frame_name)

    def _get_conduit_by_spell_id(
            self,
            spell_id: str,
            aetheric_frame_name: str = "default",
    ) -> Conduit:
        """
        Internal

        Resolve the conduit that owns the supplied spell id through Aether.

        Args:
            spell_id:
                Version id / spell id to resolve.
            aetheric_frame_name:
                Frame name to search. `"default"` is normalized to this
                Spellbook's current frame.

        Returns:
            Conduit:
                The root conduit that owns the spell id.

        Raises:
            ValueError: If no conduit in the frame claims the id - unknown or removed, bound in
                another frame, its owner cleaned, or its SpellIndex between owners while an ownership
                transfer runs - or the frame does not exist (`Aether._get_conduit_by_spell_id`).
                It always raised; until 0.2.8230 this docstring promised None.
        """
        if aetheric_frame_name == "default":
            aetheric_frame_name = self._aetheric_frame_name
        return self._aether._get_conduit_by_spell_id(
            spell_id,
            aetheric_frame_name,
        )

    def _check_spell_id_in_aether(
            self,
            spell_id: str,
            aetheric_frame_name: str = "default",
    ) -> bool:
        """
        Internal

        Return whether the supplied spell id is registered in the uniqueness scope of a frame.

        Contract:
            - `Aether._check_for_spell`: one lookup in the frame's spell-id registry,
              so a spell_id any Spellbook of that scope bound counts, conjured or not
              (0.2.8327, GitHub #361).

        Args:
            spell_id:
                Version id / spell id to check.
            aetheric_frame_name:
                Frame name to search. `"default"` is normalized to this
                Spellbook's current frame.

        Returns:
            bool:
                "True" when a Spellbook of that scope owns the spell id, else "False".
        """
        if aetheric_frame_name == "default":
            aetheric_frame_name = self._aetheric_frame_name
        return self._aether._check_for_spell(spell_id, aetheric_frame_name)

    def _get_spell_by_id_via_aether(
            self,
            spell_id: str,
            aetheric_frame_name: str = "default",
    ) -> Optional[Spell]:
        """
        Internal

        Resolve a spell by its spell_id through Aether ownership lookup.

        Contract:
            - Two steps: Aether names the conduit that owns `spell_id`
              (`_get_conduit_by_spell_id`), and that conduit's Spellbook answers
              with the spell bound under it, active or parked
              (`Spellbook.find_spell_by_spell_id`) - never the spell its index has
              active in its place.

        Args:
            spell_id:
                The spell_id (SHA256) to resolve, active or parked.
            aetheric_frame_name:
                Frame name to search. `"default"` is normalized to this
                Spellbook's current frame.

        Returns:
            Optional[Spell]:
                The spell that owns `spell_id` in the owning conduit's Spellbook,
                or None when that Spellbook holds no spell under it (it moved or
                left between the two steps).

        Raises:
            ValueError: If no conduit in the frame claims the id, or the frame does not exist
                (`_get_conduit_by_spell_id`).
            RuntimeError: If the owning conduit has no spellbook.
        """
        owner = self._get_conduit_by_spell_id(spell_id, aetheric_frame_name)
        if owner is None:
            return None
        owner_spellbook = owner._spellbook
        if owner_spellbook is None:
            raise RuntimeError("Owner conduit has no spellbook.")
        return owner_spellbook.find_spell_by_spell_id(spell_id)

    def describe_spells_in_spellbook(self) -> list[dict[str, Any]]:
        """
        Public API

        Return a stable authoring dump of spell targeting details currently
        visible through this Spellbook.

        Purpose:
            Provide an ACL-authoring/introspection surface that lets callers
            inspect the exact `spell_id` values available in this Spellbook
            alongside the logical targeting fields users may prefer when they
            do not want to author by SHA256 alone.

        Contract:
            - Uses the Spellbook-owned spell-id pool as the visible spell set.
            - Returns one detached dictionary per spell.
            - Does not mutate local or contracted registries.
            - Includes only the user-facing selector and ownership fields:
              `spell_id`, `spell_name`, `binding_name`, `spellframe`,
              `existence`, `resolvable`, and `owner_conduit_id`.
            - Sorts results deterministically by spell name, effective binding
              name, and spell id.

        Returns:
            list[dict[str, Any]]:
                Detached spell-target description payloads for all visible
                spells in this Spellbook.
        """
        self.check_cleaned()
        with self._lock:
            spell_descriptions: list[dict[str, Any]] = []
            for spell in self._spell_id_pool.values():
                owner_conduit_id, _ = spell.owner_conduit_info
                spellframe_value = spell.spellframe
                spellframe_display = (
                    getattr(spellframe_value, "__name__", str(spellframe_value))
                    if spellframe_value is not None
                    else None
                )
                spell_descriptions.append(
                    {
                        "spell_id": spell.spell_id,
                        "spell_name": spell.spell_name,
                        "binding_name": spell.binding_name or "__default__",
                        "spellframe": spellframe_display,
                        "existence": spell.existence.name,
                        "resolvable": spell.resolvable,
                        "owner_conduit_id": owner_conduit_id,
                    }
                )
            return sorted(
                spell_descriptions,
                key=lambda description: (
                    description["spell_name"],
                    description["binding_name"],
                    description["spell_id"],
                ),
            )


    def _check_all_spells(self) -> None:
        """
        Internal

        Performs a system check to verify that no locally bound spell ID is already
        registered in the global Aether registry for this frame.

        Contract:
            - Uses the warmed local version cache when available.
            - Falls back to SpellIndex version scans when the cache is empty.
            - Rises on the first duplicate detected in the Aether registry.

        Raises:
            RuntimeError: If a spell ID is found to be duplicated in the Aether.
        """
        with self._lock:
            check_for_spell = self._aether._check_for_spell
            aetheric_frame = self._aetheric_frame_name
            spell_ids = self._spell_ids

            if spell_ids:
                for spell_id in spell_ids:
                    if check_for_spell(spell_id, aetheric_frame):
                        self._logger.error(
                            f"Spell with ID {spell_id} already exists in the registry.",
                            "_check_all_spells",
                            exc_info=True,
                        )
                        raise RuntimeError(f"Spell with ID {spell_id} already exists in the registry.")
                return

            for spell_index in self._spells.keys():
                member_ids = spell_index._spells_in_index
                if not member_ids:
                    continue
                for member_id in member_ids:
                    if check_for_spell(member_id, aetheric_frame):
                        self._logger.error(
                            f"Spell with ID {member_id} already exists in the registry.",
                            "_check_all_spells",
                            exc_info=True,
                        )
                        raise RuntimeError(f"Spell with ID {member_id} already exists in the registry.")


    #endregion General Methods
    #region Contract API
    def _find_contracted_spell_by_id(self, spell_id: str, conduit_id: str) -> Optional[Spell]:
        """
        Internal

        Resolve a borrowed version by its spell_id, from this Book's copies of what one peer lends it.

        Purpose:
            A spell_id names one version (D33, the owner's rule of 2026-10-17 for own spells and of 2026-12-30 for
            borrowed ones): the answer is the copy of exactly that version, active or parked, never another
            version of its index (GitHub #558). Until then a parked id answered the copy its index had active,
            and a version never borrowed answered whichever copy of the index the Book held.

        Args:
            spell_id (str): The version SHA of the spell.
            conduit_id (str): The contracting peer conduit ID.

        Returns:
            Optional[Spell]: The borrowed copy of that version, or None when the Book holds none from that peer.

        Threading:
            Lock-free (cross_object_lock_gaps, 0.2.8231): the active borrowed copy is held in
            `_contracted_spells_by_id` under its own version id, and a parked one in `_inactive_contracted_spells`,
            so two single-key reads answer. A notch moves a copy between the two maps inside one locked section of
            the Book; a read that falls between its two steps can miss the copy, as `find_spell_by_spell_id` can.
        """
        # The active borrowed copy under its own version id, else the parked one.
        active_by_id = self._contracted_spells_by_id.get(conduit_id)
        if active_by_id is not None:
            active = active_by_id.get(spell_id)
            if active is not None:
                return active
        parked = self._inactive_contracted_spells.get(conduit_id)
        if parked is None:
            return None
        return parked.get(spell_id)



    def _create_link_contract(self, conduit_id: str) -> None:
        """
        Internal

        Initializes the internal storage maps for a new contract link with a peer conduit.

        This method ensures `_contracted_spells` (value map), `_lookup_contracted_spells`
        (key map), `_contracted_spell_ids` (version cache), and
        `_contracted_spells_by_id` (id map) are initialized
        atomically to maintain a consistent state.

        Args:
            conduit_id (str): The ID of the peer conduit to create the contract structure for.

        Raises:
            RuntimeError: If the contract structure is found in one map but not the others
                          (inconsistent state).
        """

        a_exists = conduit_id in self._contracted_spells
        b_exists = conduit_id in self._lookup_contracted_spells
        c_exists = conduit_id in self._contracted_spell_ids
        d_exists = conduit_id in self._contracted_spells_by_id

        if not (a_exists == b_exists == c_exists == d_exists):
            self._logger.error("Inconsistent link contract state", "_create_link_contract", exc_info=True)
            raise RuntimeError(
                f"Inconsistent link contract state for conduit ID {conduit_id}: "
                f"_contracted_spells={a_exists}, "
                f"_lookup_contracted_spells={b_exists}, "
                f"_contracted_spell_ids={c_exists}, "
                f"_contracted_spells_by_id={d_exists}"
            )

        if not a_exists and not b_exists and not c_exists and not d_exists:
            with self._lock:
                self._contracted_spells[conduit_id] = {}
                self._lookup_contracted_spells[conduit_id] = {}
                self._contracted_spell_ids[conduit_id] = set()
                self._contracted_spells_by_id[conduit_id] = {}


    def _remove_link_contract(self, conduit_id: str) -> None:
        """
        Internal

        Removes the internal storage maps for a dissolved contract link with a peer conduit.

        This ensures all four maps are removed atomically and consistently.

        Args:
            conduit_id (str): The ID of the peer conduit whose contract structure should be removed.

        Raises:
            RuntimeError: If the contract structure is found in some maps but not all
                          (inconsistent cleanup).
        """

        a_exists = conduit_id in self._contracted_spells
        b_exists = conduit_id in self._lookup_contracted_spells
        c_exists = conduit_id in self._contracted_spell_ids
        d_exists = conduit_id in self._contracted_spells_by_id

        if not (a_exists == b_exists == c_exists == d_exists):
            self._logger.error("Inconsistent link contract state", "_remove_link_contract", exc_info=True)
            raise RuntimeError(
                f"Inconsistent link contract state for conduit ID {conduit_id}: "
                f"_contracted_spells={a_exists}, "
                f"_lookup_contracted_spells={b_exists}, "
                f"_contracted_spell_ids={c_exists}, "
                f"_contracted_spells_by_id={d_exists}"
            )

        if a_exists:
            with self._lock:
                self._contracted_spells.pop(conduit_id, None)
                self._lookup_contracted_spells.pop(conduit_id, None)
                self._contracted_spell_ids.pop(conduit_id, None)
                self._contracted_spells_by_id.pop(conduit_id, None)
                # The parked (inactive) borrowed map is created lazily on the add
                # side (`_add_inactive_contracted_spell`), so it is not part of the
                # four-map lockstep check above. Drop its bucket too so a dissolved
                # contract leaves no orphaned inactive-copy map behind.
                self._inactive_contracted_spells.pop(conduit_id, None)
                self._held_back_contracted_spells.pop(conduit_id, None)


    def _add_contracted_spell(self, spell: Spell, conduit_id: str) -> None:
        """
        Internal

        Adds a specific spell (borrowed from a peer) to the contracted spells
        and updates the key and version caches for the given conduit.

        The SpellIndex is also attached to this Spellbook so future version
        updates can refresh spell_id lookup maps.

        When a link transaction is active, this also refreshes staged contract
        keys for the peer conduit so change-control commit hooks can observe
        the updated contract scope.

        Once the Book has conjured, the Book's SpellContract consumers of the
        copy's key are marked for revalidation after the Book lock is released
        (`_mark_contract_dependents_dirty`; rule 2 of
        contract_recheck_on_notch_2026_10_16), so their next meld builds against
        the new copy; the mark walks on to what depends on them.

        A copy bound under a spellframe also announces its class's type key in
        the same collection-dependent mark (2026-11-07, patch
        hidden_provider_2026_11_07, the owner's D1 = B;
        `CompilerPhase3._hidden_type_key`): a consumer that compiled with that
        class unresolved waits under the class name, and the copy's arrival is
        what makes Phase 4 refuse it (HIDDEN_PROVIDER) at its next meld. A bare
        copy adds nothing - its frame key already is its type key.

        Args:
            spell (Spell): The spell object to add.
            conduit_id (str): The ID of the peer conduit the spell was contracted from.
        Raises:
            RuntimeError: If the contracted spell's binding key collides with existing bindings.
            Exception: Whatever a registry mark raises, logged; the added copy stays published.
        """
        frame_key = None
        type_key = None
        should_mark = False
        with self._lock:
            if conduit_id not in self._contracted_spells:
                self._create_link_contract(conduit_id)

            spell_key = self._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name)
            self._assert_lookup_key_available(
                lookup_key=spell_key,
                spell_index=spell.spell_index,
                context="_add_contracted_spell",
                check_local=False,
                check_contracted=True,
            )

            spell_map = self._contracted_spells[conduit_id]
            lookup_map = self._lookup_contracted_spells[conduit_id]
            conduit_spell_ids = self._contracted_spell_ids[conduit_id]

            spell_index = spell.spell_index
            self._register_contracted_spell_id(conduit_id, spell_index.selected_spell_id, spell)

            # Main maps: SpellIndex? Spell and key? SpellIndex
            spell_map[spell_index] = spell
            lookup_map[spell_key] = spell_index

            # Track all known versions for this SpellIndex in the per-conduit version set
            # A locked copy: a lender's cleanup_spell takes no transaction, and may change the index while
            # this walks it (GitHub #627).
            member_ids = spell_index.spells_in_index()
            if member_ids:
                for member_id in member_ids:
                    conduit_spell_ids.add(member_id)

            frame_key = spell.key[0]
            # A framed copy's class name: its class consumers wait under it (2026-11-07).
            type_key = CompilerPhase3._hidden_type_key(spell)
            should_mark = bool(self._conjured)

        if should_mark and frame_key:
            announced = {frame_key} if type_key is None else {frame_key, type_key}
            self._mark_collection_dependents_dirty(announced, borrowed_copy=True)
        if should_mark:
            # Rule 2: a new active copy for this key - its consumers rebuild against it at their next meld.
            self._mark_contract_dependents_dirty({spell_key})
        self._mark_for_change(arrived=[spell])
        self._try_update_staged_contract_keys(conduit_id)
        if self._conjured and self._conduit is not None:
            self._register_spell_with_risk_manager(self._conduit._id, spell)
        self._judge_loans_after_commit()

    def _add_inactive_contracted_spell(self, spell: Spell, conduit_id: str) -> None:
        """
        Internal

        Add an INACTIVE spell (borrowed from a peer) to the contracted-spell state,
        parked exactly like a deactivated contracted spell. Only the inactive map
        and the per-conduit existence set are populated -- NOT the active
        `_contracted_spells` / `_lookup_contracted_spells` / `_contracted_spells_by_id`
        maps and NOT the shared `_spell_id_pool`. The borrowed copy therefore stays
        off resolution (unmeldable) until the owner notches the SpellIndex and the
        owning Conduit drives `_activate_contract_spell` on this spellbook.

        This is the inactive counterpart of `_add_contracted_spell`. The linking
        framework chooses between them based on the owner spell's active state, so a
        parked owner spell produces a parked borrowed copy -- not a resolvable one
        keyed under the wrong (selected) version id.

        Args:
            spell (Spell): The inactive spell object to park as a borrowed copy.
            conduit_id (str): The id of the peer conduit the spell was contracted from.
        """
        self.check_cleaned()
        with self._lock:
            if conduit_id not in self._contracted_spells:
                self._create_link_contract(conduit_id)
            spell_id = spell.spell_id
            spell_index = spell.spell_index
            # Park the borrowed copy (mirror of _deactivate_contracted_spell's resting
            # state): inactive map only, create the per-conduit bucket on demand since
            # _create_link_contract does not make the inactive one.
            parked = self._inactive_contracted_spells.get(conduit_id)
            if parked is None:
                parked = {}
                self._inactive_contracted_spells[conduit_id] = parked
            parked[spell_id] = spell
            # Existence: track every member id of the SpellIndex, matching the active
            # path, so the borrower knows all versions exist.
            conduit_spell_ids = self._contracted_spell_ids[conduit_id]
            # A locked copy: a lender's cleanup_spell takes no transaction, and may change the index while
            # this walks it (GitHub #627).
            member_ids = spell_index.spells_in_index()
            if member_ids:
                for member_id in member_ids:
                    conduit_spell_ids.add(member_id)
        self._try_update_staged_contract_keys(conduit_id)

    def _add_contracted_index(self, index: SpellIndex) -> None:
        """
        Internal

        Track a contracted SpellIndex by its stable id. This spellbook owns the
        concrete index object the borrower follows (`index_id -> SpellIndex`); the
        ConduitWard owns the per-peer contract relationship and the version deltas.
        Idempotent -- re-adding the same index just refreshes the mapping.

        Args:
            index (SpellIndex): The contracted index to track.
        """
        self.check_cleaned()
        with self._lock:
            self._contracted_indexes[index.id] = index

    def _remove_contracted_index(self, index_id: str) -> None:
        """
        Internal

        Stop tracking a contracted SpellIndex by id. Idempotent -- a no-op when the
        id is not tracked.

        Args:
            index_id (str): Stable id of the contracted index to drop.
        """
        self.check_cleaned()
        with self._lock:
            self._contracted_indexes.pop(index_id, None)

    def _get_owned_spell(self, spell_id: str) -> Optional[Spell]:
        """
        Internal

        Return this spellbook's owned spell for `spell_id` -- active (in the id pool)
        or inactive (parked) -- or None if it owns no such spell. Used to resolve the
        members of an owned index for per-member contracting.

        Args:
            spell_id (str): Version id of the owned spell to resolve.

        Returns:
            Optional[Spell]: The owned (active or inactive) spell, or None.
        """
        self.check_cleaned()
        with self._lock:
            spell = self._spells_by_id.get(spell_id)
            if spell is not None:
                return spell
            return self._inactive_spells.get(spell_id)

    def _find_visible_version(self, spell_id: str) -> Optional[Spell]:
        """
        Internal

        Return the version this Book can see under `spell_id` - owned or borrowed, active or parked - or None.

        Purpose:
            Give the doors that build nothing - purge and the live-creation probes - the exact version a spell_id
            names, wherever this Book keeps it (STORY-2026-10-25-probe_and_purge_reach_every_version). A spell_id
            names one version (owner ruling, 2026-10-17): this answers with that version, never with the version
            its index has active, and a version a notch parked keeps its objects under its own spell_id.

        Contract:
            - Reads the Book's four id maps once, in this order: `_spells_by_id` (owned, active),
              `_inactive_spells` (owned, parked), every lender's `_contracted_spells_by_id` (borrowed, active),
              every lender's `_inactive_contracted_spells` (borrowed, parked). Returns the first Spell found. A
              spell_id is owned by one Book and a borrower holds one copy of a version, so one map at most
              holds it.
            - Returns None when no map holds it: an unknown spell_id, a disposed version, another Book's version
              this Book does not borrow, or a version between an ownership transfer's flip and its migration.
            - Pure lookup: creates, registers and mutates nothing.

        Threading:
            Takes `self._lock` alone and holds it only for the dict reads. Every writer of these maps holds that
            lock - a notch's park and promotion and their borrowed twins, the index moves, disposal, a transfer -
            and moves a version from one map to another inside one locked section, so under the lock a version
            is in exactly one map: a lookup racing a notch to or from the version finds it, where a lock-free
            read can land between the two steps. The caller holds no other Melder lock when it calls (the Meld's
            miss path calls before any store, slot or spell lock). The returned Spell is borrowed, not leased.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            spell_id: The spell_id of the version - the SHA256 `bind` or `bind_inactive` returned.

        Returns:
            Optional[Spell]: The version, or None when this Book can see none under `spell_id`.

        Raises:
            RuntimeError: If the Spellbook has already been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            spell = self._spells_by_id.get(spell_id)
            if spell is not None:
                return spell
            spell = self._inactive_spells.get(spell_id)
            if spell is not None:
                return spell
            for active_copies in self._contracted_spells_by_id.values():
                spell = active_copies.get(spell_id)
                if spell is not None:
                    return spell
            for parked_copies in self._inactive_contracted_spells.values():
                spell = parked_copies.get(spell_id)
                if spell is not None:
                    return spell
        return None

    def _remove_contracted_spell(self, spell_id: str, conduit_id: str, *, hold_back: bool = False) -> None:
        """
        Internal

        Removes a specific contracted spell from the internal registry.

        The SpellIndex attachment is removed, so this Spellbook no longer
        receives spell_id updates for the contracted spell index.

        When a link transaction is active, this also refreshes staged contract
        keys for the peer conduit so change-control commit hooks can observe
        the updated contract scope.

        It removes the copy of exactly the version `spell_id` names: the active
        copy only when that copy's own `spell_id` is `spell_id`, otherwise the
        version's parked copy; when the Book holds neither it raises and changes
        nothing. A copy held back for a lender's block (#569) is dropped from there.

        With `hold_back`, the copy is taken out of use but kept, for the unblock
        (`_give_back_contracted_spell`); a Book that holds no copy, or holds it
        back already, is left as it is, without an error. The index's member set is never consulted, so with one version
        parked and another version of the same index active (an index link after
        a notch, or two version grants) removing the parked version leaves the
        active copy alone, and an index unlink completes in any member order
        (contracted_copy_removal_by_version_2026_10_16, 0.2.8251).

        Removing an ACTIVE copy (an uncontract, an index unlink or destroy, a
        version leaving its index) marks the Book's SpellContract consumers of
        its key for revalidation after the Book lock is released, once the Book
        has conjured (`_mark_contract_dependents_dirty`; rule 2): their next meld
        asks for the value (`UnresolvedInputError`, 0.2.8367, GitHub #532), unless
        its override has it. It announces that the copy left under its frame key too,
        so that what two providers made ambiguous works again (#581). A parked copy
        is dropped without a mark - no consumer resolves it.

        Args:
            spell_id (str): The version SHA of the spell to remove.
            conduit_id (str): The ID of the peer conduit the spell was contracted from.
            hold_back (bool): Keep the copy aside while its lender blocks it, instead of dropping it.
        Raises:
            RuntimeError: If the conduit has no contracted maps or holds no copy of `spell_id`, without `hold_back`.
            Exception: Whatever the registry's mark raises, logged; the removal stays published.
        """

        removed_spell = None
        removed_key: Optional[tuple[str, str]] = None
        conjured = False
        with self._lock:
            held = self._held_back_contracted_spells.get(conduit_id)
            if held is not None and spell_id in held:
                if not hold_back:
                    held.pop(spell_id, None)
                return
            spell_map = self._contracted_spells.get(conduit_id)
            lookup_map = self._lookup_contracted_spells.get(conduit_id)
            conduit_spell_ids = self._contracted_spell_ids.get(conduit_id)

            if spell_map is None or lookup_map is None or conduit_spell_ids is None:
                if hold_back:
                    return
                self._logger.error(
                    f"No contracted spell maps for conduit {conduit_id}",
                    "_remove_contracted_spell",
                    exc_info=True,
                )
                raise RuntimeError(f"No contracted spell maps found for conduit ID {conduit_id}.")

            # Find the ACTIVE copy of exactly this version: the entry whose copy's own
            # id is `spell_id`, for a live or a destroyed (cleaned) index alike. Never
            # match by index membership: a live index lists every version, so a
            # membership match took another version's active copy whenever this
            # version was parked beside it (the unlink after a notch), and the later
            # removal of that version then raised
            # (contracted_copy_removal_by_version_2026_10_16, 0.2.8251). The index comes
            # from the map key, so neither a cleaned index's member set nor a cleaned
            # copy's `spell_index` is read.
            spell_index = None
            spell = None
            for idx, s in spell_map.items():
                if s.spell_id == spell_id:
                    spell_index = idx
                    spell = s
                    break

            if spell_index is None or spell is None:
                # No ACTIVE copy of this version. A borrowed member can be
                # parked (inactive) instead of active: `_add_inactive_contracted_spell`
                # populates ONLY `_inactive_contracted_spells` plus the per-conduit
                # existence set -- never the active maps, the lookup, or the risk
                # manager. Removal must mirror that so it is symmetric with add for
                # parked members. This is the common case, not an edge one:
                # `remove_from_spell_index` only ever removes INACTIVE members
                # (`_apply_remove_from_index` forces an active head to be notched
                # away first), so the member handed to teardown is virtually always
                # the parked borrowed copy.
                parked = self._inactive_contracted_spells.get(conduit_id)
                parked_spell = parked.get(spell_id) if parked is not None else None
                if parked_spell is None:
                    if hold_back:
                        return
                    self._logger.error(
                        f"Spell version {spell_id} not found for conduit {conduit_id}",
                        "_remove_contracted_spell",
                        exc_info=True,
                    )
                    raise RuntimeError(f"Spell version {spell_id} not found for conduit ID {conduit_id}.")
                # Drop the parked copy and its existence entry. No active-map,
                # lookup-map, or risk-manager teardown: a parked copy never
                # populated any of those (leave `removed_spell` None so the
                # risk-manager unregister below is skipped).
                parked.pop(spell_id, None)
                conduit_spell_ids.discard(spell_id)
                if hold_back:
                    self._held_back_contracted_spells.setdefault(conduit_id, {})[spell_id] = parked_spell
            else:
                # Use the contracted spell's own id (the active member copy) rather than
                # the index selected id, which is unavailable once the index is cleaned.
                self._unregister_contracted_spell_id(conduit_id, spell.spell_id, spell)

                # Remove from main map
                spell_map.pop(spell_index, None)

                # Remove from lookup map
                key = self._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name)
                lookup_map.pop(key, None)

                # Drop the removed member from the version cache. While the index is
                # live, drop every member id it carries; once destroyed, only the
                # removed id remains to clear.
                if not spell_index._cleaned:
                    # A locked copy: a lender's cleanup_spell takes no transaction, and may change the index while
                    # this walks it (GitHub #627).
                    member_ids = spell_index.spells_in_index()
                    if member_ids:
                        for member_id in member_ids:
                            conduit_spell_ids.discard(member_id)
                else:
                    conduit_spell_ids.discard(spell_id)
                removed_spell = spell
                removed_key = key
                conjured = self._conjured
                if hold_back:
                    self._held_back_contracted_spells.setdefault(conduit_id, {})[spell_id] = spell
        # Rule 2: the active copy for this key is gone - its consumers rebuild at their next meld, and ask for the value
        # then (0.2.8367, GitHub #532). What two providers made ambiguous works again (#581).
        if removed_key is not None and conjured:
            self._mark_contract_dependents_dirty({removed_key})
            self._mark_collection_dependents_dirty({removed_key[0]}, departed_copy=True)
        if removed_spell is not None:
            self._mark_for_change(departed=[removed_spell])
        self._try_update_staged_contract_keys(conduit_id)
        if removed_spell is not None and self._conjured and self._conduit is not None:
            self._unregister_spell_with_risk_manager(self._conduit._id, removed_spell)

    def _give_back_contracted_spell(self, spell_id: str, conduit_id: str) -> None:
        """
        Internal

        Put a held-back copy back once its lender's block is off (#569): active or parked, as the lender has the
        version now.

        Contract:
            - A Book that holds nothing back for `spell_id` is left as it is.
            - The copy is added as any borrowed copy, so consumers waiting for it wake.

        Args:
            spell_id (str): The version that the lender no longer blocks.
            conduit_id (str): The lender's conduit id.

        Returns:
            None.

        Raises:
            RuntimeError: If this Book is cleaned, or the copy can't be added (its address taken meanwhile).

        Threading:
            Called by the lender's ward under its locks, which keep loans of this contract from changing meanwhile.
        """
        self.check_cleaned()
        with self._lock:
            held = self._held_back_contracted_spells.get(conduit_id)
            spell = None if held is None else held.pop(spell_id, None)
        if spell is None:
            return
        try:
            if spell._active:
                self._add_contracted_spell(spell, conduit_id)
            else:
                self._add_inactive_contracted_spell(spell, conduit_id)
        except BaseException:
            with self._lock:
                self._held_back_contracted_spells.setdefault(conduit_id, {})[spell_id] = spell
            raise

    def _add_held_back_contracted_spell(self, spell: Spell, conduit_id: str) -> None:
        """
        Internal

        Take on a loan whose copy may not be in use now (#569): kept aside until the lender's block is off.

        Args:
            spell (Spell): The lender's version.
            conduit_id (str): The lender's conduit id.

        Returns:
            None.

        Raises:
            RuntimeError: If this Book is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._held_back_contracted_spells.setdefault(conduit_id, {})[spell.spell_id] = spell

    def _is_held_back(self, spell_id: str, conduit_id: str) -> bool:
        """
        Internal

        Whether this Book holds back a copy of this version from this lender (#569).

        Args:
            spell_id (str): The version.
            conduit_id (str): The lender's conduit id.

        Returns:
            bool: True when the loan stands and its copy is held back.
        """
        held = self._held_back_contracted_spells.get(conduit_id)
        return held is not None and spell_id in held

    def _record_lending_rules(self, spells: Collection[Spell], *, whole_index: bool) -> None:
        """
        Internal

        Write a changed lending rule into the record (#569): each version's own crystal, or its index's.

        Args:
            spells (Collection[Spell]): The versions that were named.
            whole_index (bool): Whether the rule is on their indexes.

        Returns:
            None. A no-op while the crystallizer is inactive.
        """
        if not self._crystallizer.activated:
            return
        for spell in spells:
            if whole_index:
                self._crystallizer.emit(self._crystallizer.create_spell_index_crystal(spell.spell_index, self._id))
            else:
                self._crystallizer.emit_spell_crystal(
                    self._crystallizer.create_spell_crystal(spell, spellbook_id=self._id),
                    active=spell._active,
                )

    def _clear_contracted_spells_for_conduit(self, conduit_id: str) -> None:
        """
        Internal

        Clears all spells associated with a contracted conduit, retaining
        the contract structure and zeroing the version cache.

        SpellIndex attachments are removed, so this Spellbook no longer
        receives spell_id updates for the contracted spell index.

        When a link transaction is active, this also refreshes staged contract
        keys for the peer conduit so change-control commit hooks can observe
        the updated contract scope.

        Once the Book has conjured, the Book's SpellContract consumers of every
        active copy's key are marked for revalidation after the Book lock is
        released (`_mark_contract_dependents_dirty`; rule 2) - the keys the
        copies were filed under (`_make_spell_key`, as `_add_contracted_spell`
        files them), so the mark names exactly the keys the clear drops. Under
        their frame keys, what two providers made ambiguous is marked too (#581).

        Args:
            conduit_id (str): The ID of the peer conduit whose contracted spells are to be cleared
        Raises:
            RuntimeError: If the conduit has no contracted maps.
            Exception: Whatever the registry's mark raises, logged; the clear stays published.
        """

        removed_spells: list[Spell] = []
        cleared_keys: set[tuple[str, str]] = set()
        conjured = False
        with self._lock:
            if (
                conduit_id not in self._contracted_spells
                or conduit_id not in self._lookup_contracted_spells
                or conduit_id not in self._contracted_spell_ids
                or conduit_id not in self._contracted_spells_by_id
            ):
                self._logger.error(
                    f"No contracted spell maps for conduit {conduit_id}",
                    "_clear_contracted_spells_for_conduit",
                    exc_info=True,
                )
                raise RuntimeError(f"No contracted spell maps found for conduit ID {conduit_id}.")

            spell_map = self._contracted_spells[conduit_id]
            removed_spells = list(spell_map.values())
            cleared_keys = {
                self._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name)
                for spell in removed_spells
            }
            conjured = self._conjured
            for spell in spell_map.values():
                self._unregister_contracted_spell_id(conduit_id, spell.spell_index.selected_spell_id, spell)

            self._contracted_spells[conduit_id].clear()
            self._lookup_contracted_spells[conduit_id].clear()
            self._contracted_spell_ids[conduit_id].clear()
            self._contracted_spells_by_id[conduit_id].clear()
            # Parked (inactive) borrowed copies live in a separate map the active
            # clears above never touch. Clear them too so a full contract teardown
            # is symmetric with the add side (which parks inactive members via
            # `_add_inactive_contracted_spell`). No risk-manager teardown: parked
            # copies were never registered with it.
            parked = self._inactive_contracted_spells.get(conduit_id)
            if parked is not None:
                parked.clear()
            self._held_back_contracted_spells.pop(conduit_id, None)
        # Rule 2: every active copy this clear dropped leaves its key's consumers without a provider.
        if cleared_keys and conjured:
            self._mark_contract_dependents_dirty(cleared_keys)
            # What two providers made ambiguous works again (#581).
            self._mark_collection_dependents_dirty({key[0] for key in cleared_keys}, departed_copy=True)
            self._mark_for_change(departed=removed_spells)
        self._try_update_staged_contract_keys(conduit_id)
        if removed_spells and self._conjured and self._conduit is not None:
            for spell in removed_spells:
                self._unregister_spell_with_risk_manager(self._conduit._id, spell)


    def _sever_link_contract(self, conduit_id: str) -> None:
        """
        Internal

        Sever the link contract for a given conduit ID by removing all
        contracted spells and the contract structure itself.

        Args:
            conduit_id (str): The ID of the peer conduit whose contract is to be severed
        """

        # 1) Clear all contracted spells but keep the structure (verifies existence)
        self._clear_contracted_spells_for_conduit(conduit_id)

        # 2) Remove the contract structure itself (three maps in lockstep)
        self._remove_link_contract(conduit_id)

    def _keys_borrowed_from(self, conduit_id: str) -> set[tuple[str, str]]:
        """
        Internal

        Return the addresses of everything this Book borrows from one peer.

        Purpose:
            Tells the ward which SpellContract consumers a link concerns, before the link ends
            (`ConduitWard._remove_contract`, GitHub #405).

        Contract:
            - Has the address of each borrowed copy, of the active ones and of the parked ones.
            - Is empty when nothing is borrowed from the peer. Changes nothing.

        Args:
            conduit_id (str): The peer conduit's id.

        Returns:
            set[tuple[str, str]]: The binding keys, as `_make_spell_key` makes them.

        Threading:
            - Reads the maps under the Spellbook lock, and returns a set of its own.
        """
        with self._lock:
            borrowed = [
                *self._contracted_spells.get(conduit_id, {}).values(),
                *self._inactive_contracted_spells.get(conduit_id, {}).values(),
            ]
            return {
                self._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name) for spell in borrowed
            }

    def _detach_link_contract(
            self,
            conduit_id: str,
    ) -> Optional[tuple[dict[SpellIndex, Spell], dict[tuple, SpellIndex], set[str], dict[str, Spell],
                        Optional[dict[str, Spell]]]]:
        """
        Internal

        Reversibly pop one peer's whole bucket surface (BUG-005 seam).

        Purpose:
            Phase 1 of the two-phase link sever: pull the peer's five bucket
            maps off the live surface WITHOUT destroying any content, so a
            failure severing the other side can restore this side exactly
            via `_reattach_link_contract`. Destruction is deferred to
            `_destroy_detached_link_contract` after the sever commits.

        Contract:
            - Non-destructive and reversible: no id-pool removal, no
              risk-manager teardown, no staged-key refresh happens here.
            - Residue-tolerant: returns `None` when the peer has no bucket
              (already-detached residue must not fail a sever retry).
            - Lockstep guard: raises when the four active maps disagree
              about the peer's presence (mirrors `_remove_link_contract`).

        Args:
            conduit_id (str): The peer conduit id whose buckets to detach.

        Returns:
            Optional[Tuple[...]]: `(active_map, lookup_map, spell_id_set,
            by_id_map, inactive_map_or_None)` when a bucket existed,
            otherwise `None`.

        Raises:
            RuntimeError: If the bucket maps are in inconsistent lockstep
                state for this peer.

        Threading:
            - Acquires the Spellbook lock for the pop group.
        """
        a_exists = conduit_id in self._contracted_spells
        b_exists = conduit_id in self._lookup_contracted_spells
        c_exists = conduit_id in self._contracted_spell_ids
        d_exists = conduit_id in self._contracted_spells_by_id

        if not (a_exists == b_exists == c_exists == d_exists):
            self._logger.error("Inconsistent link contract state", "_detach_link_contract", exc_info=True)
            raise RuntimeError(
                f"Inconsistent link contract state for conduit ID {conduit_id}: "
                f"_contracted_spells={a_exists}, "
                f"_lookup_contracted_spells={b_exists}, "
                f"_contracted_spell_ids={c_exists}, "
                f"_contracted_spells_by_id={d_exists}"
            )
        if not a_exists:
            return None
        with self._lock:
            return (
                self._contracted_spells.pop(conduit_id),
                self._lookup_contracted_spells.pop(conduit_id),
                self._contracted_spell_ids.pop(conduit_id),
                self._contracted_spells_by_id.pop(conduit_id),
                # The parked (inactive) map is created lazily on the add
                # side, so it is outside the four-map lockstep guard and
                # may legitimately be absent.
                self._inactive_contracted_spells.pop(conduit_id, None),
            )

    def _reattach_link_contract(
            self,
            conduit_id: str,
            payload: tuple[
                dict[SpellIndex, Spell],
                dict[tuple, SpellIndex],
                set[str],
                dict[str, Spell],
                Optional[dict[str, Spell]],
            ],
    ) -> None:
        """
        Internal

        Restore one detached bucket payload exactly (BUG-005 seam).

        Purpose:
            The rollback half of the two-phase sever: when the second
            side's detach fails, the first side's payload is reattached so
            a raised sever leaves ZERO asymmetric state - bucket content
            included.

        Contract:
            - Restores the exact detached objects; nothing is copied or
              rebuilt, so borrowed-spell content survives verbatim.
            - Refuses to overwrite: raises when any bucket already exists
              for the peer (a reattach must never merge two surfaces).

        Args:
            conduit_id (str): The peer conduit id being restored.
            payload: The exact tuple returned by `_detach_link_contract`.

        Raises:
            RuntimeError: If a bucket surface already exists for this peer.

        Threading:
            - Acquires the Spellbook lock for the restore group.
        """
        with self._lock:
            if (
                conduit_id in self._contracted_spells
                or conduit_id in self._lookup_contracted_spells
                or conduit_id in self._contracted_spell_ids
                or conduit_id in self._contracted_spells_by_id
                or conduit_id in self._inactive_contracted_spells
            ):
                self._logger.error(
                    f"Reattach refused: bucket already present for {conduit_id}",
                    "_reattach_link_contract",
                )
                raise RuntimeError(
                    f"Cannot reattach link contract for {conduit_id}: a bucket surface already exists."
                )
            active_map, lookup_map, spell_id_set, by_id_map, inactive_map = payload
            self._contracted_spells[conduit_id] = active_map
            self._lookup_contracted_spells[conduit_id] = lookup_map
            self._contracted_spell_ids[conduit_id] = spell_id_set
            self._contracted_spells_by_id[conduit_id] = by_id_map
            if inactive_map is not None:
                self._inactive_contracted_spells[conduit_id] = inactive_map

    def _destroy_detached_link_contract(
            self,
            conduit_id: str,
            payload: tuple[
                dict[SpellIndex, Spell],
                dict[tuple, SpellIndex],
                set[str],
                dict[str, Spell],
                Optional[dict[str, Spell]],
            ],
    ) -> None:
        """
        Internal

        Destructively tear down one detached bucket payload (BUG-005 seam).

        Purpose:
            Phase 3 of the two-phase sever, after the removal committed:
            run the destructive per-spell teardown the old one-shot sever
            performed inline - warm-pool release, staged-contract-key
            refresh, and risk-manager unregistration - against the
            DETACHED payload, where a failure can no longer split the
            contract topology (the caller treats this phase as loud
            best-effort).

        Contract:
            - Mirrors `_clear_contracted_spells_for_conduit` semantics over
              a detached payload: each active borrowed spell's selected id
              leaves `_spell_id_pool`; parked copies die with the payload.
            - Refreshes staged contract keys so an active link transaction
              observes the shrunken contract scope.
            - Risk-manager unregistration runs only when this book is
              conjured (parked copies never registered there).
            - On a conjured book, marks what two providers made ambiguous under the
              removed copies' frame keys, so that it works again (#581).

        Args:
            conduit_id (str): The peer conduit id the payload belonged to.
            payload: The exact tuple returned by `_detach_link_contract`.

        Threading:
            - Acquires the Spellbook lock for the pool-release group; the
              staged-key and risk-manager calls run outside it, mirroring
              the clear path.
        """
        active_map = payload[0]
        removed_spells = list(active_map.values())
        with self._lock:
            for spell in removed_spells:
                self._spell_id_pool.pop(spell.spell_index.selected_spell_id, None)
        self._try_update_staged_contract_keys(conduit_id)
        if removed_spells and self._conjured and self._conduit is not None:
            for spell in removed_spells:
                self._unregister_spell_with_risk_manager(self._conduit._id, spell)
            self._mark_collection_dependents_dirty(
                {
                    self._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name)[0]
                    for spell in removed_spells
                },
                departed_copy=True,
            )

        self._mark_for_change(departed=removed_spells)

    def _refresh_devops_identity_state(self) -> None:
        """
        Internal

        Refresh this Spellbook's dev-ops identity metadata.

        Purpose:
            Keep the Spellbook identity in sync with the local bind-resolution
            facts the mediator needs, without pushing transaction orchestration
            back into the Spellbook.
        """
        conduit_id = None
        if self._conduit is not None:
            conduit_id = self._conduit._id
        self._transaction_identity.update_metadata(
            spellbook_id=self._id,
            conjured=self._conjured,
            conduit_id=conduit_id,
        )

    def _bind_family_disabled_for_current_posture(self) -> bool:
        """
        Internal

        Return whether bind-family entry should be rejected for current posture.

        Contract:
            - Pre-conjure bind/scan remains allowed unless `disable_bind` is
              explicitly set.
            - Post-conjure bind/scan is rejected when bind is disabled, when
              post-conjure transactions are disabled, or when the frame is not
              dynamic.
        """
        frame_configuration = self._aetheric_frame_configuration
        if frame_configuration is None:
            return False
        if frame_configuration.disable_bind:
            return True
        if not self._conjured:
            return False
        if frame_configuration.disable_all_transactions_after_conjure:
            return True
        return frame_configuration.system_state is not SystemState.dynamic

    def _refuse_spell_cleanup_where_bind_is_refused(self) -> None:
        """
        Internal

        Refuse retiring a spell one at a time where this frame refuses binding one.

        Purpose:
            Spell cleanup follows binding (the owner's decisions of 2026-11-30;
            spell_cleanup_route_2026_11_30): where a spell cannot be added, it
            cannot be taken out one at a time, and the frame's spells go only
            with their Spellbook - its `cleanup()`, or the root conduit's
            teardown once conjured.

        Contract:
            - Reads bind's own posture check
              (`_bind_family_disabled_for_current_posture`): refused when the
              frame sets `disable_bind` (before and after conjure) or, once this
              Book has conjured, `disable_all_transactions_after_conjure`.
            - The automatic posture is refused before this by each way in (the
              root conduit's dynamic check, or `_is_dynamic_posture` before
              conjure), with its own text.
            - Called by both ways in - `Conduit.cleanup_spell` and, before
              conjure, `cleanup_spell` - before anything is read or changed.

        Raises:
            RuntimeError: "cleanup_spell is disabled for the current frame
                posture: ..." when the frame refuses binding.

        Threading:
            Reads the frame posture under its own lock with no Book lock held,
            as `bind` reads it.

        Returns:
            None.
        """
        if self._bind_family_disabled_for_current_posture():
            self._logger.error(
                "cleanup_spell denied by current frame posture",
                "cleanup_spell",
            )
            raise RuntimeError(
                "cleanup_spell is disabled for the current frame posture: a spell is retired one at a time only "
                "where one can be bound, and this frame refuses binding (disable_bind, or "
                "disable_all_transactions_after_conjure once conjured). Its spells are cleaned only with their "
                "Spellbook (its cleanup, or its root conduit's teardown once conjured)."
            )

    def _is_dynamic_posture(self) -> bool:
        """
        Internal

        Return whether this Spellbook's frame runs in dynamic mode.

        Dynamic posture is a Spellbook/frame property (owned by the
        AethericFrameConfiguration), not a per-conduit one, so it is available
        before conjure. Pre-conjure dynamic-only paths such as `bind_inactive`
        read it here rather than depending on a conduit that may not exist yet.
        """
        frame_configuration = self._aetheric_frame_configuration
        return (
            frame_configuration is not None
            and frame_configuration.system_state is SystemState.dynamic
        )

    def _get_required_transaction_mediator(self) -> TransactionMediator:
        """
        Internal

        Return the frame-owned live transaction mediator.

        Returns:
            TransactionMediator:
                Transaction mediator instance owned by the frame control plane.
        """
        change_control = self._aether._get_change_control_manager(
            self._aetheric_frame_name,
        )
        return change_control.transaction_mediator()

    def _binding_transaction_is_active(self) -> bool:
        """
        Internal

        Return whether bind/scan operations are currently allowed.

        Contract:
            - Pre-conjure spellbooks allow local bind/scan without an explicit
              transaction window.
            - Post-conjure spellbooks require an active bind-capable session.
        """
        if not self._conjured:
            return True
        session = self._get_required_transaction_mediator().get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.BIND,
        )
        if session is None and self._conduit is not None:
            session = self._get_required_transaction_mediator().get_session_for_identity(
                identity=self._conduit._transaction_identity,
                transaction_type=ChangeTransactionType.BIND,
            )
        if session is None:
            return False
        return session.supports_capabilities(("bind",))

    #endregion Contract API
    #region Binding API

    def _notch_spell(
            self,
            *,
            spell_index: SpellIndex,
            spell: Spell,
            change_reason: SpellStateChangeReason = SpellStateChangeReason.selected_different_spell,
            after_switch: Optional[Callable[[], None]] = None,
            validate: bool = True,
            change_id: str,
    ) -> Optional[RuntimeError]:
        """
        Internal -- called by the owning Conduit (Conduit.notch_spell is the public surface).

        Notch a SpellIndex so `spell` becomes its selected (resolvable) spell,
        admitted as a `notch` change-control transaction through the mediator. A
        version that fails its structural check stays active and broken; the
        check's report is returned, for the Conduit to raise once the notch has
        committed.

        `change_reason` records WHY the active member was repointed; it defaults
        to `selected_different_spell` (a general selection, not a mutation) and is
        threaded into the spell-owned invalidation so the SpellIndex -- and its
        dependents -- are flagged with that reason.

        Contract:
            - Runs inside the `notch` transaction the owning Conduit admits and
              ends (`Conduit.notch_spell`): its seal claims this spellbook, the
              acting conduit, the conduits linked to it and the spell binding key,
              all EXCLUSIVE, and freezes those conduits' creation gates
              (`NotchTransactionStrategy`; corrected 2026-10-16: this said the
              spellbook admits the transaction and claims itself INTENT). It
              performs the selected-spell switch inside the held window.
            - The actual switch (a SpellIndex repoint via `SpellIndex.update`) is
              the SpellIndex-model seam `_apply_notch`.
            - COMPILING NEVER UNDOES A NOTCH (0.2.8334, C15 of GitHub #209; the
              owner's direction of 2026-12-13: the late bind's approach of #362).
              The entry records the before-state, runs the seam, then - when
              `validate` is True, the default - checks the incoming version
              (`_check_notched_version`: phases 1-4 every time, fresh, whatever it
              remembers, while it is active and so in the pool Phase 3 resolves
              against; the owner's direction of 2026-12-14). The check runs inside the
              held window, where the frozen creation gates keep every other meld of
              the sealed conduits waiting, so no meld compiles the version at the
              same time.
            - A version that passes, or is not checked, is journaled to the research
              record and None is returned; the commit's structural validator
              compiles nothing for a notch (0.2.8334).
            - `validate=False` (the owner's direction of 2026-12-14): no check runs;
              the fan-out and the journal run as for a pass. The version is active
              unchecked, its lineage gated by the seam, so its first meld checks it.
            - A version that fails stays active and broken: its Phase 1-4 result is
              kept, so its melds raise SpellbookValidationError; the borrowers
              follow it; the promotion is journaled; and the entry returns a
              SpellbookValidationError whose first line says so and names the
              version to notch back to (`_notch_broken_line`), chained from the
              check's own error. From 0.2.8262 to 0.2.8333 such a version was
              refused with nothing moved (2026-10-19;
              STORY-2026-10-17-failed_notch_keeps_switch_without_borrowers).
            - `after_switch` (design 2, TASK-2026-10-16-order_inflight_borrower_melds_against_notch_fanout):
              the owning conduit's borrower fan-out, run after the structural check inside the same guarded
              section. Any error in that section other than the check's verdict - the fan-out failing, or the
              check failing to run - aborts the window: `_revert_refused_notch` puts the before-state back and
              resets the version's Phase 1-4 artifacts, nothing is journaled, and the error is raised as it is.
            - A notch to the index's active version is a no-op: it checks and
              journals nothing and returns None.
            - `change_id` (0.2.8335): the NOTCH request id, which the owning
              Conduit passes from the session it started (the Book could not
              find the Conduit's session under its own identity). Required and
              checked first, before anything moves, so a bad id can never
              surface later as a recording failure.
            - Incidents (0.2.8335, patch incidents_and_change_records_2026_12_15,
              D2): once the notch stands - after the guarded section and the
              journal, still inside the held window, before the Conduit's commit -
              what its check found is recorded in the frame's IncidentManager,
              pinned to the Book that owns the lineage, with `change_id`
              (`_record_notch_incident`): `spell_broken` for a version that failed
              its check, naming the dependents the seam's marking reached that
              have an open reason in their own Book, each pinned to its own Book;
              `validation_required` for a version that passed, or that no check
              ran for (`validate=False`) - none for a version bound
              resolvable=False, which owes no full check. A recording failure
              becomes a note on the returned report, or an ERROR log line when
              there is none; it never changes what the notch returns. A no-op
              notch and an aborted window record nothing. A NOTCH commit that
              fails afterwards does not undo the switch, so the incident stays
              true.

        Args:
            spell_index: The SpellIndex whose selected spell is switched.
            spell: The already-bound spell to make selected.
            change_reason: Why the active member is repointed; threaded into the
                seam's invalidation.
            after_switch: The owning Conduit's borrower fan-out, or None when no
                borrower moves (a first selection, a no-op).
            validate: Whether to check the version (phases 1-4, fresh); True by
                default. False runs no check.
            change_id: The NOTCH request id (`session.request.request_id` of the
                Conduit's NOTCH session); a non-empty str. The incidents the notch
                opens carry it, and the notch's change record is joined to them
                by it.

        Returns:
            Optional[RuntimeError]: What the Conduit raises after the commit, or
                None. The SpellbookValidationError of a version that failed its
                check, carrying a note when its incident could not be recorded,
                and one when research refused the promotion as well. Otherwise
                the error that says that MutationResearch has no record of the
                notch (0.2.8367, GitHub #402). The notch stands either way.

        Raises:
            TypeError: If `change_id` is not a str; raised before anything moves.
            ValueError: If `change_id` is empty; raised before anything moves.
            RuntimeError: If the Spellbook is cleaned or the seam refuses `spell` -
                among its refusals, an address another spell holds (2026-10-25;
                raised before anything moves, so no reversal runs); or when the
                reversal of an aborted notch fails, a Melder bug whose message
                names both versions.
            Exception: An error the borrower fan-out raises, or one that keeps the
                check from running, as it is, after the reversal has run.

        Threading:
            Runs on the notch thread inside the held window. Takes the Book lock to
            read the before-state and adds no lock: the seam and the phase runner
            take the locks they take at a notch commit today. The incident
            recording runs with no Book lock held: the IncidentManager's lock is a
            leaf, and the RiskManager and registry reads take only their own.
        """
        self.check_cleaned()
        self._require_notch_change_id(change_id)
        # The owning Conduit admits the `notch` transaction (it owns the
        # change-control envelope and the conduit-link surface); this entry
        # performs the local selected-spell switch inside that held window. The
        # before-state is read first, while the seal keeps every other operation
        # off this Book, its conduits and the binding key.
        with self._lock:
            restored = self._spells.get(spell_index)
            before_selected = spell_index.selected_spell_id
            before_lookup = self._lookup_spells.get(spell._key)
            before_claim = self._aetheric_frame.get_lookup(spell._key)
        if restored is spell:
            # Already the active member: the seam's no-op, nothing to check or journal.
            return None
        # The lineage's registration before the switch: whether it is tracked, the
        # dependencies its active version registered, and that version's topology -
        # the check's Phase 3 overwrites both on the lineage.
        tracked_state = self._spell_system_states.get_by_index_id(spell_index.id)
        before_dependencies = tuple(tracked_state.direct_dependencies) if tracked_state is not None else ()
        before_topology = (
            self._spell_system_states.get_local_topology_by_id(restored.spell_id) if restored is not None else None
        )
        # The lineages the seam's marking reached, seeds excluded: the dependents a broken version's incident names.
        dependents_marked = self._apply_notch(spell_index=spell_index, spell=spell, change_reason=change_reason)
        # The promoted member's phases 1-4 run HERE, inside the held window, when
        # `validate` is True - every time, fresh (`_check_notched_version`; the
        # owner's direction of 2026-12-14). From 0.2.8262 to 0.2.8333 they ran only
        # for a member never compiled - the commit validator's test then (no Phase-4
        # result and no Phase-5 root blueprint) - which trusted a remembered result
        # that goes out of date in either direction. A no-op notch returns above and
        # checks nothing (a rerun once keyed on the transient Phase-4 results fired on
        # every notch, including no-op notches).
        # Running here, not at the transaction commit, keeps the check inside the
        # held window, where the frozen creation gates keep every other meld of the
        # sealed conduits waiting (corrected 2026-10-19: the check ran at the NOTCH
        # commit, after the switch). Since 0.2.8334 a failing check no longer undoes
        # the switch (C15 of GitHub #209): the version stays active and broken and
        # its report is returned; from 2026-10-19 to 0.2.8333 it was undone here.
        check_error: Optional[SpellbookValidationError] = None
        try:
            if validate:
                try:
                    self._check_notched_version(spell)
                except SpellbookValidationError as error:
                    # The version is broken and the notch stands. The report is built now, while the Phase-4
                    # result it renders from is still on the spell (a reversal after a failed fan-out resets
                    # it), and chained from the check's own error, as `raise ... from error` would chain it.
                    check_error = SpellbookValidationError(
                        error.broken_spells, preface=self._notch_broken_line(spell, restored),
                    )
                    check_error.__cause__ = error
            # Design 2: the borrower fan-out runs here, inside the held window and before the
            # promotion is journaled, so the borrowers follow the notch whatever its check found.
            if after_switch is not None:
                after_switch()
        except BaseException:
            # Any other error inside the window - the fan-out failing, the check failing to run, or an interrupt
            # (0.2.8357, GitHub #483) - aborts it: the switch is undone and the error is re-raised as it is.
            self._revert_refused_notch(
                spell_index=spell_index,
                refused=spell,
                restored=restored,
                before_selected=before_selected,
                before_lookup=before_lookup,
                before_claim=before_claim,
                before_dependencies=before_dependencies,
                before_topology=before_topology,
                tracked=tracked_state is not None,
            )
            raise
        # Research record: the notch stands - journal the promotion
        # (forward-only; None on a first selection; the root declares an
        # unknown incoming id before journaling), a broken version's too.
        # What research refuses comes back, for the Conduit to raise after the commit (0.2.8367, GitHub #402): raised
        # here, it made the Conduit move the borrowers back, while this Book stayed on the new version.
        unrecorded = self._record_research_promotion(
            restored.spell_id if restored is not None else None,
            spell,
        )
        # Incidents (0.2.8335): the notch stands - the switch kept, the borrowers moved - so what its check found is
        # recorded now, inside the held window and before the Conduit's commit. A failure to record it becomes a note
        # on `check_error`, or an ERROR log line when there is none.
        self._record_notch_incident(
            spell=spell,
            restored=restored,
            check_error=check_error,
            checked=validate,
            change_id=change_id,
            dependent_ids=dependents_marked,
        )
        if check_error is None:
            return unrecorded
        if unrecorded is not None:
            check_error.add_note(str(unrecorded))
        return check_error

    def _apply_notch(
            self,
            *,
            spell_index: SpellIndex,
            spell: Spell,
            change_reason: SpellStateChangeReason = SpellStateChangeReason.selected_different_spell,
    ) -> set[str]:
        """
        Internal SEAM -- notch the SpellIndex's ACTIVE member to `spell`.

        Runs inside the held `notch` transaction window (the owning spellbook,
        the acting conduit, the conduits linked to it and the binding key, all
        EXCLUSIVE; corrected 2026-10-16: this said spellbook INTENT). A
        SpellIndex holds a SET of member spell ids;
        `selected_spell_id` is the one currently active. Notch swaps which member
        is active using the active/inactive park machinery.

        Steps (owner side):
            0a. Check the incoming version first (`_refuse_unparked_incoming`):
               it must be the version parked in this Book under its spell_id,
               parked in `spell_index`, and not being disposed by a
               `cleanup_spell`; otherwise the notch is refused before anything
               moves (2026-11-08,
               TASK-2026-10-16-notch_seam_checks_incoming_before_parking).
               `Conduit.notch_spell` checks its target before the transaction
               and again inside the window, but `cleanup_spell` takes no
               transaction, so a disposal can land between that check and this
               seam's Book lock. Until then step 1 parked the outgoing version
               before step 2's check, which then left the index with no active
               version.
            0. Move the index's address claim, by compare-and-set
               (`AethericFrame.repoint_lookup`), from the outgoing version - or
               from no one, on an index with no active version - to `spell`.
               Every version of the index is bound at the index's address
               (`SpellIndex.check_admits`), so any other holder is another
               spell - another index's active version in this Book (a version
               split off with `remove_from_spell_index` while its source still
               serves the address) or another Book's spell - and the notch is
               refused before anything moves (`_refuse_taken_address`;
               2026-10-25, STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
               Until then step 4 set the claim after the promotion, whoever held it.
            1. Park the outgoing active spell off the four active owned maps via
               `_deactivate_owned_spell` (existence kept in `_spell_ids`), then
               tear down its creation context to bump the door epoch so the warm
               fast-door cannot serve the stale spell.
            2. Promote `spell` from `_inactive_spells` into the four active maps
               via `_reactivate_owned_spell` (precondition: `spell` is parked --
               staged by `bind_inactive` or a prior notch). If step 1 or 2 raises,
               the claim goes back to its holder before the error propagates.
            3. Repoint the index pointer + record the member (`SpellIndex.update`).
            4. (Gone: the claim moved in step 0.)
            5. Re-register the index so it is structurally gated + dirty; meld-time
               revalidation recompiles lazily on next resolve.
            6. Mark every SpellIndex downstream of this one for revalidation
               (`SpellSystemStates.mark_dependents_for_revalidation`; D2 of
               contract_recheck_on_notch_2026_10_16): its dependents by registry
               edge, in any Book, and the SpellContract consumers of its binding
               key, transitively. Mark only: each rechecks and rebuilds at its next
               meld; objects already built keep what they were built with.

        Borrowers are updated by the owning Conduit, not here: its after-switch hook,
        run by the entry inside the window after the incoming version's check (design
        2, 0.2.8275; corrected 2026-12-13: this said after the transaction window), has
        `Conduit._deactivate_borrowed_spell` park every linked peer's copy of the
        outgoing version, `Conduit._activate_borrowed_spell` make a parked copy of the
        incoming one active again and `ConduitWard._emit_index_notch` move index-link
        subscriptions to the incoming one; the borrower Book's contracted-map mutators
        mark its consumers (rule 2).

        The seam journals nothing to the research record: its entry
        (`_notch_spell`) journals the promotion once the notch stands, after the
        incoming version's structural check and the borrower fan-out. When the window
        aborts - the fan-out fails, or the check fails to run - the entry runs this
        seam back toward the outgoing version (`_revert_refused_notch`, change reason
        `mutation_rolled_back`), as a notch back does. A check that finds the version
        broken keeps the notch since 0.2.8334 (C15 of GitHub #209); from 2026-10-19 it
        ran this seam back too.

        Both of the promoted id's verdicts go back to gated (settled choice 13
        of patch incidents_and_change_records_2026_12_15): the spell-level mark
        makes meld's validation lane recompile the version, and the root-level
        mark is the full check the version still owes - its next direct meld,
        or the manual pending check, publishes that verdict again; until then
        the version's `validation_required` incident, which the entry opens,
        holds it (its `spell_broken` incident when the check failed).

        Args:
            spell_index: The SpellIndex whose active member is switched.
            spell: The already-staged (inactive) spell to make active.

        Returns:
            set[str]: The spell-index ids step 6's marking returned
                (`mark_dependents_for_revalidation`: a set the registry built for
                this call, seeds excluded) - the dependents the entry names when
                the version fails its check (0.2.8335). Empty for a notch to the
                index's active version, which marks nothing. Until 0.2.8335 this
                returned `spell`, which neither caller used.

        Raises:
            RuntimeError: If `spell` is not parked in this Book, is parked in
                another index or is being disposed (step 0a), or another spell
                holds the index's address (step 0) - nothing moved in either
                case; each message names the version still active and any
                remedy - or the outgoing spell is not the active owned one.
        """
        self.check_cleaned()
        new_id = spell.spell_id
        key = spell._key
        with self._lock:
            outgoing = self._spells.get(spell_index)
            if outgoing is spell:
                # Already the active member for this index; notch is idempotent and marks no dependent.
                return set()
            # Step 0a: the incoming version must be the one parked in this Book, parked in this index and not being
            # disposed, checked under the Book lock before the claim or anything else moves. A `cleanup_spell` of the
            # target can land between the conduit's in-window check and this lock (it takes no transaction); until
            # 2026-11-08 the outgoing version was parked first and the index was left with no active version
            # (TASK-2026-10-16-notch_seam_checks_incoming_before_parking).
            self._refuse_unparked_incoming(spell_index=spell_index, spell=spell, outgoing=outgoing)
            # Step 0: the index's address claim moves first, by compare-and-set, from the outgoing version or -
            # on an index with no active version - from no one. Any other holder is another spell at this
            # index's address, and the notch is refused before anything moves (2026-10-25,
            # STORY-2026-10-17-notch_moves_signature_by_incoming_key_only; until then the claim was set after
            # the promotion, whoever held it).
            previous_holder = self._aetheric_frame.get_lookup(key)
            holder = self._aetheric_frame.repoint_lookup(
                key,
                new_id,
                from_spell_id=outgoing.spell_id if outgoing is not None else None,
            )
            if holder is not None:
                self._refuse_taken_address(spell_index=spell_index, spell=spell, holder=holder)
            try:
                if outgoing is not None:
                    # Park the outgoing active spell (off the four active maps; keeps
                    # _spell_ids existence), then kill its fast-door so meld(old_id)
                    # cannot serve the stale spell.
                    self._deactivate_owned_spell(outgoing)
                    outgoing._cleanup_creation_context()
                # Promote the incoming spell from _inactive_spells into the active maps.
                self._reactivate_owned_spell(spell)
            except Exception:
                # Compensation, then re-raise: a park or promotion that still raises gives the claim back to the
                # spell that held it. Step 0a now refuses an unparked or foreign target before the claim moves
                # (TASK-2026-10-16-notch_seam_checks_incoming_before_parking, 2026-11-08), so this covers only an
                # unexpected error from the park or the promotion themselves.
                if previous_holder is None:
                    self._aetheric_frame.release_lookup_by_spell_id(new_id)
                else:
                    self._aetheric_frame.repoint_lookup(key, previous_holder, from_spell_id=new_id)
                raise
            # Index pointer: select the new id and record it as a member.
            spell_index.update(new_id)
            # Membership snapshot AFTER the repoint: the park/promote tails
            # above fire while the index still points at the OLD member, so
            # the one truthful selection snapshot for a notch lives here.
            if self._crystallizer.activated:
                self._crystallizer.emit(
                    self._crystallizer.create_spell_index_crystal(
                        spell_index, self._id
                    )
                )
        # Research record: the entry (`_notch_spell`) journals the promotion once
        # the notch stands - after the incoming version's structural check and the
        # borrower fan-out - so an aborted notch, and this seam run back to undo it,
        # journal nothing (2026-10-19; the promotion was journaled here until then).
        # Structural gate: re-register marks the index gated + dirty so meld-time
        # revalidation recompiles on next resolve (lazy).
        self._spell_system_states.register_index(
            spell_index=spell_index,
            owner_spellbook_id=self._id,
            resolvable=spell.resolvable,
            binding_key=spell._key,
        )
        # D2: everything downstream of the notched SpellIndex - its dependents by registry edge, in any Book, and the
        # SpellContract consumers of its binding key - revalidates at its next meld (mark only). What the marking
        # returns - the ids it marked, seeds excluded - goes back to the entry, which names them as the dependents of
        # a version that fails its check (0.2.8335).
        dependents_marked = self._spell_system_states.mark_dependents_for_revalidation((spell_index.id,))
        # Refresh the spellbook validation-required flag for the promoted member:
        # register_spell recomputes its structural/resolution validity and, for a
        # not-yet-validated member, flips `_spellbook_validation_required` True --
        # which is exactly what makes meld run the gated revalidation (the compile)
        # instead of trying to build a CreationContext for an uncompiled spell.
        if self._conjured and self._conduit is not None:
            self._register_spell_with_risk_manager(
                self._get_required_conduit_surface()._id,
                spell,
            )
        # Nexus visibility: the active member changed, so remove the parked
        # outgoing member's now-stale record and publish the newly-active one
        # (a plain publish when there is no outgoing member). Not phase-6-gated:
        # the active-member swap must be reflected regardless of any recompile.
        if self._conjured and self._conduit is not None:
            if outgoing is not None:
                self._replace_spell_record_in_nexus(outgoing.spell_id, spell)
            else:
                self._publish_spell_record_to_nexus(spell)
        # Mark the promoted spell's SpellIndex structurally changed (the walk above marked its
        # dependents) and clear the spell's stale CreationContext. invalidate_spell also sets
        # resolution_required=True as a side effect; bind-parity routing below sets
        # it back to False so meld's validation-required lane (the one that runs
        # the full 5-7/8-11 target pass) owns the recompile, exactly as it does for
        # a freshly bound spell. (Before 0.2.8215 resolution_required=True would
        # have routed the deferred 8-11 lane, which could not compile a member
        # with no phase-5 blueprint; that lane now runs the full target pass for
        # such a spell, but the verdict-driven validation lane stays the owner of
        # this recompile.)
        spell.invalidate_spell(change_reason=change_reason)
        spell.resolution_required = False
        # Phases 1-4 for the promoted member run in the entry (`_notch_spell`),
        # after this seam returns and still inside the held window: for every notch
        # with `validate` True, fresh, since 0.2.8334 (until then only for a member
        # never compiled). When they find it broken, the version stays active and
        # broken (C15 of GitHub #209; from 2026-10-19 to 0.2.8333 the entry ran this
        # seam back toward the outgoing version). The strategy still stages this
        # binding key, but the structural commit validator compiles nothing for a
        # notch since 0.2.8334 (until then it met the member and skipped it, its
        # Phase-4 result present). No structural run here -- the seam owns the swap,
        # the entry owns the check (corrected 2026-10-19: the check ran at the
        # NOTCH commit, after the switch, and nothing undid it).
        #
        # Bind gets its meld revalidation for free: a freshly bound id was never
        # validated in this conduit (UNKNOWN verdict). A notched member can carry a
        # stale conjure-era `valid` verdict here, so both of the promoted id's
        # verdicts go back to gated. The spell-level mark is the explicit flag that
        # makes meld's validation lane recompile it. The second, root-level mark is
        # the full check the new version still owes: only the version's own full
        # check - its next direct meld, or the manual pending check - publishes its
        # root-level verdict again, and until then the version's
        # `validation_required` incident, opened by the entry (`_notch_spell`),
        # holds it (its `spell_broken` incident when the check failed).
        # `validate_resolution()` does not publish it for a version that is not a
        # structural root (both marks kept by the owner, 2026-12-15).
        if self._conjured and self._conduit is not None:
            resolution_state = self._spell_system_states.get_or_create_conduit_resolution_state(
                self._get_required_conduit_surface()._id,
            )
            resolution_state.set_spell_validity(
                new_id,
                SpellValidity.gated,
                change_reason=change_reason,
            )
            resolution_state.set_root_validity(
                new_id,
                SpellValidity.gated,
                change_reason=change_reason,
            )
        # The index now points at the incoming version: announced with the Book lock free (GitHub #531).
        self._mark_for_change(arrived=[spell], departed=[] if outgoing is None else [outgoing])
        return dependents_marked

    def _refuse_unparked_incoming(self, *, spell_index: SpellIndex, spell: Spell, outgoing: Optional[Spell]) -> None:
        """
        Internal

        Refuse a notch whose incoming version is not parked in this Book's `spell_index`, before anything moves.

        Purpose:
            `_apply_notch`'s step 0a (2026-11-08, TASK-2026-10-16-notch_seam_checks_incoming_before_parking).
            `Conduit.notch_spell` checks its target before the notch transaction and again inside the held
            window (`Conduit._owned_notch_target`), but `cleanup_spell` takes no transaction, so a disposal of
            the target can land between that check and the seam's Book lock, and an internal caller can hand the
            seam an unchecked target. Until this check the seam parked the outgoing version first and
            `_reactivate_owned_spell`'s check then failed, leaving the index with no active version until a notch
            back; a version parked in another index of this Book passed that check and was promoted under this
            index.

        Contract:
            - Called by `_apply_notch` under the Book lock, after its no-op return and before the claim moves.
            - Returns when `spell` is the version `_inactive_spells` holds under its spell_id, its index is
              `spell_index`, and no `cleanup_spell` is disposing it; otherwise logs at ERROR and raises, having
              changed nothing.
            - A disposing version is refused although it is still parked: `_dispose_spell` marks it in
              `_disposing_spell_ids` in its Book-locked decision, then releases it from the contracts with no Book
              lock held, and only then removes it from the Book and the index. Promoted in that window, it would
              be removed and cleaned while the index selected it.
            - Reads the version's index through `Spell._spell_index_unless_cleaned`, so a cleaned version reads
              None instead of raising AttributeError. A disposed parked version has already left
              `_inactive_spells` (`_dispose_spell` pops it under the Book lock before it cleans the Spell), and a
              cleaned Spell keeps its spell_id, so the message can always name it.

        Args:
            spell_index (SpellIndex): The index being notched.
            spell (Spell): The version the notch would make active.
            outgoing (Optional[Spell]): The index's active version, named in the message; None when the index
                has none.

        Returns:
            None when the version may be promoted.

        Raises:
            RuntimeError: "notch_spell refused: spell_id '<id>' is not a version parked in this Spellbook - it was
                disposed, is active, or was never staged here - so the notch did not happen and nothing moved;
                ...", "notch_spell refused: '<name>' (spell_id <id>) is being disposed by cleanup_spell, ..." or
                "notch_spell refused: '<name>' (spell_id <id>) is parked in SpellIndex <other>, not in SpellIndex
                <index>, ...", each naming the version still active (or that the index still has none) and, where
                one exists, the remedy.

        Threading:
            Runs under the Book lock and takes the version's own lock inside it (Book -> spell, the order Book
            teardown takes); holds no other lock and calls no user code.
        """
        spell_id = spell.spell_id
        parked = self._inactive_spells.get(spell_id) is spell
        parked_in = spell._spell_index_unless_cleaned() if parked else None
        # A version `_dispose_spell` has decided to dispose is still parked while its contracts are released with no
        # Book lock held; promoting it then would leave the index selecting a version the disposal removes next.
        disposing = spell_id in self._disposing_spell_ids
        if parked and parked_in is spell_index and not disposing:
            return
        if outgoing is None:
            still = "the index still has no active version"
        else:
            still = f"'{outgoing.spell_name}' (spell_id {outgoing.spell_id}) is still the active version of the index"
        if parked_in is None:
            message = (
                f"notch_spell refused: spell_id '{spell_id}' is not a version parked in this Spellbook - it was "
                f"disposed, is active, or was never staged here - so the notch did not happen and nothing moved; "
                f"{still}. Stage the version on this index with bind_inactive, which returns the spell_id to pass, "
                "and notch again."
            )
        elif disposing:
            message = (
                f"notch_spell refused: '{spell.spell_name}' (spell_id {spell_id}) is being disposed by cleanup_spell, "
                f"so the notch did not happen and nothing moved; {still}."
            )
        else:
            message = (
                f"notch_spell refused: '{spell.spell_name}' (spell_id {spell_id}) is parked in SpellIndex "
                f"{parked_in.id}, not in SpellIndex {spell_index.id}, so the notch did not happen and nothing moved; "
                f"{still}. Notch it through its own index, or move it into this one with add_to_spell_index first."
            )
        self._logger.error(message, "_apply_notch")
        raise RuntimeError(message)

    def _refuse_taken_address(self, *, spell_index: SpellIndex, spell: Spell, holder: str) -> None:
        """
        Internal

        Refuse a notch whose index's address another spell holds.

        Purpose:
            `_apply_notch`'s step 0 found the address claim held by a spell
            other than the index's outgoing version. Every version of an index
            is bound at the index's address (`SpellIndex.check_admits`), so the
            holder is another spell: another index's active version in this
            Book - a version split off with `remove_from_spell_index` while its
            source index still serves the address - or a spell of another Book
            of this frame. There is one active spell per address per frame, so
            the notch is refused (2026-10-25,
            STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).

        Contract:
            - Called by `_apply_notch` under the Book lock, before anything has
              moved; reads `_spells_by_id` to tell the two holders apart, logs
              and raises. Changes nothing.
            - The message names the index, its binding (the incoming version's,
              which is the index's), the holder's spell_id and the remedy.

        Args:
            spell_index (SpellIndex): The index being notched.
            spell (Spell): The version the notch would make active.
            holder (str): The spell_id holding the index's address.

        Returns:
            None. Always raises.

        Raises:
            RuntimeError: "notch_spell refused: the address of SpellIndex <id>
                - <its binding> - is held by spell_id '<holder>' ..." - for this
                Book's other index: move the version back into that index with
                add_to_spell_index and notch there, or dispose that index's
                versions first; for another Book's spell: notch once it is
                disposed, or bind the class as a new spell at another address.
        """
        binding = SpellIndex._describe_binding(
            spellframe=spell.spellframe, spell_name=spell.spell_name, binding_name=spell.binding_name,
        )
        held_here = self._spells_by_id.get(holder)
        if held_here is not None:
            whose = (
                f" ('{held_here.spell_name}'), the active version of another index of this Spellbook, so the notch "
                "did not happen and nothing moved. A version split off with remove_from_spell_index goes active "
                "only once its address is free: move it back into that index with add_to_spell_index and notch "
                "there, or dispose that index's versions with cleanup_spell first."
            )
        else:
            whose = (
                ", an active spell of another Spellbook of this frame, so the notch did not happen and nothing "
                "moved. There is one active spell per address per frame: notch once that spell is disposed, or "
                "bind this class as a new spell at another address."
            )
        message = (
            f"notch_spell refused: the address of SpellIndex {spell_index.id} - {binding} - is held by spell_id "
            f"'{holder}'{whose}"
        )
        self._logger.error(message, "_apply_notch")
        raise RuntimeError(message)

    def _check_notched_version(self, spell: Spell) -> None:
        """
        Internal

        Run phases 1-4 for a version a notch just made active - every time, fresh.

        Contract:
            - Runs for a conjured Book whenever the notch entry asks (`_notch_spell`
              with `validate` True, the default; the owner's direction of 2026-12-14).
              It no longer skips a version with a Phase-4 result or a Phase-5 root
              blueprint: a remembered result goes out of date in either direction - a
              cause removed, or a provider bound, between two notches - so it is never
              trusted. A re-run recomputes the phases, as the meld gate's structural
              re-run does; Phase 5 and later artifacts are kept. From 0.2.8262 to
              0.2.8333 it ran only for a version with no Phase-4 result and no Phase-5
              root blueprint, the commit structural validator's test then.
            - Runs while `spell` is active, so it is in the pool Phase 3 resolves
              against (parked, it is not, and a self-dependency could not resolve
              to itself).
            - A version that passes keeps its Phase 1-4 results, and so does one that
              fails: since 0.2.8334 (C15 of GitHub #209) the entry keeps the notch, so
              the version stays active and broken.

        Args:
            spell (Spell): The version the seam just promoted.

        Returns:
            None.

        Raises:
            SpellbookValidationError: When the version validates as broken.
            Exception: Any phase execution failure, as the phase runner raises it.

        Threading:
            Called by `_notch_spell` on the notch thread inside the held window,
            without the Book lock, as the late bind's compile calls the phase runner.
        """
        if not self._conjured:
            return
        self._run_post_conjure_structural_phases([spell])

    @staticmethod
    def _notch_broken_line(broken: Spell, restored: Optional[Spell]) -> str:
        """
        Internal

        The first line of the SpellbookValidationError a notch reports when the version it made active fails its
        structural check.

        Contract:
            - One line: the notch happened, the version stays active and broken, and the way back - the version it
              replaced, by name and spell_id, to notch back to, or that the index had no active version before it.
            - Replaces the refusal line of 0.2.8262-0.2.8333 (`_notch_refusal_line`: "... so the notch did not
              happen; ...", naming the version still active): since C15 of GitHub #209 (0.2.8334) a failed check
              undoes nothing.

        Args:
            broken (Spell): The version the notch made active, checked broken.
            restored (Optional[Spell]): The version active before the notch, or None for an index with no active
                version (one `remove_from_spell_index` minted).

        Returns:
            str: The line, without a line break.
        """
        line = (
            f"notch_spell: '{broken.spell_name}' (spell_id {broken.spell_id}) is now the active version of the index "
            "but failed its structural check, so it stays active and broken; "
        )
        if restored is None:
            return line + "the index had no active version before it."
        return line + (
            f"notch back to '{restored.spell_name}' (spell_id {restored.spell_id}) to restore the version it "
            "replaced."
        )

    @staticmethod
    def _notch_broken_summary(broken: Spell, restored: Optional[Spell]) -> str:
        """
        Internal

        The summary of the `spell_broken` incident a notch opens when the version it made active fails its check.

        Contract:
            - The notch's broken line (`_notch_broken_line`: the version stays active and broken, and the version to
              notch back to), then the way out when a fix does not touch the version: `validate_resolution()`
              (settled choice 11 of patch incidents_and_change_records_2026_12_15; a re-check on disposal is a #209
              follow-up).

        Args:
            broken (Spell): The version the notch made active, checked broken.
            restored (Optional[Spell]): The version active before the notch, or None for an index with no active
                version.

        Returns:
            str: The summary.
        """
        return Spellbook._notch_broken_line(broken, restored) + (
            " Run validate_resolution() when a fix does not touch it, such as disposing one of two competing "
            "providers."
        )

    @staticmethod
    def _notch_pending_summary(spell: Spell, *, checked: bool) -> str:
        """
        Internal

        The summary of the `validation_required` incident a notch opens for a version it made active that was not
        found broken.

        Contract:
            - Names the version by name and spell_id as the index's active version; says it passed its structural
              check (Phases 1-4), or, when `checked` is False (`notch_spell(validate=False)`), that no structural
              check ran; and that it still owes its full check, which its next direct meld or a Nexus capability or
              codegen room's `devops_validate_pending` runs.

        Args:
            spell (Spell): The version the notch made active.
            checked (bool): Whether the notch checked the version.

        Returns:
            str: The summary.
        """
        check = (
            "passed its structural check (Phases 1-4)"
            if checked
            else "was not checked: no structural check ran (notch_spell(validate=False))"
        )
        return (
            f"'{spell.spell_name}' (spell_id {spell.spell_id}) is the index's active version and {check}; it still "
            "owes its full check, which its next direct meld or devops_validate_pending in a Nexus capability or "
            "codegen room runs."
        )

    @staticmethod
    def _require_notch_change_id(change_id: object) -> None:
        """
        Internal

        Refuse a notch change id that is not a non-empty str, before the notch moves anything.

        Contract:
            - `_notch_spell` calls it first: a bad id raises before the switch, so it can never surface later as a
              failure to record the notch's incident.
            - Takes `object`: the entry's annotation states the contract, this enforces it.

        Args:
            change_id (object): The id `_notch_spell` was given.

        Returns:
            None.

        Raises:
            TypeError: If `change_id` is not a str.
            ValueError: If `change_id` is empty.
        """
        if not isinstance(change_id, str):
            raise TypeError(
                "Spellbook._notch_spell(change_id=...) takes the NOTCH request id, a str; got "
                f"{type(change_id).__name__}. Conduit.notch_spell passes its NOTCH session's request id."
            )
        if not change_id:
            raise ValueError(
                "Spellbook._notch_spell(change_id=...) takes the NOTCH request id, a non-empty str; got "
                f"{change_id!r}. Conduit.notch_spell passes its NOTCH session's request id."
            )

    def _record_notch_incident(
            self,
            *,
            spell: Spell,
            restored: Optional[Spell],
            check_error: Optional[SpellbookValidationError],
            checked: bool,
            change_id: str,
            dependent_ids: Iterable[str],
    ) -> None:
        """
        Internal

        Record what a standing notch's check found: the notch's incident producer (D2 of patch
        incidents_and_change_records_2026_12_15).

        Contract:
            - `check_error` set (the version failed its check): `spell_broken` for the version's lineage, with
              `change_id` and the dependents the seam's marking reached (`_record_broken_spell_incident`).
            - Otherwise - it passed, or no check ran (`checked` False) - `validation_required` for the version
              (`_record_validation_required_incident`), unless the version is bound resolvable=False: it owes no full
              check, and nothing opens.
            - Documented best-effort (architecture_patch.md invariant 9): any failure of the recording - reaching a
              manager, a registry or RiskManager read, the root cause, the open, the post-open check - is caught here
              and reported by `_report_incident_failure`: a note on `check_error`, which the Conduit raises after its
              commit, or an ERROR log line through the Book's logger when there is no report. It never replaces or
              changes what the notch returns.

        Args:
            spell (Spell): The version the notch made active.
            restored (Optional[Spell]): The version active before the notch, or None.
            check_error (Optional[SpellbookValidationError]): The report of the version's failed check, or None.
            checked (bool): Whether the notch checked the version (`validate`).
            change_id (str): The NOTCH request id.
            dependent_ids (Iterable[str]): The spell-index ids the seam's marking returned.

        Returns:
            None.

        Threading:
            Runs on the notch thread inside the held window, holding no Book lock.
        """
        try:
            if check_error is not None:
                self._record_broken_spell_incident(
                    spell,
                    summary=self._notch_broken_summary(spell, restored),
                    change_id=change_id,
                    dependent_ids=dependent_ids,
                )
            elif spell.resolvable:
                self._record_validation_required_incident(
                    spell,
                    summary=self._notch_pending_summary(spell, checked=checked),
                    change_id=change_id,
                )
        except Exception as failure:
            # Documented best-effort recording (invariant 9): the notch stands and returns what it returns.
            self._report_incident_failure(spell, failure, check_error, "_notch_spell")

    def _revert_refused_notch(
            self,
            *,
            spell_index: SpellIndex,
            refused: Spell,
            restored: Optional[Spell],
            before_selected: Optional[str],
            before_lookup: Optional[SpellIndex],
            before_claim: Optional[str],
            before_dependencies: tuple[str, ...],
            before_topology: Optional[SpellLocalTopology],
            tracked: bool,
    ) -> None:
        """
        Internal

        Undo a notch whose window aborted, inside the held window: its borrower fan-out failed, or its incoming
        version's check failed to run. Since 0.2.8334 (C15 of GitHub #209) a check that finds the version broken no
        longer brings a notch here - the notch stands; from 2026-10-19 to 0.2.8333 it did.

        Contract:
            - With an outgoing version (`restored`): the seam runs back toward it
              (`_apply_notch`, change reason `mutation_rolled_back`), as a notch
              back does - `restored` active, selected, claimed and routed by its
              key, registered with SpellSystemStates and the RiskManager, published
              to Nexus; `refused` parked with its creation context cleaned. The
              lineage's dependencies and the topology-derived indexes are then put
              back (`update_dependencies` with `before_dependencies`,
              `register_local_topology` with `before_topology`): the check's Phase 3
              registered `refused`'s on the lineage, and another Book's resolution
              would otherwise read `restored` as depending on them (a self-dependent
              `refused` made `restored` depend on `refused` itself). Every
              version of an index shares its key (2026-10-25,
              STORY-2026-10-17-notch_moves_signature_by_incoming_key_only), so the
              seam run back moves the frame claim and the Book lookup back to
              `restored` by itself; the branch that set a `refused` keyed
              elsewhere back to its before-values (`_restore_binding_key`) is
              gone with the case.
            - With none (an index `remove_from_spell_index` minted):
              `_revert_refused_activation` parks `refused` again and puts the
              selection, the lineage registration, the RiskManager entry and the
              Nexus record back; then the key is set back.
            - Then `refused`'s Phase 1-4 artifacts are reset, so a retry checks it
              again instead of reading a verdict computed while it was active.
            - Not restored, by design: `restored`'s creation context (the switch
              cleaned it) and its per-conduit verdicts (gated, as after any notch),
              the marks the switch left on dependents (mark only), the Crystallizer's
              twins, which take the switch and then this reversal, and `refused`'s
              own topology under its spell_id (nothing reads it while it is parked;
              its next check replaces it).

        Args:
            spell_index (SpellIndex): The notched index.
            refused (Spell): The version the aborted notch made active, active now.
            restored (Optional[Spell]): The version active before the notch, or None.
            before_selected (Optional[str]): The index's selected spell_id before the notch.
            before_lookup (Optional[SpellIndex]): The Book's address lookup for `refused`'s key before the notch.
            before_claim (Optional[str]): The spell_id holding the frame claim for `refused`'s key before the notch.
            before_dependencies (tuple[str, ...]): The lineage's direct dependencies before the notch.
            before_topology (Optional[SpellLocalTopology]): `restored`'s registered topology, or None.
            tracked (bool): Whether SpellSystemStates tracked the index before the notch.

        Returns:
            None.

        Raises:
            RuntimeError: When any step fails - a Melder bug; the message names both
                versions and the error is chained from the failing step's.

        Threading:
            Called by `_notch_spell` inside the held window. The seam and the helpers
            take the locks a notch takes: the Book lock with the frame lookup's leaf
            lock inside it, then the registry and the RiskManager outside the Book lock.
        """
        try:
            if restored is not None:
                self._apply_notch(
                    spell_index=spell_index,
                    spell=restored,
                    change_reason=SpellStateChangeReason.mutation_rolled_back,
                )
                self._spell_system_states.update_dependencies(spell_index, before_dependencies)
                if before_topology is not None:
                    self._spell_system_states.register_local_topology(spell_index, before_topology)
            else:
                self._revert_refused_activation(
                    spell_index=spell_index, refused=refused, before_selected=before_selected, tracked=tracked,
                )
                self._restore_binding_key(refused._key, before_lookup, before_claim)
            refused._compiler_artifact.reset_phase_artifacts()
        except Exception as error:
            active = (
                f"'{restored.spell_name}' (spell_id {restored.spell_id})" if restored is not None
                else "no active version"
            )
            self._logger.error(
                f"Reversal of the refused notch to spell_id={refused.spell_id} failed: {error}",
                "_revert_refused_notch",
                exc_info=True,
            )
            raise RuntimeError(
                f"notch_spell refused '{refused.spell_name}' (spell_id {refused.spell_id}) but could not put the "
                f"index back to {active}: {error}. The index may be left switched to the refused version. This is "
                "a Melder bug; please report it with this message."
            ) from error

    def _revert_refused_activation(
            self,
            *,
            spell_index: SpellIndex,
            refused: Spell,
            before_selected: Optional[str],
            tracked: bool,
    ) -> None:
        """
        Internal

        Undo an aborted notch on an index that had no active version (one `remove_from_spell_index` minted).

        Contract:
            - Parks `refused` again (`_deactivate_owned_spell`) and cleans its
              creation context, sets the selection back to `before_selected` when
              it moved, and emits the index crystal while the Crystallizer
              records - all under the Book lock, as the seam does.
            - SpellSystemStates forgets the index when it did not track it before
              the notch (`unregister_index`), else re-registers it to follow the
              selection; the RiskManager entry the seam added for an untracked
              index is removed, and the Nexus record the seam published is removed.
            - Leaves the binding key to the caller (`_restore_binding_key`).

        Args:
            spell_index (SpellIndex): The notched index.
            refused (Spell): The version the aborted notch made active, active now.
            before_selected (Optional[str]): The index's selected spell_id before the notch.
            tracked (bool): Whether SpellSystemStates tracked the index before the notch.

        Returns:
            None.

        Raises:
            RuntimeError: As the steps raise them (the caller reports a Melder bug).

        Threading:
            The Book lock for the park and the selection (the seam's order); the
            registry, the RiskManager and Nexus outside it.
        """
        with self._lock:
            self._deactivate_owned_spell(refused)
            refused._cleanup_creation_context()
            if before_selected is not None and spell_index.selected_spell_id != before_selected:
                spell_index.update(before_selected)
            if self._crystallizer.activated:
                self._crystallizer.emit(
                    self._crystallizer.create_spell_index_crystal(spell_index, self._id)
                )
        if tracked:
            self._spell_system_states.register_index(spell_index=spell_index, owner_spellbook_id=self._id)
        else:
            self._spell_system_states.unregister_index(spell_index)
        if self._conjured and self._conduit is not None:
            if not tracked:
                self._unregister_spell_with_risk_manager(self._get_required_conduit_surface()._id, refused)
            self._remove_spell_record_from_nexus(refused.spell_id)
        self._mark_for_change(departed=[refused])

    def _restore_binding_key(
            self,
            key: tuple[str, str],
            lookup: Optional[SpellIndex],
            claim: Optional[str],
    ) -> None:
        """
        Internal

        Set one binding key's Book address lookup and frame claim back to the values a refused notch recorded.

        Contract:
            - The Book lookup is set to `lookup`, or removed when it was None.
            - The frame claim is re-pointed to `claim` (`update_lookup`, which sets
              unconditionally), or released when it was None.

        Args:
            key (tuple[str, str]): The `(frame_key, binding_key)` to restore.
            lookup (Optional[SpellIndex]): The index the Book routed the key to, or None.
            claim (Optional[str]): The spell_id that held the frame claim, or None.

        Returns:
            None.

        Threading:
            Under the Book lock, taking the frame lookup's leaf lock inside it as
            the seam does.
        """
        with self._lock:
            if lookup is None:
                self._lookup_spells.pop(key, None)
            else:
                self._lookup_spells[key] = lookup
            if claim is None:
                self._aetheric_frame.release_lookup(key)
            else:
                self._aetheric_frame.update_lookup(key, claim)

    def _add_to_spell_index(self, *, spell: Spell, target_index: SpellIndex) -> Spell:
        """
        Internal -- called by the owning Conduit (Conduit.add_to_spell_index is the public surface).

        Move an owned spell onto `target_index`, admitted as an `add_to_index`
        change-control transaction through the mediator.

        Contract:
            - Only a spell owned by THIS Spellbook may be added (enforced in the
              seam via `spell._spellbook is self`).
            - The `target_index` must be an index this Spellbook owns (enforced via
              `target_index.selected_spell_id in self._spell_ids`); you cannot add
              onto a foreign index.
            - The spell must be inactive; notch away from an active spell first.
            - The spell must be bound the way `target_index`'s versions are
              (`SpellIndex.check_admits`, 2026-10-25): a version of another
              binding is refused before anything moves.
            - The spell leaves its current index and joins `target_index` as an
              inactive member. If its old index empties, that index is destroyed.

        Args:
            spell: The owned, inactive spell to move.
            target_index: The index to move it onto.

        Returns:
            Spell: The moved `spell`.

        Raises:
            RuntimeError: If the Spellbook is cleaned, the spell is not owned
                here, or the spell is active.
            ValueError: If the spell is bound another way than `target_index`'s
                versions.
        """
        self.check_cleaned()
        # The owning Conduit admits the `add_to_index` transaction; this seam
        # performs the move-onto-target inside that held window.
        return self._apply_add_to_index(spell=spell, target_index=target_index)

    def _apply_add_to_index(self, *, spell: Spell, target_index: SpellIndex) -> Spell:
        """
        Internal SEAM -- move an owned inactive spell onto `target_index`.

        Runs inside the held `add_to_index` transaction window (the mediator
        seals the source and target surfaces EXCLUSIVE, so this choreography is
        race-safe). The move is membership-only: the spell stays owned and
        inactive, so its id-keyed state (`_inactive_spells`, `_spell_ids`, id
        pools, Nexus record, fast-door, Creations) travels with it untouched.

        Steps:
            1. Enforce ownership: `spell._spellbook is self`, and `target_index` is
               owned here -- its selected spell id is in `self._spell_ids`
               (`target_index.selected_spell_id in self._spell_ids`, O(1)). You can
               only add onto an index you own.
            2. Enforce the spell is inactive (active members must be notched away
               first; moving an active member would orphan its active maps).
            3. Enforce the binding: `target_index.check_admits(spell)` - every
               version of an index is bound the way its first version was
               (2026-10-25, STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
               On `bind_inactive`'s fold it passes: that verb checked it first.
            4. Remove the spell id from its source index member set, add it to the
               target index, and repoint `spell.spell_index`.
            5. Re-point the moved version's creation gate to the target index's
               (`Spell._repoint_creation_gate`), so its meld doors admit on the
               gate of the index it now belongs to and no live version holds the
               source's gate when the source ends. Until 0.2.8318 the version
               kept the gate of the index its owner stamp found - for a
               post-conjure `bind_inactive`, the index this fold destroys
               (spell_cleanup_route_2026_11_30; C3 of #209).
            6. If the source index is now empty, destroy it
               (`_destroy_spell_index`, which also unregisters and cleans its
               gate).

        Args:
            spell: The owned, inactive spell to move.
            target_index: The index to move it onto.

        Returns:
            Spell: The moved `spell`.

        Raises:
            RuntimeError: If `spell` is not owned by this Spellbook, is active, or
                `target_index` is not an index this Spellbook owns.
            ValueError: If `spell` is bound another way than `target_index`'s
                versions; nothing moves.
        """
        self.check_cleaned()
        if spell._spellbook is not self:
            self._logger.error(
                f"add_to_spell_index: spell {spell.spell_id} is not owned by this spellbook.",
                "_apply_add_to_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"add_to_spell_index: spell {spell.spell_id} is not owned by this spellbook."
            )
        spell_id = spell.spell_id
        if spell_id not in self._inactive_spells:
            self._logger.error(
                f"add_to_spell_index: spell {spell_id} is active; notch away before moving it.",
                "_apply_add_to_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"add_to_spell_index: spell {spell_id} is active in its index; "
                f"notch away from it before moving it."
            )
        source_index = spell.spell_index
        if source_index is target_index:
            return spell
        if target_index.selected_spell_id not in self._spell_ids:
            self._logger.error(
                f"add_to_spell_index: target index {target_index.id} is not owned by this spellbook.",
                "_apply_add_to_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"add_to_spell_index: target index {target_index.id} is not owned by this "
                f"spellbook; you can only add onto an index you own."
            )
        # Every version of an index is bound the way its first version was (2026-10-25,
        # STORY-2026-10-17-notch_moves_signature_by_incoming_key_only): another binding is refused before anything
        # moves.
        target_index.check_admits(spell, verb="add_to_spell_index")
        binding_key = spell._key
        owner_conduit_id = spell._owner_conduit_id
        with self._lock:
            source_index.remove_member(spell_id)
            target_index.add_member(spell_id)
            target_index.remember_classes_of(spell.spell, spell.implemented_protocols)
            spell.spell_index = target_index
            source_emptied = source_index.is_empty()
        # The gate follows the index (spell_cleanup_route_2026_11_30): re-pointed after the Book-locked move and
        # before an emptied source ends, so the source's gate is held by no live version when its destroy cleans it.
        spell._repoint_creation_gate()
        if source_emptied:
            self._destroy_spell_index(
                source_index,
                spell_id=spell_id,
                binding_key=binding_key,
                owner_conduit_id=owner_conduit_id,
            )
        if self._crystallizer.activated:
            # Membership moved between indexes: re-emit the target snapshot
            # always, and the source when it survived (the emptied case is
            # evicted by the destroy seam above).
            self._crystallizer.emit(
                self._crystallizer.create_spell_index_crystal(
                    target_index, self._id
                )
            )
            if not source_emptied:
                self._crystallizer.emit(
                    self._crystallizer.create_spell_index_crystal(
                        source_index, self._id
                    )
                )
        return spell

    def _destroy_spell_index(
            self,
            spell_index: SpellIndex,
            *,
            spell_id: str,
            binding_key: tuple[str, str],
            owner_conduit_id: Optional[str],
            wait_until: Optional[float] = None,
    ) -> None:
        """
        Internal -- idempotently end a LOCAL SpellIndex: the one routine every
        lineage end runs.

        Tears down every system that can hold a reference to the index. Each step
        is a no-op when the index was never registered there (an inactive-only
        index touches almost none of these), so the routine is safe regardless of
        the index's history.

        NOTE: contracted/borrower fan-out for a SHARED index is intentionally NOT
        handled here -- this covers the local (un-shared) case only. The route's
        door, `Conduit.cleanup_spell`, tells index-link borrowers of the index a
        disposal ends.

        Contract:
            - Every caller hands it an index whose lineage ends: the index of an
              ACTIVE last version being retired (`_cleanup_and_remove_spell`,
              which retires the version after this returns - since 0.2.8318), or
              an index a PARKED member just left empty - the index Bind mints for
              a `bind_inactive` (folded off by `_apply_add_to_index`), a source
              index an index move emptied, or the index a lone parked version is
              disposed out of (`_dispose_spell`)
              (spell_cleanup_route_2026_11_30).
            - It touches no other spell's binding signature: the Book route for
              `binding_key` goes only when it routes the key to THIS index, and the
              frame claim is released only when the departing member `spell_id`
              holds it. A parked member shares its key with the active version it
              was staged beside - or with an active spell of another Book of the
              frame - so releasing by key took that version's claim and route while
              it still served (staged_signature_claims_2026_10_19, 0.2.8263;
              STORY-2026-10-17-staged_version_releases_active_signature).
            - The frame removal is the single-index verb, so the frame keeps its
              link to this Book's spell ids however many indexes remain; only the
              root's teardown drops it (C1 of #209).
            - The index's creation gate is unregistered from the frame's
              controller and cleaned (C2 of #209). No live version holds it: the
              index moves re-point a moved version to its new index's gate before
              they end the source (`Spell._repoint_creation_gate`), a parked
              version is never admitted at a meld door, and a meld racing the
              retirement of its own version is lifecycle misuse, loud by the
              gate's contract.

        Steps:
            1. Spellbook: drop the active-map entry and its index-id entry
               (`_spell_indexes_by_id`), and the binding-key route only when it
               routes the key to this index.
            2. Frame: release the claim the departing member holds (by spell_id; a
               no-op when it holds none, as a parked version claims no signature)
               + unregister the index from the spell registry.
            3. SpellSystemStates: `unregister_index` (states, closure, risk).
            4. For an index whose version was active, with `wait_until` given: the
               wait for the checks that were running by now
               (`_wait_for_running_checks`). One of them can hold the index, its
               spell and its creation gate, from the copy it made, so this comes
               before the gate goes (GitHub #503). An index that only ever held
               parked versions is in no such copy, so an index move and
               `bind_inactive` don't wait (0.2.8351, GitHub #391).
            5. The creation gate: when the Book is conjured, unregister and clean
               the gate registered under the index's id (`_release_unwound_gate`;
               a no-op when none is, as in an automatic world).
            6. The index crystal, when the Crystallizer is activated.
            7. The index object: `cleanup()`.

        Args:
            spell_index: The index to end.
            spell_id: The departing member's spell_id - the last member the index
                held, moved out or being disposed.
            binding_key: The `(frame_key, bind_key)` key of the departing member.
            owner_conduit_id: The owning conduit id, or None when unconjured.
            wait_until: The moment until which to wait for running checks before
                the index is cleaned, or None when no check can hold it.

        Threading:
            The route check and pops run under the Book lock; the claim release is
            the frame lookup's leaf call, taken after the Book lock is released, as
            before; the gate release takes no Book or frame lock. No lock or
            lock-order edge is added. The wait for running checks holds none of them.
        """
        with self._lock:
            self._spells.pop(spell_index, None)
            self._spell_indexes_by_id.pop(spell_index.id, None)
            # The route goes only when it routes the key to THIS index: the departing
            # parked member shares its key with the active version it was staged
            # beside, and the route is that version's (0.2.8263).
            if self._lookup_spells.get(binding_key) is spell_index:
                self._lookup_spells.pop(binding_key, None)
        # BY SPELL_ID, NOT BY KEY: `release_lookup` pops whoever holds the key - the
        # active version keyed like the departing member, in this Book or another of
        # the frame - while `release_lookup_by_spell_id` releases only a claim the
        # departing member holds; an active last version's claim is released here too
        # since 0.2.8318, when `_cleanup_and_remove_spell` ends its lineage here (0.2.8263).
        self._aetheric_frame.release_lookup_by_spell_id(spell_id)
        if owner_conduit_id is not None:
            # The single-index verb: the frame keeps its link to this Book's spell ids (C1 of #209).
            self._aether._remove_single_spell_index(
                owner_conduit_id,
                spell_index,
                self._aetheric_frame_name,
            )
        self._spell_system_states.unregister_index(spell_index)
        if wait_until is not None:
            # Before the gate goes: a check that picked the class earlier may still be about to hold it (#503).
            self._wait_for_running_checks(spell_id, until=wait_until)
        # The index takes its creation gate with it (C2 of #209, 0.2.8318). Gates exist only once the Book is
        # conjured - the owner stamp registers them through the root conduit's controller - so an unconjured
        # Book has none to release.
        if self._conduit is not None:
            Spellbook._release_unwound_gate(self._conduit._creation_gate_controller, spell_index.id)
        # Membership twin leaves with the destroyed index (tolerant when
        # the index never recorded).
        if self._crystallizer.activated:
            self._crystallizer.emit_spell_index_removed(spell_index.id)
        spell_index.cleanup()

    def _wait_for_running_checks(self, spell_id: str, *, until: float, whole_book_only: bool = False) -> None:
        """
        Internal

        Wait, while a spell is being retired, until the checks that it would disturb have ended.

        Purpose:
            A check goes over a copy of the Book's spells, and the spells in that copy are the live ones. One that made
            its copy before the spell left the lists would read fields that are gone, and fail a bind or a first meld
            that has nothing to do with the spell. Until 0.2.8350 that happened, and one of the walks hid the error and
            left a wrong plan behind (GitHub #391).
            A check of the whole Book reads the lists several times. A spell that leaves them in between makes it take
            every spell of the Book for invalid, so that one has to end before the spell leaves them.

        Contract:
            - The route calls it twice: with `whole_book_only` before it touches a contract or a list, and without once
              the spell is off every list that a check copies, before its index or the spell itself is cleaned.
            - Waits only for the checks of this frame that were running at the call, in any of its Books, because a
              borrower's check reads what its lender lent it. One that begins later can't see the spell any more.
            - Nobody waits for this call. Binds, melds and checks go on, and new ones begin.
            - Goes on at `until`, with a warning: a check that is still running then can fail.

        Args:
            spell_id: The spell that is being retired, for the warning.
            until: The moment at which to go on anyway. One disposal takes one (`RunningChecks.deadline()`) for both
                calls, so it never waits longer than `RunningChecks.WAIT_SECONDS`.
            whole_book_only: True to wait only for checks of the whole Book.

        Returns:
            None.

        Threading:
            The caller holds no Melder lock. The calling thread's own checks don't count.
        """
        if not self._aetheric_frame._running_checks.wait_for_earlier(until=until, whole_book_only=whole_book_only):
            self._logger.warning(
                f"The cleanup of spell {spell_id} went ahead after {RunningChecks.WAIT_SECONDS} s with a check still "
                "running that began before it. That check can fail.",
                "_wait_for_running_checks",
            )

    def _remove_from_spell_index(self, *, spell: Spell, source_index: SpellIndex) -> Spell:
        """
        Internal -- called by the owning Conduit (Conduit.remove_from_spell_index is the public surface).

        Separate an owned inactive spell out of `source_index` into its own fresh
        index, admitted as a `remove_from_index` change-control transaction.

        Contract:
            - Only a spell owned by THIS Spellbook may be moved (seam-enforced).
            - The spell must be inactive (notch away from an active spell first).
            - If the spell is the sole member of `source_index` this raises;
              use `cleanup_spell` to dispose it instead.
            - Otherwise the spell leaves `source_index` (which keeps its remaining
              members) and becomes the sole member of a fresh inactive index, which
              is registered with the frame as `bind` registers the index it creates,
              so the frame's lookups by spell_id find the spell there. No index is
              destroyed.

        Args:
            spell: The owned, inactive spell to separate.
            source_index: The index the spell currently belongs to.

        Returns:
            Spell: The separated `spell`.

        Raises:
            RuntimeError: If the Spellbook is cleaned, the spell is not owned
                here, the spell is active, or it is not a member of `source_index`.
        """
        self.check_cleaned()
        # The owning Conduit admits the `remove_from_index` transaction; this seam
        # performs the split-into-fresh-index inside that held window.
        return self._apply_remove_from_index(spell=spell, source_index=source_index)

    def _apply_remove_from_index(self, *, spell: Spell, source_index: SpellIndex) -> Spell:
        """
        Internal SEAM -- separate an owned inactive spell into its own fresh index.

        Runs inside the held `remove_from_index` transaction window. Membership-
        only: the spell stays owned and inactive, so its id-keyed state
        (`_inactive_spells`, `_spell_ids`, id pools, Nexus, fast-door, Creations)
        is untouched. No index is destroyed -- the source keeps its remaining
        members; the separated spell gets a fresh inactive index, registered with
        the frame as `bind` registers the index it creates.

        Steps:
            1. Enforce ownership (`spell._spellbook is self`) + inactive + that the
               spell actually belongs to `source_index`.
            2. If the spell is the sole member of `source_index`, raise (use
               `cleanup_spell` to dispose it instead).
            3. Otherwise mint a fresh `SpellIndex` for this spell's binding
               (`SpellIndex.for_binding`, the way Bind builds an index), seeded with
               its spell id, remove the spell from `source_index`, and repoint
               `spell.spell_index`. The version keeps its binding - its source
               index's - so `add_to_spell_index` can move it back, and its index can
               be notched active once no other spell holds its address (2026-10-25,
               STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
            4. Re-point the separated version's creation gate to the fresh
               index's (`Spell._repoint_creation_gate`, which registers that gate
               when the version is stamped in a dynamic world), so its meld doors
               admit on the gate of the index it now belongs to. Until 0.2.8318 it
               kept the gate of the index its owner stamp found
               (spell_cleanup_route_2026_11_30; C3 of #209).
            5. Register the fresh index in the frame's spell registry the way a
               post-conjure `bind` registers the index it creates: the same guard
               (the Book is conjured) and the same call, under the Book's root
               conduit. The frame's lookups by spell_id (the Aether conduit lookup,
               a grant or transfer by spell_id, bind's collision guard,
               MutationResearch residency) walk that registry. Until 0.2.8259
               (minted_index_registry) the index was never registered, so they all
               missed the version, parked or later notched active there.

        Args:
            spell: The owned, inactive spell to separate.
            source_index: The index the spell currently belongs to.

        Returns:
            Spell: The separated `spell`.

        Raises:
            RuntimeError: If `spell` is not owned here, is active, or is not a
                member of `source_index`.

        Threading:
            The move runs under the Book lock; the registration takes the frame
            lock alone, after the Book lock is released, as bind's registration
            and `_destroy_spell_index`'s unregistration do. No lock-order edge.
        """
        self.check_cleaned()
        if spell._spellbook is not self:
            self._logger.error(
                f"remove_from_spell_index: spell {spell.spell_id} is not owned by this spellbook.",
                "_apply_remove_from_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"remove_from_spell_index: spell {spell.spell_id} is not owned by this spellbook."
            )
        spell_id = spell.spell_id
        if spell_id not in self._inactive_spells:
            self._logger.error(
                f"remove_from_spell_index: spell {spell_id} is active; notch away before moving it.",
                "_apply_remove_from_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"remove_from_spell_index: spell {spell_id} is active in its index; "
                f"notch away from it before moving it."
            )
        if spell.spell_index is not source_index:
            self._logger.error(
                f"remove_from_spell_index: spell {spell_id} is not a member of the given source index.",
                "_apply_remove_from_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"remove_from_spell_index: spell {spell_id} is not a member of the given source index."
            )
        if source_index.is_sole_member(spell_id):
            self._logger.error(
                f"remove_from_spell_index: spell {spell_id} is the only member of its index.",
                "_apply_remove_from_index",
                exc_info=True,
            )
            raise RuntimeError(
                f"remove_from_spell_index: spell {spell_id} is the only member of its index; "
                f"use cleanup_spell to dispose it instead."
            )
        with self._lock:
            new_index = SpellIndex.for_binding(
                spell_id,
                spellframe=spell.spellframe,
                spell_name=spell.spell_name,
                binding_name=spell.binding_name,
            )
            new_index.remember_classes_of(spell.spell, spell.implemented_protocols)
            # A version split off from a blocked or whitelisted index keeps that rule (#569).
            new_index._lending_rule = source_index._lending_rule
            source_index.remove_member(spell_id)
            spell.spell_index = new_index
        # The gate follows the index (spell_cleanup_route_2026_11_30): after the Book-locked move, the version is
        # admitted on the fresh index's gate, registered here when the version is stamped in a dynamic world.
        spell._repoint_creation_gate()
        # Register the fresh index with the frame the way a post-conjure bind registers the index it creates: the
        # same guard and the same call, under the Book's root conduit, so every lookup that walks the frame's
        # spell registry finds the spell. Frame lock alone, after the Book lock. `_destroy_spell_index`
        # unregisters the index when it empties, and the root's teardown with the rest
        # (`_unregister_conduit_spells_from_aether`) (minted_index_registry, 0.2.8259).
        if self._conjured and self._conduit is not None:
            self._aether._register_single_spell_index(
                self._get_required_conduit_surface()._id,
                new_index,
                self._aetheric_frame_name,
            )
        if self._crystallizer.activated:
            # The member split onto a FRESH index: snapshot both sides.
            self._crystallizer.emit(
                self._crystallizer.create_spell_index_crystal(
                    source_index, self._id
                )
            )
            self._crystallizer.emit(
                self._crystallizer.create_spell_index_crystal(
                    new_index, self._id
                )
            )
        return spell

    def cleanup_spell(self, *, spell: Spell) -> None:
        """
        Public API

        Fully dispose an owned spell: the Book's way into the spell-cleanup
        route. On a conjured Book every contract that holds the version drops it
        first, through the root conduit's `cleanup_spell` - the agents' way in.
        Then invalidate it so the spell and its SpellIndex are flagged dirty (and
        dependents are rechecked) while the index and dependency edges still exist,
        then take it off every resolution surface, destroying its index when the
        spell was that index's only member.
        This is the disposal path `remove_from_spell_index` points at for a
        sole-member index.

        Contract:
            - ONE ROUTE (spell_cleanup_route_2026_11_30, 0.2.8318): this call and
              `Conduit.cleanup_spell` are the two ways in; a direct
              `Spell.cleanup()` of a live spell comes here. Every step that
              retires a version is private to the route
              (`_dispose_spell`, `_cleanup_and_remove_spell`,
              `_destroy_spell_index`); until 0.2.8318 a direct cleanup and the
              public `cleanup_and_remove_spell` removed an active version
              without its contract release or borrower notice.
            - ONLY WHERE A SPELL CAN BE BOUND, AND ONLY IN A DYNAMIC FRAME (the
              owner's decisions, 2026-11-30): an automatic frame retires no
              spell one at a time, before or after conjure, and neither does a
              dynamic frame that refuses binding - `disable_bind`, or
              `disable_all_transactions_after_conjure` once conjured
              (`_refuse_spell_cleanup_where_bind_is_refused`). Their spells are
              cleaned only with the Book (its `cleanup()`, or the root
              conduit's teardown once conjured). The refusal comes before
              anything is read or changed: before conjure here, after conjure
              at the root conduit's `cleanup_spell`.
            - Only a spell owned by THIS Spellbook may be disposed.
            - The ACTIVE member of a MULTI-member index cannot be disposed
              (it would leave the index's parked versions without an active
              one): notch the index to one of them, dispose them with
              `cleanup_spell`, or move them out with `remove_from_spell_index`
              first. The sole member of an index may always be disposed -- the
              index is destroyed with it.
            - Invalidation happens before any teardown (`spell.invalidate_spell()`): the creation
              context is cleared and its SpellIndex is marked structurally changed so
              dependents are rechecked, while the index and dependency edges still
              exist. Teardown only runs afterwards. Before conjure nothing is
              stamped or compiled, so there is nothing to invalidate and the
              version is retired directly; ending its lineage still re-checks
              its dependents (`SpellSystemStates.unregister_index`).
            - An ACTIVE spell is then retired through `_cleanup_and_remove_spell`,
              which removes every id/lookup map and ends its index in
              `_destroy_spell_index`: the index's frame registration (the frame
              keeps its link to this Book's spell ids), `SpellSystemStates`
              (fanning the dependent closure via `compute_impact_closure`), the
              index's creation gate, the index; the spell is cleaned last. An
              INACTIVE member is dropped from its index directly; the shared
              index survives unless this empties it, and an emptied one ends in
              `_destroy_spell_index` too.
            - Conduit Creations persist in this model and are left alone here.
            - NOTE: not yet sealed by a mediator transaction (no cleanup strategy
              exists); the map mutations run under the Spellbook lock.
            - On a conjured Book the call goes through its root conduit's
              `cleanup_spell`: after this Book's decision and before its
              disposal, every contract that holds the version drops it - an
              index link's member Detail or a version grant, with the borrower's
              entry and borrowed id - and an index that dies with it leaves its
              index links (cleanup_releases_contracts_2026_10_19, 0.2.8261).
              Before conjure no contract exists and the Book disposes it
              directly.

        Args:
            spell: The owned spell to dispose.

        Raises:
            RuntimeError: If the spell has already been disposed ("cleanup_spell:
                spell <id> has already been disposed."; before 0.2.8231 a second
                call raised AttributeError), is not owned here, or is the active
                member of a multi-member index.
            RuntimeError: If another cleanup_spell of the same spell is still
                running ("cleanup_spell: spell <id> is already being disposed by
                another call."; before 0.2.8232 both calls ran the disposal).
            RuntimeError: If this Spellbook has been cleaned - including one torn
                down while the call waited for its lock, unless that teardown
                cleaned the given spell (then the call returns); until 0.2.8318
                such a call raised AttributeError.
            RuntimeError: In an automatic frame ("Dynamic environment is not
                enabled. cleanup_spell requires dynamic mode: ..."), or in one
                that refuses binding ("cleanup_spell is disabled for the current
                frame posture: ..."), before conjure from here and after it from
                the root conduit; nothing changes.
            RuntimeError: From the root conduit's `cleanup_spell` once conjured
                (a cleaned conduit; a failed contract release, nothing disposed).

        Threading:
            Ownership, activity and sole membership are read under the Book lock
            from the Book's own maps; a spell no longer in them is classified
            through the spell's own lock (`Spell._spell_index_unless_cleaned`),
            outside the Book lock, so the two locks are never nested here: Book
            cleanup and conjure's ownership stamping take them Book -> spell, and
            a direct `Spell.cleanup` no longer holds its spell lock when it
            reaches the Book (direct_spell_cleanup_lock_order, 0.2.8233).
            (cross_object_lock_gaps, 0.2.8231)
            The same locked section marks the spell id as being disposed and the
            disposal clears the mark when it ends, so of two calls for one spell
            that overlap, the second refuses before touching anything. The spell
            lock is not held across the disposal: that would take the Book and
            frame locks under it, against Book and frame teardown, which take the
            spell lock under theirs. (lock_residuals, 0.2.8232)
            A call that passes `check_cleaned()` and then waits for the Book lock
            while the Book is torn down re-checks under it: teardown cleaned
            every spell it held, so a spell it cleaned returns and anything else
            raises the cleaned-Book error - what a direct `Spell.cleanup()`
            racing its Book's teardown needs, now that it comes here
            (direct_spell_cleanup_lock_order, 0.2.8233; this call since
            0.2.8318). A teardown that starts after the re-check is not ordered
            against the disposal (callers quiesce removals before tearing a Book
            down).
            The call lets a check of the whole Book that is running in the frame
            end, takes the spell off every list, and then waits for the other
            checks that were already running before it takes the spell apart -
            `RunningChecks.WAIT_SECONDS` at most, both waits together. Until
            0.2.8350 it waited for none, and a bind or a first meld on another
            thread could fail (GitHub #391). Nobody waits for this call.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._cleaned:
                # Torn down while this call waited for the lock: the teardown cleaned every spell this Book held,
                # so a spell it cleaned has nothing left to dispose; anything else gets the error a call made after
                # the teardown gets (direct_spell_cleanup_lock_order, 0.2.8233; spell_cleanup_route_2026_11_30).
                if spell._cleaned:
                    return
                self.check_cleaned()
            # Read under the lock the re-check above holds: Book teardown deletes `_conduit` after its own locked
            # section, so a read after releasing the lock could meet a deleted field; this snapshot is the value
            # the re-check vouched for (spell_cleanup_route_2026_11_30).
            conduit = self._conduit
        if conduit is not None:
            # Conjured: the root conduit's cleanup_spell runs this Book's disposal with the contract release
            # first, so no borrower keeps the version (cleanup_releases_contracts_2026_10_19, 0.2.8261), and it
            # refuses an automatic frame. Before conjure no conduit and no contract exist.
            conduit.cleanup_spell(spell=spell)
            return
        if not self._is_dynamic_posture():
            # An automatic frame retires no spell one at a time, before conjure either: its spells go with the
            # Book (the owner's decision, 2026-11-30; spell_cleanup_route_2026_11_30). Read with no Book lock held,
            # as bind reads the posture.
            self._logger.error(
                "cleanup_spell called in non-dynamic posture before conjure",
                "cleanup_spell",
            )
            raise RuntimeError(
                "Dynamic environment is not enabled. cleanup_spell requires dynamic mode: an automatic frame's "
                "spells are cleaned only with their Spellbook (its cleanup, or its root conduit's teardown once "
                "conjured)."
            )
        # A dynamic frame that refuses binding refuses this too: cleanup follows binding.
        self._refuse_spell_cleanup_where_bind_is_refused()
        self._dispose_spell(spell)

    def _dispose_spell(
            self,
            spell: Spell,
            *,
            release_contracts: Optional[Callable[[str], None]] = None,
            change_id: Optional[str] = None,
    ) -> Optional[str]:
        """
        Internal

        The body of `cleanup_spell`, returning what the owning Conduit needs to
        tell index-link borrowers: the id of the index the disposal destroyed, or
        None when the index survived.

        Contract:
            - Same checks, order and disposal as `cleanup_spell`.
            - Returns the destroyed index's id when the spell was the sole member
              of its index (an active sole member, or the last inactive member);
              None when other members keep the index alive.
            - Marks the spell id in `_disposing_spell_ids` in the decision's own
              Book-locked section, and clears it under the Book lock when the
              disposal ends (finished or failed), so a second call for the same
              spell that starts meanwhile refuses before it touches anything.
            - `release_contracts`, when given, is called once with the spell_id
              after the decision and the refusals and before anything is
              invalidated or disposed: `Conduit.cleanup_spell` passes the root
              ward's `_emit_spell_disposed`, so every contract drops the version
              while it is still live. A refused call never reaches it; a raise
              from it ends the call with nothing disposed, and the finally
              clears the in-flight mark. (cleanup_releases_contracts_2026_10_19,
              0.2.8261)
            - With `change_id`, once conjured, each class that takes a removed
              active version gets a `validation_required` incident naming it
              (`_record_cleanup_incidents`, GitHub #387); a parked version has
              no takers. Named before anything is released or removed, opened
              after the removal, best-effort.

        Args:
            spell: The owned spell to dispose.
            release_contracts: Optional hook taking the spell_id, run between the
                decision and the disposal; None disposes with no contract release
                (an unconjured Book holds no contract).
            change_id: The id of the change the takers' incidents carry, or None
                to record none; `Conduit.cleanup_spell` passes its operation id.

        Returns:
            Optional[str]: The destroyed index's id, or None.

        Raises:
            RuntimeError: As `cleanup_spell`.
            Exception: Whatever `release_contracts` raises; nothing is disposed.

        Threading:
            As `cleanup_spell`. (cross_object_lock_gaps, 0.2.8231; the in-flight
            mark, lock_residuals, 0.2.8232) `release_contracts` runs with no Book
            lock held: the decision's section is released before it and the
            disposal's sections are taken after it. The decision's section opens
            with the same re-check `cleanup_spell` makes: a Book torn down while
            the call waited for the lock returns None for a spell the teardown
            cleaned and raises the cleaned-Book error otherwise; until 0.2.8318
            it read the deleted in-flight set and raised AttributeError
            (spell_cleanup_route_2026_11_30).
            The call waits twice, with no Book lock held (`_wait_for_running_checks`): after the decision for a running
            check of the whole Book, and before the version is taken apart, active or parked, for every check that was
            running when it left the lists. A parked version can be in a check's copy too, when a notch has parked it
            since (0.2.8351, GitHub #391).
        """
        self.check_cleaned()
        spell_id = spell.spell_id
        owned = False
        is_active = False
        is_sole = False
        already_disposing = False
        with self._lock:
            if self._cleaned:
                # Torn down while this call waited for the lock: the teardown cleaned every spell this Book held,
                # so a spell it cleaned has nothing left to dispose; anything else gets the error a call made after
                # the teardown gets (spell_cleanup_route_2026_11_30, as direct_spell_cleanup_lock_order, 0.2.8233).
                if spell._cleaned:
                    return None
                self.check_cleaned()
            # A disposal of this spell already in flight: refuse before reading or touching anything
            # (lock_residuals, 0.2.8232).
            already_disposing = spell_id in self._disposing_spell_ids
            if not already_disposing:
                is_active = self._spells_by_id.get(spell_id) is spell
                owned = is_active or self._inactive_spells.get(spell_id) is spell
                if owned:
                    # Still in this Book's maps, so no cleanup has popped it, and Spell.cleanup deletes the spell's
                    # fields only after that pop (under this lock): its index is live here. Index moves repoint it
                    # under this lock too.
                    index = spell.spell_index
                    index_id = index.id
                    is_sole = index.is_sole_member(spell_id)
                    if is_sole or not is_active:
                        # This call disposes it: mark it in the decision's own locked section, so a second call
                        # that starts before this one ends refuses instead of repeating the disposal; cleared in the
                        # finally below (lock_residuals, 0.2.8232).
                        self._disposing_spell_ids.add(spell_id)
        if already_disposing:
            raise RuntimeError(
                f"cleanup_spell: spell {spell_id} is already being disposed by another call."
            )
        if not owned:
            # Classified outside the Book lock, so the two locks are never nested here: Book cleanup and conjure's
            # ownership stamping take the spell lock under this Book's lock (cross_object_lock_gaps, 0.2.8231;
            # corrected lock_residuals, 0.2.8232), and a direct Spell.cleanup no longer takes this Book's lock under
            # the spell lock (direct_spell_cleanup_lock_order, 0.2.8233).
            if spell._spell_index_unless_cleaned() is None:
                raise RuntimeError(f"cleanup_spell: spell {spell_id} has already been disposed.")
            self._logger.error(
                f"cleanup_spell: spell {spell_id} is not owned by this spellbook.",
                "cleanup_spell",
                exc_info=True,
            )
            raise RuntimeError(
                f"cleanup_spell: spell {spell_id} is not owned by this spellbook."
            )
        with self._lock:
            if is_active and not is_sole:
                self._logger.error(
                    f"cleanup_spell: spell {spell_id} is the active member of a multi-member index.",
                    "cleanup_spell",
                    exc_info=True,
                )
                raise RuntimeError(
                    f"cleanup_spell: spell {spell_id} is the active member of a multi-member index, and disposing "
                    f"it would leave the index's parked versions without an active one. Notch the index to one of "
                    f"them, dispose them with cleanup_spell, or move them out with remove_from_spell_index first."
                )
        # Reached only when this call marked the spell above: nothing between the mark and here can raise.
        try:
            # One deadline for both waits of this call, the one here and the one before the version is taken apart
            # (0.2.8351, GitHub #391). A check of the whole Book reads the lists several times, so the version doesn't
            # leave a contract or a list while one is running.
            wait_until = RunningChecks.deadline()
            self._wait_for_running_checks(spell_id, until=wait_until, whole_book_only=True)
            # Who takes the class is read while its registry state and edges still stand (#387).
            takers = (self._classes_that_took(index_id)
                      if change_id is not None and is_active and self._conjured else [])
            removed_name = spell.spell_name
            # CONTRACTS FIRST (the owner's order, 2026-10-19): the caller's hook takes the version out of every
            # contract that holds it while it is still live, before anything below invalidates or disposes it;
            # a raise here leaves it undisposed and the finally clears the mark
            # (cleanup_releases_contracts_2026_10_19, 0.2.8261).
            if release_contracts is not None:
                release_contracts(spell_id)
            # CLEAN UP. Only an ACTIVE spell is invalidated first: flag it + its SpellIndex
            # dirty (clear the creation context, force a next-meld rebuild) while the index
            # and dependency edges still exist, so dependents can be rechecked before
            # teardown. An INACTIVE member is off the resolution surface -- nothing resolves
            # through it and dependents run through the active member -- so it is dropped
            # without invalidation (invalidating a parked spell is pointless, and pre-notch
            # it is not even valid).
            if is_active:
                # Authoritative disposal: removes every id/lookup map and ends the index in
                # `_destroy_spell_index` (its unregister_index fans the dependent closure through
                # compute_impact_closure; the index's gate goes with it), then cleans the spell.
                # Self-guards re-entry via _spellbook_cleanup.
                # Invalidated only once conjured: the route runs only in a dynamic frame (both doors refuse an
                # automatic one), where conjure stamps every version dynamic; before conjure nothing is stamped or
                # compiled, so there is nothing to invalidate (spell_cleanup_route_2026_11_30).
                if self._conjured:
                    spell.invalidate_spell(change_reason=SpellStateChangeReason.cleaned_up_spell)
                self._cleanup_and_remove_spell(spell, wait_until=wait_until)
                if takers and change_id is not None:
                    self._record_cleanup_incidents(takers, removed_name, spell_id, change_id)
                return index_id
            else:
                # Inactive member: drop just this member; the shared index and its other
                # members survive unless this empties it.
                binding_key = spell._key
                owner_conduit_id = spell._owner_conduit_id
                with self._lock:
                    self._inactive_spells.pop(spell_id, None)
                    self._spell_ids.discard(spell_id)
                    # The spell_id leaves the spell-id registry with the owned-id set, so another Book can bind the
                    # object (0.2.8327, GitHub #361).
                    self._spell_id_registry.release(spell_id, self)
                    # True removal (parked lane): custody leaves the record
                    # entirely so restore never rebuilds a shed spell.
                    if self._crystallizer.activated:
                        self._crystallizer.emit_spell_removed(
                            spell_id, frame_name=self._aetheric_frame_name
                        )
                    index.remove_member(spell_id)
                    index_emptied = index.is_empty()
                if index_emptied:
                    self._destroy_spell_index(
                        index,
                        spell_id=spell_id,
                        binding_key=binding_key,
                        owner_conduit_id=owner_conduit_id,
                    )
                elif self._crystallizer.activated:
                    # The shared index survived minus one member: re-emit its
                    # membership snapshot.
                    self._crystallizer.emit(
                        self._crystallizer.create_spell_index_crystal(
                            index, self._id
                        )
                    )
                # A check that began before a notch parked this version can still hold it (0.2.8351, GitHub #391).
                self._wait_for_running_checks(spell_id, until=wait_until)
                # Local teardown only (already off the maps); set the guard so
                # Spell.cleanup() does not re-enter the route (`cleanup_spell`).
                spell._spellbook_cleanup = True
                spell.cleanup()
                return index_id if index_emptied else None
        finally:
            # The disposal is over, finished or failed: a later call for this spell decides afresh
            # (lock_residuals, 0.2.8232).
            with self._lock:
                self._disposing_spell_ids.discard(spell_id)

    def begin_transaction(
            self,
            transaction_type: Union[str, ChangeTransactionType],
            *,
            conduit_id: Optional[str] = None,
            conduit_ids: Optional[Iterable[str]] = None,
            scope_keys: Optional[Iterable[str]] = None,
            scope_hashes: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[tuple[str, str, str]]] = None,
            metadata: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        Public API

        Begin a change-control transaction for this Spellbook.

        Purpose:
            Admit a mutation request through the frame-owned transaction
            mediator and, for bind transactions, open the binding transaction
            window.
        Contract:
            - Only one change-control transaction may be active per Spellbook.
            - Admission is serialized by the mediator-owned change-control
              pipeline.
            - Bind transactions open the binding transaction window. The root
              start of a bind window on this thread creates the window's record
              (`BindWindow`) under the session's request id (0.2.8335, C16 of
              GitHub #209); a bind started while this thread already holds a
              bind session of this Book joins that session, and so its window and
              record. The record holds what the window stages and late-binds
              until its outermost end (`end_transaction`).
            - Scan is not a transaction type; it must run inside a bind transaction.
        Args:
            transaction_type:
                A member, its exact name, or its historical lowercase value.
            conduit_id:
                Optional initiator conduit id for logging. Defaults to the
                conjured conduit id when available.
            conduit_ids:
                Optional list of conduits participating in the request.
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
                Optional binding keys are affected by the request.
            contract_keys:
                Optional contract keys are affected by the request.
            metadata:
                Optional structured metadata for diagnostics.
        Returns:
            None.
        Raises:
            RuntimeError: If a change transaction is already active.
            RuntimeError: If the binding transaction is already active for bind requests.
            RuntimeError: If change-control admission is denied.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.
        Threading:
            Admission uses the orchestrator lock; the local state uses the Spellbook lock.
        """
        self.check_cleaned()
        request_type = transaction_type
        mediator = self._get_required_transaction_mediator()
        if ChangeTransactionType._comparison_token(request_type) == "bind":
            if self._bind_family_disabled_for_current_posture():
                self._logger.error(
                    "Bind-family transaction denied by current frame posture",
                    "begin_transaction",
                )
                raise RuntimeError(
                    "[SPELLBOOK] Bind and scan are disabled for the current frame posture."
                )
            bind_metadata = dict(metadata) if metadata is not None else {}
            bind_metadata.update(
                self._build_bind_transaction_metadata(
                    origin_surface="spellbook.bind",
                    conduit_id=conduit_id,
                    scope_keys=scope_keys,
                    scope_hashes=scope_hashes,
                    binding_keys=binding_keys,
                )
            )
            existing_bind_session = mediator.get_session_for_identity(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.BIND,
            )
            session = mediator.start_transaction(
                identity=self._transaction_identity,
                transaction_type=ChangeTransactionType.BIND,
                metadata=bind_metadata,
            )
            # Spellbook owns its own local bind state, one record per window (0.2.8335, C16 of GitHub #209). Only the
            # root start of a window on this thread creates a record, under the session's request id. Nested bind
            # calls inside an already-active scan/bind session join that session, so their spells are staged on the
            # outer window's record and the compile after the commit sees the full bound set. Until 0.2.8335 the
            # root start reset three Book-level collections instead, which a window still finishing on another
            # thread could then no longer read.
            if existing_bind_session is None:
                window_id = session.request.request_id
                with self._lock:
                    self._bind_windows[window_id] = BindWindow(window_id)
            return
        existing_session = mediator.get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=request_type,
        )

        initiator = conduit_id
        if not initiator and self._conduit is not None:
            initiator = self._conduit._id
        if not initiator:
            initiator = f"spellbook:{self._id}"

        transaction_manager = self._aether._get_change_control_manager(
            self._aetheric_frame_name,
        ).transaction_manager()

        scope_values = list(scope_keys) if scope_keys else []
        base_scope = transaction_manager.make_scope_key_spellbook(self._id)
        if base_scope not in scope_values:
            scope_values.append(base_scope)

        conduit_values = list(conduit_ids) if conduit_ids else []
        if initiator and initiator not in conduit_values and not initiator.startswith("spellbook:"):
            conduit_values.append(initiator)

        session = mediator.begin_transaction(
            identity=self._transaction_identity,
            transaction_type=request_type,
            existing_request_id=(
                existing_session.request.request_id
                if existing_session is not None
                else None
            ),
            spellbook_id=self._id,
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

        End the active change-control transaction for this Spellbook.

        Purpose:
            Finalize an admitted change-control request and release any
            implicit transaction state tracked through the mediator-owned
            change-control pipeline.
        Contract:
            - Ends the active request tracked by this Spellbook.
            - Bind transactions close the binding transaction window. At the outermost end of a window that
              committed, after conjure, the spells it late-bound run Phases 1-4 here, right after the commit
              (`_compile_committed_late_binds`, #362, 2026-12-09); a spell that fails stays bound and broken. The
              window's end then clears exactly its own late-bind marks, closes its own reason and drops its record
              (`_finish_bind_window`, 0.2.8335, C16 of GitHub #209), committed, aborted or failed.
            - The routing rule (0.2.8335, settled choice 7 of patch incidents_and_change_records_2026_12_15): a
              typed end of "bind" ends this thread's bind window. An untyped end (`transaction_type` None) takes the
              same bind branch when this thread's innermost session (`TransactionMediator.get_active_session`, the
              top of its stack) is this Book's bind session; any other untyped end ends the innermost request as
              before, and a bind window lying deeper in the stack is left to its own end. Until 0.2.8335 every
              untyped end skipped the window's end: its late binds were never compiled and their marks stayed.
            - The bind branch reads the window's id before the end, because a failed commit raises out of the
              mediator and returns nothing; it takes success from the in-flight exception and ABORT_ONLY, not from
              `success` (`TransactionMediator.end_transaction_for_identity`), typed or untyped.
            - Raises if no change transaction is active.
        Args:
            transaction_type:
                Optional transaction type assertion for safety checks.
            success:
                Honoured for every transaction but a bind window: False marks the ended frame failed, so its root
                aborts. Ignored for a bind window, typed or untyped: the window commits unless an error is in flight
                as it ends or it was marked abort-only, and nothing it registered is undone either way. Before
                conjure (an early window) commit and abort differ only in the change record's outcome. After conjure
                (a late window) a commit announces what the window bound to the Book's waiting consumers and checks
                its late binds, and an abort does neither: an agent that fixes and rebinds after a failed bind
                window runs `Conduit.validate_resolution()` to bring those consumers up to date (GitHub #209,
                2026-12-20).
        Returns:
            None.
        Raises:
            RuntimeError: If no change transaction is active.
            RuntimeError: If transaction_type does not match the active request.
            RuntimeError: If the outermost end of a bind window finds no record of it - a Melder defect.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.
            SpellbookValidationError: At the outermost end of a bind window after conjure - typed, or untyped while
                the window is this thread's innermost session - when a spell it bound fails its Phases 1-4; the
                spell stays bound and broken, and the first line says so.
            RuntimeError: At the outermost end of a bind window that committed, when MutationResearch refused to
                record a bind of it (0.2.8367, GitHub #402). Every bind stands, and the message names each such one.
        Threading:
            Uses the Spellbook lock for the local state; orchestrator handles admission state.
        """
        self.check_cleaned()
        mediator = self._get_required_transaction_mediator()
        bind_session = mediator.get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.BIND,
        )
        # The bind session whose window this call ends, or None when it ends another request.
        window_session: Optional[TransactionSession] = None
        if transaction_type is not None:
            expected_type = ChangeTransactionType._comparison_token(transaction_type)
            if bind_session is not None and expected_type != "bind":
                raise RuntimeError(
                    "[SPELLBOOK] Active change transaction does not match the requested type."
                )
            if expected_type == "bind":
                window_session = bind_session
        elif bind_session is not None:
            # The untyped end (0.2.8335, settled choice 7): it ends this Book's bind window only when the window is
            # this thread's innermost session; otherwise the innermost request ends below, as before.
            active_session = mediator.get_active_session()
            if active_session is not None and active_session.request.request_id == bind_session.request.request_id:
                window_session = bind_session
        if window_session is not None:
            # Read before the end: a failed commit raises out of the mediator and returns nothing.
            window_id = window_session.request.request_id
            committed = False
            try:
                ended = mediator.end_transaction_for_identity(
                    identity=self._transaction_identity,
                    transaction_type=ChangeTransactionType.BIND,
                )
                committed = ended.status == TransactionSession.STATUS_COMMITTED
            finally:
                # Spellbook owns its own local bind state (see begin_transaction).
                # Nested bind windows (scan / bind_inactive joins) share the outer
                # session, so clearing after EVERY end wiped the staged structural
                # set down to the most recent bind and starved the compile that
                # follows the commit. Act only when the mediator reports the bind
                # envelope fully finalized (the outermost end) - committed,
                # aborted, or failed and raising. A window that committed has its
                # late binds compiled first (#362, 2026-12-09), while their marks
                # and the window's reason still hold; the window's end then clears
                # them on every path - its own record, marks and reason only
                # (0.2.8335).
                if mediator.get_session_for_identity(
                    identity=self._transaction_identity,
                    transaction_type=ChangeTransactionType.BIND,
                ) is None:
                    self._finish_bind_window(window_id, committed)
            return
        request = mediator.get_active_request()
        if request is None:
            raise RuntimeError("[SPELLBOOK] No active change transaction to end.")
        session = mediator.get_session_by_request_id(request.request_id)
        if session is None:
            raise RuntimeError("[SPELLBOOK] Active transaction session could not be resolved.")

        if transaction_type is not None:
            expected_type = ChangeTransactionType._comparison_token(transaction_type)
            if ChangeTransactionType._comparison_token(request.request_type) != expected_type:
                raise RuntimeError(
                    "[SPELLBOOK] Active change transaction does not match the requested type."
                )

        mediator.end_transaction_by_request_id(
            request.request_id,
            expected_type=transaction_type,
            success=success,
        )

    @contextmanager
    def transaction(
            self,
            transaction_type: Union[str, ChangeTransactionType],
            *,
            conduit_id: Optional[str] = None,
            conduit_ids: Optional[Iterable[str]] = None,
            scope_keys: Optional[Iterable[str]] = None,
            scope_hashes: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[tuple[str, str, str]]] = None,
            metadata: Optional[dict[str, Any]] = None,
    ) -> Generator[Spellbook]:
        """
        Public API

        Context-managed change-control transaction for this Spellbook.

        Purpose:
            Provide a safe begin/end wrapper for change-control transactions.
        Contract:
            - Begins a change-control transaction on entry.
            - Ends the transaction on exit, even if an exception is raised.
            - Bind transactions open/close the binding transaction window, each
              window with its own record, flag reason and late-bind marks
              (0.2.8335, C16 of GitHub #209).
            - After conjure, a bind window's exit commits it, then runs Phases
              1-4 on the spells it bound (#362, 2026-12-09): every spell stays
              bound, and SpellbookValidationError propagates from the exit
              naming the ones that failed, which stay bound and broken. A body
              that raises aborts the window and compiles nothing: its spells
              stay bound. That goes for an interrupt such as KeyboardInterrupt
              too, which then goes on (0.2.8357, GitHub #483; until then the
              window stayed open, and the next bind joined it).
            - In a dynamic frame the compile records what it found (0.2.8335):
              a `spell_broken` incident per broken spell and a
              `validation_required` incident per spell that passed and still
              owes its full check, each carrying the window's request id.
        Args:
            transaction_type:
                A member, its exact name, or its historical lowercase value.
            conduit_id:
                Optional initiator conduit id for logging.
            conduit_ids:
                Optional list of conduits participating in the request.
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
                Optional binding keys are affected by the request.
            contract_keys:
                Optional contract keys are affected by the request.
            metadata:
                Optional structured metadata for diagnostics.
        Yields:
            Spellbook: The current Spellbook instance for the duration of the transaction context.
        Raises:
            RuntimeError: If a change transaction is already active.
            RuntimeError: If the binding transaction is already active for bind requests.
            RuntimeError: If change-control admission is denied.
            ValueError: If transaction_type is invalid.
            TypeError: If transaction_type has an invalid type.
            SpellbookValidationError: From the exit of a bind window after
                conjure when a spell it bound fails its Phases 1-4; every spell
                of the window stays bound, the failed ones broken.
            RuntimeError: From the exit of a bind window when MutationResearch
                refused to record a bind of it (0.2.8367, GitHub #402); every
                spell of the window stays bound.

        Returns:
            Generator[Spellbook, None, None]: A context manager yielding this spellbook
                inside a held change-control transaction window.
        """
        self.begin_transaction(
            transaction_type,
            conduit_id=conduit_id,
            conduit_ids=conduit_ids,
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
            self.end_transaction(transaction_type, success=False)
            raise
        else:
            self.end_transaction(transaction_type, success=True)

    def _current_bind_window(self) -> BindWindow:
        """
        Internal

        Return the record of this thread's bind window on this Book.

        Purpose:
            The window a bind call works in (0.2.8335, C16 of GitHub #209): its late bind records its spell id there
            and staging appends its spell there. Replaces the Book-level collections every window shared, and
            `_prepare_bind_transaction_state`, which reset them at every root window start.

        Contract:
            - Resolves this thread's bind session for the Book (`get_session_for_identity`; a nested bind shares the
              outer session) and returns the record filed under its request id (`_bind_window_for_request`).
            - Changes nothing.

        Returns:
            BindWindow: The window's record.

        Raises:
            RuntimeError: When this thread holds no bind session for the Book, or the session has no record - both
                Melder defects, since `bind` always runs inside `transaction("bind")` and every root bind session of
                the Book starts through `begin_transaction`'s bind branch.

        Threading:
            The session lookup reads this thread's stack, outside the Book lock; the record is read under it.
        """
        session = self._get_required_transaction_mediator().get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.BIND,
        )
        if session is None:
            raise RuntimeError(
                "[SPELLBOOK] A bind window's work ran with no bind session of this Spellbook on its thread. bind "
                "always runs inside transaction('bind'), so this is a Melder defect; please report it."
            )
        return self._bind_window_for_request(session.request.request_id)

    def _bind_window_for_request(self, request_id: str) -> BindWindow:
        """
        Internal

        Return the record of the bind window filed under `request_id`.

        Contract:
            - Reads `_bind_windows` under the Book lock, one short section; changes nothing.

        Args:
            request_id: The window's request id (its root bind session's).

        Returns:
            BindWindow: The window's record.

        Raises:
            RuntimeError: When no record is filed under `request_id` - a Melder defect: every root bind session of
                this Book creates its record at its start, and only its outermost end removes it.
        """
        with self._lock:
            window = self._bind_windows.get(request_id)
        if window is None:
            raise RuntimeError(
                f"[SPELLBOOK] No bind window record is filed under request id {request_id!r}: every root bind "
                "session of this Spellbook creates one at its start (begin_transaction) and only its outermost end "
                "removes it, so this is a Melder defect; please report it."
            )
        return window

    def _build_bind_transaction_metadata(
            self,
            *,
            origin_surface: str,
            conduit_id: Optional[str],
            scope_keys: Optional[Iterable[str]],
            scope_hashes: Optional[Iterable[str]],
            binding_keys: Optional[Iterable[tuple[str, str]]],
    ) -> dict[str, object]:
        """
        Internal

        Build the bind metadata handed to the mediator strategy layer.

        Purpose:
            Keep the Spellbook bind entry surface thin. The spellbook only
            supplies the local object plus caller-provided bind metadata; the
            mediator side resolves request shape, embargo scope, and bind
            transaction policy from there.
        """
        resolved_conduit_id = conduit_id
        if resolved_conduit_id is None and self._conduit is not None:
            resolved_conduit_id = self._conduit._id
        return {
            "conduit_id": resolved_conduit_id,
            "origin_surface": origin_surface,
            "scope_keys": tuple(scope_keys) if scope_keys is not None else tuple(),
            "scope_hashes": tuple(scope_hashes) if scope_hashes is not None else tuple(),
            "binding_keys": tuple(binding_keys) if binding_keys is not None else tuple(),
        }

    def _end_bind_window(self, window: BindWindow) -> None:
        """
        Internal

        End the outermost bind window: clear the late-bind marks it left, close its reason and clean its record.

        Purpose:
            The one exit of a bind window (#330, 2026-11-23). `_finish_bind_window` runs it in a `finally` once the
            mediator holds no bind session for this Book any more - after a commit and the compile of its late binds
            (#362, 2026-12-09), after a failed commit and after an in-window abort - so a late-bind mark never
            outlives its window, and never comes off before the compile has run. Since 0.2.8335 (C16 of GitHub #209)
            it ends exactly the window it is given: until then it cleared Book-level collections that another
            thread's window could have emptied or refilled meanwhile.

        Contract:
            - Clears `SpellState.late_bind_in_progress` from every lineage this window marked that is still
              registered (`SpellSystemStates.clear_late_bind_marks` with the record's late-bound spell ids only): a
              committed late bind's spells meld like any other from here on - a broken one raising its validation
              error - and so do an aborted window's, which stay bound. A lineage disposed meanwhile (`cleanup_spell`)
              left with its mark already.
            - Then closes this window's reason in the RiskManager (`close_window_reason` with the root conduit and
              the window's request id), which writes the Book's flag from the reasons left; another window's reason
              stays open. Until 0.2.8335 the window dropped a pin the Book's setter read and asked the RiskManager to
              recompute the flag (`refresh_spellbook_flag`, removed with this caller).
            - Both run only for a window that late-bound something - only that opens a reason and marks lineages.
            - Best-effort, documented: it runs in a `finally`, possibly while an error propagates, so a failure of
              the mark clearing or of the close is logged at ERROR and does not replace the error in flight; the
              reason then holds the flag up (slow melds, no refusals: the marks were cleared first). The record is
              cleaned regardless.
            - Safe when what it clears is already gone (a lineage disposed meanwhile; a reason never opened, because
              its open failed).

        Args:
            window: The record of the window that ends, already popped from `_bind_windows`.

        Returns:
            None.

        Threading:
            Runs on the window's thread after the window's claims are released, holding no Book lock: the record is
            the owner thread's alone once popped. The registry's lock inside `clear_late_bind_marks`, then the
            RiskManager's inside the close - one at a time, never nested here.
        """
        marked = list(window.late_bind_spell_ids)
        if marked:
            try:
                self._spell_system_states.clear_late_bind_marks(marked)
            except Exception as error:
                self._logger.error(
                    f"Could not clear the late-bind marks of {marked} at the end of their bind window: {error}",
                    "_end_bind_window",
                    exc_info=True,
                )
            try:
                self._get_required_devops_manager().risk_manager.close_window_reason(
                    self._get_required_conduit_surface()._id,
                    window.window_id,
                )
            except Exception as error:
                self._logger.error(
                    f"Could not close the reason of bind window {window.window_id!r}, so the Book's validation flag "
                    f"stays up: {error}",
                    "_end_bind_window",
                    exc_info=True,
                )
        window.cleanup()

    def _finish_bind_window(self, window_id: str, committed: bool) -> None:
        """
        Internal

        Finish the outermost bind window: take its record, compile its late binds when it committed, then end it.

        Purpose:
            The step `end_transaction` runs once the mediator holds no bind session for this Book any more (#362, the
            owner's decision of 2026-12-09). A late bind's Phases 1-4 run here, right after its window committed,
            instead of inside the commit, so a compile that fails leaves the spell bound and broken rather than
            undoing the window.

        Contract:
            - Pops the window's record from `_bind_windows` first, once, before anything can raise (0.2.8335): from
              here on only this thread holds it, and a later window of the Book can neither read nor change it.
            - When `committed`, runs `_compile_committed_late_binds(window)` first; it may raise.
            - Then, also when that raised, lends the window's late binds to every conduit that borrows all from this
              Book's (`_lend_committed_late_binds`, #565). A borrower that can't be given one doesn't undo the bind:
              the failures are raised here, or noted on the compile's error.
            - Then, in a `finally`, `_end_bind_window(window)`: the window's late-bind marks come off and its reason
              closes after the compile on every path, and its record is cleaned; a window that aborted or failed its
              commit runs it alone.
            - In the same `finally`, a conjured Book's Bind forgets what it remembered about code for the window's
              binds (GitHub #409); before conjure it keeps it until the conjure ends.
            - At last, for a committed window, raises what research refused to record, as one error
              (`_unrecorded_binds_error`; 0.2.8367, GitHub #402). When the compile found a broken spell too, its error
              is raised and carries the other as a note, so that neither hides the other. An aborted window raises its
              own error; the log has the refusals.

        Args:
            window_id: The window's request id, read from its root session before the session ended.
            committed: Whether the window's root session committed (`TransactionSession.STATUS_COMMITTED`).

        Returns:
            None.

        Raises:
            RuntimeError: When no record is filed under `window_id` - a Melder defect (every root bind session of the
                Book creates its record at its start).
            SpellbookValidationError: From `_compile_committed_late_binds`, when a late-bound spell is broken.
            RuntimeError: When research has no record of a bind of the committed window.
            RuntimeError: When a borrower of all couldn't be given a late-bound spell; it stays bound.
            Exception: A phase execution failure, as the phase runner raises it.

        Threading:
            Runs on the window's thread after the window's claims are released; the pop is one short section under
            the Book lock.
        """
        with self._lock:
            window = self._bind_windows.pop(window_id, None)
        if window is None:
            raise RuntimeError(
                f"[SPELLBOOK] The bind window with request id {window_id!r} ended, but no record of it is filed: "
                "every root bind session of this Spellbook creates one at its start (begin_transaction), so this is "
                "a Melder defect; please report it."
            )
        # Built before the window's end, which cleans the record.
        unrecorded = self._unrecorded_binds_error(window) if committed else None
        refused: list[str] = []
        try:
            if committed:
                try:
                    self._compile_committed_late_binds(window)
                finally:
                    refused = self._lend_committed_late_binds(window)
                    # After the compile, so a reader marked here meets the new classes compiled (GitHub #531).
                    self._mark_for_change(arrived=self._committed_late_binds(window))
        except SpellbookValidationError as report:
            if unrecorded is not None:
                report.add_note(str(unrecorded))
            if refused:
                report.add_note(self._refused_loans_line(refused))
            raise
        finally:
            self._end_bind_window(window)
            if self._conjured:
                self._bind.forget_code_memory()
        if unrecorded is not None:
            if refused:
                unrecorded.add_note(self._refused_loans_line(refused))
            raise unrecorded
        if refused:
            raise RuntimeError(self._refused_loans_line(refused))

    def _committed_late_binds(self, window: BindWindow) -> list[Spell]:
        """
        Internal

        The spells the window late-bound that are still this Book's active versions.

        Args:
            window: The record of the committed window.

        Returns:
            list[Spell]: A spell disposed or transferred since the commit is left out; a window before conjure has
                none.

        Threading:
            Reads the window's own record and `_spells_by_id` under the Book lock.
        """
        with self._lock:
            late_bind_ids = set(window.late_bind_spell_ids)
            return [
                spell
                for spell in window.staged_spells
                if spell.spell_id in late_bind_ids and self._spells_by_id.get(spell.spell_id) is spell
            ]

    def _lend_committed_late_binds(self, window: BindWindow) -> list[str]:
        """
        Internal

        Lend the window's late binds to every conduit that borrows all from this Book's conduit (#565), and list the
        cluster spells among them in the conduit's clusters (GitHub #619).

        Args:
            window: The record of the committed window.

        Returns:
            list[str]: The loans that failed (`ConduitWard._lend_to_borrowers_of_all`); [] without a conduit.

        Threading:
            Runs on the window's thread after its claims are released, with no Book lock held while listing and
            lending.
        """
        if self._conduit is None:
            return []
        late_bound = self._committed_late_binds(window)
        if not late_bound:
            return []
        conduit = self._get_required_conduit_surface()
        cloud = conduit.get_conduit_cloud()
        for cluster_name in cloud.get_clusters_for_conduit(conduit._id):
            try:
                cluster = cloud.get_cluster(cluster_name)
            except ValueError:
                # Deleted since it was named: there is nothing to list in it.
                continue
            cluster._list_late_binds(conduit._id, late_bound)
        return conduit._conduit_ward._lend_to_borrowers_of_all(late_bound)

    @staticmethod
    def _refused_loans_line(refused: list[str]) -> str:
        """
        Internal

        The error text of a late bind that some borrower of all couldn't be given.

        Args:
            refused: One line for each loan that failed.

        Returns:
            str: The text.
        """
        return (
            "[SPELLBOOK] The spell is bound, but these borrowers of all weren't given it: " + "; ".join(refused)
        )

    def _compile_committed_late_binds(self, window: BindWindow) -> None:
        """
        Internal

        Run Phases 1-4 on the spells a committed bind window late-bound, report the broken ones and record incidents.

        Purpose:
            A late bind registers and commits first; its structural check runs here, in the call that bound it (the
            owner's decision of 2026-12-09, #362). Until 0.2.8328 the window's commit ran it and a refusal undid the
            window (#330, 0.2.8316). Nothing is undone now: a broken spell is bound and broken, and the agent fixes
            the cause or disposes it with `cleanup_spell` and binds it again.

        Contract:
            - Takes the window's late binds (`_committed_late_binds`): the spells it staged whose spell_id it
              late-bound and that are still this Book's active versions; a spell disposed or transferred since the
              commit is left out. A window before conjure late-binds nothing, and this returns at once. Since
              0.2.8335 it reads the window's own record, never another window's (C16 of GitHub #209).
            - Runs Phases 1-4 (`_run_post_conjure_structural_phases`) on those with no Phase-4 result; one the
              binding thread compiled inside its window - by melding it there - is not compiled again.
            - Builds SpellbookValidationError for every one of them that is broken - just compiled, or compiled
              broken inside the window - its first line from `_late_bind_broken_line`, then the validation report.
              When none is broken but the phase runner raised its own SpellbookValidationError, that error is raised
              as it is and nothing is recorded (not expected: the runner raises only for broken spells).
            - Records the incidents (0.2.8335, patch incidents_and_change_records_2026_12_15, D1;
              `_record_late_bind_incidents`): `spell_broken` for each broken spell, `validation_required` for each
              one that passed and was bound resolvable, each with the window's request id as its change id. The
              window's reason is still open meanwhile, so the flag stays up while they open.
            - Then raises the SpellbookValidationError, chained from the phase runner's own error when there is one,
              carrying a note for each incident that could not be recorded; with no broken spell it returns, each
              recording failure logged at ERROR. Every spell stays registered.
            - Another thread's meld of these spells is refused by their late-bind marks until the window ends
              (`_end_bind_window` runs after this), so no other thread builds from a spell before its check.

        Args:
            window: The record of the window that committed, popped by `_finish_bind_window`.

        Returns:
            None.

        Raises:
            SpellbookValidationError: When a late-bound spell of the window is broken.
            Exception: A phase execution failure other than a verdict, as the phase runner raises it.

        Threading:
            Runs on the window's thread after the window's claims are released, holding the Book lock only for the
            snapshot; the phase runner and the incident recording run with no Book lock held, as the commit's
            validator called the runner. An admitted operation of the Book or a `cleanup_spell` may land between the
            commit and this; a spell it took away is not compiled.
        """
        late_bound = self._committed_late_binds(window)
        if not late_bound:
            return
        compile_error: Optional[SpellbookValidationError] = None
        uncompiled = [spell for spell in late_bound if spell.validation_result_phase4 is None]
        if uncompiled:
            try:
                # Serialized with a check and a conjure of this Book, beside other binds (GitHub #531, #503).
                with self._check_window(beside_binds=True):
                    self._run_post_conjure_structural_phases(uncompiled)
            except SpellbookValidationError as error:
                compile_error = error
        broken = [spell for spell in late_bound if spell.validation_result_phase4 is not None and spell.is_broken]
        if not broken and compile_error is not None:
            raise compile_error
        clean = [spell for spell in late_bound if spell.validation_result_phase4 is not None and not spell.is_broken]
        report = SpellbookValidationError(broken, preface=self._late_bind_broken_line(broken)) if broken else None
        self._record_late_bind_incidents(window.window_id, broken=broken, clean=clean, report=report)
        if report is not None:
            raise report from compile_error

    @staticmethod
    def _late_bind_broken_line(broken: Sequence[Spell]) -> str:
        """
        Internal

        The first line of the SpellbookValidationError a late bind raises when a spell it bound is broken.

        Contract:
            - One line: names each broken spell as "'<Name>' (spell_id <id>)", says it is bound but broken and that
              nothing was undone, and names the ways out - fix the cause the report shows, or dispose the spell with
              `cleanup_spell` and bind it again.

        Args:
            broken: The broken late-bound spells, at least one.

        Returns:
            str: The line, without a line break.
        """
        names = ", ".join(f"'{spell.spell_name}' (spell_id {spell.spell_id})" for spell in broken)
        if len(broken) == 1:
            return (
                f"{names} is bound but broken: its structural check failed after its bind committed and nothing was "
                "undone, so its melds raise this error. Fix the cause the report below names, or dispose it with "
                "cleanup_spell and bind it again."
            )
        return (
            f"{names} are bound but broken: their structural checks failed after their bind committed and nothing "
            "was undone, so their melds raise this error. Fix the causes the report below names, or dispose them "
            "with cleanup_spell and bind them again."
        )

    @staticmethod
    def _late_bind_broken_summary(spell: Spell) -> str:
        """
        Internal

        The summary of the `spell_broken` incident a late bind opens for a spell whose structural check failed.

        Contract:
            - Names the spell by name and spell_id; says it is bound but broken, its structural check having failed
              after its bind committed; and names the ways out: fix the cause and meld it (its next meld checks it
              again), run `validate_resolution()` when the fix does not touch it - such as disposing one of two
              competing providers (settled choice 11 of patch incidents_and_change_records_2026_12_15) - or dispose
              it with `cleanup_spell` and bind it again.

        Args:
            spell (Spell): The broken late-bound spell.

        Returns:
            str: The summary.
        """
        return (
            f"'{spell.spell_name}' (spell_id {spell.spell_id}) is bound but broken: its structural check failed "
            "after its bind committed. Fix the cause and meld it (its next meld checks it again); run "
            "validate_resolution() when the fix does not touch it, such as disposing one of two competing providers; "
            "or dispose it with cleanup_spell and bind it again."
        )

    @staticmethod
    def _late_bind_passed_summary(spell: Spell) -> str:
        """
        Internal

        The summary of the `validation_required` incident a late bind opens for a spell that passed its structural
        check.

        Contract:
            - Names the spell by name and spell_id; says it passed its structural check (Phases 1-4) and still owes
              its full check, which its next direct meld or a Nexus capability or codegen room's
              `devops_validate_pending` runs.

        Args:
            spell (Spell): The late-bound spell that passed.

        Returns:
            str: The summary.
        """
        return (
            f"'{spell.spell_name}' (spell_id {spell.spell_id}) was late-bound and passed its structural check "
            "(Phases 1-4); it still owes its full check, which its next direct meld or devops_validate_pending in a "
            "Nexus capability or codegen room runs."
        )

    def _record_late_bind_incidents(
            self,
            window_id: str,
            *,
            broken: Sequence[Spell],
            clean: Sequence[Spell],
            report: Optional[SpellbookValidationError],
    ) -> None:
        """
        Internal

        Record what a committed window's compile found: the late bind's incident producer (D1 of patch
        incidents_and_change_records_2026_12_15).

        Contract:
            - For each broken spell, in bind order: `spell_broken` (`_record_broken_spell_incident`) with the window's
              request id, naming the dependents `SpellSystemStates.dependents_of` finds for its lineage.
            - Then, for each clean spell bound resolvable, in bind order: `validation_required`
              (`_record_validation_required_incident`) with the window's request id. A version bound
              resolvable=False owes no full check and is skipped.
            - Documented best-effort (architecture_patch.md invariant 9): each spell's recording sits in its own
              broad `except`, so one failure - reaching a manager, a registry or RiskManager read, the root cause, the
              open, the post-open check - never stops the next spell's, and `_report_incident_failure` turns it into a
              note on `report`, the error the caller raises next, or an ERROR log line when there is none. Never
              swallowed, never replacing the caller's error.

        Args:
            window_id (str): The window's request id: the incidents' change id.
            broken (Sequence[Spell]): The window's broken late-bound spells, in bind order.
            clean (Sequence[Spell]): Its late-bound spells that passed, in bind order.
            report (Optional[SpellbookValidationError]): The error the compile raises next, or None.

        Returns:
            None.

        Threading:
            Runs on the window's thread holding no Book lock.
        """
        for spell in broken:
            try:
                self._record_broken_spell_incident(
                    spell,
                    summary=self._late_bind_broken_summary(spell),
                    change_id=window_id,
                    dependent_ids=self._spell_system_states.dependents_of((spell.spell_index.id,)),
                )
            except Exception as failure:
                # Documented best-effort recording (invariant 9): a note on the report, or an ERROR line.
                self._report_incident_failure(spell, failure, report, "_compile_committed_late_binds")
        for spell in clean:
            try:
                if spell.resolvable:
                    self._record_validation_required_incident(
                        spell,
                        summary=self._late_bind_passed_summary(spell),
                        change_id=window_id,
                    )
            except Exception as failure:
                # Documented best-effort recording (invariant 9): a note on the report, or an ERROR line.
                self._report_incident_failure(spell, failure, report, "_compile_committed_late_binds")

    def _classes_that_took(self, index_id: str) -> list[Spell]:
        """
        Internal

        Return the active, resolvable classes of any Book of the frame that are built directly with this index's class
        (GitHub #387).

        Contract:
            - The takers are `SpellSystemStates.takers_of`, each as the Spell its owner Book holds under its current
              version; one with no owner or a non-resolvable version is left out.
            - Reads only, another Book's map by one `dict.get`.

        Args:
            index_id (str): The class's SpellIndex id.

        Returns:
            list[Spell]: The takers, in the order of their index ids.

        Raises:
            RuntimeError: If the frame's registry has been cleaned.
        """
        states = self._spell_system_states
        takers: list[Spell] = []
        for taker_id in sorted(states.takers_of(index_id)):
            state = states.get_by_index_id(taker_id)
            current = None if state is None else state.current_spell_id
            if current is None:
                continue
            owner = self._spell_id_registry.owner_of(current)
            taker = None if owner is None else owner._spells_by_id.get(current)
            if taker is not None and taker.resolvable:
                takers.append(taker)
        return takers

    def _record_cleanup_incidents(
            self,
            takers: Sequence[Spell],
            removed_name: str,
            removed_spell_id: str,
            change_id: str,
    ) -> None:
        """
        Internal

        Open or refresh the `validation_required` incident of each class that takes a class this Book just removed:
        the cleanup's incident producer (GitHub #387, design D25).

        Contract:
            - `_record_validation_required_incident` with the cleanup's change id, pinned to each taker's owner Book;
              a taker cleaned meanwhile is left out.
            - The next passing check of the class resolves it: a missing input is legal, so a class that now only
              lacks one passes. What was built before stays usable.
            - Documented best-effort (invariant 9): each class's recording sits in its own broad `except`, so one
              failure never stops the next, and `_report_incident_failure` logs it.

        Args:
            takers (Sequence[Spell]): The classes, from `_classes_that_took`.
            removed_name (str): The removed class's name.
            removed_spell_id (str): The removed version's spell id.
            change_id (str): The cleanup's operation id.

        Returns:
            None.

        Threading:
            Runs on the cleanup's thread holding no Book lock.
        """
        for taker in takers:
            try:
                if not taker.cleaned:
                    self._record_validation_required_incident(
                        taker,
                        summary=(
                            f"'{taker.spell_name}' (spell_id {taker.spell_id}) takes '{removed_name}' (spell_id "
                            f"{removed_spell_id}), which cleanup_spell removed; it still owes its full check without "
                            "it, which its next direct meld or devops_validate_pending in a Nexus capability or "
                            "codegen room runs."
                        ),
                        change_id=change_id,
                    )
            except Exception as failure:
                # Documented best-effort recording (invariant 9): an ERROR line.
                self._report_incident_failure(taker, failure, None, "_dispose_spell")

    def _record_broken_spell_incident(
            self,
            spell: Spell,
            *,
            summary: str,
            change_id: str,
            dependent_ids: Iterable[str],
    ) -> None:
        """
        Internal

        Open or refresh the `spell_broken` incident of a spell this Book's late bind or notch found broken, then run
        the post-open check: the producer protocol (D0 of patch incidents_and_change_records_2026_12_15) for one
        broken spell.

        Contract:
            - Reaches the frame's IncidentManager and RiskManager through its DevOps manager
              (`_get_required_devops_manager`), which raises instead of returning None.
            - Every argument is computed before the open, which calls nothing outside the IncidentManager: the Book
              the incident is pinned to (`_incident_spellbook_id` of the spell's lineage), the dependents and the root
              cause (`IncidentManager.root_cause_of(spell)`, a static read of the spell's Phase-4 errors).
            - Dependents: one (owner Book, lineage) pair per id of `dependent_ids`, in sorted order, each pinned to
              its own Book (`_incident_spellbook_id`), kept only when that lineage has an open reason in that Book
              (`RiskManager.lineage_has_open_reason`), so a consumer with nothing pending is never named.
            - Opens with `change_id`, no `found_by`, and the Book's root conduit as its only conduit.
            - Then the post-open check (`_settle_incident_if_nothing_left_to_check`).
            - Raises whatever any of it raises; the producers catch it (documented best-effort, invariant 9).

        Args:
            spell (Spell): The broken spell.
            summary (str): The incident's one-line summary.
            change_id (str): The change that surfaced the failure: the window's or the NOTCH request id.
            dependent_ids (Iterable[str]): Spell-index ids downstream of the spell: `dependents_of` at a late bind,
                what the seam's marking returned at a notch.

        Returns:
            None.

        Raises:
            Exception: Whatever reaching the managers, the reads or the open raises.

        Threading:
            Holds no Book lock: the registry reads take the registry lock, the RiskManager reads its own lock, and
            the IncidentManager's lock is a leaf.
        """
        devops = self._get_required_devops_manager()
        risk_manager = devops.risk_manager
        incident_manager = devops.incident_manager
        lineage_id = spell.spell_index.id
        spellbook_id = self._incident_spellbook_id(lineage_id)
        dependents: list[tuple[str, str]] = []
        for index_id in sorted(dependent_ids):
            dependent_spellbook_id = self._incident_spellbook_id(index_id)
            if risk_manager.lineage_has_open_reason(dependent_spellbook_id, index_id):
                dependents.append((dependent_spellbook_id, index_id))
        root_cause_code, root_cause_details = incident_manager.root_cause_of(spell)
        incident_manager.open_broken_spell_incident(
            spellbook_id=spellbook_id,
            spell_index_id=lineage_id,
            spell_id=spell.spell_id,
            spell_name=spell.spell_name,
            summary=summary,
            root_cause_code=root_cause_code,
            root_cause_details=root_cause_details,
            change_id=change_id,
            found_by=None,
            conduit_ids=(self._get_required_conduit_surface()._id,),
            dependents=dependents,
        )
        self._settle_incident_if_nothing_left_to_check(risk_manager, incident_manager, spellbook_id, lineage_id)

    def _record_validation_required_incident(self, spell: Spell, *, summary: str, change_id: str) -> None:
        """
        Internal

        Open or refresh the `validation_required` incident of a version this Book's late bind or notch made active
        and did not find broken, then run the post-open check: the producer protocol (D0 of patch
        incidents_and_change_records_2026_12_15) for one version that still owes its full check.

        Contract:
            - Reaches the managers as `_record_broken_spell_incident` does; pins the incident to the owner Book of
              the spell's lineage (`_incident_spellbook_id`); opens with `change_id` and the Book's root conduit.
            - Then the post-open check (`_settle_incident_if_nothing_left_to_check`): a version with nothing left to
              check - fully melded inside its window - has its incident settled at once.
            - The caller skips a version bound resolvable=False, which owes no full check.
            - Raises whatever any of it raises; the producers catch it (documented best-effort, invariant 9).

        Args:
            spell (Spell): The version that still owes its full check.
            summary (str): The incident's one-line summary.
            change_id (str): The window's or the NOTCH request id.

        Returns:
            None.

        Raises:
            Exception: Whatever reaching the managers, the reads or the open raises.

        Threading:
            Holds no Book lock (as `_record_broken_spell_incident`).
        """
        devops = self._get_required_devops_manager()
        risk_manager = devops.risk_manager
        incident_manager = devops.incident_manager
        lineage_id = spell.spell_index.id
        spellbook_id = self._incident_spellbook_id(lineage_id)
        incident_manager.open_validation_required_incident(
            spellbook_id=spellbook_id,
            spell_index_id=lineage_id,
            spell_id=spell.spell_id,
            spell_name=spell.spell_name,
            summary=summary,
            change_id=change_id,
            conduit_ids=(self._get_required_conduit_surface()._id,),
        )
        self._settle_incident_if_nothing_left_to_check(risk_manager, incident_manager, spellbook_id, lineage_id)

    def _incident_spellbook_id(self, index_id: str) -> str:
        """
        Internal

        Return the id of the Book an incident about the lineage `index_id` is pinned to.

        Contract:
            - The lineage's owner Book (`SpellSystemStates.owner_spellbook_id`), or this Book's id when the registry
              records no owner for it (D0 of patch incidents_and_change_records_2026_12_15).

        Args:
            index_id (str): The lineage (SpellIndex id).

        Returns:
            str: The Book's public id.

        Raises:
            RuntimeError: If the frame's registry has been cleaned.
        """
        owner_spellbook_id = self._spell_system_states.owner_spellbook_id(index_id)
        return owner_spellbook_id if owner_spellbook_id is not None else self._id

    @staticmethod
    def _settle_incident_if_nothing_left_to_check(
            risk_manager: RiskManager,
            incident_manager: IncidentManager,
            spellbook_id: str,
            lineage_id: str,
    ) -> None:
        """
        Internal

        The producers' post-open check: settle an incident whose lineage has nothing left to check in its Book.

        Contract:
            - When the lineage has no open reason in the Book (`RiskManager.lineage_has_open_reason`), hands the
              IncidentManager the announcement it missed (`on_lineage_settled(<Book>, <lineage>, "validated")`): a
              settlement announced between the producer's check and its open is applied here, so every open incident
              keeps an open reason in its Book (architecture invariant 2).
            - Otherwise changes nothing.

        Args:
            risk_manager (RiskManager): The frame's RiskManager.
            incident_manager (IncidentManager): The frame's IncidentManager.
            spellbook_id (str): The Book the incident is pinned to.
            lineage_id (str): The incident's lineage.

        Returns:
            None.

        Raises:
            Exception: Whatever the RiskManager read or the settlement raises.
        """
        if not risk_manager.lineage_has_open_reason(spellbook_id, lineage_id):
            incident_manager.on_lineage_settled(spellbook_id, lineage_id, risk_manager.LINEAGE_SETTLED_VALIDATED)

    def _report_incident_failure(
            self,
            spell: Spell,
            failure: Exception,
            error: Optional[BaseException],
            method_name: str,
    ) -> None:
        """
        Internal

        Report a failure to record a producer's incident, without swallowing it and without replacing the producer's
        own error.

        Contract:
            - The line: "The incident for '<Name>' (spell_id <id>) could not be recorded: <type>: <message>". The
              name and spell id stay readable after a Spell's cleanup, so the line can always be built.
            - With `error` - the error the producer raises next - the line is added to it as a note, and the error is
              raised by the producer exactly as before.
            - Without one, the line is logged at ERROR with the failure's traceback through the Book's logger.

        Args:
            spell (Spell): The spell whose incident could not be recorded.
            failure (Exception): What the recording raised.
            error (Optional[BaseException]): The producer's own error, or None when it raises nothing.
            method_name (str): The producer's method, for the log line.

        Returns:
            None.
        """
        line = (
            f"The incident for '{spell.spell_name}' (spell_id {spell.spell_id}) could not be recorded: "
            f"{type(failure).__name__}: {failure}"
        )
        if error is not None:
            error.add_note(line)
        else:
            self._logger.error(line, method_name, exc_info=failure)

    @staticmethod
    def _release_unwound_gate(gate_controller: CreationGateController, index_id: str) -> None:
        """
        Internal

        Unregister and clean the creation gate registered under an index that ends.

        Contract:
            - The frame's controller owns a spell-index gate until it is unregistered; this takes it out
              (`unregister_spell_index_gate`) and cleans it, since no one else owns it after. Nothing to do when no
              gate is registered under the id (an automatic world registers none, and a second call finds none).
            - Two callers, when no meld can hold the gate: `_destroy_spell_index`, for the gate of every index whose
              lineage ends (spell_cleanup_route_2026_11_30, 0.2.8318): the index moves re-point a moved version to
              its new index's gate first, a parked version never reaches a meld door, and a meld racing the
              retirement of its own version is lifecycle misuse, loud by the gate's contract. And the Book's
              teardown, for every index it ends (`_release_index_gate_for_teardown` from `_cleanup_spells`; C10 of
              GitHub #209, 0.2.8331), after the root's teardown closed the gate and gave the melds inside up to one
              second (`Conduit._close_gates_for_teardown`). Its name keeps the word from its first caller, the undo
              of a refused late-bind window (#330), retired at 0.2.8328 (#362).

        Args:
            gate_controller: The frame's CreationGateController the owner stamps used.
            index_id: The index id the gate is registered under.

        Returns:
            None.
        """
        gate = gate_controller.get_spell_index_gate(index_id)
        if gate is None:
            return
        gate_controller.unregister_spell_index_gate(index_id)
        gate.cleanup()

    def _stage_spell_for_structural_phases(self, spell: Spell) -> None:
        """
        Internal

        Stage `spell` on the current thread's bind window and push the window's
        staged binding keys onto its session. The commit compiles nothing
        (`ChangeControlManager._default_structural_validator` returns for every
        transaction type since 0.2.8334; a bind compiles nothing at its commit
        since #362, 0.2.8328): the staged keys feed the commit's dirty marker
        (`_default_dirty_marker`). After conjure the window's late binds are
        compiled right after its commit, at the window's end
        (`_compile_committed_late_binds`); before conjure, conjure's structural
        run covers them. A notch does not stage: its entry checks the version it
        makes active itself, inside the held window, every time (`_notch_spell`
        with `validate` True), and a version that fails stays active and broken
        (C15 of #209, 0.2.8334).

        Corrected 0.2.8335 (patch incidents_and_change_records_2026_12_15, G):
        this said the commit runs the structural phases on the staged spell and
        that the notch's entry runs them only for a never-compiled member,
        refusing the notch when they fail; neither held. The window is the
        current thread's record (`_current_bind_window`; C16 of GitHub #209),
        not a Book-level collection, and the frame key the Book used to collect
        beside it had no reader.

        Used by the active bind path.

        Args:
            spell (Spell): The spell to stage.

        Returns:
            None.

        Raises:
            RuntimeError: When this thread holds no bind window of this Book - a
                Melder defect (`_current_bind_window`).
        """
        self._current_bind_window().stage(spell)
        self._try_update_staged_binding_keys()

    def _try_update_staged_binding_keys(self) -> None:
        """
        Internal

        Update staged binding keys for an active bind transaction.

        Purpose:
            Refresh staged binding metadata with the normalized keys for spells
            bound during the active change-control bind transaction.
        Contract:
            - No-op if this thread holds no bind session of this Spellbook.
            - No-op if the window has no staged spell to report.
            - Uses the current window's record - the one filed under the
              session's request id - as the source of truth (0.2.8335, C16 of
              GitHub #209; until then a Book-level list every window shared).
        Returns:
            None.
        Raises:
            RuntimeError: If the Spellbook has been cleaned, or the session has
                no window record (a Melder defect, `_bind_window_for_request`).
        Threading:
            Reads the record under the Spellbook lock; change-control
            update is performed without the Spellbook lock.
        """
        session = self._get_required_transaction_mediator().get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.BIND,
        )
        if session is None:
            return
        pending_spells = self._bind_window_for_request(session.request.request_id).staged_spells
        if not pending_spells:
            return
        binding_keys: list[tuple[str, str]] = []
        seen_keys: set[tuple[str, str]] = set()
        for spell in pending_spells:
            key = spell.key
            if key in seen_keys:
                continue
            seen_keys.add(key)
            binding_keys.append(key)
        self._get_required_transaction_mediator().update_transaction_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.BIND,
            binding_keys=binding_keys,
        )

    def _try_update_staged_contract_keys(self, conduit_id: str) -> None:
        """
        Internal

        Update staged contract keys for an active link transaction.

        Purpose:
            Refresh staged contract metadata for a peer conduit after contract
            changes are applied to the contracted spell maps.
        Contract:
            - No-op if no change transaction is active, or it is not a link request.
            - Replaces contract keys for the supplied conduit id while preserving
              staged keys for other peers.
            - No-op if conduit_id is empty.
        Args:
            conduit_id:
                Peer conduit id whose contract keys should be refreshed.
        Returns:
            None.
        Raises:
            RuntimeError: If the Spellbook has been cleaned.
        Threading:
            Captures current contracted lookup keys under the Spellbook lock
            and uses mediator-owned session metadata as the source of truth for
            the currently staged contract keys.
        """
        if not conduit_id:
            return
        lookup_keys: list[tuple[str, str]] = []
        with self._lock:
            if self._lookup_contracted_spells is not None:
                lookup_map = self._lookup_contracted_spells.get(conduit_id)
                if lookup_map:
                    lookup_keys = list(lookup_map.keys())
        session = self._get_required_transaction_mediator().get_session_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.LINK,
        )
        if session is None:
            return
        existing_keys = session.staged.contract_keys
        filtered_keys = [key for key in existing_keys if key[2] != conduit_id]
        for frame_key, binding_key in lookup_keys:
            filtered_keys.append((frame_key, binding_key, conduit_id))

        self._get_required_transaction_mediator().update_transaction_for_identity(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.LINK,
            contract_keys=filtered_keys,
        )

    def _mark_for_change(self, *, arrived: Iterable[Spell] = (), departed: Iterable[Spell] = ()) -> None:
        """
        Internal

        Mark every class of this Book that classes arriving or leaving can break or free (GitHub #531).

        Purpose:
            The one announcement of a change: every way a class comes into or goes out of this Book's view ends here,
            so no operation picks its own marks and misses a reader.

        Contract:
            - Only after conjure, and only while the registry lives; an arriving parked version isn't announced.
            - Called by the operation that changed the maps, once they and the index are settled, with the Book lock
              free; a failure is logged and raised.
            - The registry marks the readers of the classes' address names, of the classes themselves and everything
              built on those, and retires their verdicts (`SpellSystemStates.mark_readers_of_change`).

        Args:
            arrived: Classes now in view.
            departed: Classes that left view, still whole enough to name.

        Returns:
            None.

        Raises:
            Exception: Whatever the registry raises, logged first.

        Threading:
            Takes the registry lock.
        """
        if not self._conjured:
            return
        states = self._spell_system_states
        # The frame's registry, which a frame's teardown can end before this Book.
        if states.cleaned:
            return
        came = [spell for spell in arrived if spell.spell_index.selected_spell_id == spell.spell_id]
        gone = list(departed)
        if not came and not gone:
            return
        try:
            states.mark_readers_of_change(
                spellbook_id=self._id,
                arrived_keys=self._address_names(came),
                departed_keys=self._address_names(gone),
                changed_index_ids={spell.spell_index.id for spell in came + gone},
                visible_spell_ids=self._spell_id_pool,
            )
        except Exception as error:
            self._logger.error(f"Failed to mark what reads a change: {error}", "_mark_for_change", exc_info=True)
            raise

    @staticmethod
    def _address_names(spells: Iterable[Spell]) -> set[str]:
        """
        Return the names under which these classes are taken: each one's frame name, and a framed class's own name.

        Args:
            spells: The classes.

        Returns:
            set[str]: The names that readers watch.
        """
        names: set[str] = set()
        for spell in spells:
            if spell.key[0]:
                names.add(spell.key[0])
            type_key = CompilerPhase3._hidden_type_key(spell)
            if type_key is not None:
                names.add(type_key)
        return names

    def _mark_collection_dependents_dirty(
            self,
            frame_keys: set[str],
            *,
            borrowed_copy: bool = False,
            departed_copy: bool = False,
    ) -> None:
        """
        Internal

        Mark list[Frame] consumers dirty for this Spellbook after binding changes.

        Args:
            frame_keys: Frame keys whose collection membership changed.
            borrowed_copy: Whether a borrowed copy arrived under them, which marks the consumers of a single need too,
                since it may give them a second provider (#581).
            departed_copy: Whether a borrowed copy under them left, which marks only the consumers that two providers
                made ambiguous (#581).
        Returns:
            None.
        Raises:
            RuntimeError: If the spell system state is unavailable.
        """
        if not frame_keys:
            return
        if self._spell_system_states is None:
            self._logger.error("SpellSystemStates unavailable for revalidation", "_mark_collection_dependents_dirty")
            raise RuntimeError("SpellSystemStates unavailable for revalidation.")
        try:
            self._spell_system_states.mark_collection_dependents_dirty(
                spellbook_id=self._id,
                frame_keys=frame_keys,
                borrowed_copy=borrowed_copy,
                departed_copy=departed_copy,
            )
        except Exception as e:
            self._logger.error(
                f"Failed to mark collection dependents dirty: {e}",
                "_mark_collection_dependents_dirty",
                exc_info=True,
            )
            raise

    def _mark_contract_dependents_dirty(self, contract_keys: set[tuple[str, str]]) -> None:
        """
        Internal

        Mark this Book's SpellContract consumers of `contract_keys` for revalidation after a contracted copy changed.

        Purpose:
            Rule 2 of contract_recheck_on_notch_2026_10_16: a satisfied SpellContract is not checked on every meld.
            Instead every change of an active contracted (borrowed) copy - a lender's notch and notch back, a parked
            or reactivated version-anchored copy, an add, a removal, an index unlink or destroy, a contract clear -
            marks the consumers of the copy's key, so their next meld reruns phases 1-4 and rebuilds against the copy
            now active, or asks for the value when there is none (0.2.8367, GitHub #532; until then it failed there,
            also with an override). Mark only: objects already built keep their provider.

        Contract:
            - A no-op for no keys. Otherwise one `SpellSystemStates.mark_contract_dependents_dirty` call for this
              Book, which gates the consumers (`contract_unvalidated`) and walks on to what depends on them. Then one
              `mark_dependents_on_borrowed_consumers` call, for what this Book builds on consumers that it has
              borrowed (0.2.8367, GitHub #532).
            - The five contracted-map mutators call it after releasing the Book lock, and only once the Book has
              conjured: before conjure, conjure runs phases 1-4 for every spell anyway.

        Args:
            contract_keys: The normalized `(frame_key, binding_key)` keys of the copies that changed.

        Returns:
            None.

        Raises:
            RuntimeError: If the spell system state is unavailable.
            Exception: Whatever the registry raises, after logging it; the map change the mark follows stays
                published.

        Threading:
            Called with the Book lock free. The registry lock it takes is never held while a Book, ward, contract
            or conduit lock is taken (registry -> state -> RiskManager), so no lock-order cycle can close.
        """
        if not contract_keys:
            return
        if self._spell_system_states is None:
            self._logger.error("SpellSystemStates unavailable for revalidation", "_mark_contract_dependents_dirty")
            raise RuntimeError("SpellSystemStates unavailable for revalidation.")
        try:
            self._spell_system_states.mark_contract_dependents_dirty(
                spellbook_id=self._id,
                contract_keys=contract_keys,
            )
            self._spell_system_states.mark_dependents_on_borrowed_consumers(
                spellbook_id=self._id,
                contract_keys=contract_keys,
                visible_spell_ids=self._spell_id_pool,
            )
        except Exception as e:
            self._logger.error(
                f"Failed to mark contract dependents dirty: {e}",
                "_mark_contract_dependents_dirty",
                exc_info=True,
            )
            raise

    def add_bind_hooks(
            self,
            *,
            pre: Optional[Sequence[Callable[[Any], object]]] = None,
            activation: Optional[Sequence[Callable[[Spell], object]]] = None,
            post: Optional[Sequence[Callable[[Spell], object]]] = None,
    ) -> None:
        """
        Register ordered callbacks for this Spellbook's binding lifecycle.

        Purpose:
            Check incoming references, customize newly constructed Spell definitions
            and observe completed registrations through the canonical bind paths.

        Contract:
            - Appends each supplied sequence; validates all items before changing
              any stage. None and empty sequences add nothing. Repeated callables
              are repeated registrations, executed in registration order.
            - Pre receives the original reference and rejects by raising. Activation
              receives the actual new Spell before profile completion/publication.
              Post receives that Spell after active registration or inactive parking.
            - Callbacks are synchronous; return values are ignored. These callbacks
              are separate from bind's pre_hooks/activation_hooks/post_hooks kwargs,
              which configure later application-object creation during Meld.
            - Setup is allowed on a live book before or after conjure, independently
              of configuration freeze. Each bind retains one callback set; updates
              during a callback affect subsequent binds, including nested binds.
            - Post is not an outer-transaction commit notification. A later failure
              can abort that envelope; callback effects have no automatic rollback.
            - Hooks belong only to this Book, including when configuration is shared.
              Preset books start empty. Cleanup releases callbacks without disposing
              them. Crystallizer records stage presence, never callback code.

        Args:
            pre: Reference-checking callback sequence; reject by raising.
            activation: Callback sequence receiving the actual new Spell definition.
            post: Callback sequence receiving a completed active or parked binding.

        Threading:
            Registry replacement and marker refresh serialize on the owned Bind.
            Callback execution holds no Bind construction lock. Existing transaction
            rules still govern nested and concurrent bind operations.

        Returns:
            None.

        Raises:
            TypeError: If a supplied item is not callable.
            RuntimeError: If this Book has been cleaned.

        Examples:
            book.add_bind_hooks(pre=[check_reference], activation=[configure_spell])
        """
        self.check_cleaned()
        self._bind.add_hooks(pre=pre, activation=activation, post=post)

    def clear_bind_hooks(self) -> None:
        """
        Remove all registration hooks from this Spellbook's future binds.

        Contract:
            Existing in-flight binds retain their captured callbacks. Leaves Meld
            creation hooks and already registered Spells unchanged. Refreshes the
            recorded Book twin when applicable; clearing an empty registry is a
            no-op. Releases references without disposing user callback objects.

        Returns:
            None.

        Raises:
            RuntimeError: If this Book has been cleaned.
        """
        self.check_cleaned()
        self._bind.clear_hooks()

    def _emit_bind_hook_presence(self) -> None:
        """
        Refresh the complete recorded Book twin after bind-hook registration changes.

        Contract:
            Called under Bind's registry lock; acquires no Book map lock. Before
            origin-bearing configuration freeze, conjure will perform the first
            emission. Later changes reuse the same producer and replace the whole
            twin so configuration and existing Meld/Conduit markers survive.
            Inactive recorders and automatic frames allocate no twin payload.

        Returns:
            None.
        """
        if (
                self._configuration_locked
                and self._crystallizer.activated
                and self._is_dynamic_posture()
        ):
            self._configuration._emit_spellbook_twin_when_recording(
                self._id,
                self._aetheric_frame_name,
                True,
                origin_bind_hook_names=self._bind.get_hook_names(),
            )

    def bind_inactive(
            self,
            *,
            spell: Any,
            spell_index: SpellIndex,
            existence: Union[str, Existence],
            permissions: Union[str, Permissions] = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            disposal_method_names: Optional[Sequence[str]] = None,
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

        Bind a spell as an INACTIVE member of an existing owned `spell_index`.

        Purpose:
            Stage a spell off the resolution surface so a later `notch` can
            promote it. The spell is created (the `Bind` component mints its own
            fresh index), its spell_id claimed in the spell-id registry like any
            bind's (0.2.8327, GitHub #361), parked into `_inactive_spells` with
            existence kept in `_spell_ids` and `_active = False`, then folded onto the caller
            provided `spell_index` via `_apply_add_to_index` (which repoints the
            spell's index to the target and destroys the throwaway fresh index).
            The parked spell is inert and unmeldable until `notch_spell` promotes
            it.

        Contract:
            - Requires an active binding transaction and a dynamic Spellbook
              posture.
            - Refuses a target that `bind` refuses, and a world that isn't
              dynamic, before a transaction opens or a hook runs (0.2.8355,
              GitHub #472; until then the pre and activation hooks ran first).
            - `spell_index` must be an index this Spellbook owns (its selected
              member id is in `_spell_ids`) and must admit the version
              (`SpellIndex.check_admits`): every version of an index is bound
              the way its first version was - the same kind of spellframe
              (none, a string category, a Protocol) and the same address
              (spellframe and binding name, case-insensitive). Stage an edited
              class with the index's spellframe and binding_name; a renamed
              class or a new binding name is a new spell (2026-10-25,
              STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
              The index's liveness, its ownership, then the binding are checked
              right after the spell_id collision check, before the hooks and any
              registration, so a refusal leaves nothing registered and a retry is
              not refused as a collision.
            - Performs no active-map registration and claims no binding
              signature; the spell stays inactive until notched.
            - Inside its transaction, once the version is registered, borrowers that
              follow the target index are told of it, a parked copy per borrower,
              when the lender hands it over (`ConduitWard._emit_index_member_added`,
              #572, D90). A borrower's link change waits for that: until GitHub #623
              the hand-over came after the transaction, and an unlink in between found
              a loan with no copy and left the copy behind.
            - Resolves disposal metadata once using the same ordered group
              composition as active bind; staging does not change the index's selection.
            - Runs this Book's captured bind callbacks: pre on the input,
              activation on the new Spell, and post after parking on the final
              target index. Post precedes outer transaction commit. Later notch
              does not rerun bind activation. Callback failures stop later stages.

        Args:
            spell (Any):
                The class, function, lambda, or existing object to register.
            spell_index (SpellIndex):
                The already-owned index to attach the inactive spell to.
            existence (Union[str, Existence]):
                Lifecycle scope for the spell.
            permissions (str | Permissions):
                Permission level exposed to other conduits.
            spellframe (Any):
                Logical interface/frame grouping key.
            binding_name (Optional[str]):
                Secondary disambiguation key within the frame.
            disposal_method_names (Optional[Sequence[str]]):
                Ordered per-spell candidates, combined with configured book candidates.
                The complete matching book block comes last by default, first with
                enforce_priority_disposal_methods=True. Shared names belong to that block
                in both modes; spell-only names keep their supplied order. Missing names
                are skipped and duplicates run once. Empty input still permits book methods.
            profile (str):
                Spell profile family to attach after bind completion.
            resolvable (bool):
                Native capability of this parked version, independent of index selection.
                Defaults to True; False retains existing naming and lifecycle restrictions.
            block_index (bool):
                Block the spell's SpellIndex from lending as it is bound (#569): no link gets any version of it until
                `unblock_spell_index`. Default False.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]):
                Pool policy of an `Existence.managed_spell_quantity` binding: elastic (default),
                limited_quantity or queue - a ManagedSpellMode member or its name.
            managed_spell_limit (Optional[int]):
                elastic: the most idle objects kept (default 256); limited_quantity and queue: the
                most objects alive at once (required). An int >= 1.
            managed_spell_timeout_seconds (Optional[float]):
                queue only, required there: how long a lease waits for a release before it raises.
            managed_spell_reset_methods (Optional[Sequence[str]]):
                Names of zero-argument methods of the class run, in order, on every release.
                The managed options must stay None on any other existence; they are settings
                of the spell, not part of its spell_id (0.2.8254).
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
            SpellIdCollisionError:
                If the object is already registered: a Spellbook of this Book's
                uniqueness scope owns a version under its spell_id, active or
                parked, conjured or not - this Book included (0.2.8327, GitHub
                #361; until then another Book's versions counted only once it
                was conjured). A `RuntimeError` whose `spell_id` names it, its
                message unchanged (0.2.8324, GitHub #356); `registered_spell_id`
                asks first, without binding.
            RuntimeError:
                If the Spellbook is not in a dynamic posture, `spell_index` is not
                owned here ("... is not owned by this spellbook ...", raised before
                anything is registered), or `spell_index` has been cleaned.
            TypeError:
                If the target is a bool, a number, a text or bytes, resolvable is not a
                bool or the target violates Bind admission rules, including a managed
                option of the wrong type or a managed non-class.
            ValueError:
                If the target is None, a managed option is malformed or set on another
                existence, or the version is bound another way than `spell_index`'s versions
                (`SpellIndex.check_admits`: the message names both bindings and
                the remedy; nothing is registered).
            HookExecutionError:
                A Book bind callback failed. Activation failure cleans its
                unpublished allocation; post failure does not undo registration.
            RuntimeError:
                When MutationResearch refused to record the version. It's staged
                all the same, and the message says so and what to do (0.2.8367,
                GitHub #402). Inside an outer bind window, this comes at that
                window's exit.
            RuntimeError:
                When a conduit that borrows all from this one couldn't be given
                the version. The version stays bound, and the transaction ends
                as it would have.
        """
        self.check_cleaned()
        self._refuse_unbindable_target(spell, "bind_inactive")
        if not self._is_dynamic_posture():
            raise RuntimeError(
                "bind_inactive requires a dynamic Spellbook posture. Build the "
                "frame configuration with system_state=dynamic before staging an "
                "inactive spell for later notch activation."
            )
        # The staging transaction lives directly in this method. Conduit
        # .bind_inactive delegates here without holding a window of its own,
        # so `bind_inactive` opens the bind window and runs the inactive
        # registration inside it end to end. If a bind session is already
        # active on this thread the mediator joins it instead of opening a
        # second root.
        with self.transaction(
                "bind",
                metadata=self._build_bind_transaction_metadata(
                    origin_surface="spellbook.bind_inactive",
                    conduit_id=None,
                    scope_keys=None,
                    scope_hashes=None,
                    binding_keys=None,
                ),
        ):
            new_spell: Optional[Spell] = None
            registration_started = False
            claimed = False
            try:
                permissions_enum = EnumHelpers.convert_enum_and_check(permissions, Permissions)
                existence_enum = EnumHelpers.convert_enum_and_check(existence, Existence)
                bind_hooks = self._bind.capture_hooks()
                new_spell = self._bind.bind(
                    permissions=permissions_enum,
                    spell=spell,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    profile=profile,
                    resolvable=resolvable,
                    managed_spell_mode=managed_spell_mode,
                    managed_spell_limit=managed_spell_limit,
                    managed_spell_timeout_seconds=managed_spell_timeout_seconds,
                    managed_spell_reset_methods=managed_spell_reset_methods,
                    managed_spell_baseline_idle=managed_spell_baseline_idle,
                    managed_spell_stretch_percent=managed_spell_stretch_percent,
                    managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
                    managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
                    managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
                    _lifecycle_hooks=bind_hooks,
                    existence=existence_enum,
                    aetheric_frame=self._aetheric_frame_name,
                    configured_disposal_method_names=(
                        self._configuration.get_property("disposal_method_names")
                        if self._configuration.has_property("disposal_method_names") else None
                    ),
                    disposal_method_names=disposal_method_names,
                    enforce_priority_disposal_methods=self._configuration.get_property(
                        "enforce_priority_disposal_methods"
                    ),
                    # Owner ruling 2026-07-19: non-hook bind kwargs thread into
                    # Spell's construction (its native **kwargs metadata channel).
                    **{
                        key: value for key, value in kwargs.items()
                        if key not in ("pre_hooks", "activation_hooks", "post_hooks")
                    },
                )

                # The duplicate spell-ID guard (GitHub #356) is the spell-id registry's claim (0.2.8327, GitHub #361):
                # one atomic step records this Book as the id's owner or names the Book that holds it, so of two Books
                # binding one object at once exactly one registers it, before conjure or after.
                self._claim_spell_id_or_refuse(new_spell.spell_id, "bind_inactive")
                claimed = True

                # The index this version joins must be live, this Book's, and admit the version - bound the way the
                # index's first version was (2026-10-25, STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
                # All three are checked here, before the hooks and the registration below, so a refusal leaves
                # nothing registered (the handler retires the unpublished Spell and its fresh index) and a retry is
                # not refused as a spell_id collision. Until then another Book's index was refused only by
                # `_apply_add_to_index`, after the registration, which left the version parked here.
                spell_index.check_cleaned()
                if spell_index.selected_spell_id not in self._spell_ids:
                    self._logger.error(
                        f"bind_inactive: target index {spell_index.id} is not owned by this spellbook.",
                        "bind_inactive",
                        exc_info=True,
                    )
                    raise RuntimeError(
                        f"bind_inactive: target index {spell_index.id} is not owned by this spellbook; stage a "
                        "version only onto an index this Spellbook owns (call bind_inactive through the conduit of "
                        "the Spellbook that owns the index)."
                    )
                spell_index.check_admits(new_spell, verb="bind_inactive")
                if block_index and spell_index._lending_rule is LendingRule.whitelisted:
                    raise RuntimeError(
                        f"SpellIndex {spell_index.id} is whitelisted as a whole; take that off with "
                        "unwhitelist_spell_index first."
                    )

                self._add_hooks_to_spell(new_spell, **kwargs)
                # Inactive pathing: route the registration setters to the inactive
                # surface instead of the active one. The SpellIndex records the
                # spell as a member (no active select); the Spellbook parks it in
                # _inactive_spells and keeps existence in _spell_ids. No id-pools,
                # no _lookup_spells, no _spells[index], no binding-signature claim
                # -- the spell is inert/unmeldable until notch_spell promotes it.
                inactive_index = new_spell.spell_index
                inactive_index.add_member(new_spell.spell_id)
                self._inactive_spells[new_spell.spell_id] = new_spell
                registration_started = True
                new_spell._active = False
                # Dynamic posture is a Spellbook/frame property, not a per-conduit
                # one, and no conduit exists here (pre-conjure). Stamp it from the
                # Spellbook so the parked spell is invalidation-eligible when a later
                # notch promotes it -- without attaching a conduit or invalidating it.
                new_spell._dynamic_environment = True
                # If a conduit already exists (post-conjure bind_inactive), follow the
                # same conduit wiring an active bind does so the parked spell owns a
                # CreationContextFactory. Pre-conjure inactive spells have no conduit
                # yet; they are wired at conjure like pre-conjure active spells
                # (SpellbookCreationSystem.define_conduit_into_spells stamps
                # `_inactive_spells` with this same stamp since 0.2.8248; before it,
                # conjure walked only the active spells and left them unwired).
                if self._conjured and self._conduit is not None:
                    conduit = self._get_required_conduit_surface()
                    caching_enabled = self._resolve_system_caching_enabled()
                    new_spell._add_owned_conduit(
                        conduit._id,
                        conduit._name,
                        conduit._creations,
                        dynamic_environment=conduit.__dynamic_environment__,
                        creation_gate_controller=conduit._creation_gate_controller,
                        caching_enabled=caching_enabled,
                    )
                if self._spell_ids is not None:
                    self._spell_ids.add(new_spell.spell_id)
                # Fold the parked spell from its own fresh index onto the caller's
                # target index (membership-only move; destroys the emptied source).
                self._apply_add_to_index(spell=new_spell, target_index=spell_index)
                # Staged binds are binds: they count toward the conjure
                # configuration-discipline evidence, and they map custody
                # the same way an active bind does (custody always; the
                # parked member seeds nothing until a notch promotes it).
                # Posture is already enforced above - this path is
                # structurally dynamic-only.
                if self._configuration is not None and not self._configuration._frozen:
                    self._binds_before_configuration_count += 1
                if self._crystallizer.activated:
                    self._crystallizer.emit_spell_crystal(
                        self._crystallizer.create_spell_crystal(
                            new_spell,
                            spellbook_id=self._id,
                        ),
                        active=False,
                    )
                    # The staged member joined an EXISTING index: re-emit
                    # its membership snapshot.
                    self._crystallizer.emit(
                        self._crystallizer.create_spell_index_crystal(
                            new_spell.spell_index, self._id
                        )
                    )
                # Research record: a staged bind is a world entry too
                # (bind_inactive is structurally dynamic-only, so no
                # posture re-check is needed here).
                self._record_research_world_entry(new_spell, staged=True)
                Bind.execute_post_hooks(new_spell, bind_hooks)
                staged_id = new_spell.spell_id
            except Exception as e:
                if new_spell is not None and not registration_started:
                    Bind._cleanup_unpublished_spell(new_spell, new_spell.spell_index)
                if claimed:
                    self._release_claim_not_yet_owned(new_spell.spell_id)
                self._logger.error(f"Error while binding spell: {e}", "bind", exc_info=True)
                raise
            # Borrowers of the index are told of the new version from here, so the Book's own call reaches them as the
            # Conduit's does (#572). A Book without a Conduit has no borrowers. Inside the transaction, so that a
            # borrower's unlink, which claims this conduit, waits until every borrower that gets the version has its
            # copy (#623).
            refused: Optional[RuntimeError] = None
            if block_index:
                # The whole index is blocked from now, its older versions too: loans of them are held back (#569).
                spell_index._lending_rule = LendingRule.blocked
                self._record_lending_rules([new_spell], whole_index=True)
            if self._conjured and self._conduit is not None:
                ward = self._get_required_conduit_surface()._conduit_ward
                if block_index:
                    ward._apply_lending([
                        member for member in map(self._get_owned_spell, spell_index.spells_in_index())
                        if member is not None
                    ])
                try:
                    ward._emit_index_member_added(spell_index, staged_id)
                except RuntimeError as error:
                    # A borrower couldn't be given it. The version is bound either way, so the transaction ends as a
                    # bind that stood, and the error goes on after it.
                    refused = error
        if refused is not None:
            raise refused
        return staged_id

    def _record_research_world_entry(self, spell: Spell, *, staged: bool) -> None:
        """
        Declare one bind into the research record, when it is live.

        Purpose:
            The MutationResearch runtime seam: every dynamic-lane world
            entry (active bind or staged bind_inactive) is a formal
            research declaration once the MR root is active.

        Contract:
            - NO-OP unless the Aether-hosted MutationResearch root is live and
              activated. The Aether builds that root with itself, so there is
              always one to ask, and the bind path never builds it.
            - Rediscovery (identical content rebinding to the same SHA256)
              is a quiet no-op inside the root - research bookkeeping never
              gates a bind.
            - An entry that research refuses doesn't stop the bind (0.2.8367,
              GitHub #402): the refusal is logged and kept on the bind window,
              whose outermost end raises it once everything else is done. Until
              then it was raised here, halfway: the Book had the spell, the frame
              and Nexus never heard of it, and no waiting consumer was woken.

        Args:
            spell:
                The bound spell, active or parked.
            staged:
                True for parked (`bind_inactive`) entries.

        Returns:
            None.

        Raises:
            Exception: Any error of the root other than a refusal (KeyError,
                RuntimeError, ValueError), as it is.

        Threading:
            Runs on the bind's thread, inside its window.
        """
        research = self._aether._mutation_research
        if research.cleaned or not research.activated:
            return
        try:
            research.record_world_entry(spell.spell_id, staged=staged)
        except (KeyError, RuntimeError, ValueError) as refusal:
            self._logger.error(
                f"MutationResearch has no record of '{spell.spell_name}' (spell_id {spell.spell_id}), which is bound: "
                f"{refusal}",
                "_record_research_world_entry",
                exc_info=True,
            )
            self._current_bind_window().note_unrecorded(spell.spell_name, spell.spell_id, refusal)

    def _record_research_promotion(
            self,
            from_spell_id: Optional[str],
            spell: Spell,
    ) -> Optional[RuntimeError]:
        """
        Record one notch selection change into the research record.

        Contract:
            - Same liveness gates as `_record_research_world_entry`; the
              root declares an unknown incoming version before journaling the
              promotion (world-entry catch-up).
            - Raises no refusal of research: the notch stands, so its error is
              returned, for the Conduit to raise after the commit (0.2.8367,
              GitHub #402).

        Args:
            from_spell_id:
                Previously selected spell id, when one existed.
            spell:
                The newly selected version.

        Returns:
            Optional[RuntimeError]: None when research has recorded the notch, or
            isn't live. Otherwise the error that says what holds and what to do,
            chained from the refusal.

        Raises:
            Exception: Any error of the root other than a refusal (KeyError,
                RuntimeError, ValueError), as it is.

        Threading:
            Runs on the notch thread inside the held window.
        """
        research = self._aether._mutation_research
        if research.cleaned or not research.activated:
            return None
        try:
            research.record_promotion(from_spell_id, spell.spell_id)
        except (KeyError, RuntimeError, ValueError) as refusal:
            unrecorded = RuntimeError(
                f"'{spell.spell_name}' (spell_id {spell.spell_id}) is active now, here and for its borrowers, but "
                f"MutationResearch has no record of the notch: {refusal} Clear the cause, and then record it with "
                f"MutationResearch().record_promotion({from_spell_id!r}, {spell.spell_id!r})."
            )
            unrecorded.__cause__ = refusal
            return unrecorded
        return None

    @staticmethod
    def _unrecorded_binds_error(window: BindWindow) -> Optional[RuntimeError]:
        """
        Internal

        Build the error a bind window raises when MutationResearch refused to record binds of it.

        Contract:
            - One line for each such bind, in bind order, with its name, its spell_id and the refusal; then the way
              out. Chained from the first refusal.
            - Changes nothing.

        Args:
            window: The record of the window that ends, not cleaned yet.

        Returns:
            Optional[RuntimeError]: The error, or None when research recorded every bind of the window or isn't live.
        """
        unrecorded = window.unrecorded_binds
        if not unrecorded:
            return None
        lines = [
            f"'{name}' (spell_id {spell_id}) is bound, but MutationResearch has no record of it: {refusal}"
            for name, spell_id, refusal in unrecorded
        ]
        lines.append(
            "Nothing was undone. Clear the cause, and then declare each one with "
            "MutationResearch().record_world_entry(spell_id)."
        )
        error = RuntimeError("\n".join(lines))
        error.__cause__ = unrecorded[0][2]
        return error

    def bind(
            self,
            *,
            spell: Any,
            existence: Union[str, Existence],
            permissions: Union[str, Permissions] = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            disposal_method_names: Optional[Sequence[str]] = None,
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
        Bind a spell into the Spellbook for future instantiation and dependency
        injection.

        Purpose:
            Register one class, function, lambda, or existing object into the
            Spellbook's local registry so later conduit work can resolve it by
            spell identity, `(spellframe, binding_name)` lookup key, and
            lifecycle policy.

        Contract:
            - Direct spellbook-level `bind()` opens a bind-family transaction
              automatically when none is active.
            - If a bind-family transaction is already active, the method reuses
              that existing window.
            - The underlying registration semantics are identical whether the
              bind-family transaction window was opened explicitly or
              implicitly.
            - Disposal names are resolved once for this binding. Both input
              groups contribute, and the resolved order is part of the binding
              manifest (`Spell.binding_hash`), never of the spell_id (0.2.8258).
              A bind never establishes disposal candidates for a later binding.
            - Captures this Book's registration callbacks once: pre receives the
              reference, activation receives the actual new Spell before profile
              completion, and post receives the completed registration. Post runs
              before leaving the bind envelope, not after an outer batch commits.
              Changing callbacks during this operation affects subsequent binds.
            - A bind after conjure (a late bind) registers and commits first;
              then, right after the commit, at the outermost end of its bind
              window, Phases 1-4 run on the spells the window bound (#362, the
              owner's decision of 2026-12-09). Until they have run the spell is
              marked as being late-bound: a meld that reaches it on another
              thread raises MeldExecutionError and is retried once the bind
              finishes, and this thread's melds build it. A spell that fails
              them stays bound and broken - nothing is undone - and the bind
              raises SpellbookValidationError whose first line says so; its
              melds raise the validation error until the cause is fixed, or it
              is disposed with `cleanup_spell` and bound again. Until 0.2.8328
              the window's commit ran them and a refusal undid the window (#330).
            - The late bind belongs to its window (0.2.8335, C16 of GitHub
              #209): it is recorded in the window's own record, holds the
              Book's validation flag up through the window's own reason in the
              RiskManager (until 0.2.8335 a pin in the Book), and its mark is
              cleared by its own window's end, whatever another thread's window
              does meanwhile.
            - In a dynamic frame the compile records what it found (0.2.8335,
              patch incidents_and_change_records_2026_12_15): a `spell_broken`
              incident for a broken spell and a `validation_required` incident
              for one that passed and still owes its full check, each carrying
              the window's request id. A failure to record one becomes a note
              on the SpellbookValidationError, or an ERROR log line when the
              bind raises nothing.
            - The bind registers the spell_id in its uniqueness scope in one
              step: the duplicate spell-ID guard claims it in the spell-id
              registry, so the Book owns the object from this bind, conjured or
              not, and another Book binding the same object is refused at its
              bind - of two Books binding it at once exactly one succeeds. The
              id is released when the Book gives it up (`cleanup_spell`, the
              Book's teardown). Until 0.2.8327
              a Book's ids counted for other Books only once it was conjured
              (0.2.8327, GitHub #361).

        Args:
            spell (Any):
                The class, function, lambda, or existing object to register.
            existence (Existence):
                Lifecycle scope for the spell.
            permissions (str):
                Permission level exposed to other conduits (`"read"`,
                `"create"`, or `"block"`).
            spellframe (Optional[Any]):
                Logical interface, frame, or grouping key for the spell.
            binding_name (Optional[str]):
                Secondary key used to distinguish this spell among others in
                the same frame.
            profile (str):
                Spell profile family to attach after bind completion.
            resolvable (bool):
                Native per-version resolution capability, default True. False registers a
                non-resolvable definition without changing naming or lifecycle restrictions.
            block_index (bool):
                Block the spell's SpellIndex from lending as it is bound (#569): no link gets any version of it until
                `unblock_spell_index`. Default False.
            disposal_method_names (Optional[Sequence[str]]):
                Ordered per-spell candidates, combined with configured book candidates.
                The complete matching book block comes last by default, first with
                enforce_priority_disposal_methods=True. Shared names belong to that block
                in both modes; spell-only names keep their supplied order. Missing names
                are skipped and duplicates run once. Empty input still permits book methods.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]):
                Pool policy of an `Existence.managed_spell_quantity` binding: elastic (default),
                limited_quantity or queue - a ManagedSpellMode member or its name.
            managed_spell_limit (Optional[int]):
                elastic: the most idle objects kept (default 256); limited_quantity and queue: the
                most objects alive at once (required). An int >= 1.
            managed_spell_timeout_seconds (Optional[float]):
                queue only, required there: how long a lease waits for a release before it raises.
            managed_spell_reset_methods (Optional[Sequence[str]]):
                Names of zero-argument methods of the class run, in order, on every release.
                The managed options must stay None on any other existence; they are settings
                of the spell, not part of its spell_id (0.2.8254).
            managed_spell_baseline_idle, managed_spell_stretch_percent, managed_spell_settle_time_seconds (Optional):
                elastic only (0.2.8322, GitHub #351): the pool's idle floor (0 to the limit; default min(20, limit)),
                stretch headroom percent (default 0) and pressure window in seconds (default 1800).
            managed_spell_decay_percent_per_interval, managed_spell_decay_interval_seconds (Optional):
                elastic only: decay percent per step (0 to 100; default 10) and decay interval in seconds (> 0; default
                600). For all five, None keeps the default; Bind refuses them on another mode or existence.
            **kwargs:
                Optional application-object lifecycle hooks, executed during Meld
                and separate from add_bind_hooks registration callbacks:
                - pre_hooks
                - activation_hooks
                - post_hooks

        Returns:
            str:
                The unique SHA256 `spell_id` associated with the bound spell.

        Raises:
            ValueError:
                If ``spell`` is ``None``.
            TypeError:
                If ``spell`` is a primitive value (int, float, bool, complex,
                str, bytes, bytearray); a spell must be a class, function,
                lambda, or an existing object instance.
                Also raised when resolvable is not a bool, when a managed option has the
                wrong type, or when a managed binding targets a non-class.
            ValueError:
                If a managed option is malformed or set on another existence.
            SpellIdCollisionError:
                If the object is already registered: a Spellbook of this Book's
                uniqueness scope owns a version under its spell_id, active or
                parked, conjured or not - this Book included (0.2.8327, GitHub
                #361; until then another Book's versions counted only once it
                was conjured). A `RuntimeError` whose `spell_id` names it, its
                message unchanged (0.2.8324, GitHub #356); `registered_spell_id`
                asks first, without binding.
            HookExecutionError:
                A registration callback failed; the original error is chained.
                Activation failure retires its unpublished Spell/index. Post
                failure does not undo the already completed registration.
            SpellbookValidationError:
                After conjure, when a spell this bind's window bound fails its
                Phases 1-4 after the window commits; the spell stays bound and
                broken, and the first line says so (see Contract). Inside an
                outer bind window the compile, and this error, come at that
                window's exit.
            RuntimeError:
                When MutationResearch is active and refused to record the bind.
                The bind is finished all the same - the frame and Nexus know the
                spell, and it is checked - and the message says so, why, and what
                to do (0.2.8367, GitHub #402). At an outer window's exit, too.
            Exception:
                After conjure, what opening the window's reason in the
                RiskManager raises (RuntimeError after its cleanup), before the
                spell is marked or published; the spell-id claim is released as
                for any failed registration.
        """
        self.check_cleaned()
        self._refuse_unbindable_target(spell, "bind")
        if self._bind_family_disabled_for_current_posture():
            self._logger.error(
                "bind denied by current frame posture",
                "bind",
            )
            raise RuntimeError(
                "[SPELLBOOK] Bind is disabled after conjure for the current frame posture."
            )
        # The bind transaction lives directly in this method: open a bind
        # window and run the registration inside it. If a bind session is
        # already active on this thread (a nested bind, or a bind issued
        # inside a conjure/scan window), the mediator joins the existing
        # session instead of opening a second root -- so one unconditional
        # `with` covers both the fresh and the reuse case. No separate
        # "is a bind transaction active?" pre-check is required.
        with self.transaction(
                "bind",
                metadata=self._build_bind_transaction_metadata(
                    origin_surface="spellbook.bind",
                    conduit_id=None,
                    scope_keys=None,
                    scope_hashes=None,
                    binding_keys=None,
                ),
        ):
            new_spell: Optional[Spell] = None
            registration_started = False
            claimed = False
            try:
                permissions_enum = EnumHelpers.convert_enum_and_check(permissions, Permissions)
                existence_enum = EnumHelpers.convert_enum_and_check(existence, Existence)
                bind_hooks = self._bind.capture_hooks()
                new_spell = self._bind.bind(
                    permissions=permissions_enum,
                    spell=spell,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    profile=profile,
                    resolvable=resolvable,
                    managed_spell_mode=managed_spell_mode,
                    managed_spell_limit=managed_spell_limit,
                    managed_spell_timeout_seconds=managed_spell_timeout_seconds,
                    managed_spell_reset_methods=managed_spell_reset_methods,
                    managed_spell_baseline_idle=managed_spell_baseline_idle,
                    managed_spell_stretch_percent=managed_spell_stretch_percent,
                    managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
                    managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
                    managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
                    _lifecycle_hooks=bind_hooks,
                    existence=existence_enum,
                    aetheric_frame=self._aetheric_frame_name,
                    configured_disposal_method_names=(
                        self._configuration.get_property("disposal_method_names")
                        if self._configuration.has_property("disposal_method_names") else None
                    ),
                    disposal_method_names=disposal_method_names,
                    enforce_priority_disposal_methods=self._configuration.get_property(
                        "enforce_priority_disposal_methods"
                    ),
                    # Owner ruling 2026-07-19: non-hook bind kwargs thread into
                    # Spell's construction (its native **kwargs metadata channel).
                    **{
                        key: value for key, value in kwargs.items()
                        if key not in ("pre_hooks", "activation_hooks", "post_hooks")
                    },
                )

                # The duplicate spell-ID guard (GitHub #356) is the spell-id registry's claim (0.2.8327, GitHub #361):
                # one atomic step records this Book as the id's owner or names the Book that holds it, so of two Books
                # binding one object at once exactly one registers it, before conjure or after.
                self._claim_spell_id_or_refuse(new_spell.spell_id, "bind")
                claimed = True

                self._add_hooks_to_spell(new_spell, **kwargs)
                # Register into local spell maps
                spell_index = new_spell.spell_index
                if block_index:
                    # Before anything can lend it: a late bind of a conduit that is borrowed all from lends next.
                    spell_index._lending_rule = LendingRule.blocked
                # Framewide one-active-signature-per-frame gate (replaces the old
                # local-only lookup-key check): claim before committing local maps.
                self._aetheric_frame.claim_lookup(new_spell._key, new_spell.spell_id)
                registration_started = True
                # A bind after conjure is a late bind (#330, 2026-11-23): record it in this thread's window, open the
                # window's reason - the RiskManager writes the Book's validation flag up under its lock - then
                # register the lineage marked `late_bind_in_progress` with this thread's id, and only then publish the
                # Book maps below. A meld on another thread can find the spell only through those maps, so by then it
                # takes the validation lane and the lane sees the mark: the meld is refused until the window ends,
                # while this thread's own melds pass. The window's end compiles it right after the commit
                # (`_compile_committed_late_binds`, #362), then clears the window's own marks and closes its own
                # reason (`_end_bind_window`), pass or fail. The open goes through `_get_required_devops_manager`,
                # which raises (so does every RiskManager call since 0.2.8344): a failed open raises here, before the
                # mark and the maps, because a spell published with the flag down could be served warm on another
                # thread. Until 0.2.8335 the Book pinned the flag up itself and kept the late binds in a Book-level
                # list (C16 of GitHub #209). Before conjure nothing can meld, so the lineage is registered unmarked
                # at the same point.
                late_bind_thread_id: Optional[int] = None
                if self._conjured and self._conduit is not None:
                    window = self._current_bind_window()
                    window.record_late_bind(new_spell.spell_id)
                    self._get_required_devops_manager().risk_manager.open_window_reason(
                        self._conduit._id,
                        window.window_id,
                    )
                    late_bind_thread_id = threading.get_ident()
                self._spell_system_states.register_index(
                    spell_index=new_spell.spell_index,
                    owner_spellbook_id=self._id,
                    resolvable=new_spell.resolvable,
                    binding_key=new_spell._key,
                    late_bind_thread_id=late_bind_thread_id,
                )
                # Publish into the four active maps (_lookup_spells, _spells, and through
                # _register_owned_spell_id _spells_by_id and _spell_id_pool) and the index-id map beside _spells
                # (_spell_indexes_by_id) under the Book lock, as every
                # other writer of `_spells` does (removal, notch park and promote, index destruction,
                # transfer and its rollback), so a walk that holds the lock never meets this insert
                # mid-walk. Narrow on purpose: claim_lookup above and the bind callbacks stay outside it.
                # No new lock-order edge: _register_owned_spell_id always took this lock at this point.
                with self._lock:
                    self._lookup_spells[new_spell._key] = spell_index
                    self._spells[spell_index] = new_spell
                    self._spell_indexes_by_id[spell_index.id] = spell_index
                    self._register_owned_spell_id(new_spell.spell_id, new_spell)

                # Configuration-discipline evidence: count binds that ran
                # while the SpellbookConfiguration was still mutable. The
                # counter self-limits to pre-freeze binds (conjure freezes
                # the configuration), and dynamic-mode conjure refuses a
                # crystallizer-recorded world with a non-zero count.
                if self._configuration is not None and not self._configuration._frozen:
                    self._binds_before_configuration_count += 1

                # keep local version cache warm
                if self._spell_ids is not None:
                    member_ids = spell_index._spells_in_index
                    if member_ids:
                        for member_id in member_ids:
                            self._spell_ids.add(member_id)
                    else:
                        self._spell_ids.add(new_spell.spell_id)

                # If a Conduit already exists, stamp ownership metadata and runtime
                # resolution defaults for the new spell. Existing-object spells are
                # also eagerly registered into Creations.
                if self._conjured and self._conduit is not None:
                    conduit = self._get_required_conduit_surface()
                    caching_enabled = self._resolve_system_caching_enabled()
                    new_spell._add_owned_conduit(
                        conduit._id,
                        conduit._name,
                        conduit._creations,
                        dynamic_environment=conduit.__dynamic_environment__,
                        creation_gate_controller=conduit._creation_gate_controller,
                        caching_enabled=caching_enabled,
                    )
                    # Compilation is always full/eager (AOT/JIT knob removed);
                    # post-conjure spells get compiled via the gated revalidation
                    # paths, not via a deferred-resolution flag. One exception
                    # (0.2.8215): a spell first compiled only inside a consumer's
                    # target-local pass is flagged resolution_required there
                    # (SpellbookCreationSystem.flag_dependencies_without_own_plan),
                    # and its first direct meld runs its own full target pass.
                    new_spell.resolution_required = False
                    if new_spell.user_created_object is not None:
                        try:
                            conduit._register_to_creations(
                                new_spell,
                                new_spell.user_created_object,
                            )
                        except Exception as reg_err:
                            self._logger.error(
                                f"Failed to register existing-object spell into Creations "
                                f"(spell_id={new_spell.spell_id}): {reg_err}",
                                "bind",
                                exc_info=True,
                            )

                if self._conjured and self._conduit is not None:
                    self._register_spell_with_risk_manager(
                        self._get_required_conduit_surface()._id,
                        new_spell,
                    )
                self._stage_spell_for_structural_phases(new_spell)
                # Bind maps the crystal, uniformly: every bind (pre- or
                # post-conjure, active or staged) mints + emits custody
                # when the crystallizer records and the FRAME posture is
                # dynamic. The frame configuration is the posture truth
                # (owner canon: frames are configured before building;
                # Nexus-managed frames are born dynamic), and the conjure
                # guard already enforces configuration-before-bind in the
                # recorded lane - so bind-time knows everything it needs.
                if (
                        self._crystallizer.activated
                        and self._is_dynamic_posture()
                ):
                    self._crystallizer.emit_spell_crystal(
                        self._crystallizer.create_spell_crystal(
                            new_spell,
                            spellbook_id=self._id,
                        ),
                        active=True,
                    )
                    # Membership twin: every index state change re-emits
                    # the full snapshot (replace-on-emit keeps one per
                    # index); a fresh bind mints a fresh index.
                    self._crystallizer.emit(
                        self._crystallizer.create_spell_index_crystal(
                            new_spell.spell_index, self._id
                        )
                    )
                # Research record: every dynamic-lane world entry is a formal
                # declaration once MutationResearch is active (independent of
                # crystallizer recording; the root handles rediscovery).
                if self._is_dynamic_posture():
                    self._record_research_world_entry(new_spell, staged=False)
                if self._conjured and self._conduit is not None:
                    self._aether._register_single_spell_index(
                        self._get_required_conduit_surface()._id,
                        spell_index,
                        self._aetheric_frame_name,
                    )
                    self._publish_spell_record_to_nexus(new_spell)
                Bind.execute_post_hooks(new_spell, bind_hooks)
                return new_spell.spell_id
            except Exception as e:
                if new_spell is not None and not registration_started:
                    Bind._cleanup_unpublished_spell(new_spell, new_spell.spell_index)
                if claimed:
                    self._release_claim_not_yet_owned(new_spell.spell_id)
                self._logger.error(f"Error while binding spell: {e}", "bind", exc_info=True)
                raise

    def _claim_spell_id_or_refuse(self, spell_id: str, verb: str) -> None:
        """
        Internal

        The duplicate spell-ID guard of `bind` and `bind_inactive`: claim `spell_id` for this Book, or refuse the bind.

        Contract:
            - One `SpellIdRegistry.claim`: records this Book as the id's owner, or names the Book that holds it -
              another Book of this Book's uniqueness scope, conjured or not, or this Book itself (a version it owns,
              active or parked). Of several Books claiming one id at once exactly one registers it (0.2.8327, GitHub
              #361); until then the guard read this Book's owned ids and the frame's links to conjured Books' ids,
              so two Books binding one object before either conjured both registered it (#359).
            - A claim made here is this Book's from now on: the bind adds the id to `_spell_ids`, or its failure
              handler gives the claim back (`_release_claim_not_yet_owned`).

        Args:
            spell_id: The spell_id of the Spell the bind built.
            verb: The binding verb, for the log ("bind" or "bind_inactive").

        Returns:
            None.

        Raises:
            SpellIdCollisionError: The id is already registered; the bind registered nothing and this call claimed
                nothing. Its message and `spell_id` are unchanged (0.2.8324, GitHub #356).

        Threading:
            The claim takes no lock: one atomic dict call in the registry. Called inside the bind window.
        """
        holder = self._spell_id_registry.claim(spell_id, self)
        if holder is None:
            return
        self._logger.error(
            f"Spell with ID {spell_id} already exists in the registry"
            f"{' of this Spellbook' if holder is self else ' of another Spellbook'}.",
            verb,
            exc_info=True,
        )
        raise SpellIdCollisionError.already_registered(spell_id=spell_id)

    def _release_claim_not_yet_owned(self, spell_id: str) -> None:
        """
        Internal

        Give back a spell-id claim a failed `bind` or `bind_inactive` made, when the id never became this Book's.

        Contract:
            - Releases the claim only when `spell_id` is not in `_spell_ids`: a bind that raises before its id joined
              the owned-id set leaves nothing registered, so a retry is not refused as a collision, while a bind that
              raises after it keeps the claim beside the id it keeps (nothing undoes a registration that landed). The
              registry stays equal to the owned-id set either way.
            - A no-op on a Book cleaned meanwhile: its teardown released what it owned, and a bind racing its own
              Book's teardown is the caller's to avoid, as for removals.

        Args:
            spell_id: The spell_id the failed bind claimed.

        Returns:
            None.

        Threading:
            Under the Book lock, the lock `_spell_ids` is written under; the release takes the registry's leaf lock
            under it (Book -> registry, the one order).
        """
        with self._lock:
            if self._cleaned or spell_id in self._spell_ids:
                return
            self._spell_id_registry.release(spell_id, self)

    def ensure_bound(
            self,
            *,
            spell: Any,
            existence: Union[str, Existence],
            permissions: Union[str, Permissions] = "create",
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            disposal_method_names: Optional[Sequence[str]] = None,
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

        Bind `spell` unless it is already registered, deciding in one step, and say which happened.

        Purpose:
            A caller that may meet an object someone else already registered - a registry binding declarations for
            several consumers - wants the plain outcome: the object is registered, here is its spell_id, and whether
            this call registered it. A probe (`check_if_bound`) followed by `bind` leaves a window in which another
            bind can land, so the caller would still have to catch `SpellIdCollisionError`. This call closes that
            window for every bind of this Book (0.2.8325, GitHub #358).

        Contract:
            - Refuses first a frame posture that refuses binding, whether or not `spell` is registered.
            - Runs the duplicate spell-ID guard's own test (`_spell_id_registered`) on the id `bind` would give
              `spell` (`Bind.spell_id_for`). A hit returns at once; a miss opens a bind window on this Book, runs
              the test again inside it, and binds there unless that second test hits.
            - Registered: returns `(spell_id, False)`. Nothing is built or registered, no registration callback runs
              and nothing is logged; `block_index` blocks nothing then (#569). "Registered" is exactly where `bind`
              would refuse `spell`: a version any Spellbook of this Book's uniqueness scope owns, active or parked,
              conjured or not - every frame of the process under process-wide spell ids, only this Book's frame under
              per-frame ones (`process_wide_unique_spell_ids`). A hit in another Book returns that spell's id too;
              `find_spell_by_spell_id(spell_id)` is None when this Book does not own it.
            - Another Book binding `spell` at the same moment: the spell-id registry's claim decides between the two
              binds, and this call returns `(spell_id, False)` when the other Book won - this call's bind registered
              nothing (0.2.8327, GitHub #361).
            - A hit counts whatever binding `spell` was registered with: the binding arguments here are used only
              when this call binds, and a hit does not compare or check them.
            - Not registered: calls `bind` with every argument unchanged, inside the window, and returns
              `(spell_id, True)` with the spell_id `bind` returned. Everything `bind` does and promises applies:
              its registration callbacks, its checks and its errors.
            - On a thread already inside a bind window of this Book the window joins that one. After conjure the
              window's end - at this call's exit, or at the outer window's - compiles a spell this call bound right
              after the commit; a spell that fails stays bound and broken, as for `bind`.
            - `bind`, `bind_inactive` and `registered_spell_id` are unchanged: their collisions still raise.

        Threading:
            Every bind-family transaction of this Book - `bind`, `bind_inactive`, `scan`, `ensure_bound`'s window -
            claims the Book's bind transaction-owner scope exclusively, and after conjure its root conduit's scope
            too, so a window opened on another thread waits until this one ends (up to the frame's transaction
            wait). The second test and the bind therefore see no other bind of this Book in between: threads racing
            to ensure one object bind it once, and every other call returns its spell_id with False. A hit is
            answered before any window opens, which is as sound as inside one: a registration leaves only through
            `cleanup_spell` or its Book's teardown, which take no transaction of this Book and so can retire a hit
            right after this call returns either way. Binds of other Books are not ordered against this one, but
            their claims and this call's are decided in one atomic step, so racing Books bind the object once
            between them and no call raises for it (0.2.8327, GitHub #361).

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            spell, existence, permissions, spellframe, binding_name, disposal_method_names, profile, resolvable:
                As for `bind`, which receives them unchanged when this call binds.
            managed_spell_mode, managed_spell_limit, managed_spell_timeout_seconds, managed_spell_reset_methods:
                As for `bind`: the settings of an `Existence.managed_spell_quantity` binding.
            managed_spell_baseline_idle, managed_spell_stretch_percent, managed_spell_settle_time_seconds: As above.
            managed_spell_decay_percent_per_interval, managed_spell_decay_interval_seconds: As above.
            **kwargs:
                As for `bind`: application-object lifecycle hooks (`pre_hooks`, `activation_hooks`, `post_hooks`)
                and bind-time metadata.

        Returns:
            Tuple[str, bool]: The spell_id `spell` is registered under, and True when this call registered it, False
            when it was already registered.

        Raises:
            RuntimeError: This Spellbook has been cleaned; the frame posture refuses binding, whether or not `spell`
                is registered; change-control admission is denied or times out.
            ValueError, TypeError, HookExecutionError: As `bind` raises them, when this call binds.
            SpellbookValidationError: After conjure, when the spell this call bound fails its Phases 1-4 after the
                window commits; it stays bound and broken, as for `bind`, and a later call answers it found.
        """
        self.check_cleaned()
        if self._bind_family_disabled_for_current_posture():
            self._logger.error("ensure_bound denied by current frame posture", "ensure_bound")
            raise RuntimeError(
                "[SPELLBOOK] ensure_bound is disabled for the current frame posture: the frame refuses binding."
            )
        spell_id = self._bind.spell_id_for(spell)
        # A hit needs no window: a registration leaves only through `cleanup_spell`, which no bind window orders,
        # so the answer is as good before the window as inside it, and a hit skips the window's admission.
        if self._spell_id_registered(spell_id):
            return spell_id, False
        with self.transaction("bind"):
            # Checked again inside the window: another thread's bind of this Book may have landed since the first
            # check, and every bind of this Book now waits for this window, so this answer stands until the bind.
            if self._spell_id_registered(spell_id):
                return spell_id, False
            try:
                bound_spell_id = self.bind(
                    spell=spell,
                    existence=existence,
                    permissions=permissions,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    disposal_method_names=disposal_method_names,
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
            except SpellIdCollisionError as collision:
                # Another Book claimed the id between the check above and this bind's claim - binds of different
                # Books are not ordered against each other, but the claim decides between them, and the loser's bind
                # registered nothing. The object is registered: found, not an error (0.2.8327, GitHub #361).
                if collision.spell_id != spell_id:
                    raise
                return spell_id, False
            return bound_spell_id, True

    def scan(self, module: ModuleType) -> list[str]:
        """
        Public API

        Scan a module for `scan_bind`-decorated objects and bind them.

        This is a module-only scan: it does not traverse packages or import
        submodules. Any object marked with `scan_bind` must originate from the
        scanned module, otherwise the scan fails.

        Contract:
            - Posture gate first. The scan is refused outright when the frame
              configuration sets `disable_bind`, and additionally - once this
              book has conjured - when the frame sets
              `disable_all_transactions_after_conjure` or when the frame's
              system state is anything other than `dynamic`. In practice:
              POST-CONJURE SCANNING REQUIRES A DYNAMIC FRAME. The refusal is a
              `RuntimeError` raised here, before any binding is attempted.
            - Transaction window is chosen, not always opened: inside an active
              bind-capable window scan opens nothing; otherwise it opens its own
              `"bind"` transaction. Neither window makes the scan atomic against
              a bind that raises: when one target's bind raises inside the
              window, the targets bound before it stay registered and the error
              propagates. (Corrected 2026-10-10; this claimed a rollback.) After
              conjure, the window's end runs the structural phases on its
              targets right after the commit: every target stays bound, and
              SpellbookValidationError propagates naming the ones that failed,
              which stay bound and broken (#362, 2026-12-09).
            - Recovering from a scan a failing target stopped: bind that
              target, fixed, on its own rather than scanning the module again,
              since a second scan refuses the first target already bound
              (SpellIdCollisionError). After conjure the stopped scan's window
              aborted, so the Book's waiting consumers were not told what it
              bound: run `Conduit.validate_resolution()` once the rest is bound
              (GitHub #209, 2026-12-20).
            - Pre-conjure books always take the "already active" branch, so a
              pre-conjure scan never opens a transaction of its own.
            - Post-conjure, "already active" means a live BIND session on this
              spellbook's transaction identity, or - failing that - on its
              conduit's identity, and that session must advertise the `bind`
              capability.
            - Binding is delegated to `Scan.scan_module`, which walks the module dict
              in definition order and binds each self-declared object once.

        Threading:
            Takes no lock itself; serialization comes from the bind lane and
            from the transaction window in effect.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Args:
            module (ModuleType): The module to scan for decorated spell targets.
        Returns:
            list[str]: Spell IDs bound during the scan, in module dict order.
        Raises:
            TypeError: If `module` is not a module or metadata is invalid.
            ValueError: If the module does not own a decorated object.
            RuntimeError: If the current frame posture disables the bind family
                (see the posture gate above), or propagated from Spellbook.bind
                on binding errors.
        """
        self.check_cleaned()
        if self._bind_family_disabled_for_current_posture():
            self._logger.error(
                "scan denied by current frame posture",
                "scan",
            )
            raise RuntimeError(
                "[SPELLBOOK] Scan is disabled after conjure for the current frame posture."
            )
        # The helper ends with the scan, also when the scan fails (0.2.8355, GitHub #489).
        scanner = Scan(self)
        try:
            if self._binding_transaction_is_active():
                return scanner.scan_module(module)
            with self.transaction(
                    "bind",
                    metadata=self._build_bind_transaction_metadata(
                        origin_surface="spellbook.scan",
                        conduit_id=None,
                        scope_keys=None,
                        scope_hashes=None,
                        binding_keys=None,
                    ),
            ):
                return scanner.scan_module(module)
        finally:
            scanner.cleanup()

    @staticmethod
    def _refuse_unbindable_target(spell: Any, verb: str) -> None:
        """
        Internal

        Refuse a target that can never be a spell, before a bind verb does anything.

        Purpose:
            One check for `bind` and `bind_inactive`, so that a staged version is held to what an active one is. Until
            0.2.8355 only `bind` asked: `bind_inactive` staged a number or a text, and None ended in an AttributeError
            (GitHub #472).

        Contract:
            - Looks at the target alone: no lock, no transaction, no hook.
            - Everything that passes is judged further by `Bind`.

        Args:
            spell: What the caller wants to bind.
            verb: The public verb's name, for the message.

        Raises:
            ValueError: If `spell` is None.
            TypeError: If `spell` is a bool, a number, a text or bytes.

        Returns:
            None.
        """
        if spell is None:
            raise ValueError(
                f"[SPELLBOOK] {verb} requires a spell target, but got None. "
                "Bind a class, function, lambda, or an existing object instance."
            )
        if isinstance(spell, (bool, int, float, complex, str, bytes, bytearray)):
            raise TypeError(
                f"[SPELLBOOK] {verb} received a primitive "
                f"{type(spell).__name__!r}, which is not a valid spell target. "
                "Bind a class, function, lambda, or an existing object instance."
            )

    def _add_hooks_to_spell(self, spell: Spell, **kwargs: Any) -> None:
        """
        Internal

        Attaches validation and lifecycle hooks to the newly bound spell object.

        Args:
            spell (Spell): The newly created spell object.
            **kwargs: Contains optional keys for `pre_hooks`, `activation_hooks`, and `post_hooks`.

        Raises:
            TypeError: If any provided hook is not callable.
        """
        if not isinstance(spell, Spell):
            self._logger.error("spell must be an instance of Spell.", "_add_hooks_to_spell", exc_info=True)
            raise TypeError("spell must be an instance of Spell.")
        if len(kwargs) == 0:
            return

        with self._lock:
            pre_hooks = None
            activation_hooks = None
            post_hooks = None
            if "pre_hooks" in kwargs:
                for hook in kwargs["pre_hooks"]:
                    if not callable(hook):
                        self._logger.error("pre_hooks must be a list of callables.", "_add_hooks_to_spell", exc_info=True)
                        raise TypeError("pre_hooks must be a list of callables.")
                pre_hooks = kwargs["pre_hooks"]
            if "activation_hooks" in kwargs:
                for hook in kwargs["activation_hooks"]:
                    if not callable(hook):
                        self._logger.error("activation_hooks must be a list of callables.", "_add_hooks_to_spell", exc_info=True)
                        raise TypeError("activation_hooks must be a list of callables.")
                activation_hooks = kwargs["activation_hooks"]
            if "post_hooks" in kwargs:
                for hook in kwargs["post_hooks"]:
                    if not callable(hook):
                        self._logger.error("post_hooks must be a list of callables.", "_add_hooks_to_spell", exc_info=True)
                        raise TypeError("post_hooks must be a list of callables.")
                post_hooks = kwargs["post_hooks"]

            if pre_hooks is not None or activation_hooks is not None or post_hooks is not None:
                spell._set_hooks(
                    pre_hooks=pre_hooks,
                    activation_hooks=activation_hooks,
                    post_hooks=post_hooks,
                )

    #endregion Binding API
    #region SpellbookConfiguration API
    def _initialize_configuration(self) -> None:
        """
        Internal

        Initialize configuration with the following rules:
          - If the canonical frame posture already permits explicit frame-wide
            rich-config sharing, and the frame already has such a config:
              * If a config was passed in, and it's different object, throw.
              * Otherwise, adopt the frame-owned config directly.
          - Otherwise:
              * If a config was passed in, verify its frame matches and keep it (unlocked).
              * Otherwise create a fresh SpellbookConfiguration for this frame (unlocked).
        """
        try:
            aether_config: Optional[SpellbookConfiguration] = self._get_configuration_from_aether()
            if aether_config is not None:
                if self._configuration is not None and aether_config is not self._configuration:
                    self._logger.error(
                        "Aether configuration does not match provided configuration",
                        "_initialize_configuration",
                        exc_info=True,
                    )
                    raise RuntimeError("Aether configuration does not match the provided configuration.")

                self._configuration = aether_config
                self._configuration_locked = True
                return

            # No configuration registered in Aether yet
            if self._configuration is not None:
                # User supplied a configuration object
                if self._configuration._aether_frame != self._aetheric_frame_name:
                    self._logger.error(
                        "SpellbookConfiguration name does not match the aetheric frame",
                        "_initialize_configuration",
                        exc_info=True,
                    )
                    raise RuntimeError("SpellbookConfiguration name does not match the aetheric frame.")

                self._configuration_locked = False
                return

            # No config in Aether and none provided: create a fresh one and load defaults.
            self._configuration = SpellbookConfiguration(self._aetheric_frame_name)
            self._configuration.load_default_dictionary()
            self._configuration_locked = False
        except Exception as e:
            self._logger.error(
                f"Failed to initialize configuration: {e}",
                "_initialize_configuration",
                exc_info=True,
            )
            raise

    def _get_configuration_from_aether(self) -> Optional[SpellbookConfiguration]:
        """
        Internal

        Retrieve the current frame-owned shared rich configuration from Aether,
        when the canonical frame posture explicitly permits shared rich config.

        Returns:
            SpellbookConfiguration | None: The frame-owned shared rich configuration for
            this Aether frame, or None when explicit shared rich-config reuse is
            not active.
        """
        try:
            frame_configuration = self._aetheric_frame_configuration
            if (
                frame_configuration is None
                or not frame_configuration.shared_framewide_spellbook_configuration
            ):
                return None
            return self._aether._get_configuration(self._aetheric_frame_name)
        except Exception as e:
            self._logger.error(
                f"Error retrieving configuration from Aether: {e}",
                "_get_configuration_from_aether",
                exc_info=True,
            )
            raise

    def _is_frame_owned_shared_configuration(
            self,
            configuration: Optional[SpellbookConfiguration] = None,
    ) -> bool:
        """
        Internal

        Determine whether one rich Spellbook configuration is the frame-owned
        shared configuration for this Spellbook's frame.

        Contract:
            - Only this Spellbook's cleanup asks, and it has to go on. So this never
              raises: when the Aether or the frame is gone already, the answer is
              False.

        Args:
            configuration:
                Optional configuration object to check. When omitted, the
                Spellbook's current `_configuration` reference is used.

        Returns:
            bool: True when the given configuration is the current frame-owned
            shared rich configuration and the active frame posture explicitly
            enables that sharing mode.
        """
        target_configuration = configuration
        if target_configuration is None:
            target_configuration = self._configuration
        if target_configuration is None:
            return False
        try:
            frame_configuration = self._aetheric_frame_configuration
            if (
                frame_configuration is None
                or not frame_configuration.shared_framewide_spellbook_configuration
            ):
                return False
            shared_configuration = self._aether._get_configuration(
                self._aetheric_frame_name
            )
            return shared_configuration is target_configuration
        except Exception:
            return False

    def _initialize_aetheric_frame_configuration(self) -> None:
        """
        Internal

        Attach the frame-owned `AethericFrameConfiguration` reference for this
        Spellbook.

        Contract:
            - The owning `AethericFrame` creates the default posture object.
            - Spellbook only retrieves and retains that frame-owned object.
        """
        try:
            frame_configuration = self._aether._get_aetheric_frame_configuration(
                self._aetheric_frame_name
            )
            if frame_configuration is None:
                raise RuntimeError("AethericFrameConfiguration is unavailable.")
            self._aetheric_frame_configuration = frame_configuration
        except Exception as e:
            self._logger.error(
                f"Failed to initialize frame configuration: {e}",
                "_initialize_aetheric_frame_configuration",
                exc_info=True,
            )
            raise


    def _get_required_devops_manager(self) -> DevOpsManager:
        """
        Internal

        Return the frame's DevOpsManager, raising instead of returning None.

        Purpose:
            A live Book's way to its frame's RiskManager and IncidentManager (0.2.8335, patch
            incidents_and_change_records_2026_12_15; the RiskManager helpers since 0.2.8344, which until then
            went through `_get_risk_manager` and its `except Exception: return None`). Opening a window's reason must
            fail the late bind rather than pass
            silently, and a producer that cannot reach the IncidentManager records that as a failure (a note or an
            ERROR log line), never as a silent skip. The Book's own cleanup doesn't come through here, because the
            Aether may be ending by then (`_unregister_conduit_from_risk_manager`, 0.2.8352).

        Returns:
            DevOpsManager: The DevOps manager of this Book's frame.

        Raises:
            ValueError: If the frame no longer exists.
            RuntimeError: If the Aether or the frame has been cleaned.
        """
        return self._aether._get_devops_manager(self._aetheric_frame_name)

    def _set_spellbook_validation_required(self, required: bool) -> None:
        """
        Internal

        Store the meld validation gate the RiskManager computed for this Spellbook.

        Purpose:
            The Book's end of the flag: one plain store of the value the RiskManager computed from the open reasons
            of the Book's conduit (0.2.8335, patch incidents_and_change_records_2026_12_15; architecture invariant
            1). The meld doors read `_spellbook_validation_required` to decide whether a meld may skip the gate.

        Contract:
            - Stores `bool(required)` and nothing else: no lock, no callback, no read of any window state. The Book
              never computes the flag; after construction (True) the RiskManager is its only writer, under its own
              lock, so two writes for one Book are serialized and the later is computed from the later state.
            - A late-bind window holds the flag up through its own reason in the RiskManager
              (`open_window_reason` at the late bind, `close_window_reason` at the window's end).
            - History: from 0.2.8316 (#330, 2026-11-23) to 0.2.8334 the setter ORed in a pin - the Book's list of
              late binds of the open window - so the flag stayed True while a window was open, and the late bind
              wrote the flag True directly; another thread's window could empty that list (C16 of GitHub #209).

        Args:
            required: The value the RiskManager computed from its reasons.

        Returns:
            None.

        Threading:
            Called by the RiskManager under its lock: one reference store, read lock-free by the meld doors.
        """
        self._spellbook_validation_required = bool(required)

    def _register_conduit_with_risk_manager(self, conduit: Conduit) -> None:
        """
        Internal

        Register this Spellbook's root conduit with its frame's RiskManager.

        Purpose:
            Conjure's risk step (`SpellbookCreationSystem`): the RiskManager creates the conduit's bucket, seeds it
            from every spell the Book shows and writes the Book's validation flag.

        Contract:
            - Reads the RiskManager through `_get_required_devops_manager`. It exists while this Book does - the
              frame tears its conduits, and with them their Books, down before its DevOps - so there is no None
              branch (0.2.8344, GitHub #209).
            - Whatever the RiskManager raises reaches the caller; a seeding failure has already written the Book's
              flag True, its fail-safe. Until 0.2.8344 `_get_risk_manager` returned None on any lookup error and this
              logged a RiskManager failure and went on.

        Args:
            conduit: The Book's root conduit, just built.

        Returns:
            None.

        Raises:
            ValueError: If the Book's frame no longer exists.
            RuntimeError: If the Aether, the frame or the RiskManager has been cleaned.
            Exception: Whatever `RiskManager.register_conduit` raises while it seeds the bucket.
        """
        self._get_required_devops_manager().risk_manager.register_conduit(conduit._id, self)

    def _unregister_conduit_from_risk_manager(self, conduit_id: str) -> None:
        """
        Internal

        Remove this Spellbook's root conduit from its frame's RiskManager.

        Purpose:
            The first step of a conjured Book's `cleanup`: the conduit's bucket goes, with its reasons and open
            windows.

        Contract:
            - Takes the RiskManager from the frame that this Book holds, and doesn't ask the Aether for it as the
              other helpers do (0.2.8352, GitHub #496). When the frame or the Aether ends this Book, both are
              marked as cleaned already and refuse every question, while the frame's DevOps still lives: the
              frame ends its conduits, and with them their Books, first. From 0.2.8344 to 0.2.8351, that refusal
              stopped the whole cleanup here, and the Book kept its worker threads and its spell_ids.
            - Whatever the RiskManager raises reaches the caller. Until 0.2.8344 it was logged and skipped.

        Args:
            conduit_id: The root conduit's id.

        Returns:
            None.

        Raises:
            RuntimeError: If the RiskManager has been cleaned.
        """
        self._aetheric_frame._dev_ops_manager.risk_manager.unregister_conduit(conduit_id)

    def _register_spell_with_risk_manager(self, conduit_id: str, spell: Spell) -> None:
        """
        Internal

        Track one version in its conduit's RiskManager bucket.

        Purpose:
            Called after conjure where a version joins what the conduit melds: a late bind, after the spell is
            published (`bind`); a notch's incoming version (`_apply_notch`); a contracted copy added or made active
            again (`_add_contracted_spell`, `_reactivate_contracted_spell`). The RiskManager tracks its SpellIndex,
            recomputes its risk from the live registry and writes the Book's flag.

        Contract:
            - Reads the RiskManager through `_get_required_devops_manager`; whatever it raises reaches the caller, so
              a late bind raises with its spell bound, as after any failure past its publish. Until 0.2.8344 it was
              logged and skipped.

        Args:
            conduit_id: The Book's root conduit id.
            spell: The version to track.

        Returns:
            None.

        Raises:
            ValueError: If the Book's frame no longer exists.
            RuntimeError: If the Aether, the frame or the RiskManager has been cleaned.
            Exception: Whatever reading the version's selected id, structural state or conduit verdict raises inside
                `RiskManager.register_spell`.
        """
        self._get_required_devops_manager().risk_manager.register_spell(conduit_id, spell)

    def _unregister_spell_with_risk_manager(self, conduit_id: str, spell: Spell) -> None:
        """
        Internal

        Drop one version from its conduit's RiskManager bucket.

        Purpose:
            Called after conjure where a version leaves what the conduit melds: a disposal
            (`_cleanup_and_remove_spell`); a contracted copy removed or cleared (`_remove_contracted_spell`,
            `_clear_contracted_spells_for_conduit`, `_destroy_detached_link_contract`); a refused activation undone
            (`_revert_refused_activation`). The RiskManager clears its risk markers, writes the Book's flag and
            announces the lineage settled once no bucket of the Book tracks it.

        Contract:
            - Reads the RiskManager through `_get_required_devops_manager`; whatever it raises reaches the caller.
              Until 0.2.8344 it was logged and skipped.

        Args:
            conduit_id: The Book's root conduit id.
            spell: The version to drop.

        Returns:
            None.

        Raises:
            ValueError: If the Book's frame no longer exists.
            RuntimeError: If the Aether, the frame or the RiskManager has been cleaned.
        """
        self._get_required_devops_manager().risk_manager.unregister_spell(conduit_id, spell)

    def is_configuration_locked(self) -> bool:
        """
        Public API

        Report whether this spellbook's configuration is frozen.

        Purpose:
            Answer "can configuration still change?" before attempting a
            configuration-mutating call, so callers can branch instead of
            provoking a refusal.

        Contract:
            - Starts `False` on a newly constructed book.
            - Becomes `True` on the paths that commit this book to a
              configuration - conjure, and adoption of a frame-shared
              configuration - and returns to `False` on the paths that replace
              or reset the configuration outright.
            - Reports the LOCK FLAG only. It says nothing about whether a
              configuration object is actually present; an unlocked book may
              still have no configuration at all (see `get_configuration`).

        Threading:
            Unsynchronized read of a plain bool. It is a snapshot, not a
            reservation - a concurrent conjure can flip it immediately after
            this returns, so a `False` here does not guarantee a subsequent
            configuration write will be accepted.

        Lifecycle / Cleanup:
            NOT guarded by `check_cleaned()`, and the backing slot is deleted
            during core teardown. Calling this on a cleaned spellbook therefore
            raises `AttributeError` rather than the `RuntimeError` the guarded
            methods raise. Do not use it as a liveness probe.

        Returns:
            bool: True if the configuration is locked, False otherwise.

        Raises:
            AttributeError: If the spellbook has already been cleaned.
        """
        return self._configuration_locked



    def _validate_and_freeze_configuration(self) -> None:
        """
        Internal

        Validates configuration, then freezes it (no further mutation allowed).
        Sets `_configuration_locked` upon success.

        This assumes that any desired properties (including AI-native flags,
        worker counts, etc.) have already been applied via the SpellbookConfiguration's
        own API. This method does not mutate properties; it only validates and
        finalizes.

        Raises:
            ValueError: If validation fails.
            RuntimeError: If no configuration is present.
        """
        if self._configuration is None:
            self._logger.error(
                "No configuration instance available to validate/freeze.",
                "_validate_and_freeze_configuration",
                exc_info=True,
            )
            raise RuntimeError("No configuration instance available to validate/freeze.")

        # If the configuration is already frozen (the recorded lane's law:
        # finalize BEFORE the first bind), re-enter freeze WITH origin
        # identity anyway - the freeze transition no-ops on a frozen
        # configuration, but the spellbook-twin emission (conjure is the
        # emission factor for recorded worlds) must still fire. Skipping
        # this call left every legal recorded world without its book twin
        # (restore_engine_2026_07_07 round-trip finding).
        if self._configuration._frozen:
            self._configuration.freeze(
                origin_spellbook_id=self._id,
                origin_frame_name=self._aetheric_frame_name,
                origin_dynamic=self._conjure_dynamic_hint,
                origin_bind_hook_names=self._bind.get_hook_names(),
            )
            self._configuration_locked = True
            return

        try:

            if not self._configuration.validate():
                self._logger.error(
                    "SpellbookConfiguration validation failed.",
                    "_validate_and_freeze_configuration",
                    exc_info=True,
                )
                raise ValueError("SpellbookConfiguration validation failed.")

            self._configuration.freeze(
                origin_spellbook_id=self._id,
                origin_frame_name=self._aetheric_frame_name,
                origin_dynamic=self._conjure_dynamic_hint,
                origin_bind_hook_names=self._bind.get_hook_names(),
            )
            self._configuration_locked = True

        except Exception as e:
            self._logger.error(
                f"Error validating/freezing configuration: {e}",
                "_validate_and_freeze_configuration",
                exc_info=True,
            )
            raise




    def _bind_configuration_to_aether(self) -> None:
        """
        Internal

        Bind the now-frozen rich configuration into Aether only when the
        effective frame posture permits explicit shared rich-config reuse.

        Contract:
            - The first shared rich configuration bound for the frame wins.
            - Later concurrent binders adopt the frame-owned shared
              configuration instead of overwriting it.
        """
        if self._configuration is None:
            self._logger.error(
                "No configuration instance available to bind to Aether.",
                "_bind_configuration_to_aether",
                exc_info=True,
            )
            raise RuntimeError("No configuration instance available to bind to Aether.")

        frame_configuration = self._aetheric_frame_configuration

        if frame_configuration is not None:
            if not frame_configuration.shared_framewide_spellbook_configuration:
                return

            existing_shared_configuration = self._aether._get_configuration(
                self._aetheric_frame_name
            )
            if existing_shared_configuration is not None:
                if existing_shared_configuration is not self._configuration:
                    local_configuration = self._configuration
                    self._configuration = existing_shared_configuration
                    self._configuration_locked = True
                    if local_configuration is not None:
                        local_configuration.cleanup()
                return

        else:
            return
        try:
            self._aether._bind_configuration(self._configuration, self._aetheric_frame_name)
            shared_configuration = self._aether._get_configuration(
                self._aetheric_frame_name
            )
            if (
                    shared_configuration is not None
                    and shared_configuration is not self._configuration
            ):
                local_configuration = self._configuration
                self._configuration = shared_configuration
                self._configuration_locked = True
                if local_configuration is not None:
                    local_configuration.cleanup()
        except Exception as e:
            self._logger.error(
                f"Failed to bind configuration to Aether: {e}",
                "_bind_configuration_to_aether",
                exc_info=True,
            )
            raise

    def _bind_aetheric_frame_configuration_to_aether(self) -> None:
        """
        Internal

        Bind the retained frame-owned AR posture reference into Aether.

        Contract:
            - Uses the `AethericFrame`-owned posture reference already attached
              to this Spellbook.
            - Binds it through the owning `AethericFrame`, which freezes it on
               the first successful bind or accepts Nexus-provided posture that was
              already bound earlier.

        Returns:
            None.

        Raises:
            RuntimeError: If no frame posture reference exists.
            Exception: Propagates failures from Aether
                binding.
        """
        if self._aetheric_frame_configuration is None:
            self._logger.error(
                "No frame configuration instance available to bind to Aether.",
                "_bind_aetheric_frame_configuration_to_aether",
                exc_info=True,
            )
            raise RuntimeError(
                "No frame configuration instance available to bind to Aether."
            )

        try:
            frame = self._aether._ensure_frame(self._aetheric_frame_name)
            frame.bind_frame_configuration(
                self._aetheric_frame_configuration
            )
        except Exception as e:
            self._logger.error(
                f"Failed to bind AethericFrameConfiguration to Aether: {e}",
                "_bind_aetheric_frame_configuration_to_aether",
                exc_info=True,
            )
            raise

    def _refresh_nexus_publish_enabled(self) -> bool:
        """
        Internal

        Refresh the cached passive Nexus publication flag from the retained
        frame-owned posture reference.

        Returns:
            bool: True when the current frame is publishable into Nexus.
        """
        frame_configuration = self._aetheric_frame_configuration
        self._nexus_publish_enabled = (
            frame_configuration is not None and frame_configuration.rift_enabled
        )
        return self._nexus_publish_enabled

    def _publish_nexus_state_for_conjure(self, conduit: Conduit) -> None:
        """
        Internal

        Publish the frame/root-conduit spell state into Nexus after successful
        conjure wiring.

        Args:
            conduit:
                Root conduit created during conjuring.

        Returns:
            None.
        """
        if not self._refresh_nexus_publish_enabled():
            conduit_surface = conduit
            conduit_surface._nexus_publish_enabled = False
            return

        conduit_surface = conduit
        conduit_surface._nexus_publish_enabled = True
        self._nexus._publish_frame_record(self)
        self._nexus._publish_conduit_record(conduit)
        for spell in self._spells.values():
            self._nexus._publish_spell_record(self, spell, conduit._id)

    def _publish_spell_record_to_nexus(self, spell: Spell) -> None:
        """
        Internal

        Publish one incremental spell record into Nexus after bind when the
        Spellbook already has a root conduit.

        Args:
            spell:
                Newly bound spell.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if not self._conjured or self._conduit is None:
            return

        owner_conduit_id = spell._owner_conduit_id or self._conduit._id
        self._nexus._publish_spell_record(self, spell, owner_conduit_id)

    def _replace_spell_record_in_nexus(
            self,
            old_spell_id: str,
            spell: Spell,
    ) -> None:
        """
        Internal

        Replace one published SpellRecord after the active version id changes.

        Args:
            old_spell_id:
                Previous current spell/version id.
            spell:
                Spell whose `spell_id` now reflects the new current version id.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return

        self._nexus._remove_spell_record(
            self._id,
            old_spell_id,
            self._aetheric_frame_name,
        )
        self._nexus._publish_spell_record(self, spell, spell._owner_conduit_id)

    def _remove_spell_record_from_nexus(self, spell_id: str) -> None:
        """
        Internal

        Remove one published SpellRecord of this Spellbook from Nexus.

        Contract:
            - The gates of `_publish_spell_record_to_nexus`: a publishing frame and
              a conjured Book with a root conduit; otherwise nothing happens.
            - Used when a refused notch takes back the record its switch published
              for a version that is parked again (`_revert_refused_activation`).

        Args:
            spell_id:
                The spell_id whose record is removed.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if not self._conjured or self._conduit is None:
            return
        self._nexus._remove_spell_record(
            self._id,
            spell_id,
            self._aetheric_frame_name,
        )

    def _remove_spells_from_nexus(self) -> None:
        """
        Internal

        Remove all currently published local spell records for this Spellbook
        from Nexus during Spellbook cleanup.

        Returns:
            None.
        """
        if not self._nexus_publish_enabled:
            return
        if self._spells is None:
            return
        for spell in self._spells.values():
            self._nexus._remove_spell_record(
                self._id,
                spell.spell_id,
                self._aetheric_frame_name,
            )



    def get_configuration(self) -> SpellbookConfiguration:
        """
        Public API

        Return the active configuration object for this Spellbook.

        Contract:
            - Returns the LIVE configuration object, not a copy or a snapshot.
              Configuration objects are deliberately shared between spellbooks
              on the same frame, so mutating the returned object is visible to
              every book sharing it. Treat the result as read-only unless you
              intend that reach.
            - Raises rather than returning None. A spellbook constructed
              without an explicit configuration holds none until one is adopted
              or created, and calling this in that window is an error, not an
              empty result.

        Threading:
            Unsynchronized read. The reference is stable once adopted, but the
            object it points at is shared mutable state.

        Lifecycle / Cleanup:
            NOT guarded by `check_cleaned()`, and the backing slot is deleted
            during teardown, so a call on a cleaned spellbook raises
            `AttributeError` rather than the documented `RuntimeError`.

        Returns:
            SpellbookConfiguration: The active configuration instance.

        Raises:
            RuntimeError: If this spellbook has no configuration yet.
            AttributeError: If the spellbook has already been cleaned.
        """
        return self._get_required_configuration()

    def configure_aether_frame(
            self,
            *,
            system_state: Optional[str],
            disposal: Optional[bool],
            disposal_method_names: Optional[list[str]],
            system_caching_enabled: Optional[bool] = None,
            ai_native: Optional[bool] = None,
            rift_enabled: Optional[bool] = None,
            shared_framewide_spellbook_configuration: Optional[bool] = None,
            system_cache_root_path: Optional[Union[str, Path]] = None,
            disable_all_transactions_after_conjure: Optional[bool] = None,
            disable_mutations: Optional[bool] = None,
            disable_linking: Optional[bool] = None,
            disable_bind: Optional[bool] = None,
            disable_conduit_cluster: Optional[bool] = None,
            disable_transfer_of_ownership: Optional[bool] = None,
            disable_contract_mutation: Optional[bool] = None,
            max_transaction_wait_time_in_seconds: Optional[float] = None,
    ) -> None:
        """
        Public API

        Apply frame/runtime posture inputs, freeze configuration, and bind the
        result into Aether for this spellbook's frame.

        Purpose:
            This is the ONE public door onto a book's frame posture. The
            `AethericFrameConfiguration` this method writes through is created
            and retained by the spellbook itself - it is never handed to the
            caller - so every knob that is not a parameter here is a knob no
            user can reach. That made two capabilities unreachable from the
            public root before this door was widened:

              - `rift_enabled` is the frame's OPT-IN TO BEING OBSERVABLE. It
                gates passive Nexus publication
                (`_refresh_nexus_publish_enabled`) and static AR attachment,
                which raises `"AR requires rift_enabled on target frame"` when
                it is False.
              - `ai_native` is the AI-native runtime posture, and it is the
                single consistency rule `AethericFrameConfiguration.validate()`
                enforces.

        Contract:
            - Uses the existing spellbook configuration and frame-configuration
              objects rather than creating a parallel setup path.
            - Applies only provided values; omitted values leave the current state
              unchanged. `None` means "do not touch", NOT "reset to default" -
              there is no way to clear a knob through this door, only to set it.
            - COVERS THE WHOLE FRAME POSTURE. Every `with_*` builder on
              `AethericFrameConfiguration` has a parameter here.
            - `system_state` IS APPLIED FIRST, DELIBERATELY. `ai_native`
              requires dynamic state and that rule is enforced at FREEZE rather
              than at assignment, so ordering the two lets a single call move a
              frame to dynamic and enable AI-native together. Passing
              `ai_native=True` without a dynamic frame (either already dynamic
              or made so by `system_state` in this same call) succeeds here and
              makes the later frame freeze raise `ValueError`.
            - PRE-SETTLEMENT ONLY. The frame posture freezes when the frame
              settles at conjure, and every `with_*` builder refuses afterwards.
              This method does not freeze the frame posture itself; it freezes
              the rich SPELLBOOK configuration and binds that to the owning
              Aether frame.
            - NOT ATOMIC. Values are applied in parameter order and a rejected
              value leaves the earlier ones already written. Re-call with a
              corrected argument rather than assuming the posture is untouched.

        Threading:
            Each `with_*` assignment takes the frame configuration's own lock
            individually; this method holds no lock spanning the group, which
            is why the sequence is not atomic.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. The frame configuration is owned by
            this spellbook and is not the caller's to clean.

        Args:
            system_state:
                Optional frame system-state name, e.g. `"dynamic"` or
                `"automatic"`. Applied before every other posture value.
            disposal:
                Optional disposal toggle for the rich spellbook configuration.
            disposal_method_names:
                Optional replacement disposal-method list.
            system_caching_enabled:
                Optional replacement system-caching-enabled toggle.
            ai_native:
                Optional AI-native frame posture. Requires the frame to be
                dynamic by the time it freezes.
            rift_enabled:
                Optional Rift-visibility opt-in. Must be True for a Rift to
                attach to this frame, for static AR to target it, and for the
                frame to publish passively into Nexus.
            shared_framewide_spellbook_configuration:
                Optional toggle for sharing one spellbook configuration across
                every book on the frame.
            system_cache_root_path:
                Optional folder for the build plans of this world, as a `str` or
                `Path`. MUST BE RELATIVE - it names a folder inside Melder's cache
                folder (`Aether().storage_folders.cache_folder`), and an absolute
                path raises `ValueError`. To move the cache folder itself, use
                `AetherConfiguration.with_melder_home(path)` or `MELDER_HOME`.
            disable_all_transactions_after_conjure:
                Optional toggle that closes the transaction surface once the
                frame has conjured.
            disable_mutations:
                Optional toggle that refuses spell mutation on this frame.
            disable_linking:
                Optional toggle that refuses conduit linking on this frame.
            disable_bind:
                Optional toggle that refuses further binding on this frame.
            disable_conduit_cluster:
                Optional toggle that refuses conduit clustering on this frame.
            disable_transfer_of_ownership:
                Optional toggle that refuses ownership transfer on this frame.
            disable_contract_mutation:
                Optional toggle that refuses contract mutation on this frame.
            max_transaction_wait_time_in_seconds:
                Optional transaction wait ceiling, in seconds.

        Returns:
            None.

        Raises:
            RuntimeError: If this spellbook has been cleaned, if the frame
                configuration or the spellbook configuration is unavailable, or
                if the frame posture has already frozen.
            TypeError: If a posture value is not the type its `with_*` builder
                requires.
            ValueError: If the spellbook configuration fails validation during
                the freeze that closes this call.
        """
        self.check_cleaned()
        frame_configuration = self._aetheric_frame_configuration
        if frame_configuration is None:
            raise RuntimeError("AethericFrameConfiguration is unavailable.")
        # system_state leads on purpose: ai_native's dynamic requirement is
        # checked at freeze, so applying the state first lets one call satisfy
        # both. Do not reorder these two.
        if system_state is not None:
            frame_configuration.with_system_state(system_state)
        if system_caching_enabled is not None:
            frame_configuration.with_system_caching_enabled(system_caching_enabled)
        if ai_native is not None:
            frame_configuration.with_ai_native(ai_native)
        if rift_enabled is not None:
            frame_configuration.with_rift_enabled(rift_enabled)
        if shared_framewide_spellbook_configuration is not None:
            frame_configuration.with_shared_framewide_spellbook_configuration(
                shared_framewide_spellbook_configuration,
            )
        if system_cache_root_path is not None:
            frame_configuration.with_system_cache_root_path(system_cache_root_path)
        if disable_all_transactions_after_conjure is not None:
            frame_configuration.with_disable_all_transactions_after_conjure(
                disable_all_transactions_after_conjure,
            )
        if disable_mutations is not None:
            frame_configuration.with_disable_mutations(disable_mutations)
        if disable_linking is not None:
            frame_configuration.with_disable_linking(disable_linking)
        if disable_bind is not None:
            frame_configuration.with_disable_bind(disable_bind)
        if disable_conduit_cluster is not None:
            frame_configuration.with_disable_conduit_cluster(disable_conduit_cluster)
        if disable_transfer_of_ownership is not None:
            frame_configuration.with_disable_transfer_of_ownership(
                disable_transfer_of_ownership,
            )
        if disable_contract_mutation is not None:
            frame_configuration.with_disable_contract_mutation(disable_contract_mutation)
        if max_transaction_wait_time_in_seconds is not None:
            frame_configuration.with_max_transaction_wait_time_in_seconds(
                max_transaction_wait_time_in_seconds,
            )

        configuration = self._configuration
        if configuration is None:
            raise RuntimeError("Spellbook configuration is unavailable.")
        if disposal is not None:
            configuration.set_property("disposal", disposal)
        if disposal_method_names is not None:
            configuration.set_property(
                "disposal_method_names",
                disposal_method_names,
            )

        self._validate_and_freeze_configuration()
        self._bind_configuration_to_aether()

    #endregion SpellbookConfiguration API
    #region Conduit API

    def create_new_preset_spellbook(self) -> Spellbook:
        """
        Internal

        Create a new `Spellbook` on this book's frame, sharing its configuration.

        Used when upgrading a lesser conduit's spellbook to a normal conduit
        spellbook.

        Contract:
            - Shares the configuration OBJECT by reference; it is not copied.
              The new book and this one therefore observe each other's
              configuration mutations. That sharing is the point of the call -
              the upgraded conduit must land on the same frame policy - so
              callers must not treat the new book's configuration as private.
            - Carries over the aetheric frame name, so both books resolve to
              the same frame.
            - Carries over NOTHING else. The new book gets a fresh generated
              `id`, its own logger, and an empty spell registry; bindings,
              spell indexes, and conduit attachment do not transfer. Migrating
              spells is the caller's job.
            - Constructs only. It does not register the new book with this one,
              conjure it, or attach it to any conduit.

        Threading:
            Takes no lock. The new book is unpublished and reachable only by
            the caller until the caller shares it.

        Lifecycle / Cleanup:
            The returned book is independently owned - cleaning this spellbook
            does not clean it. Because the configuration is shared, however,
            the new book keeps that object alive.

        Returns:
            Spellbook: A new Spellbook instance ready for use by a normal conduit.
        """
        return Spellbook(self._aetheric_frame_name, self._configuration)

    @property
    def conduit(self) -> Optional[Conduit]:
        """
        Return this book's conjured root conduit, or None pre-conjure.

        Purpose:
            Public accessor (spell_index_graft 2026-07-12): borrowers -
            the crystallizer's graft runner first among them - previously
            had no public read for the conjured conduit and would have
            needed the `_conduit` slot as a documented seam.

        Contract:
            - `None` is a normal answer, not a failure. It means the book has
              not conjured, and it is how borrowers detect an unconjured host
              rather than by catching an exception.
            - Returns the ROOT conduit only. Lesser conduits and contracted
              conduits are not reachable through this accessor.
            - Returns a live reference, not a handle or proxy. Reading it does
              not keep the conduit alive or prevent its teardown.

        Threading:
            Unsynchronized read. Because the value transitions from `None` to
            the root conduit at conjure, a caller racing conjure can observe
            either; re-read rather than caching the `None`.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. Distinguish the two negative
            outcomes: `None` means "not conjured yet", while `RuntimeError`
            means "this spellbook is gone".

        Returns:
            Optional[Conduit]: The live root conduit, or None when this
            book has not conjured yet.

        Raises:
            RuntimeError: If the spellbook has been cleaned.
        """
        self.check_cleaned()
        return self._conduit

    @property
    def mutation_research(self) -> MutationResearch:
        """
        Return the Aether-hosted MutationResearch WORLD root.

        Purpose:
            Accessor door (owner ruling 2026-07-12): hand back the one
            process-wide research root without routing through `Aether`,
            mirroring how this book already carries `_crystallizer`.

        Contract:
            - The reference is BORROWED and world-scoped: it is the exact
              object `Aether().mutation_research` returns, never a book-
              or conduit-scoped view. This book never cleans it.
            - The door only returns the object. Activation, liveness, and
              recording gates are enforced by the root's own verbs; an
              inactive root refuses research work itself.
            - Bound once at `__init__`; the reference is stable for this
              book's lifetime and deleted during cleanup.

        Returns:
            MutationResearch: The hosted mutation-research singleton root.

        Raises:
            RuntimeError: If the spellbook has been cleaned.
        """
        self.check_cleaned()
        return self._mutation_research

    @property
    def process_wide_unique_spell_ids(self) -> bool:
        """
        Public API

        Return the spell-id regime this Spellbook lives under: True when a spell_id may be registered only once in the
        whole process, False when only once per aetheric frame.

        Purpose:
            Say from the Book where a spell_id must be unique, and so where `bind` looks for a collision and where
            `ensure_bound` and `check_if_bound` look for an object already registered (0.2.8325, GitHub #358): the
            frame's registry and, under process-wide spell ids, every other frame of the process.

        Contract:
            - Reads `Aether.process_wide_unique_spell_ids` on every call: the Aether stays the one source of truth,
              and the Book keeps no copy.
            - A Book's frame exists from its construction on, so the answer is the regime the first frame of the
              process sealed. The Aether refuses another regime while any frame exists, so the answer cannot change
              while this Book is live.
            - Read-only: installs, freezes and creates nothing.

        Threading:
            Lock-free, as the Aether's read is.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Returns:
            bool: True for process-wide spell ids, False for per-frame spell ids.

        Raises:
            RuntimeError: If the spellbook has been cleaned.
        """
        self.check_cleaned()
        return self._aether.process_wide_unique_spell_ids

    def _settle_or_inherit_conjure_mode(self, dynamic: bool) -> bool:
        """
        Internal

        Resolve the EFFECTIVE conjure mode under the settle-then-inherit
        law (owner ruling 2026-07-20):

        Contract:
            - UNSETTLED world (frame posture still the unfrozen birth
              default): dynamic=True SETTLES the world dynamic through the
              canonical bind_frame_configuration lifecycle (first bind
              freezes); plain conjure leaves settlement to the existing
              derive-and-bind step (automatic).
            - SETTLED world (posture frozen/explicit): every conjure
              INHERITS the world's mode; the flag never polices - dynamic-
              only operations fail later at their own gates, on purpose.
            - `_effective_conjure_mode` predicts this result WITHOUT settling
              so `conjure()` can refuse before settlement (0.2.8211); the two
              must stay in lockstep.
        Args:
            dynamic (bool): The caller's requested mode (settlement input
                on unsettled worlds; ignored in favor of the world's truth
                on settled worlds).
        Returns:
            bool: The effective conjure mode.
        """
        frame_configuration = self._aetheric_frame_configuration
        if frame_configuration is None:
            # check_system_state keeps its honest missing-posture refusal.
            return dynamic
        if dynamic and not frame_configuration._frozen:
            # Settlement: conjure is the settlement point for unset
            # configuration - the flag is a legitimate input here.
            # Settle the RETAINED frame-owned posture object ITSELF
            # (with_system_state + rebind of the SAME object):
            # bind_frame_configuration's unfrozen branch copies attempted
            # values over the canonical posture only for a DIFFERENT
            # object, so binding a fresh posture here would bulldoze
            # every flag staged pre-conjure (with_disable_*, ai_native,
            # rift, wait bound) back to defaults.
            if frame_configuration.system_state is not SystemState.dynamic:
                frame_configuration.with_system_state(SystemState.dynamic)
            self._aetheric_frame.bind_frame_configuration(frame_configuration)
        return frame_configuration.system_state is SystemState.dynamic

    def _effective_conjure_mode(self, dynamic: bool) -> bool:
        """
        Internal

        Predict the conjure mode `_settle_or_inherit_conjure_mode(dynamic)`
        would produce, without settling anything (0.2.8211).

        Purpose:
            `conjure()` refuses a conjure the recorded-world configuration
            discipline forbids BEFORE the frame posture is settled, so a
            refusal leaves the frame exactly as it was. That check needs the
            mode settlement would produce; this is that mode.

        Contract:
            - PURE: reads the frame posture and mutates nothing.
            - Missing posture -> the caller's flag (settlement returns it
              unchanged and `check_system_state` refuses later).
            - Unfrozen posture and dynamic=True -> True (settlement would
              settle the world dynamic).
            - Otherwise -> whether the posture's `system_state` is dynamic
              (the world's mode is inherited, as in settlement).
            - Mirrors `_settle_or_inherit_conjure_mode` branch for branch;
              the two must stay in lockstep.

        Threading:
            Unsynchronized reads of the frame posture. Another Book settling
            the same frame between this prediction and settlement can make
            the prediction stale; the transaction window re-checks the
            settled mode, so the discipline still holds.

        Args:
            dynamic (bool): The caller's requested mode.

        Returns:
            bool: The effective mode settlement would produce.
        """
        frame_configuration = self._aetheric_frame_configuration
        if frame_configuration is None:
            return dynamic
        if dynamic and not frame_configuration._frozen:
            return True
        return frame_configuration.system_state is SystemState.dynamic

    def _refuse_recorded_conjure_after_mutable_binds(self, dynamic: bool) -> None:
        """
        Internal

        Refuse a dynamic conjure in a recorded world (active Crystallizer)
        when binds ran while this Book's configuration was still mutable.

        Contract:
            - Raises only when `dynamic` is True, at least one bind preceded
              configuration finalization, and the Crystallizer is active.
              Automatic-mode worlds and worlds without an active Crystallizer
              are exempt, so non-recorded runtimes stay byte-identical.
            - Mutates nothing; on refusal it logs one ERROR line and raises.
            - `conjure()` calls it with the PREDICTED mode before settlement
              (0.2.8211), so a refusal leaves the frame posture untouched and
              a later automatic conjure in that frame is not forced dynamic.
              The transaction window calls it again with the SETTLED mode;
              that second call only fires if another Book settled the shared
              frame in between.

        Threading:
            Reads the early-bind count and the Crystallizer flag under the
            Spellbook lock, which callers take only after the CONJURE
            transaction claimed the Book (embargo-then-lock order); binds need
            the spellbook INTENT that transaction excludes, so the count
            cannot move during a conjure.

        Args:
            dynamic (bool): The effective conjure mode (predicted or settled).

        Returns:
            None.

        Raises:
            RuntimeError: When the discipline is violated; the message names
                how many spells were bound early and how to fix it.
        """
        with self._lock:
            # Dynamic-mode configuration discipline (crystallizer worlds):
            # a recorded world must not be born from binds that ran while
            # the configuration was still mutable -- the profile record and
            # default bootstrap would durably persist config-incoherent
            # bind truth. Automatic mode and crystallizer-off worlds are
            # exempt so non-recorded runtimes stay byte-identical.
            if (
                    dynamic
                    and self._binds_before_configuration_count > 0
                    and self._crystallizer.activated
            ):
                early_bind_count = self._binds_before_configuration_count
                self._logger.error(
                    f"conjure refused: {early_bind_count} bind(s) preceded configuration "
                    "finalization in a dynamic crystallizer world",
                    "conjure",
                )
                raise RuntimeError(
                    "[SPELLBOOK] Dynamic-mode conjure with an active Crystallizer requires the \n"
                    f"SpellbookConfiguration to be finalized BEFORE the first bind. {early_bind_count} spell(s) \n"
                    "were bound while the configuration was still mutable, so the recorded world \n"
                    "(profiles, checkpoints, the default bootstrap) would persist binds that ran \n"
                    "against unsettled configuration. Fix: build and finalize the configuration \n"
                    "first, pass it to the Spellbook before binding, then conjure. Automatic-mode \n"
                    "worlds and worlds without an active Crystallizer are not affected."
                )

    def conjure(
            self,
            policy: Optional[str] = "default",
            dynamic: bool = False,
            name: Optional[str] = None,
            conduit_logger: Optional[Any] = None,
            validation_warnings: bool = False,
    ) -> Conduit:
        """
        Public API

        Creates a new **Conduit** (execution channel) from this Spellbook.

        This method finalizes the configuration, validates all local spells, and instantiates the `Conduit`.
        Conjuring disables the default binding transaction; post-conjure bind/scan
        requires an explicit bind-family transaction through
        `begin_transaction("bind")` or
        `transaction("bind")`.

        Args:
            policy (str, optional):
                Access control policy for this conduit (dynamic-only modes). Must match a `Policies` enum member.
                Defaults to "default".
            dynamic (bool, optional):
                If True, operate in dynamic mode and require `system_state` to
                be dynamic. Defaults to False.
            name (str, optional):
                An optional name for the conduit.
            conduit_logger (Any, optional):
                An optional logger instance to attach to the conduit for logging purposes.
            validation_warnings (bool, optional):
                If True, log this Spellbook's validation warnings once, grouped by
                warning code, at WARNING level through the Spellbook logger. Warnings
                never stop conjure; they flag things that may fail later, such as a
                typed parameter no registered spell provides or a SpellMap default
                whose address has nothing bound (UNRESOLVED_INPUT, which the meld that
                constructs that spell must supply). Useful while
                learning or debugging a new graph. Defaults to False, which logs
                nothing.

        Returns:
            Conduit: The newly created Conduit instance.

        Raises:
            RuntimeError: If this Spellbook has already conjured a Conduit (only one is allowed).
            RuntimeError: If dynamic-only policies are used when `system_state` is "automatic" or when `dynamic` is False.
            RuntimeError: If the conjure would run dynamic while the Crystallizer is active and spells were
                bound before this Spellbook's configuration was finalized. Refused BEFORE the frame posture
                is settled (0.2.8211): the frame is left as it was, so an unsettled frame stays unsettled
                and a later automatic conjure there still runs automatic.
            ValueError: If the configuration fails validation or the policy string is invalid.
            SpellbookValidationError: If a spell is broken in the structural run (Phases 1-4), or a
                from-scratch resolution records an ERROR diagnostic; the report names the spells and no
                conduit is made, in automatic and dynamic mode alike, so no incident opens at conjure
                (named here since 0.2.8335; the behaviour is unchanged).

        Policies:
            - **Non-dynamic mode (dynamic=False)**: only `"default"` is allowed (linking disabled).
            - **Dynamic mode (dynamic=True and `system_state` is dynamic)**:
                * `"default"`: normal per-spell rules.
                * `"whitelist_all"`: lend every spell that isn't blocked, for create or read.
                * `"block_all"`: take part in no contract - no link from either side and no cluster.
                * `"inbound_only"` / `"outbound_only"`: say who may start a link; nothing else changes.

        Hook integration
        ----------------
        If the active SpellbookConfiguration has Conduit lifecycle hooks registered under this
        Spellbook's ID, they are fetched via
        "SpellbookCreationSystem.get_conjure_hook_map()" and invoked
        in the following order:

            1. "on_conduit_pre_created()"
                   Fired **before** the Conduit is constructed. No Conduit instance
                   is passed because it does not exist yet.

            2. "on_conduit_activated(conduit)"
                   Fired immediately after the Conduit has been constructed
                   (its "__init__" has run), but before it is wired into spells.

            3. "on_conduit_post_created(conduit)"
                   Fired after the Conduit has been integrated into all local
                   spells via
                   "SpellbookCreationSystem.define_conduit_into_spells".

        For conjured (root) conduits, these hooks receive:

            - pre  : no arguments
            - act : (conduit,)
            - post : (conduit,)
        """
        self.check_cleaned()
        mediator = self._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.CONJURE,
            metadata={
                "spellbook_id": self._id,
                "origin_surface": "spellbook.conjure",
            },
        )
        try:
            # Refuse the recorded-world configuration discipline on the mode
            # settlement WOULD produce, before settling: a refused conjure
            # must not leave its frame settled dynamic (0.2.8211).
            self._refuse_recorded_conjure_after_mutable_binds(
                self._effective_conjure_mode(dynamic)
            )
            return self._conjure_within_transaction_window(
                policy=policy,
                dynamic=self._settle_or_inherit_conjure_mode(dynamic),
                name=name,
                conduit_logger=conduit_logger,
                validation_warnings=validation_warnings,
            )
        finally:
            try:
                mediator.end_transaction_for_identity(
                    identity=self._transaction_identity,
                    transaction_type=ChangeTransactionType.CONJURE,
                )
            finally:
                # The conjure's runs are over: a conjured Book holds no worker threads (GitHub #622).
                self._release_phase_workers()

    def _conjure_existing_conduit(
            self,
            conduit: Conduit,
            *,
            policy: Optional[str] = "default",
            dynamic: bool = False,
            name: Optional[str] = None,
            restore_gate_enabled: Optional[bool] = None,
    ) -> Conduit:
        """
        Conjure this Book against a supplied, prepared normal Conduit.

        Purpose:
            Complete normal Spellbook setup without constructing a second
            Conduit. This is the private counterpart of conjure for an upgrade
            caller that has already prepared the existing runtime as a normal
            root. It deliberately has its own orchestration path.

        Contract:
            - The caller supplies a live, detached, unregistered normal conduit
              on this Book's frame, with normal ward/pool/store ownership ready.
              This method does not promote its status or transfer an old Book.
              Public lifecycle admission and a live receiving Book are caller
              preconditions; this private route does not repeat cleaned guards.
            - The Book may conjure once. Configuration selection occurred in
              its constructor; default/local/frame-wide rules remain unchanged.
            - Runs configuration, structural and resolution phases through the
              same helpers as ordinary conjure. Resolution uses the supplied ID
              from the start; no replacement Conduit or conduit ID is allocated.
            - Replaces Book lookup references and configured Conduit/Meld hooks.
              Old input/fast-door caches cannot grant access to prior definitions.
              Retains the conduit and spellspace creation stores themselves.
            - Rebinds registered manual Spaces, idle pooled Spaces and managed
              Spaces on the calling thread. The private caller must first return
              foreign-thread managed Spaces and stop concurrent scope acquisition;
              their thread-local stacks cannot be enumerated from this thread.
            - Preserves normal pre(), activation(conduit), post(conduit) ordering,
              owner stamping, record publication and RiskManager registration.
            - Input/configuration/phase/policy/name failures precede attachment.
              Once attached, publication failures have normal conjure semantics:
              the caller owns cleanup; arbitrary callback effects are not undone.
            - Name admission uses the shared Cloud namespace and permits this
              identity's existing lesser name. The upgrade caller reserves the
              destination across preparation; frame registration replaces its alias.

        Args:
            conduit: Existing runtime already prepared in normal status.
            policy: Normal conduit policy name, defaulting to "default".
            dynamic: Requested mode; the settled frame remains authoritative.
            name: Root name, or the prepared name/default when omitted.
            restore_gate_enabled: Admission state captured before the upgrade
                caller parked the target. None captures the state at this method's
                entry. Restoration occurs before activation callbacks may meld.

        Returns:
            Conduit: The exact supplied instance, attached to this Book.

        Raises:
            RuntimeError: If already conjured, not normal, terminally
                closed, or recorded configuration discipline is violated.
                Gate drain may time out. Also when it is called from inside a
                meld of that conduit: it would wait for that meld, so it's
                refused at once (0.2.8357, GitHub #473).
            ValueError: If the frame, configuration, policy or root name is invalid,
                or the supplied target is already registered as a root.
            SpellbookValidationError: If normal compilation rejects this Book.

        Threading / Lifecycle:
            Admits CONJURE before taking the Book lock. Parks the existing creation
            gate only during attachment and restores its prior admission state
            before activation hooks. Caller owns structural promotion/quiescence.
            Configuration callbacks and former Book objects are never disposed here.
        """
        if conduit._conduit_state is not ConduitState.normal:
            raise RuntimeError(
                "Existing-conduit conjure requires normal status. Prepare the "
                "lesser as a normal conduit before passing it to Spellbook."
            )
        if conduit._aetheric_frame is not self._aetheric_frame:
            raise ValueError("The existing conduit and receiving Spellbook must use the same frame.")
        if conduit._creation_gate.is_closed():
            raise RuntimeError("A terminally closed conduit cannot receive a new Spellbook.")
        # From inside a meld of that conduit, the conjure would wait for itself (0.2.8357, GitHub #473).
        CreationGate.refuse_calling_thread_inside((conduit._creation_gate,))

        mediator = self._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.CONJURE,
            metadata={
                "spellbook_id": self._id,
                "origin_surface": "spellbook._conjure_existing_conduit",
                "existing_conduit_id": conduit._id,
            },
        )
        try:
            effective_dynamic = self._settle_or_inherit_conjure_mode(dynamic)
            self._conjure_dynamic_hint = effective_dynamic
            with self._lock:
                if self._conjured:
                    raise RuntimeError("This Spellbook has already conjured a Conduit. Only one is allowed.")
                resolved_name = (
                    name or conduit._name or SpellbookCreationSystem._DEFAULT_ROOT_CONDUIT_NAME
                )
                # Refuse existing roots before phases can write resolution state
                # under their IDs. Registration rechecks under this lock later.
                with self._aetheric_frame._lock:
                    if conduit._id in self._aetheric_frame._conduits:
                        raise ValueError("The supplied conduit is already registered as a root.")
                    self._aetheric_frame._conduit_cloud._assert_name_available(
                        resolved_name, conduit._id,
                    )
                if (
                        effective_dynamic
                        and self._binds_before_configuration_count > 0
                        and self._crystallizer.activated
                ):
                    raise RuntimeError(
                        "Existing-conduit conjure with an active Crystallizer requires "
                        "configuration to be finalized BEFORE the first bind."
                    )
                # A frame-shared configuration is already locked, but this NEW
                # Book still needs its own origin-bearing configuration record.
                if self.is_configuration_locked():
                    self._validate_and_freeze_configuration()
                SpellbookCreationSystem._prepare_spellbook_for_conjure(
                    spellbook=self,
                    phase_scheduler_cls=PhaseScheduler,
                )
                cache_state = SpellbookCreationSystem._build_conjure_cache_state(
                    spellbook=self,
                    dynamic=effective_dynamic,
                    conduit_name=resolved_name,
                )
                # The ordinary preparation helper mints an ID. This route must
                # instead scope every phase to the supplied runtime's existing ID.
                SpellbookCreationSystem.run_resolution_phases_for_conduit(
                    spellbook=self,
                    conduit_id=conduit._id,
                    phase_scheduler_cls=PhaseScheduler,
                    force_skip_plan_phases=cache_state["cache_path"] == "full_hit",
                )
                if cache_state["cache_path"] != "full_hit":
                    SpellbookCreationSystem._enforce_conduit_resolution_valid(
                        spellbook=self,
                        conduit_id=conduit._id,
                    )
                policy_enum = SpellbookCreationSystem._resolve_conjure_policy(
                    spellbook=self, policy=policy, dynamic=effective_dynamic,
                )
                hook_map = SpellbookCreationSystem.get_conjure_hook_map(self)
                SpellbookCreationSystem.fire_conjure_hooks(
                    self, hook_map, "on_conduit_pre_created",
                )

                gate = conduit._creation_gate
                gate_was_enabled = (
                    gate.enabled if restore_gate_enabled is None else restore_gate_enabled
                )
                try:
                    gate.close_and_drain()
                    with conduit._lock:
                        with self._aetheric_frame._lock:
                            if conduit._conduit_state is not ConduitState.normal:
                                raise RuntimeError("The supplied conduit is no longer in normal status.")
                            if conduit._id in self._aetheric_frame._conduits:
                                raise ValueError("The supplied conduit is already registered as a root.")
                            self._aetheric_frame._conduit_cloud._assert_name_available(
                                resolved_name, conduit._id,
                            )

                            # Snapshot scope membership only for this one ownership
                            # transition; do not change ordinary pool or meld paths.
                            spaces = set(conduit._spellspace_registry)
                            spaces.update(conduit._spellspace_pool._idle)
                            spaces.update(conduit._spellspace_stack.get())
                            meld_runtimes = [conduit._meld]
                            meld_runtimes.extend(space._meld for space in spaces)
                            conduit._spellbook = self
                            conduit._configuration = self._configuration
                            conduit._name = resolved_name
                            conduit.__dynamic_environment__ = effective_dynamic
                            conduit._initialize_hook_baselines()
                            conduit._conduit_ward._policy = policy_enum
                            for runtime in meld_runtimes:
                                runtime._spellbook = self
                                runtime._owned_spells = self._spells
                                runtime._contracted_spells = self._contracted_spells
                                runtime._spells_by_id = self._spells_by_id
                                runtime._contracted_spells_by_id = self._contracted_spells_by_id
                                runtime._spell_id_pool = self._spell_id_pool
                                runtime._lookup_owned_spells = self._lookup_spells
                                runtime._lookup_contracted_spells = self._lookup_contracted_spells
                                runtime._resolution_conduit_id = conduit._id
                                runtime._dynamic_environment = effective_dynamic
                                runtime._root_creations = conduit._creations
                                runtime._cluster_creations = conduit._cluster_creations
                                runtime._input_resolution_cache.clear()
                                runtime._fast_meld_doors.clear()
                                runtime._fast_input_doors.clear()
                                runtime._bind_meld_hook_baseline(conduit._meld_hooks)
                            conduit._ensure_transaction_identity_registered()
                            conduit._refresh_devops_identity_state()
                            conduit._add_root_conduit()
                        # Match constructor registration without retaining the
                        # frame lock across Aether dispatch or recorder callbacks.
                        conduit._add_spells_to_aether()
                        conduit._emit_conduit_twin()
                finally:
                    # A promotion caller already parked before changing status.
                    # On pre-attachment failure it must finish rollback before
                    # waking waiters; standalone callers restore admission here.
                    if (
                            gate_was_enabled
                            and not gate.is_closed()
                            and (restore_gate_enabled is None or conduit._spellbook is self)
                    ):
                        gate.open()

                SpellbookCreationSystem._activate_conjured_conduit(
                    spellbook=self,
                    conduit=conduit,
                    hook_map=hook_map,
                    cache_state=cache_state,
                )
                return conduit
        finally:
            try:
                mediator.end_transaction_for_identity(
                    identity=self._transaction_identity,
                    transaction_type=ChangeTransactionType.CONJURE,
                )
            finally:
                # The conjure's runs are over: a conjured Book holds no worker threads (GitHub #622).
                self._release_phase_workers()

    def _conjure_within_transaction_window(
            self,
            *,
            policy: Optional[str],
            dynamic: bool,
            name: Optional[str],
            conduit_logger: Optional[Any],
            validation_warnings: bool,
    ) -> Conduit:
        """
        Internal

        Run the conjure creation pipeline inside the held CONJURE transaction
        window.

        Contract:
            - Called only by `conjure()` after the CONJURE change-control
              transaction has claimed the owning spellbook EXCLUSIVE.
            - Preserves the single-conjure invariant and the original creation
              flow unchanged.
            - Uses the disposal metadata established at bind without another
              matching pass or private-mutation check.
            - Re-enters frozen configuration with this Book's origin and effective
              mode when public frame setup already locked it, and binds the frame
              posture. Rich values stay frozen; the recorded world receives its
              Book and settled frame twins, including Rift visibility policy.
            - Passes `validation_warnings` to the creation system unchanged; only
              the public `conjure()` supplies it.
            - Re-checks the recorded-world configuration discipline on the
              SETTLED mode. `conjure()` already refused it on the predicted
              mode before settlement (0.2.8211); this call only fires if
              another Book settled the shared frame in between.
        Threading:
            - The CONJURE embargo is acquired by `conjure()` BEFORE this method
              takes the Spellbook lock, preserving embargo-then-lock ordering so
              a concurrent bind (spellbook INTENT, then lock) cannot deadlock a
              conjure (spellbook EXCLUSIVE, then lock).
        """
        self._conjure_dynamic_hint = dynamic
        with self._lock:
            # Dynamic-mode configuration discipline (crystallizer worlds), on
            # the SETTLED mode. conjure() refused it on the predicted mode
            # before settlement; this only fires if another Book settled the
            # shared frame between that prediction and settlement.
            self._refuse_recorded_conjure_after_mutable_binds(dynamic)
            if self._conjured:
                conduit_id = None
                conduit_name = None
                if self._conduit is not None:
                    conduit_id = self._conduit._id
                    conduit_name = self._conduit._name
                if self._logger is not None:
                    self._logger.error(
                        "Conjure denied: Spellbook already has a conduit "
                        f"(spellbook_id={self._id}, conduit_id={conduit_id}, "
                        f"conduit_name={conduit_name}).",
                        "conjure",
                        exc_info=True,
                    )
                raise RuntimeError(
                    "This Spellbook has already conjured a Conduit. "
                    "Only one is allowed per Spellbook. "
                    f"(spellbook_id={self._id}, conduit_id={conduit_id}, "
                    f"conduit_name={conduit_name})"
                )
            # No frame-wide spell_id check runs here: every bind already claimed its spell_ids in the spell-id
            # registry, refusing an object another Book holds (0.2.8327, GitHub #361; until then a preflight here).
            # Public frame setup and shared configuration can lock this Book before
            # its effective conjure mode exists. As in existing-conduit conjure,
            # re-freeze with origin now so recorded scopes have their owning Book.
            if self.is_configuration_locked():
                self._validate_and_freeze_configuration()
                self._bind_aetheric_frame_configuration_to_aether()

            spellbook_creation_system = SpellbookCreationSystem(
                spellbook=self,
                policy=policy,
                dynamic=dynamic,
                name=name,
                conduit_logger=conduit_logger,
                phase_scheduler_cls=PhaseScheduler,
                validation_warnings=validation_warnings,
            )
            try:
                return spellbook_creation_system.conjure()
            finally:
                try:
                    spellbook_creation_system.cleanup()
                except Exception as e:
                    if self._logger is not None:
                        self._logger.error(
                            f"Failed to cleanup SpellbookCreationSystem: {e}",
                            "conjure",
                            exc_info=True,
                        )

    def _set_policy_state(self, policy: Policies) -> None:
        """
        Internal

        Placeholder method to set the policy state for the conduit.

        Args:
            policy (Policies): The policy to set.
        """
        with self._lock:
            if policy == Policies.whitelist_all:
                self._block_all_spells = False
                self._whitelist_all_spells = True
            elif policy == Policies.block_all:
                self._block_all_spells = True
                self._whitelist_all_spells = False
            else:
                # Default: clear any prior flags
                self._block_all_spells = False
                self._whitelist_all_spells = False

    @contextmanager
    def _check_window(self, *, beside_binds: bool = False,
                      lender_spellbook_ids: Tuple[str, ...] = ()) -> Generator[None, None, None]:
        """
        Internal

        Hold this Book's `VALIDATE` transaction around a check, or around a late bind's compile (GitHub #531).

        Purpose:
            A check judges classes that a bind, a notch, a transfer or another check of this Book would change under
            it. The transaction claims the Book exclusively, so they wait for each other through the mediator.

        Contract:
            - Opens none where nothing can change beside the check: once conjured, in a frame that isn't dynamic or
              that sets `disable_all_transactions_after_conjure`.
            - Opens none where the calling thread's newest open session already claims this Book, such as a check
              inside a bind window: that claim keeps other checks and other threads' changes out.
            - Otherwise admits `VALIDATE`, waiting for the Book like any change, and ends it on every way out.
            - A check claims the Book exclusively; with `beside_binds`, a late bind's compile claims only the Book's
              check scope, so binds, staging and index moves go on and only a check waits.
            - With `lender_spellbook_ids`, as when borrowed classes are judged (GitHub #592), each of those Books is
              claimed shared as well, so that its changes wait.
            - Ends by the request it opened, so a Book torn down meanwhile still releases its claims.

        Args:
            beside_binds: True for a late bind's compile.
            lender_spellbook_ids: Books whose classes are judged and whose changes must wait.

        Returns:
            Generator[None, None, None]: The held window.

        Raises:
            RuntimeError: When the mediator can't admit the check within its wait.

        Threading:
            Takes no Book lock while it waits for admission.
        """
        if not self._changes_possible() or self._thread_holds_this_book():
            yield
            return
        mediator = self._get_required_transaction_mediator()
        request_id = mediator.start_transaction(
            identity=self._transaction_identity,
            transaction_type=ChangeTransactionType.VALIDATE,
            metadata={"spellbook_id": self._id, "origin_surface": "spellbook.check", "beside_binds": beside_binds,
                      "lender_spellbook_ids": lender_spellbook_ids},
        ).request.request_id
        failed = True
        try:
            yield
            failed = False
        finally:
            mediator.end_transaction_by_request_id(
                request_id, expected_type=ChangeTransactionType.VALIDATE, success=not failed,
            )

    def _judge_loans_after_commit(self) -> None:
        """
        Internal

        Have the borrowed classes this Book owes a check judged once the change that lent them has committed
        (GitHub #592).

        Contract:
            - Only after conjure, which judges everything it holds, and only where the Book can change.
            - Registers `_judge_loans` on the calling thread's open session, once for each Book, to run after the root
              session commits and releases its claims. Without one, as when a lender lends what it late-bound, the
              lender's ward runs `_judge_loans` itself once it has lent.

        Returns:
            None.

        Threading:
            Called by the lender's ward under its locks, so it judges nothing here.
        """
        if not self._conjured or not self._changes_possible():
            return
        session = self._get_required_transaction_mediator().get_active_session()
        if session is not None:
            session.register_after_release(f"loans:{self._id}", self._judge_loans)

    def _judge_loans(self) -> None:
        """
        Internal

        Judge the borrowed classes of this Book that owe a check, for its root conduit (GitHub #592).

        Contract:
            - Nothing to do once this Book or its root conduit has ended.

        Returns:
            None.

        Threading:
            Called with no claim and no lock of the lender's held.
        """
        with self._lock:
            if self._cleaned or self._conduit is None:
                return
            conduit = self._conduit
        conduit._judge_loans()

    def _changes_possible(self) -> bool:
        """
        Internal

        Say whether this Book can still change, as the frame's posture decides.

        Returns:
            bool: False once conjured in a frame that isn't dynamic or that disables transactions after conjure.
        """
        frame_configuration = self._aetheric_frame_configuration
        return (not self._conjured or frame_configuration is None
                or (frame_configuration.system_state is SystemState.dynamic
                    and not frame_configuration.disable_all_transactions_after_conjure))

    def _thread_holds_this_book(self) -> bool:
        """
        Internal

        Say whether the calling thread's newest open transaction session claims this Book.

        Returns:
            bool: True when that session's scopes include this Book's or its check scope.
        """
        session = self._get_required_transaction_mediator().get_active_session()
        if session is None:
            return False
        transaction_manager = self._aether._get_change_control_manager(self._aetheric_frame_name).transaction_manager()
        scope_keys = session.request.scope_keys
        return (transaction_manager.make_scope_key_spellbook(self._id) in scope_keys
                or transaction_manager.make_scope_key_spellbook_check(self._id) in scope_keys)

    def _invalid_index_ids(self) -> list[str]:
        """
        Internal

        Name the SpellIndexes of this Book whose structure is broken, for `validate_resolution` to mark what stands on
        them (GitHub #535, #531).

        Returns:
            list[str]: The index ids, as `SpellbookCreationSystem._invalid_index_ids` reads them.
        """
        return SpellbookCreationSystem._invalid_index_ids(self)

    def _run_structural_phases(self) -> dict[str, Sequence[UnitOfWork]]:
        """
        Internal

        Purpose:
            Execute structural phases (1-4) for this Spellbook.
        Contract:
            - Delegates structural orchestration to `SpellbookCreationSystem`.
            - Uses Spellbook's `PhaseScheduler` symbol to preserve patch points.
            - Does not mutate registry membership; updates phase artifacts only.
        Threading:
            Caller must hold the Spellbook lock for deterministic conjure ordering.
        Returns:
            Dict[str, Sequence[UnitOfWork]]: Phase execution result mapping.
        Raises:
            SpellbookValidationError: If structural validation marks any spell broken.
            Exception: Propagates scheduler/phase execution failures.
        """
        return SpellbookCreationSystem.run_structural_phases(
            spellbook=self,
            phase_scheduler_cls=PhaseScheduler,
        )

    def _get_or_create_phase_scheduler(
            self,
            phase_scheduler_cls: type[PhaseScheduler],
    ) -> PhaseScheduler:
        """
        Internal

        Return the Spellbook-owned persistent phase scheduler, creating it
        lazily on first use.

        Purpose:
            Provide the single long-lived scheduler that every conjure phase
            group and lazy revalidation run borrows, replacing the per-group
            construct/spawn/join lifecycle. Conjure runs use its worker pool
            and end it; revalidation runs use the calling thread (GitHub #622).

        Contract:
            - Creates the scheduler on first call with this Spellbook and its
              active configuration; later calls return the same instance.
            - Preserves the `phase_scheduler_cls` patch seam: when a caller
              supplies a different scheduler class than the live instance's
              type (test stubs), the live instance is cleaned and replaced so
              patched runs are deterministic.
            - The returned scheduler's worker pool is spawned lazily on its
              first run, not here.

        Args:
            phase_scheduler_cls:
                Scheduler class to instantiate (patch point; defaults to
                `PhaseScheduler` at every call site).

        Returns:
            PhaseScheduler: The live Spellbook-owned scheduler.

        Raises:
            RuntimeError: If the Spellbook has been cleaned.

        Threading:
            Callers hold the Spellbook lock on every phase-run path, so
            lazy creation does not race itself.
        """
        self.check_cleaned()
        scheduler = self._phase_scheduler
        if scheduler is not None and type(scheduler) is phase_scheduler_cls:
            return scheduler
        if scheduler is not None:
            # Patch-seam replacement: a different scheduler class was
            # requested than the live instance (test stubs). Retire the old
            # pool deterministically before installing the new one.
            try:
                scheduler.cleanup()
            except Exception as e:
                self._logger.error(
                    f"Error cleaning replaced phase scheduler: {e}",
                    "_get_or_create_phase_scheduler",
                    exc_info=True,
                )
        scheduler = phase_scheduler_cls(
            spellbook=self,
            configuration=self._configuration,
        )
        self._phase_scheduler = scheduler
        return scheduler

    def _release_phase_workers(self) -> None:
        """
        Internal

        End the phase scheduler's worker threads once a conjure is done, so a
        conjured Spellbook holds none (GitHub #622).

        Contract:
            - The scheduler itself stays: the checks after conjure borrow it and
              run on their calling thread, and a later pooled run would start a
              new pool.
            - Under the phase run lock, so it never cuts a run short.
            - Does nothing before the first run or after cleanup.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._phase_run_lock:
            scheduler = self._phase_scheduler
            if scheduler is not None:
                scheduler.release_workers()

    def _run_post_conjure_structural_phases(self, spells: Sequence[Spell]) -> None:
        """
        Internal

        Purpose:
            Execute structural phases for spells bound after conduit conjure.
        Contract:
            - Delegates execution to `SpellbookCreationSystem`.
            - Applies only to the provided spell sequence.
            - Leaves already-conjured conduit state intact.
        Threading:
            Takes no lock, and its callers hold no Spellbook lock (corrected at 0.2.8337, C7 of GitHub #209;
            this said the caller holds it). `_check_notched_version` calls it on the notch thread inside the
            notch's held window; `_compile_committed_late_binds` calls it on the bind window's thread after the
            window's claims are released, while other threads' melds of those spells are refused by their
            late-bind marks until the window ends. The phase runners beneath it
            (`SpellbookCreationSystem.run_post_conjure_structural_phases`,
            `SpellCompilerSystem.run_structural_phases`) take no lock either.
            Registered as a running check of the frame, so a spell in the copies it makes isn't taken apart before it
            ends (0.2.8351, GitHub #391).
        Args:
            spells: Newly bound spells requiring structural validation.
        Returns:
            None.
        Raises:
            SpellbookValidationError: If any provided spell validates as broken.
            Exception: Propagates phase execution failures.
        """
        with self._aetheric_frame._running_checks.registered():
            SpellbookCreationSystem.run_post_conjure_structural_phases(
                spellbook=self,
                spells=spells,
            )

    def _run_resolution_phases_for_conduit(
            self,
            conduit_id: str,
    ) -> dict[str, Sequence[UnitOfWork]]:
        """
        Internal

        Purpose:
            Execute conduit-scoped resolution phases (5-11) for one conduit id.
        Contract:
            - Delegates orchestration to `SpellbookCreationSystem`.
            - Uses Spellbook's `PhaseScheduler` symbol to preserve patch points.
            - Cleans temporary phase artifacts before returning.
        Threading:
            Caller must hold the Spellbook lock for a consistent conduit scope state.
        Args:
            conduit_id: Conduit id for resolution scope.
        Returns:
            Dict[str, Sequence[UnitOfWork]]: Phase execution result mapping.
        Raises:
            ValueError: If conduit_id is empty.
            Exception: Propagates phase execution failures.
        """
        return SpellbookCreationSystem.run_resolution_phases_for_conduit(
            spellbook=self,
            conduit_id=conduit_id,
            phase_scheduler_cls=PhaseScheduler,
        )

    def _run_resolution_phases_for_target_spell(
            self,
            conduit_id: str,
            target_spell: Spell,
    ) -> dict[str, Sequence[UnitOfWork]]:
        """
        Internal

        Purpose:
            Execute local resolution phases for one target spell in a conduit scope.
        Contract:
            - Delegates orchestration to `SpellbookCreationSystem`.
            - Uses Spellbook's `PhaseScheduler` symbol to preserve patch points.
            - Restricts cleanup and diagnostics to target-local scope.
        Threading:
            Caller must hold the Spellbook lock for deterministic target revalidation.
            Registered as a running check of the frame, so a spell in the copies it makes isn't taken apart before it
            ends (0.2.8351, GitHub #391).
        Args:
            conduit_id: Conduit id for resolution scope.
            target_spell: Spell being resolved locally.
        Returns:
            Dict[str, Sequence[UnitOfWork]]: Phase execution result mapping.
        Raises:
            ValueError: If conduit_id is empty or target_spell is None.
            PhaseExecutionError: On non-visibility execution failures.
        """
        with self._aetheric_frame._running_checks.registered():
            return SpellbookCreationSystem.run_resolution_phases_for_target_spell(
                spellbook=self,
                conduit_id=conduit_id,
                target_spell=target_spell,
                phase_scheduler_cls=PhaseScheduler,
            )

    def _run_deferred_resolution_phases_for_target_spell(
            self,
            conduit_id: str,
            target_spell: Spell,
    ) -> dict[str, Sequence[UnitOfWork]]:
        """
        Internal

        Purpose:
            Execute local deferred plan phases (8-11) for one target spell.
        Contract:
            - Delegates orchestration to `SpellbookCreationSystem`.
            - Uses Spellbook's `PhaseScheduler` symbol to preserve patch points.
            - Restricts execution/cleanup to target-local deferred scope.
        Threading:
            Caller must hold target spell synchronization for deterministic
            deferred runtime gating.
            Registered as a running check of the frame, so a spell in the copies it makes isn't taken apart before it
            ends (0.2.8351, GitHub #391).
        Args:
            conduit_id: Conduit id for deferred-resolution scope.
            target_spell: Spell being resolved in deferred mode.
        Returns:
            Dict[str, Sequence[UnitOfWork]]: Phase execution result mapping.
        Raises:
            ValueError: If conduit_id is empty or target_spell is None.
            PhaseExecutionError: On non-visibility execution failures.
        """
        with self._aetheric_frame._running_checks.registered():
            return SpellbookCreationSystem.run_deferred_resolution_phases_for_target_spell(
                spellbook=self,
                conduit_id=conduit_id,
                target_spell=target_spell,
                phase_scheduler_cls=PhaseScheduler,
            )

    #endregion
#endregion
