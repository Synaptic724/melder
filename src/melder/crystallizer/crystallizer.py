import threading
import time
from typing import TYPE_CHECKING, Any, Optional

from melder.crystallizer.asset_management.asset_management_system import (
    AssetManagementSystem,
)
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import (
    CrystallizerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration_builder import (
    CrystallizerConfigurationBuilder,
)
from melder.crystallizer.crystal_loader_system.crystal_loader_system import (
    CrystalLoaderSystem,
)
from melder.crystallizer.crystals.contract_crystal import (
    ContractCrystal,
)
from melder.crystallizer.crystals.crystallizer_crystal import (
    CrystallizerCrystal,
)
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.crystals.spell_crystal import SpellCrystal
from melder.crystallizer.crystals.spell_index_crystal import (
    SpellIndexCrystal,
)
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from melder.crystallizer.synthetic_module import SyntheticModule
from melder.utilities.custom_exceptions.storage_folder_error import StorageFolderError
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder
from melder.utilities.helpers.init_helpers import InitHelpers
from melder.utilities.logger.safe_logger import SafeLogger

if TYPE_CHECKING:
    from melder.aether.aether import Aether
    from melder.aether.conduit.conduit_ward.contract.contract import Contract
    from melder.aether.spellbook.bind.spell_index import SpellIndex
    from melder.aether.spellbook.spell import Spell



class Crystallizer(Cleanable):
    """
    Public facade and singleton ownership root for crystallizer behavior.

    Purpose:
        Present one stable public surface over the crystallizer's three V3
        subsystems while keeping their implementation objects private:

        - `PersistenceSystem`: the in-process record and checkpoint ledger.
        - `AssetManagementSystem`: cache, formation files, and external mesh.
        - `CrystalLoaderSystem`: admission planning and runtime unfolding.

        The package-level crystal classes remain value carriers, and
        `crystal_analysis` remains a shared service; neither becomes another
        root owned by callers.

    Usage:
        Importing `melder` constructs the hosting `Aether`, so subsequent
        `Crystallizer()` calls return its hosted facade. Create and activate a
        configuration, activate this root, then use facade verbs for profiles,
        checkpoints, formations, impact analysis, or restore. Treat the three
        owned subsystem classes as implementation boundaries; construct and
        operate them only through this facade.

    Contract:
        - Process-wide singleton privately hosted by `Aether`.
        - Construction starts unconfigured and inactive unless an explicit
          configuration is supplied; activation remains a separate act.
        - Public record, asset, analysis, and load operations require an
          activated root and reject use after cleanup.
        - Callers exchange names, ids, detached dictionaries, and crystal
          carriers through this facade. Persistence profiles, load plans,
          engines, and asset managers do not escape as public state.
        - Recording is passive: runtime owners push twins into `emit()`;
          this root does not discover or walk the live world.
        - Crystallizer-off worlds preserve runtime behavior because inactive
          emission paths do not record.

    Threading:
        The class lock protects singleton publication. The instance lock
        serializes lifecycle and facade state transitions; owned subsystems
        apply their own narrower locking contracts.

    Lifecycle / Cleanup:
        `Aether` owns the singleton. Cleanup is terminal and orders borrowers
        before the record: loader, assets, persistence, then configuration.
        Singleton bookkeeping is reset only after child teardown completes.

    Registration:
        MELDER KERNEL - guarded, access=public. A process-wide singleton privately
        hosted by `Aether`; the user configures, activates, and drives it through
        its facade verbs but never registers it with `bind()` - the guard refuses that.

    Subsystem Context:
        The public facade and ownership ROOT of the crystallizer. It presents one
        stable surface over the three V3 subsystems it privately owns -
        `PersistenceSystem` (the in-process record + checkpoint ledger),
        `AssetManagementSystem` (cache, formation files, external mesh), and
        `CrystalLoaderSystem` (admission planning + runtime unfolding) - while the
        crystal-twin value carriers and the `crystal_analysis` service stay
        callable seams beneath it. Callers exchange names, ids, detached dicts,
        and crystal carriers here; the subsystem objects never escape as public
        state.

    System Context:
        Crystallization is the DGR's serialize-then-restore capability, and this
        root is where the design's key discipline lives: recording is PASSIVE -
        runtime owners push twins into `emit()`, the root never discovers or walks
        the live world - so an active crystallizer observes the world being built
        rather than snapshotting it, and a crystallizer-off world runs identically
        because inactive emit paths simply do nothing. Owning the three subsystems
        privately behind one facade (with a strict teardown order loader -> assets
        -> persistence -> configuration) is what keeps persistence a cohesive
        capability the rest of Melder uses through verbs, not a set of engines
        callers must wire together.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. The persistence facade. Configure and activate it, then use the profile
        and checkpoint verbs (create_checkpoint, load_checkpoint, describe_profile,
        list_checkpoint_ids) plus analyze_impact(...). Every emit verb is a NO-OP while
        inactive.
    """

    _instance = None
    _lock = threading.RLock()
    _initialized = False
    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_aether",
        "_configuration",
        "_configured",
        "_activated",
        "_persistence_system",
        "_asset_management_system",
        "_crystal_loader_system",
        "_checkpoint_interval_seconds",
        "_last_automatic_checkpoint_monotonic",
        "_auto_flush_checkpoints",
        "_logger",
    ]

    def __new__(
            cls,
            *args: object,
            **kwargs: object,
    ) -> Crystallizer:
        """
        Ensure `Crystallizer` behaves as a singleton.

        Contract:
            - PROCESS-WIDE SINGLETON via double-checked locking: every construction
              returns THE SAME instance.
            - Allocation only; whether the instance is usable is decided by
              `__init__`.

        Threading:
            Double-checked under the class lock; safe to call concurrently.

        Lifecycle / Cleanup:
            Allocation only.

        Returns:
            Crystallizer: The one process-wide crystallizer instance.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
            self,
            *,
            aether: Optional[Aether] = None,
            configuration: Optional[CrystallizerConfiguration] = None,
    ) -> None:
        """
        Initialize the singleton crystallizer root.

        Args:
            aether:
                Hosting `Aether` singleton. REQUIRED for the first
                construction - the body refuses without it - but declared
                optional so that `Crystallizer()` is a legal SINGLE-ACCESS
                LOOKUP once the root exists. Python binds arguments before
                `__init__` runs, so a mandatory parameter would make the bare
                lookup a TypeError no matter how early the initialized check
                sits. The default is what keeps the lookup reachable; the
                `aether is None` branch below is what keeps the host
                mandatory.
                In practice only `Aether.__init__` passes it: the root is
                constructed EAGERLY there (owner ruling 2026-08-03) alongside
                Nexus and MutationResearch.
            configuration:
                Optional initial crystallizer configuration. When omitted, the
                root starts unconfigured and inactive.

        Contract:
            - RUNS ITS BODY ONCE. After the first successful initialization, later
              constructions return early, so CONSTRUCTOR ARGUMENTS ARE SILENTLY
              IGNORED - a second call is a lookup, not a reconfiguration.
            - ROLLS BACK ITS OWN ALLOCATION when constructed without an Aether before
              the singleton is initialized: it clears `_instance` and the initialized
              flag so the half-built object is NOT left installed. That is what makes
              a pre-boot `Crystallizer()` probe safe - a later proper construction
              still gets a clean singleton.
            - Consequently `Crystallizer._initialized` is the honest test for "is
              there a usable crystallizer", which is exactly why the emission seams
              check it before pulling the singleton.

        Threading:
            Initialization and rollback are performed under the class lock.

        Lifecycle / Cleanup:
            One-time; a failed pre-boot construction leaves no residue.

        Returns:
            None.
        """
        if Crystallizer._initialized:
            return

        if aether is None:
            with Crystallizer._lock:
                if Crystallizer._instance is self and not Crystallizer._initialized:
                    Crystallizer._instance = None
                    Crystallizer._initialized = False
            raise ValueError("Aether must be provided to initialize Crystallizer.")

        try:
            super().__init__()
            self._id: str = IDBuilder.create_id()
            self._aether: Optional[Aether] = aether
            self._configuration: Optional[CrystallizerConfiguration] = None
            self._configured: bool = False
            self._activated: bool = False
            # Silent until `activate()`: the Aether builds this root before the
            # utility system that hands out loggers.
            self._logger: SafeLogger = InitHelpers.resolve_safe_logger(None)
            self._persistence_system: PersistenceSystem = PersistenceSystem()
            # Same-rank children (V3 ownership): the record and the asset
            # system. The asset system BORROWS the record (feedstock in,
            # insert sink back) and OWNS the cache + the optional
            # ExternalPersistenceManager the user attaches via
            # configure_external_persistence_manager. Its files lie where
            # the Aether's StorageFolders say (0.2.8354, GitHub #488).
            self._asset_management_system: AssetManagementSystem = (
                AssetManagementSystem(
                    self._persistence_system, storage_folders=aether.storage_folders
                )
            )
            # The unfold owner (V3 third child): every load runs through
            # its mediated admission pipeline and it remembers the last
            # load's detached payload. The borrowed aether (may be None in
            # bare-record tests) lets load verbs claim system-wide load
            # authority through the Aether LoadGate for their span.
            self._crystal_loader_system: CrystalLoaderSystem = (
                CrystalLoaderSystem(self._persistence_system, aether=aether)
            )
            # Automatic-checkpoint cadence; installed from the frozen
            # configuration at activate() (0.0 = not yet activated).
            self._checkpoint_interval_seconds: float = 0.0
            self._last_automatic_checkpoint_monotonic: float = 0.0
            self._auto_flush_checkpoints: bool = False

            if configuration is not None:
                self.configure(configuration)
            Crystallizer._initialized = True
        except Exception:
            with Crystallizer._lock:
                if Crystallizer._instance is self:
                    Crystallizer._instance = None
                Crystallizer._initialized = False
            raise

    def cleanup(self) -> None:
        """
        Tear down the crystallizer root and release singleton publication.

        Contract:
            - Idempotent and terminal; public methods reject later use.
            - Cleans the loader and asset borrowers before the persistence
              record they reference, preserving the V3 edge and lock laws.
            - Cleans the installed configuration after all three subsystems,
              and its logger last.
            - Resets class-level singleton state only after instance teardown.

        Returns:
            None.

        Threading:
            Serialized by the instance lock. Singleton publication is reset
            under the class lock after owned state has been released.

        Lifecycle / Cleanup:
            Called by the hosting `Aether` during root teardown. This method
            does not deactivate and preserve state; use `deactivate()` for
            that reversible lifecycle transition.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            # Children first, borrowers BEFORE the record they borrow:
            # loader, then assets, then the record.
            if (
                    self._crystal_loader_system is not None
                    and not self._crystal_loader_system.cleaned
            ):
                self._crystal_loader_system.cleanup()
            if (
                    self._asset_management_system is not None
                    and not self._asset_management_system.cleaned
            ):
                self._asset_management_system.cleanup()
            if self._persistence_system is not None and not self._persistence_system.cleaned:
                self._persistence_system.cleanup()
            if self._configuration is not None:
                self._configuration.cleanup()
            self._configured = False
            self._activated = False

            del self._crystal_loader_system
            del self._asset_management_system
            del self._persistence_system
            del self._checkpoint_interval_seconds
            del self._last_automatic_checkpoint_monotonic
            del self._auto_flush_checkpoints
            del self._configuration
            del self._aether
            del self._id
            self._logger.cleanup()
            del self._logger
        with Crystallizer._lock:
            Crystallizer._instance = None
            Crystallizer._initialized = False

    @classmethod
    def _reset_singleton_for_tests(cls) -> None:
        """
        Reset the singleton for isolated test setup.

        Contract:
            - Cleans unconditionally. `cleanup()` guards its own `_cleaned`
              flag, so a caller-side liveness check buys nothing.
            - Tolerates a HUSK: `__new__` publishes the instance before
              `__init__` runs, so a construction that fails on the signature
              leaves one installed with no `_cleaned` slot at all. Its
              `cleanup()` raises `AttributeError` reading its own guard;
              there is nothing live to release.
            - Clears `_instance` / `_initialized` on every path.

        Returns:
            None.
        """
        with cls._lock:
            instance = cls._instance
        if instance is not None:
            try:
                instance.cleanup()
            except AttributeError:
                pass
        with cls._lock:
            cls._instance = None
            cls._initialized = False

    @property
    def id(self) -> str:
        """
        Return the stable crystallizer root id.

        Contract:
            - Identifies the singleton instance, assigned once at first successful
              initialization and stable for the process.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            str: Stable root id.
        """
        self.check_cleaned()
        return self._id

    @property
    def configured(self) -> bool:
        """
        Return whether a configuration is installed.

        Contract:
            - Reports that a configuration has been INSTALLED, not that recording is
              happening - that is `activated`.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            bool: True when crystallizer has an installed configuration.
        """
        self.check_cleaned()
        return self._configured

    @property
    def is_configured(self) -> bool:
        """
        Alias for the configured-state flag.

        Contract:
            - ALIAS for the `configured` property, kept for call-site readability.
              Identical behaviour and identical guard.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            bool: True when a configuration is installed.
        """
        return self.configured

    @property
    def activated(self) -> bool:
        """
        Return whether the crystallizer root is active.

        Contract:
            - Reports that the crystallizer is LIVE and recording. Every emission seam
              in the codebase checks this before emitting, which is why a missing
              record never implies a failed operation.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            bool: True when configuration is installed and activated.
        """
        self.check_cleaned()
        return self._activated

    @property
    def is_activated(self) -> bool:
        """
        Alias for the activated-state flag.

        Contract:
            - ALIAS for the `activated` property, kept for call-site readability.
              Identical behaviour and identical guard.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            bool: True when the crystallizer root is active.
        """
        return self.activated

    @property
    def configuration(self) -> Optional[CrystallizerConfiguration]:
        """
        Return the installed configuration, if any.

        Contract:
            - Returns the INSTALLED configuration by reference, not a copy. None means
              nothing has been installed yet.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            Optional[CrystallizerConfiguration]: Installed configuration.
        """
        self.check_cleaned()
        return self._configuration

    def create_configuration(self) -> CrystallizerConfiguration:
        """
        Create a fresh crystallizer configuration object.

        Contract:
            - FACTORY ONLY: returns a FRESH, unattached `CrystallizerConfiguration`
              and does NOT install it. Note that activating that configuration marks
              only the policy object ready - installing it here is a separate step.

        Threading:
            Unsynchronized read; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the object has been cleaned.

        Returns:
            CrystallizerConfiguration: New mutable config object.
        """
        self.check_cleaned()
        return CrystallizerConfiguration()

    def create_configuration_builder(self) -> CrystallizerConfigurationBuilder:
        """
        Create a fresh fluent builder for crystallizer configuration assembly.

        Purpose:
            Close the last hole in the configuration ladder. `Aether` and
            `MutationResearch` both expose this factory and
            `CrystallizerConfigurationBuilder` has always existed and been
            exported from the package root - the crystallizer just never
            published a door to it, so callers had to import the builder class
            themselves while the other two roots handed it over.

        Contract:
            - FACTORY ONLY. Returns a fresh builder wrapping a new configuration
              and does NOT install anything here.
            - The builder's exits are one-shot and they are NOT the same rung:
              `build()` yields a MUTABLE configuration, `finalize()` a frozen
              one, `activate()` an activated one. Installing whichever you get
              is still a separate `configure()` / `activate()` call on this
              root - a built configuration is not a live crystallizer.

        Threading:
            Unsynchronized read of a plain flag; a snapshot only.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`. The returned builder is the caller's
            to own; this root does not retain or clean it.

        Raises:
            RuntimeError: If the crystallizer has been cleaned.

        Returns:
            CrystallizerConfigurationBuilder: New builder instance.
        """
        self.check_cleaned()
        return CrystallizerConfigurationBuilder()

    def configure(self, configuration: CrystallizerConfiguration) -> None:
        """
        Install one configuration on the crystallizer root.

        Contract:
            - INSTALLS ONLY - it does not validate, freeze or activate, and it accepts a
              configuration that is still mutable. Passing an unactivated one succeeds
              here and fails later at `activate()`.
            - Type-checked: a non-`CrystallizerConfiguration` raises `TypeError`.
            - Replaces any previously installed configuration outright.

        Args:
            configuration:
                Configuration object to install.

        Returns:
            None.

        Raises:
            TypeError:
                If the supplied object is not a crystallizer configuration.
            RuntimeError:
                If crystallizer is already active.
        """
        self.check_cleaned()
        if not isinstance(configuration, CrystallizerConfiguration):
            raise TypeError(
                "configuration must be a CrystallizerConfiguration instance."
            )
        with self._lock:
            if self._activated:
                raise RuntimeError(
                    "Cannot reconfigure Crystallizer while it is active."
                )
            self._configuration = configuration
            self._configured = True

    def activate(
            self,
            configuration: Optional[CrystallizerConfiguration] = None,
    ) -> None:
        """
        Activate the crystallizer root using one activated configuration.

        Contract:
            - ORDERING RULE: THE CONFIGURATION MUST BE ACTIVATED FIRST. Activating with
              a merely-frozen configuration raises, so `configuration.activate()`
              precedes this call.
            - Passing a configuration is a convenience that configures first; omitting
              it uses whatever is installed.
            - Two distinct failure modes: "not configured" and "configuration not
              activated".
            - This is the switch every emission seam in the codebase checks, which is
              why a missing record never implies a failed operation upstream.
            - Takes the logger that the Aether's utility system hands out now. It
              stays silent when a program hasn't switched on Melder's logging.

        Args:
            configuration:
                Optional configuration to install before activation.

        Returns:
            None.

        Raises:
            RuntimeError:
                If no configuration is installed or the configuration has not
                itself been activated.
        """
        self.check_cleaned()
        if configuration is not None:
            self.configure(configuration)
        self._require_configured()
        if not self._configuration.activated:
            raise RuntimeError(
                "CrystallizerConfiguration must be activated before activating Crystallizer."
            )
        self._configuration.validate()
        self._refresh_logger()
        with self._lock:
            self._activated = True
            # Install the checkpoint policy from the frozen configuration:
            # cadence for the emit-driven ticker, retention for the ledger.
            self._checkpoint_interval_seconds = (
                float(self._configuration.checkpoint_interval_minutes) * 60.0
            )
            self._persistence_system.set_checkpoint_retention(
                self._configuration.max_persistence_crystals
            )
            self._auto_flush_checkpoints = (
                self._configuration.auto_flush_checkpoints
            )
            # Restore driver policy (S4, parallel_restore_ulid_identity;
            # owner ruling 2026-07-19: parallel is the driver): install
            # the loader's execution pool from the frozen configuration.
            # The three knobs are defaulted-optional by validate()'s
            # contract, so activation reads the typed properties (schema
            # defaults True/4/60000) exactly like checkpoint policy above.
            self._crystal_loader_system.configure_restore_scheduler(
                parallel_enabled=(
                    self._configuration.restore_parallel_enabled
                ),
                worker_count=(
                    self._configuration.restore_scheduler_workers
                ),
                barrier_timeout_ms=(
                    self._configuration
                    .restore_scheduler_barrier_timeout_milliseconds
                ),
            )
            self._last_automatic_checkpoint_monotonic = time.monotonic()
        # Self-emission: the recorder's own policy is recorded truth.
        # Activation is the crystallizer's configured moment, so the twin
        # emits here into the (now live) active profile - a cache-booted
        # world can reload this exact policy via
        # CrystallizerConfiguration.load_recorded_dictionary before
        # activating its own crystallizer.
        self._emit_policy_twin()
        # Root catch-up: the Aether structurally precedes the crystallizer
        # (it hosts it), so its configuration twin could never record at
        # its own activation in the normal boot order. Now that recording
        # is live, capture the already-active root exactly once - a
        # targeted root emission, not a world walk (bind still owns every
        # structural emission).
        if (
                self._aether is not None
                and self._aether.configured
                and self._aether.configuration is not None
        ):
            self._aether.configuration.emit_configured_twin_when_recording()

    def _refresh_logger(self) -> None:
        """
        Internal

        Take the logger that the hosted utility system hands out now.

        Contract:
            - Cleans the wrapper that it replaces, except when both wrap the same
              logger: cleaning the old one would then end the new one, too.

        Returns:
            None.
        """
        displaced = self._logger
        self._logger = InitHelpers.resolve_channel_logger(
            self,
            groups=["crystallizer", "persistence"],
            system_groups=["crystallizer", "aether"],
            props={"component": "crystallizer"},
            channels="system",
        )
        if displaced._logger is not self._logger._logger:
            displaced.cleanup()

    def _emit_policy_twin(self, profile_name: Optional[str] = None) -> None:
        """
        Internal emission seam

        Emit the crystallizer's own policy twin from the frozen
        configuration.

        Purpose:
            The recorder's policy is recorded truth, and EVERY snapshot
            must be self-describing (owner ruling): activation emits the
            twin first, and every checkpoint seal re-emits it so each
            checkpoint carries the policy alongside all the other
            captured items - a single cached crystal then tells a booting
            process exactly which recording policy made it.

        Contract:
            - NO-OP while not activated (emit gates internally as well).
            - The twin records the CONFIGURED surface: fluent-built
              configurations legally leave optional keys unset, and the
              reload lane backfills-with-report on the way back in.
            - Replace-on-emit keeps exactly one live twin per profile;
              per-seal re-emission costs one small payload per checkpoint.

        Args:
            profile_name:
                Profile the policy twin records into; None means the
                active profile. A profile-scoped checkpoint passes its
                explicit target so the twin lands in the sealed profile
                instead of leaking into the active one (BUG-158).

        Returns:
            None.
        """
        if not self._activated or self._configuration is None:
            return
        configuration_payload: dict[str, object] = {}
        for property_name in self._configuration.available_properties.keys():
            if not self._configuration.has_property(property_name):
                continue
            property_value = self._configuration.get_property(property_name)
            if (
                    isinstance(property_value, (str, int, float, bool))
                    or property_value is None
            ):
                configuration_payload[property_name] = property_value
            elif isinstance(property_value, (list, tuple, set, frozenset)):
                configuration_payload[property_name] = [
                    str(item) for item in property_value
                ]
            else:
                configuration_payload[property_name] = str(property_value)
        # Direct record (NOT self.emit): the seal paths call this seam,
        # and emit's cadence ticker could interleave an automatic seal
        # mid-checkpoint. The record verb is the same sink minus the
        # ticker.
        self._persistence_system.record(
            CrystallizerCrystal(configuration_payload=configuration_payload),
            profile_name=profile_name,
        )

    def _maybe_create_automatic_checkpoint(self) -> None:
        """
        Internal

        Seal an automatic checkpoint when the configured cadence elapsed.

        Purpose:
            The emit-driven ticker: every sink verb calls this after
            recording. When at least `checkpoint_interval_minutes` of wall
            time passed since the previous automatic checkpoint, the active
            profile's whole record is sealed into a new PersistenceCrystal.
            Activity-driven by design - a quiet world emits nothing and
            therefore mints nothing; no background thread exists.

        Contract:
            - NO-OP while not activated.
            - The cadence stamp advances BEFORE sealing so a failing seal
              cannot hot-loop on every subsequent emit.
            - Ledger retention (FIFO dropout) is enforced by the
              persistence system at every seal.
            - A file that can't be written fails no caller (0.2.8354, GitHub
              #488): the change that set this off, such as a late bind, has
              done its work already. The refusal is logged at WARNING, and the
              checkpoint stays in memory. Any other error propagates, also one
              of an external manager with strict uploads.
            - One that is never written harms no other checkpoint, because each
              holds the whole world (0.2.8356, GitHub #512).

        Returns:
            None.
        """
        if not self._activated:
            return
        now = time.monotonic()
        with self._lock:
            if (
                    now - self._last_automatic_checkpoint_monotonic
                    < self._checkpoint_interval_seconds
            ):
                return
            self._last_automatic_checkpoint_monotonic = now
        # Every snapshot is self-describing: the policy twin re-emits before
        # each seal (owner ruling).
        self._emit_policy_twin()
        sealed_id = self._persistence_system.create_checkpoint(
            description="automatic cadence checkpoint",
        )
        if self._auto_flush_checkpoints:
            # Crash-safe lane: the cadence seal ships to the local cache
            # immediately (one atomic file per interval), then to
            # the external manager when one is attached (the DB opt-in).
            # S3 decomposition: one asset verb runs both legs.
            try:
                self._asset_management_system.flush_checkpoint(sealed_id)
            except StorageFolderError as error:
                self._logger.warning(
                    f"An automatic checkpoint wasn't written: {error} It stays in memory, and "
                    f"flush_checkpoint({sealed_id!r}) can write it later.",
                    "_maybe_create_automatic_checkpoint",
                )

    def deactivate(self) -> None:
        """
        Deactivate the crystallizer root without dropping configuration.

        Contract:
            Stops activated-only facade operations and future recording while
            preserving the installed configuration and all subsystem state.
            Existing profiles, checkpoints, cache files, and formation files
            are not deleted.

        Returns:
            None.

        Threading:
            Serialized by the instance lock.

        Lifecycle / Cleanup:
            Reversible through `activate()`. This is not teardown and does
            not clean any owned object.
        """
        self.check_cleaned()
        with self._lock:
            self._activated = False


    def get_spell_crystal(
            self,
            spell_id: str,
            frame_name: Optional[str] = None,
    ) -> SpellCrystal:
        """
        Return the recorded custody crystal for one spell (active profile).

        Purpose:
            The runtime custody lookup: loaders (seed/unseed) and
            MutationResearch fetch a spell's crystal through this facade -
            the persistence model stays in the depths. Fetch fresh per
            use; the record cleans displaced crystals on re-emission, so
            long-lived references go stale by design.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Returns the SEALED crystal for one spell id, which is a point-in-time
              record and not a live view of the spell.
            - Per frame (0.2.8214): under per-frame spell ids one spell id may be
              recorded once per frame. `frame_name` selects that frame's copy;
              without it the lowest custody key answers.

        Args:
            spell_id:
                The spell's SHA256 identity, or a full custody key.
            frame_name:
                Optional frame whose copy is wanted.

        Returns:
            SpellCrystal:
                The currently recorded crystal for the spell.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If the active profile records no crystal for `spell_id`.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.get_spell_crystal(
            spell_id, frame_name=frame_name
        )

    def describe_mutation_research_record(self) -> Optional[dict[str, object]]:
        """
        Return the recorded MutationResearch twin payload (active profile).

        Purpose:
            The MR hydration read facade: at activation the MR root pulls
            the recorded composition to rebuild its research registry from
            the record. Detached dict only - the persistence model stays
            in the depths.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Describes the recorded mutation-research state, not the live singleton -
              the two can disagree if recording was off for part of the run.

        Returns:
            Optional[Dict[str, object]]:
                The recorded twin's `describe()` payload (carrying
                `configuration_payload` and `composition_payload`), or None
                when the active profile has never recorded the MR twin.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.describe_mutation_research_record()

    def analyze_impact(
            self,
            module_name: Optional[str] = None,
            spell_id: Optional[str] = None,
    ) -> dict[str, object]:
        """
        Answer blast-radius questions over the recorded custody surface.

        Purpose:
            The S3 impact facade: "which spells does this module reach?",
            "what does changing this spell touch?", or - with no
            arguments - the full source-drift report ("what will my
            uncommitted edits break?"). Read-only over the record; the
            live runtime is never inspected.

        Contract:
            - module_name -> that module's transitive blast radius.
            - spell_id -> the spell's root-module radius (+ identity).
            - Both None -> the engine's full describe (custody counts +
              drift statuses + radii for every drifted/absent module).
            - Supplying BOTH refuses (one question per call).
            - Unknown modules/spells answer honestly with "unknown_*"
              markers, never a raise.

        Args:
            module_name:
                Optional canonical module name at the blast center.
            spell_id:
                Optional spell SHA256 custody identity.

        Returns:
            Dict[str, object]: The detached impact view.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            ValueError:
                If both module_name and spell_id are supplied.
        """
        self.check_cleaned()
        self._require_activated()
        if module_name is not None and spell_id is not None:
            raise ValueError(
                "analyze_impact answers one question per call: supply "
                "module_name OR spell_id, not both."
            )
        # Lazy import mirrors the loader's runtime-surface import law.
        from melder.crystallizer.crystal_analysis.impact_engine import (
            ImpactEngine,
        )

        engine = ImpactEngine(
            self._persistence_system.describe_spell_crystals()
        )
        try:
            if module_name is not None:
                return engine.blast_radius_of_module(module_name)
            if spell_id is not None:
                return engine.blast_radius_of_spell(spell_id)
            return engine.describe()
        finally:
            engine.cleanup()

    def capture_index_graft(self, index_id: str) -> dict[str, object]:
        """
        Capture one spell_index's graft record from the active profile.

        Purpose:
            The graft lane's capture half (owner ruling: the graft unit
            is the INDEX - all members, custody, selection). The record
            is a versioned, JSON-safe dict; store it wherever you like
            (mesh handlers, formations, plain files) and hand it to
            graft_index against any live conjured book.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - CAPTURES a graft for one index without applying it anywhere; capture and
              application are deliberately separate steps.

        Args:
            index_id:
                The recorded index identity.

        Returns:
            Dict[str, object]: The versioned graft record.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
            KeyError: If no index twin is recorded under `index_id`.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.capture_index_graft(index_id)

    def graft_index(
            self,
            graft_record: dict[str, object],
            host_spellbook: Any,
            skip_resident: bool = False,
            merge_into_index: Optional[Any] = None,
            adopt_recorded_selection: bool = False,
    ) -> dict[str, object]:
        """
        Re-integrate one captured index into a LIVE host book.

        Purpose:
            The graft lane's restore half: the selected member binds
            ACTIVE (bind creates the fresh index and selects it), parked
            members ride bind_inactive onto it - normal verbs only,
            existing indexes never mutated. Blast-radius due diligence
            is one call away: analyze_impact BEFORE grafting into a
            world you care about.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - APPLIES a captured graft through the graft runner, so unlike
              `capture_index_graft` this one MUTATES live state.
            - The runner is imported lazily inside the call, following the loader's
              runtime-surface import law - so an import cost lands on first use rather
              than at module load.

        Args:
            graft_record:
                The versioned record from capture_index_graft.
            host_spellbook:
                The live, CONJURED book receiving the graft (live-object
                facade per the create_spell_crystal precedent).
            skip_resident:
                True skips members already resident in the host frame
                (shortfall each); False refuses the whole graft on the
                first resident member (default - the conservative
                overlap rule).
            merge_into_index:
                MERGE MODE (slice 3, 2026-07-11): a LIVE SpellIndex in
                the host frame; members park onto IT via the public
                bind_inactive verb instead of minting a fresh index.
                Fresh-index-only remains the default.
            adopt_recorded_selection:
                Merge-mode only: notch the record's selected member
                active on the target after grafting (public notch verb;
                honest shortfall when the selection did not graft).

        Returns:
            Dict[str, object]: The runner's detached report ({status,
            recorded/live index ids, merged_into_existing,
            selection_adopted, members_bound, members_parked,
            skipped_resident, shortfalls}).

        Raises:
            RuntimeError: If crystallizer is cleaned/not active, the
                host is unconjured, or a resident member is met without
                skip_resident.
            ValueError: If the record is not a spell_index graft, was
                written by a newer record major, or its selected member
                cannot anchor.
        """
        self.check_cleaned()
        self._require_activated()
        # Lazy import mirrors the loader's runtime-surface import law.
        from melder.crystallizer.crystal_loader_system.graft_runner import (
            GraftRunner,
        )

        runner = GraftRunner(
            graft_record,
            host_spellbook,
            skip_resident=skip_resident,
            merge_into_index=merge_into_index,
            adopt_recorded_selection=adopt_recorded_selection,
        )
        try:
            return runner.run()
        finally:
            runner.cleanup()

    def emit_spell_crystal(self, crystal: SpellCrystal, active: bool = True) -> None:
        """
        Record one custody crystal into the active profile's locations.

        Purpose:
            The bind-seam emission verb: active binds record active;
            staged (bind_inactive) binds record inactive - mirroring the
            spellbook's own active/parked split.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            crystal:
                The custody crystal to record.
            active:
                Which record location receives it (default active).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.record_spell_crystal(crystal, active=active)
        self._maybe_create_automatic_checkpoint()

    def emit_spell_removed(
            self,
            spell_id: str,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Evict one removed spell's custody from the record.

        Purpose:
            Called by the spellbook's true-removal seams (the spell-cleanup
            route's `_cleanup_and_remove_spell` for an active version and
            `_dispose_spell` for a parked one; the public
            `cleanup_and_remove_spell` until 0.2.8318). Custody leaves both record locations
            so restore never rebuilds a shed spell. The module world is NOT
            touched here: the spell's own cleanup path owns its teardown.

        Contract:
            - NO-OP while the crystallizer is not activated.
            - Addresses one custody key (0.2.8214): the spell id under
              process-wide ids (the frame is ignored), "<spell_id>@<frame>"
              under per-frame ids, so only that frame's copy leaves.

        Args:
            spell_id:
                The removed spell's SHA256 identity.
            frame_name:
                The frame of the Book removing the spell; required under
                per-frame spell ids.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
            ValueError:
                Under per-frame spell ids when `frame_name` is None.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_spell_crystal(
            self._custody_key_for(spell_id, frame_name)
        )
        self._maybe_create_automatic_checkpoint()

    def emit_conduit_removed(self, conduit_id: str) -> None:
        """Record one scope's retirement without evicting its shared Spellbook.

        Contract:
            Inactive recording is a no-op. The persistence owner removes the
            id's record, then normal checkpoint cadence may seal a checkpoint.
            The facade never reaches back into the live Conduit.
        Args:
            conduit_id: Retired runtime identity, used only within the record.
        Returns:
            None.
        Raises:
            RuntimeError: The Crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_conduit_crystal(conduit_id)
        self._maybe_create_automatic_checkpoint()

    def emit_spellbook_removed(self, spellbook_id: str) -> None:
        """
        Evict one dead spellbook's ENTIRE record subtree.

        Purpose:
            Called by Spellbook._cleanup_components at true book death
            (root-conduit teardown and direct cleanup both land there).
            The book twin, its conduit twin(s), and all its spell custody
            leave the record so restore never rebuilds a dead book's world.
            Lesser conduits share the root's book and never trigger this.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            spellbook_id:
                The dead spellbook's identity.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_spellbook_subtree(spellbook_id)
        self._maybe_create_automatic_checkpoint()

    def create_contract_crystal(self, contract: Contract) -> ContractCrystal:
        """
        Build one relationship twin from a live ward Contract.

        Purpose:
            Project the contract's full truth - both conduit endpoints, both
            sides' spell Details, SpellIndex subscriptions and borrow all
            (#565), whether only a pull made the link (#579) or a sharing
            cluster did (#584) - into detached plain data. A sharing
            cluster's own switches aren't recorded: the load's rejoin makes
            them again. Callers emit the result so replace-on-emit
            keeps exactly one snapshot per contract.

        Contract:
            - Snapshots under the contract's own lock (consistent view of
              both detail maps).
            - Enum values project as `.name` strings; sources sets project
              as sorted lists; index identities are record-local ULIDs.

        Args:
            contract:
                The live Contract to snapshot.

        Returns:
            ContractCrystal: Detached relationship snapshot.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
        """
        self.check_cleaned()
        self._require_activated()

        def _detail_payload(detail) -> dict[str, object]:
            return {
                "spell_id": detail.spell_id,
                "index_id": detail.spell_index.id,
                "permissions": detail.permissions.name,
                "contract_type": detail.contract_type.name,
                "reason": detail.reason.name,
                "sources": sorted(detail.sources) if detail.sources else [],
            }

        def _subscription_payload(index_detail) -> dict[str, object]:
            return {
                "index_id": index_detail.spell_index.id,
                "selected_spell_id": index_detail.selected_spell_id,
                "permissions": index_detail.permissions.name,
                "contract_type": index_detail.contract_type.name,
                "reason": index_detail.reason.name,
                "sources": (
                    sorted(index_detail.sources)
                    if index_detail.sources else []
                ),
            }

        with contract._lock:
            return ContractCrystal(
                contract_id=contract._id,
                conduit_a_id=contract._ward_a._id,
                conduit_b_id=contract._ward_b._id,
                details_a=[
                    _detail_payload(detail)
                    for detail in contract._details_a.values()
                ],
                details_b=[
                    _detail_payload(detail)
                    for detail in contract._details_b.values()
                ],
                index_details_a=[
                    _subscription_payload(entry)
                    for entry in contract._index_details_a.values()
                ],
                index_details_b=[
                    _subscription_payload(entry)
                    for entry in contract._index_details_b.values()
                ],
                borrow_all_a=[
                    {"way": way.value, "permissions": permission.name}
                    for way, permission in contract._borrow_all_a.items()
                ],
                borrow_all_b=[
                    {"way": way.value, "permissions": permission.name}
                    for way, permission in contract._borrow_all_b.items()
                ],
                made_by_a_pull=contract._made_by_a_pull,
                made_by_cluster=contract._made_by_cluster,
            )

    def emit_cluster_removed(self, cluster_id: str) -> None:
        """
        Evict one deleted cluster's twin from the record.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            cluster_id:
                The deleted cluster's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_cluster_crystal(cluster_id)
        self._maybe_create_automatic_checkpoint()

    def emit_contract_removed(self, contract_id: str) -> None:
        """
        Evict one severed contract's relationship twin from the record.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            contract_id:
                The severed contract's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_contract_crystal(contract_id)
        self._maybe_create_automatic_checkpoint()

    def create_spell_index_crystal(
            self,
            spell_index: SpellIndex,
            spellbook_id: str,
    ) -> SpellIndexCrystal:
        """
        Build one membership twin from a live SpellIndex.

        Purpose:
            Snapshot the index's grouping truth (owner edge, selection,
            full member set) for the record; callers emit the result so
            replace-on-emit keeps exactly one snapshot per index.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - Builds a crystal from a live `SpellIndex` and a spellbook id. It CONSTRUCTS
              the record only; it does not seal, store or emit it.

        Args:
            spell_index:
                The live index to snapshot.
            spellbook_id:
                The owning spellbook's identity.

        Returns:
            SpellIndexCrystal: Detached membership snapshot.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
        """
        self.check_cleaned()
        self._require_activated()
        return SpellIndexCrystal(
            index_id=spell_index.id,
            spellbook_id=spellbook_id,
            selected_spell_id=spell_index.selected_spell_id,
            member_spell_ids=list(spell_index._spells_in_index),
            served_classes=spell_index._served_classes_for_record(),
            lending_rule=None if spell_index._lending_rule is None else spell_index._lending_rule.value,
        )

    def emit_spell_index_removed(self, index_id: str) -> None:
        """
        Evict one destroyed index's membership twin from the record.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            index_id:
                The destroyed index's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_spell_index_crystal(index_id)
        self._maybe_create_automatic_checkpoint()

    def emit_frame_removed(self, frame_name: str) -> None:
        """
        Evict one dead frame's twin (+ leftover book subtrees).

        Purpose:
            Called by AethericFrame.cleanup after its teardown cascade: the
            frame genuinely leaves the live world (Aether detaches it), so
            its twin leaves the record. Books normally evicted themselves
            during the cascade; the profile's by-frame net covers the rest.

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            frame_name:
                The dead frame's canonical name.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.remove_frame_crystal(frame_name)
        self._maybe_create_automatic_checkpoint()

    def emit_nexus_state(self, state: RecordedUnitState) -> None:
        """
        Record a Nexus lifecycle flip (enabled / disabled / cleaned).

        Purpose:
            Nexus disable keeps its installed configuration, so the twin is
            RETAINED and this switch carries the truth (owner model:
            state-switch, not eviction, for MR/Nexus; Aether/Crystallizer
            are skipped - the record dies with them).

        Contract:
            - NO-OP while the crystallizer is not activated.

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.record_nexus_state(state)
        self._maybe_create_automatic_checkpoint()

    def emit_mutation_research_state(self, state: RecordedUnitState) -> None:
        """
        Record a MutationResearch lifecycle flip (enabled/disabled/cleaned).

        Contract:
            - NO-OP while the crystallizer is not activated.
            - Twin retained; the switch is the recorded truth (see
              emit_nexus_state).

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        if not self._activated:
            return
        self._persistence_system.record_mutation_research_state(state)
        self._maybe_create_automatic_checkpoint()

    def emit_spell_activity(
            self,
            spell_id: str,
            active: bool,
            frame_name: Optional[str] = None,
    ) -> None:
        """
        Mirror one runtime park/promote flip into the record and, when
        configured, into the live module world.

        Purpose:
            Called by the spellbook's park/promote seams. The record flip
            is unconditional (crystal moves between active/inactive
            locations). The module-world reaction is knob-gated:
            - promote (active=True): the spell's synthetic root module is
              re-published if it is registered (self-healing; a no-op when
              it never left `sys.modules`).
            - park (active=False): when `remove_inactive_synthmodules` is
              True, the synthetic root module is UNPUBLISHED (depth-2:
              reversible; registry + custody retained; captured references
              survive as ghosts per the hot-swap law).
            Physical-authority spells never touch the module world here.

        Contract:
            - NO-OP while the crystallizer is not activated.
            - Tolerates missing custody (activity for a spell the record
              never held is counted without a crystal move).
            - Addresses one custody key (0.2.8214): the spell id under
              process-wide ids (the frame is ignored), "<spell_id>@<frame>"
              under per-frame ids, so only that frame's copy moves.

        Args:
            spell_id:
                The spell whose activity flipped.
            active:
                True = promoted to active; False = parked inactive.
            frame_name:
                The frame of the Book that flipped it; required under
                per-frame spell ids.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
            ValueError:
                Under per-frame spell ids when `frame_name` is None.
        """
        self.check_cleaned()
        if not self._activated:
            return
        custody_key = self._custody_key_for(spell_id, frame_name)
        self._persistence_system.record_spell_activity(custody_key, active=active)
        self._maybe_create_automatic_checkpoint()
        try:
            crystal = self._persistence_system.get_spell_crystal(custody_key)
        except KeyError:
            return
        if crystal.root_module_kind != "synthetic_module":
            return
        module_name = crystal.root_module_name
        with SyntheticModule._registry_lock:
            module = SyntheticModule._registered_modules_by_name.get(module_name)
        if module is None or module.cleaned:
            return
        if active:
            module.publish_to_sys_modules()
        elif self._configuration.remove_inactive_synthmodules:
            # R11 (patch persistence_loop_load_order_r11_2026_07_12):
            # reverse-edge-aware unseed - a parked module with LIVE
            # synthetic dependents stays resident; unpublishing it would
            # strand their next lazy/deferred import mid-flight. The
            # registry is the checkable live surface (physical importers
            # cannot be enumerated at runtime; their edges are recorded
            # at analysis time and governed by the hot-swap law).
            if SyntheticModule.has_live_synthetic_dependents(module_name):
                self._logger.info(
                    f"Park kept module '{module_name}' resident: live synthetic "
                    "dependents exist (R11 reverse-edge law).",
                    "record_spell_activity",
                )
            else:
                module.unpublish_from_sys_modules()

    def _custody_key_for(self, spell_id: str, frame_name: Optional[str]) -> str:
        """
        Internal

        Return the record key a spell-level emit verb addresses.

        Contract:
            - Under process-wide spell ids the key is the spell id; the frame
              is optional and ignored.
            - Under per-frame spell ids the key is "<spell_id>@<frame_name>"
              (`SpellCrystal.compose_custody_key`), so only the named frame's
              copy is touched; a missing frame is refused (0.2.8214).
            - Reads the regime from the hosting Aether without a lock
              (`Aether.process_wide_unique_spell_ids`).

        Args:
            spell_id:
                The spell's SHA256 identity.
            frame_name:
                The frame of the Book that emits.

        Returns:
            str: The custody key.

        Raises:
            ValueError:
                Under per-frame spell ids when `frame_name` is None.
        """
        if self._aether.process_wide_unique_spell_ids:
            return spell_id
        if frame_name is None:
            raise ValueError(
                "Under per-frame spell ids a spell id can be bound in several frames and the record keeps "
                "one copy per frame, so frame_name is required to address spell {0!r}. Pass the frame of the "
                "Book that emits (Spellbook passes its own).".format(spell_id)
            )
        return SpellCrystal.compose_custody_key(spell_id, frame_name)

    def emit(self, twin: Cleanable) -> None:
        """
        Record one emitted twin into the active persistence profile.

        Purpose:
            The single sink entry of the EMIT model: structural units push
            their twins here at configuration lock-in and at the pivotal
            runtime points; the crystallizer passively records into the
            ACTIVE profile. The sink never reaches into emitters.

        Contract:
            - NO-OP while the crystallizer is not activated: hosts may call
              unconditionally without behavioral impact on non-recorded
              worlds (call-sites still pre-gate to avoid building payloads).
            - Twin-type validation is owned by the profile record path.

        Args:
            twin:
                One twin from the persistence crystal family.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned.
            TypeError:
                If the twin type is unsupported (raised by the profile).
        """
        self.check_cleaned()
        if not self._activated:
            return
        # Opt-in emission tap (external_mesh 2026-07-12, owner ruling):
        # every recorded twin streams as a delta row through the user's
        # generic store handler. THREAD SAFETY: the payload is captured
        # BEFORE record() - once recorded, replace-on-emit means a
        # concurrent same-kind emit may clean THIS twin, and a
        # post-record describe() would race that cleanup. Shipping still
        # happens AFTER the record lands (local truth leads the mirror);
        # the lane is lenient + counted, so a dying DB never touches the
        # R-A covenant. Untapped worlds pay one property read.
        tap_enabled = self._asset_management_system.emission_tap_enabled
        if tap_enabled:
            tap_kind = type(twin).__name__
            tap_payload = twin.describe()
        self._persistence_system.record(twin)
        if tap_enabled:
            self._asset_management_system.stream_emission(
                self._persistence_system.active_profile_name,
                tap_kind,
                tap_payload,
            )
        self._maybe_create_automatic_checkpoint()

    def create_spell_crystal(
            self,
            spell: Spell,
            spellbook_id: Optional[str] = None,
    ) -> SpellCrystal:
        """
        Build one `SpellCrystal` using the installed crystallizer policy.

        Purpose:
            Capture one live spell's bind identity and module-world analysis
            into the carrier used by persistence and restore.

        Contract:
            `SpellCrystal` invokes a single-use `CrystalAnalyzer`, retains
            only its value-only `CrystalAnalysisResult`, and never owns the
            analyzer or strategy machinery. User-source text is retained only
            when the installed policy enables it; bind-time fingerprints are
            recorded independently of that opt-in. The record key follows the
            regime in force: under per-frame spell ids the crystal is keyed
            "<spell_id>@<frame>" (0.2.8214). The Aether's `InstalledPackages`
            is lent to the analysis, so the record of an installed class names
            the package that its spell_id counts (GitHub #523).

        Args:
            spell:
                Live spell whose module world should be crystallized.
            spellbook_id:
                Optional owning-spellbook identity recorded on the crystal
                as its parent edge inside a persistence profile.

        Returns:
            SpellCrystal: Loader-facing manifest for the given spell.

        Raises:
            RuntimeError:
                If crystallizer is not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return SpellCrystal(
            spell,
            user_source_root_paths=self._configuration.user_source_root_paths,
            spellbook_id=spellbook_id,
            retain_user_sources=self._configuration.retain_user_sources,
            site_package_dependency_descent=(
                self._configuration.site_package_dependency_descent
            ),
            per_frame_custody=not self._aether.process_wide_unique_spell_ids,
            installed_packages=self._aether._installed_packages,
        )


    @property
    def active_profile_name(self) -> str:
        """
        Return the name of the persistence profile emissions currently target.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Names the profile every unqualified profile operation resolves to.

        Returns:
            str:
                Active profile name ("default" unless switched).

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.active_profile_name

    def create_profile(self, profile_name: str, activate: bool = True) -> None:
        """
        Create one new persistence profile and (by default) switch to it.

        Purpose:
            Facade over the buried persistence model: users and agents create
            worlds by name only; PersistenceProfile objects never escape the
            depths.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - `activate` decides whether the new profile also becomes ACTIVE; creating
              without activating leaves the current active profile in place.

        Args:
            profile_name:
                New profile name; must not collide with an existing profile.
            activate:
                When True (default), the new profile becomes the emission
                target immediately (owner model: create and default to it).

        Returns:
            None.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            ValueError:
                If `profile_name` is empty or already exists.
        """
        self.check_cleaned()
        self._require_activated()
        self._persistence_system.create_profile(profile_name, activate=activate)

    def set_active_profile(self, profile_name: str) -> None:
        """
        Switch the emission target to one existing persistence profile.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Repoints which profile unqualified operations resolve to. It moves the
              pointer only - no data is copied or migrated between profiles.

        Args:
            profile_name:
                Name of an existing profile to activate.

        Returns:
            None.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        self._require_activated()
        self._persistence_system.set_active_profile(profile_name)

    def describe_profile(self, profile_name: Optional[str] = None) -> dict[str, object]:
        """
        Return a detached structural summary of one persistence profile.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Read-only description; it neither creates a missing profile nor activates
              the one it describes.

        Args:
            profile_name:
                Profile to describe; None means the active profile.

        Returns:
            Dict[str, object]:
                Profile summary (name, per-level twin counts, emission
                sequence).

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If `profile_name` names no existing profile.
        """
        self.check_cleaned()
        self._require_activated()
        if profile_name is None:
            return self._persistence_system.active_profile.describe()
        return self._persistence_system.get_profile(profile_name).describe()

    def list_profile_names(self) -> list[str]:
        """
        Return the names of all persistence profiles.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Lists profiles that EXIST, including empty ones and the active one.

        Returns:
            List[str]:
                Sorted, detached profile-name list.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.list_profile_names()

    def clear_profile(self, profile_name: str) -> None:
        """
        Reset one persistence profile's recorded content to empty.

        Purpose:
            The generalized clear_bootstrap: clearing "default" resets the
            default bootstrap record.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - EMPTIES a profile but KEEPS IT. This is the non-destructive reset - the
              profile remains listed and can still be activated afterwards. Use
              `delete_profile` to remove it entirely.

        Args:
            profile_name:
                Name of an existing profile to clear.

        Returns:
            None.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        self._require_activated()
        self._persistence_system.clear_profile(profile_name)

    def delete_profile(self, profile_name: str) -> None:
        """
        Delete one NAMED persistence profile ("default" is never deletable).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - REMOVES the profile entirely, unlike `clear_profile` which only empties it.
              After this the name no longer appears in `list_profile_names()`.

        Args:
            profile_name:
                Name of the named profile to delete.

        Returns:
            None.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            ValueError:
                If asked to delete the default profile.
            KeyError:
                If no profile exists under `profile_name`.
        """
        self.check_cleaned()
        self._require_activated()
        self._persistence_system.delete_profile(profile_name)

    def create_checkpoint(
            self,
            profile_name: Optional[str] = None,
            description: Optional[str] = None,
    ) -> str:
        """
        Snapshot one persistence profile and return the checkpoint's ULID id.

        Contract:
            - Checkpoint ids are ULIDs, while exact chronology comes from
              the ledger's insertion order (including same-millisecond seals).
            - The crystallizer policy twin is emitted before sealing, so every
              checkpoint identifies the policy that made it.
            - Each checkpoint holds the whole world that the profile has recorded
              (0.2.8356, GitHub #512), so it can be loaded alone, whatever happens
              to those before it. In memory, it shares what hasn't changed since
              the one before. Until 0.2.8355, it held only what had changed.
            - Sealing updates the in-process ledger only. Use
              `flush_checkpoint()` to ship the sealed artifact to local cache
              and the optional external mesh.

        Args:
            profile_name:
                Profile to checkpoint; None means the active profile.
            description:
                Optional caller note stored on the checkpoint record.

        Returns:
            str:
                The new checkpoint's ULID id.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If `profile_name` names no existing profile.
        """
        self.check_cleaned()
        self._require_activated()
        # Every snapshot is self-describing: the policy twin re-emits before
        # each seal (owner ruling), so a single cached crystal
        # carries the recording policy that made it.
        self._emit_policy_twin(profile_name)
        return self._persistence_system.create_checkpoint(
            profile_name=profile_name,
            description=description,
        )

    def describe_checkpoint(self, checkpoint_id: str) -> dict[str, object]:
        """
        Return a detached copy of one checkpoint's metadata record.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Describes one checkpoint by id without replaying or loading it.
            - `whole` says that a load needs no other checkpoint. Only one that an
              older version has saved is a part, and also has `line_id`,
              `sequence_range` and `journal_entry_count` (0.2.8356, GitHub #512).

        Args:
            checkpoint_id:
                ULID identity returned by `create_checkpoint`.

        Returns:
            Dict[str, object]:
                Detached checkpoint record.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.describe_checkpoint(checkpoint_id)

    def list_checkpoint_ids(self) -> list[str]:
        """
        Return all checkpoint ids in exact ledger creation order.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Lists RECORDED checkpoint ids, which is a different set from
              `list_cached_checkpoint_ids()` - recorded does not imply cached to disk.

        Returns:
            List[str]:
                Chronologically sorted, detached checkpoint-id list.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.list_checkpoint_ids()

    def describe_record(self) -> dict[str, object]:
        """
        Return the whole record's one-shot operational summary
        (profiles + twin counts + ledger + cache, in one call).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Merges a RECORD-side description with an ASSET-side count: the
              `cached_checkpoint_count` key is computed from the asset system, so this
              is the one description that spans both halves.

        Returns:
            Dict[str, object]:
                The persistence system's describe() payload, enriched
                with the asset system's cached checkpoint count (disk
                truth moved custody in S3; the facade payload stays
                complete).

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
        """
        self.check_cleaned()
        self._require_activated()
        record_description = self._persistence_system.describe()
        record_description["cached_checkpoint_count"] = len(
            self._asset_management_system.list_cached_checkpoint_ids()
        )
        return record_description

    def checkpoint_replay_data(self, checkpoint_id: str) -> dict[str, object]:
        """
        Return one checkpoint's detached replay inputs (the units in replay order +
        captured payloads) - the restore engine's read surface.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - Returns the data needed to replay a checkpoint; it does NOT perform the
              replay.

        Args:
            checkpoint_id:
                ULID identity returned by `create_checkpoint`.

        Returns:
            Dict[str, object]:
                {"journal": [[sequence, kind, key], ...],
                 "payloads": {kind: {key: payload}}}.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.checkpoint_replay_data(checkpoint_id)

    def flush_checkpoint(self, checkpoint_id: Optional[str] = None) -> list[str]:
        """
        Flush sealed checkpoint(s) into the local crystallizer cache.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - SEAL-THEN-SHIP, one verb covering both halves: the asset system pulls
              feedstock from the record, writes the cache, FIFO-caps it, and then runs
              the remote upload leg when a manager is attached.
            - WITHOUT AN ID, IT TAKES WHAT ISN'T THERE YET (0.2.8356, GitHub #512): what
              this process hasn't written, and what the attached database hasn't got from
              it, such as an upload that failed before. Another database gets everything
              once. A file that was deleted doesn't come back. With an id, that checkpoint
              is written and sent, whether it's there or not.
            - THE REMOTE LEG IS LENIENT BY DEFAULT. Under the default posture an
              upload failure is logged and counted rather than raised, so a successful
              return does NOT prove the remote received anything - the local seal is
              what is guaranteed. Set `strict_uploads` if that must be an error.
            - The FIFO cap means an old cached checkpoint can be evicted as a side
              effect of this call. Programs that share a profile share the cap.
            - The files lie in `Aether().storage_folders.data_folder`, in a folder for
              each profile (0.2.8354, GitHub #488). Each is `<id>.json.gz`, a whole world
              packed with gzip.

        Args:
            checkpoint_id:
                One ledger ULID, or None for everything in the ledger that isn't
                stored yet.

        Returns:
            List[str]:
                The checkpoint ids that were written or sent now.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
            KeyError:
                If `checkpoint_id` names no ledger crystal.
            StorageFolderError:
                If the system refuses to write a file. It names the folder, and how to
                move it. The checkpoint stays in memory.
        """
        self.check_cleaned()
        self._require_activated()
        # Seal-then-ship: the asset system pulls feedstock from the
        # record, writes the cache, FIFO-caps it, and runs the lenient
        # remote upload leg when a manager is attached - one verb, both
        # legs (S3 decomposition absorbed the old upload hook).
        return self._asset_management_system.flush_checkpoint(checkpoint_id)

    def reload_cached_checkpoint(self, checkpoint_id: str) -> dict[str, object]:
        """
        Reload one cached checkpoint back into the ledger (history
        recovery; world restore remains `load_checkpoint`).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Reads from the LOCAL CACHE only; it does not consult any remote. A
              checkpoint that was recorded but never flushed is not reloadable here.
            - After a start, only the checkpoint that it has loaded is in memory. This
              reads an older one, which holds a whole world, too (0.2.8356, GitHub #512).

        Args:
            checkpoint_id:
                ULID of a previously flushed checkpoint.

        Returns:
            Dict[str, object]:
                The (re)loaded checkpoint's describe() summary.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
            KeyError:
                If no cached item exists for `checkpoint_id`.
            ValueError:
                If its file is damaged, or its record version can't be read.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.reload_checkpoint_from_cache(
            checkpoint_id
        )

    def list_cached_checkpoint_ids(self) -> list[str]:
        """
        Return every checkpoint id present in the local cache.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Lists what is ON DISK, which is a subset of `list_checkpoint_ids()` -
              anything never flushed, or evicted by the FIFO cap, is absent.

        Returns:
            List[str]:
                Sorted cached checkpoint ids.

        Raises:
            RuntimeError:
                If the crystallizer has been cleaned or is not activated.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.list_cached_checkpoint_ids()

    def verify_checkpoint_chain(
            self,
            profile_name: Optional[str] = None,
    ) -> dict[str, object]:
        """
        Report whether one profile's newest checkpoint can be loaded (read-only).

        Purpose:
            Answer BEFORE a restore which checkpoint is the newest, and whether
            the ledger holds everything that a load of it needs. A whole one
            needs nothing else, and is "intact" (0.2.8356, GitHub #512). For the
            parts that an older version has saved, it says whether the retained
            chain is safe to fold: "intact", "truncated_prefix" (head history
            dropped), or "broken" (number/window damage with evidence rows).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - RECORD SIDE: delegates to the persistence system, which owns the ledger.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Verifies chain integrity and REPORTS; it does not repair anything.

        Args:
            profile_name:
                Profile to audit; None means the active profile.

        Returns:
            Dict[str, object]:
                The detached chain-integrity report.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active.
            KeyError:
                If `profile_name` names no existing profile.
        """
        self.check_cleaned()
        self._require_activated()
        return self._persistence_system.verify_checkpoint_chain(profile_name)

    def reload_profile_from_cache(
            self,
            profile_name: str,
    ) -> dict[str, object]:
        """
        Reload EVERY cached checkpoint of one profile into the ledger.

        Purpose:
            Facade over AssetManagementSystem.reload_profile_from_cache: a
            profile's cache folder IS its portable form - copy the
            folder, reload it here, then load_checkpoint unfolds any of
            them. A start needs only the newest one
            (`reload_newest_checkpoint`).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Local cache only - the external counterpart is
              `reload_profile_from_external`.

        Args:
            profile_name:
                Profile whose cached checkpoints should reload.

        Returns:
            Dict[str, object]:
                {"profile_name", "inserted", "skipped_existing"}.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
            KeyError: If the profile has no cached checkpoints.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.reload_profile_from_cache(
            profile_name
        )

    def reload_newest_checkpoint(
            self,
            profile_name: str,
            include_external: bool = True,
    ) -> dict[str, object]:
        """
        Reload the newest checkpoint of one profile into the ledger, from the folder or the database.

        Purpose:
            What a start does before its load (`CrystallizerBootstrap`). Each
            checkpoint holds the whole world, so one is enough (0.2.8356, GitHub
            #512). `verify_checkpoint_chain` then names it, and `load_checkpoint`
            unfolds it.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Reads one checkpoint, the newest, wherever it lies. One that comes from the
              database is also written into the folder.
            - When the newest one was saved by an older version, it holds only what had
              changed. Then this reads every checkpoint of the profile, from both places.
            - An older checkpoint is read with `reload_cached_checkpoint(id)`.

        Args:
            profile_name:
                Profile whose newest checkpoint should reload.
            include_external:
                Whether to look in the attached database, too. Without one, this
                changes nothing.

        Returns:
            Dict[str, object]:
                {"profile_name", "cache_reload", "remote_reload"}: what came from the
                folder and from the database, each {"profile_name", "inserted",
                "skipped_existing"}. The first is None when the folder has nothing for the
                profile, and the second when no database was asked.

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active, or the attached
                database has no list or download handler.
            ValueError:
                If a file is damaged, a record version can't be read, or the database
                lists an id that it can't return.
            StorageFolderError:
                If the system refuses to write what came from the database.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.reload_newest_checkpoint(
            profile_name, include_external
        )

    def save_formation(
            self,
            formation_name: str,
            conduit_id: Optional[str] = None,
            frame_name: Optional[str] = None,
            profile_name: Optional[str] = None,
            description: str = "",
    ) -> str:
        """
        Capture and store one user-named formation.

        Purpose:
            Facade over PersistenceSystem.save_formation: keep a conduit
            formation you like (its spellbook rides along) or a whole
            frame subtree, under your own name, durable in the cache.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - SPANS BOTH HALVES: the record side captures and assembles the formation
              record, then the asset side persists it to a file. A failure can
              therefore leave a captured record with no file.

        Args:
            formation_name:
                The user's filesystem-safe name.
            conduit_id:
                Conduit-scope anchor (exactly one scope required).
            frame_name:
                Frame-scope anchor.
            profile_name:
                Profile to capture from; None means the active profile.
            description:
                Optional user note.

        Returns:
            str: Absolute path of the stored formation file.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
            ValueError/KeyError: Per the system verb's contract.
            StorageFolderError: If the system refuses to write the file. It names
                the folder, and how to move it.
        """
        self.check_cleaned()
        self._require_activated()
        # Record side captures + assembles; asset side persists the file.
        formation_record = self._persistence_system.capture_formation_record(
            formation_name,
            conduit_id=conduit_id,
            frame_name=frame_name,
            profile_name=profile_name,
            description=description,
        )
        return self._asset_management_system.store_formation(formation_record)

    def restore_formation(
            self,
            formation_name: str,
            profile_name: Optional[str] = None,
            target_frame_name: Optional[str] = None,
            skip_existing: bool = False,
    ) -> dict[str, object]:
        """
        Rebuild one stored formation directly (scoped restore).

        Purpose:
            Facade over PersistenceSystem.restore_formation: reload JUST
            the formation - not the world - with the engine's normal
            all-or-nothing and shortfall semantics. S1 load-scope
            maturity: a saved conduit COMPOSES into a live world -
            optionally retargeted onto another frame, optionally built
            without the names that are taken there. A whole saved frame
            loads only where no frame of its name exists.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - THREE-STAGE: the asset side loads the stored record, the loader mints a
              SCOPED PLAN, and a gated engine runs it. The ledger deliberately no
              longer replays anything itself.
            - NEVER OVER SOMETHING THAT IS THERE: the load raises before anything is built,
              and leaves what is alive as it is (owner decisions, 2026-12-28 and 2026-12-29,
              GitHub #416 and #499). In the way are a live frame of a saved frame's name (the
              target's name when `target_frame_name` is given), empty or not and whatever its
              mode; a conduit or cluster name that is taken in the live frame; a class or
              function that is bound already, or whose address another spell has; and a module
              that an agent has written, loaded with other code. The error names each of them
              and how to clear it. A frame stays after its last root has ended, so clean up an
              empty one first (`AethericFrame.cleanup()`). A saved conduit loads into a live
              frame beside what is there.
            - A LOAD THAT FAILS LEAVES NOTHING BEHIND (GitHub #517): everything that it has
              built is taken back, also a frame that it has made. A frame that was there before
              is never ended.
            - Restoration is PLANNED AND GATED rather than a blind replay, so it can
              legitimately refuse or partially apply - read the result rather than
              assuming a full restore.
            - Callers must quiesce lesser/SpellSpace acquisition, return and lineage
              changes during live restore. Load authority drains structural
              transactions; ordinary pooled scope cycles are not transaction spans.

        Args:
            formation_name:
                The stored formation's name.
            profile_name:
                Profile whose formation store is read; None = active.
            target_frame_name:
                Optional frame the formation should compose into instead
                of its recorded frame (the rewrite happens in the
                detached window; the stored record is never mutated).
            skip_existing:
                When True, taken conduit and cluster names downgrade to
                "skipped_existing" in the admission view and the engine
                runs its skip lanes (a taken conduit name builds unnamed
                with a shortfall; an existing cluster is reused and
                recorded members join it). It is for names only: a live
                frame of a saved frame's name and a class that is bound
                already refuse the load all the same.

        Returns:
            Dict[str, object]: The detached restore report (+ "admission"
                view carrying the additive "host" findings key).

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active,
                the piece can't be rebuilt here, something that it brings
                is there already, or the replay failed (torn down; cause
                chained).
            KeyError: If the formation does not exist.
            ValueError: If a retarget hits a multi-frame window or an
                invalid target name.
        """
        self.check_cleaned()
        self._require_activated()
        # Asset side loads the stored record; the loader side mints the
        # scoped plan and runs the gated engine (S4 - the ledger never
        # replays anything anymore).
        formation_record = self._asset_management_system.load_formation_record(
            formation_name, profile_name=profile_name
        )
        return self._crystal_loader_system.restore_formation_record(
            formation_record,
            target_frame_name=target_frame_name,
            skip_existing=skip_existing,
        )

    def list_formations(
            self,
            profile_name: Optional[str] = None,
    ) -> list[str]:
        """
        Return the targeted profile's stored formation names.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".

        Args:
            profile_name:
                Profile to list; None means the active profile.

        Returns:
            List[str]: Sorted formation names.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.list_formations(profile_name)

    def analyze_formation(
            self,
            formation_name: str,
            profile_name: Optional[str] = None,
    ) -> dict[str, object]:
        """
        Pre-flight one stored formation's bootload viability.

        Purpose:
            Run the complete default `PersistenceAnalyzer` strategy set over
            the stored formation before the user trusts a restore. The set
            covers topology, hydration, configuration, frame/cluster posture,
            synthetic and retained-source integrity, mutation-research
            composition, and live source drift.

        Contract:
            Analysis is read-only over the stored payload bundle. It does not
            execute admission, claim the LoadGate, or replay any runtime unit.

        Args:
            formation_name:
                The stored formation's name.
            profile_name:
                Profile whose formation store is read; None = active.

        Returns:
            Dict[str, object]:
                {"findings", "counts", "verdict"} analyzer report.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
            KeyError: If the formation does not exist.
        """
        self.check_cleaned()
        self._require_activated()
        from melder.crystallizer.crystal_analysis.preflight.persistence_analyzer import (
            PersistenceAnalyzer,
        )

        formation_record = (
            self._asset_management_system.load_formation_record(
                formation_name, profile_name=profile_name
            )
        )
        analyzer = PersistenceAnalyzer()
        try:
            return analyzer.analyze(dict(formation_record["payloads"]))
        finally:
            analyzer.cleanup()

    def analyze_checkpoint(
            self,
            checkpoint_id: str,
    ) -> dict[str, object]:
        """
        Pre-flight one sealed checkpoint's bootload viability.

        Purpose:
            Run the complete default `PersistenceAnalyzer` strategy set over
            the world that this checkpoint holds.

        Contract:
            This method analyzes the named checkpoint only, and doesn't replay any
            runtime unit. For a part that an older version has saved, that is what
            had changed, because it doesn't fold the target's chain.
            `load_checkpoint()` owns chain detachment, folded
            preflight, blocker refusal, and execution.

        Args:
            checkpoint_id:
                One ledger checkpoint's ULID.

        Returns:
            Dict[str, object]:
                {"findings", "counts", "verdict"} analyzer report.

        Raises:
            RuntimeError: If crystallizer is cleaned or not yet active.
            KeyError: If no checkpoint exists under the id.
        """
        self.check_cleaned()
        self._require_activated()
        from melder.crystallizer.crystal_analysis.preflight.persistence_analyzer import (
            PersistenceAnalyzer,
        )

        cached_item = self._persistence_system.cached_item_form(
            checkpoint_id
        )
        analyzer = PersistenceAnalyzer()
        try:
            return analyzer.analyze(
                dict(cached_item.get("captured_payloads", {}))
            )
        finally:
            analyzer.cleanup()

    def configure_external_persistence_manager(
            self,
            manager_configuration: ExternalPersistenceManagerConfiguration,
    ) -> None:
        """
        Attach an external transport at the configuration step.

        Purpose:
            Attach optional durability beyond the built-in local cache. An
            integration may register generic mesh callables or use a provider
            such as `SqliteMeshAdapter`; this verb builds the asset-owned manager
            while credentials, connection policy, and remote-store operation
            remain application responsibilities.

        Guidance:
            Prefer the generic store/fetch/list/delete handlers for new code
            because they carry checkpoints, formations, grafts, and emission
            events. The legacy upload/download/list trio remains supported for
            checkpoint-only integrations.

        Contract:
            - Freezes the configuration if the caller has not (load it
              in, freeze it - the reload-lane law).
            - Re-configuring replaces the previous manager (the old one
              cleans); attach BEFORE relying on upload-on-flush.

        Args:
            manager_configuration:
                The handler-bearing configuration (ownership transfers
                to the built manager).

        Returns:
            None.

        Raises:
            RuntimeError: If the crystallizer has been cleaned.
            TypeError/ValueError: Propagated from the manager's
                construction contract.
        """
        self.check_cleaned()
        # Custody moved (S3): the asset system owns the manager; freeze +
        # replace-and-clean semantics live on its verb.
        self._asset_management_system.configure_external_persistence_manager(
            manager_configuration
        )

    def describe_external_persistence_manager(self) -> dict[str, object]:
        """
        Return the attached manager's record-safe presence description.

        Contract:
            - DOES NOT REQUIRE ACTIVATION - one of the few crystallizer surfaces that
              only checks the cleaned state. You can inspect whether a remote is
              attached before the crystallizer is live.
            - Describes ATTACHMENT AND POSTURE, not remote health; it performs no
              network call.

        Returns:
            Dict[str, object]:
                Presence flags + knobs + failure diagnostics; an
                {"attached": False} stub when no manager is configured.

        Raises:
            RuntimeError: If the crystallizer has been cleaned.
        """
        self.check_cleaned()
        return (
            self._asset_management_system
            .describe_external_persistence_manager()
        )

    def reload_profile_from_external(
            self,
            profile_name: str,
    ) -> dict[str, object]:
        """
        Download and insert EVERY remote checkpoint of one profile.

        Purpose:
            The remote import lane: the manager downloads the profile's
            stored cached items (list + per-id download through the
            user's callables) and the persistence system inserts them
            insert-if-absent - then load_checkpoint unfolds as usual.
            Each one holds a whole world, so this can be a lot. A start
            needs only the newest one (`reload_newest_checkpoint`).

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Reads from the REMOTE, so it requires an attached manager with a working
              download or fetch lane; a missing lane means unavailable, not empty.

        Args:
            profile_name:
                Profile whose remote history should reload.

        Returns:
            Dict[str, object]:
                {"profile_name", "inserted", "skipped_existing"}.

        Raises:
            RuntimeError: If cleaned, not yet active, no manager is
                attached, or download/list handlers are missing.
            ValueError: If the remote lists an id it cannot return.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.reload_profile_from_external(
            profile_name
        )

    def reload_formations_from_external(
            self,
            profile_name: Optional[str] = None,
    ) -> dict[str, object]:
        """
        Download and store EVERY remote formation of one profile.

        Purpose:
            The formation half of the remote import lane (external_mesh
            2026-07-12): the manager lists + fetches through the user's
            generic callables, the local formation store inserts-if-
            absent, and restore_formation reads them as usual afterwards.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Pulls formations from the remote rather than the local cache.

        Args:
            profile_name:
                Profile whose remote formations reload; None = active.

        Returns:
            Dict[str, object]:
                {"profile_name", "inserted", "skipped_existing"}.

        Raises:
            RuntimeError: If cleaned, not yet active, no manager is
                attached, or the generic fetch/list lanes are missing.
            ValueError: If the remote lists a formation it cannot return.
        """
        self.check_cleaned()
        self._require_activated()
        resolved = (
            profile_name
            if profile_name is not None
            else self._persistence_system.active_profile_name
        )
        return self._asset_management_system.reload_formations_from_external(
            resolved
        )

    def apply_external_retention(
            self,
            profile_name: Optional[str] = None,
            max_checkpoints: Optional[int] = None,
    ) -> list[str]:
        """
        Trim the remote checkpoint history to one retention cap.

        Purpose:
            Melder-driven remote retention (owner ruling 2026-07-12,
            opt-in via the delete handler): mirrors the local FIFO - the
            newest `max_checkpoints` survive, everything older deletes
            through the user's callable.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - APPLIES A RETENTION POLICY REMOTELY, which can DELETE remote artifacts.
              This is a destructive maintenance operation, not a query.
            - Each checkpoint that stays holds the whole world, so it still loads
              (0.2.8356, GitHub #512). Only the parts that an older version has saved
              need those before them.

        Args:
            profile_name:
                Profile to trim; None = active.
            max_checkpoints:
                Survivor cap; None = the crystallizer configuration's
                max_persistence_crystals (the same knob the local FIFO
                honors).

        Returns:
            List[str]: The deleted checkpoint ids, oldest first.

        Raises:
            RuntimeError: If cleaned, not yet active, no manager is
                attached, or the list-units/delete lanes are missing.
            ValueError: If the resolved cap is not a positive int.
        """
        self.check_cleaned()
        self._require_activated()
        resolved_profile = (
            profile_name
            if profile_name is not None
            else self._persistence_system.active_profile_name
        )
        resolved_cap = (
            max_checkpoints
            if max_checkpoints is not None
            else self._configuration.max_persistence_crystals
        )
        return self._asset_management_system.apply_external_retention(
            resolved_profile, resolved_cap
        )

    def delete_cached_checkpoint(self, checkpoint_id: str) -> str:
        """
        Evict one checkpoint cached-item from the local cache by id.

        Purpose:
            Facade of the asset system's single-item delete (asset CRUD
            completion, 2026-07-11): the FIFO cap trims by age; this
            removes one specific cached snapshot.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Deletes the LOCAL cached copy only. The recorded checkpoint and any remote
              copy are untouched, so this narrows disk use without losing the record.

        Args:
            checkpoint_id:
                ULID identity of a previously flushed checkpoint.

        Returns:
            str: The deleted file's path.

        Raises:
            RuntimeError: If cleaned or not yet active.
            KeyError: If no cached item exists for `checkpoint_id`.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.delete_cached_checkpoint(
            checkpoint_id
        )

    def delete_formation(
            self,
            formation_name: str,
            profile_name: Optional[str] = None,
            include_remote: bool = False,
    ) -> dict[str, object]:
        """
        Delete one stored formation locally and, optionally, remotely.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Deletes the stored formation file; the operation is destructive and not
              undone by a later save under the same name.

        Args:
            formation_name:
                The user-chosen formation name to delete.
            profile_name:
                Owning profile; None = the active profile.
            include_remote:
                When True, also delete the remote copy (STRICT leg via
                the user's delete handler).

        Returns:
            Dict[str, object]: {"deleted_local_path", "remote_deleted"}.

        Raises:
            RuntimeError: If cleaned, not active, or include_remote is
                set without a manager/delete lane.
            KeyError: If the local formation file does not exist.
        """
        self.check_cleaned()
        self._require_activated()
        resolved_profile = (
            profile_name
            if profile_name is not None
            else self._persistence_system.active_profile_name
        )
        return self._asset_management_system.delete_formation(
            resolved_profile, formation_name, include_remote
        )

    def store_index_graft_external(
            self,
            graft_record: dict[str, object],
            profile_name: Optional[str] = None,
    ) -> str:
        """
        Ship one captured spell-index graft through the generic mesh.

        Purpose:
            First-class graft lane (asset CRUD completion): the record
            ships under kind "index_graft" keyed by its own index_id, so
            capture -> store -> fetch -> graft_index round-trips without
            the user naming a kind.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Pushes a captured graft to the remote. Subject to the same lenient-upload
              posture as other remote writes unless `strict_uploads` is set.

        Args:
            graft_record:
                The dict from capture_index_graft(...), unmodified.
            profile_name:
                Recording profile; None = the active profile.

        Returns:
            str: The unit id the record shipped under (its index_id).

        Raises:
            RuntimeError: If cleaned, not active, or no store lane.
            ValueError: If the record carries no "index_id".
        """
        self.check_cleaned()
        self._require_activated()
        resolved_profile = (
            profile_name
            if profile_name is not None
            else self._persistence_system.active_profile_name
        )
        return self._asset_management_system.store_index_graft(
            resolved_profile, graft_record
        )

    def fetch_index_graft_external(
            self,
            index_id: str,
    ) -> dict[str, object]:
        """
        Fetch one graft record back from the user's store, version-gated.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Fetches one graft from the remote by index id; it does not apply it.
              Application is `graft_index`.

        Args:
            index_id:
                The captured index id the graft shipped under.

        Returns:
            Dict[str, object]: The graft record, ready for graft_index.

        Raises:
            RuntimeError: If cleaned, not active, or no fetch lane.
            ValueError: If the record's version MAJOR is newer than this
                melder reads (the reader-gate law).
            KeyError: If the remote store has no such graft.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.fetch_index_graft(index_id)

    def list_index_grafts_external(
            self,
            profile_name: Optional[str] = None,
    ) -> list[str]:
        """
        List one profile's stored graft ids through the generic lane.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - `profile_name=None` resolves to the ACTIVE profile rather than meaning
              "all profiles".
            - Lists what the REMOTE holds, which need not match anything captured
              locally.

        Args:
            profile_name:
                Profile to list; None = the active profile.

        Returns:
            List[str]: Unit ids (captured index ids) the store reports.

        Raises:
            RuntimeError: If cleaned, not active, or no list lane.
        """
        self.check_cleaned()
        self._require_activated()
        resolved_profile = (
            profile_name
            if profile_name is not None
            else self._persistence_system.active_profile_name
        )
        return self._asset_management_system.list_index_grafts(
            resolved_profile
        )

    def describe_external_interface(self) -> dict[str, object]:
        """
        Emit the mesh interface contract joined with live presence.

        Purpose:
            The owner's "emit the table and the shape" verb: the static
            kind/shape/signature table (MeshInterfaceContract) plus this
            world's live handler presence, so users build storage and
            register callables from the emitted contract alone.

        Contract:
            - REQUIRES AN ACTIVATED CRYSTALLIZER: it calls the activation guard before
              doing anything, so a configured-but-not-activated crystallizer raises
              rather than silently no-opping. Recording is opt-in and this is where
              that shows up.
            - ASSET SIDE: delegates to the asset system, which owns cache files and
              any attached remote.
            - Describes the SHAPE of the external interface - which lanes are attached -
              rather than performing any remote call, so it is safe to call when the
              remote is unreachable.

        Returns:
            Dict[str, object]: The stamped contract dict plus
            "live_manager" (the attached manager's presence flags, or
            None when nothing is attached).

        Raises:
            RuntimeError: If cleaned or not yet active.
        """
        self.check_cleaned()
        self._require_activated()
        return self._asset_management_system.describe_external_interface()

    # NOTE (S3 decomposition): the upload hook
    # (_upload_flushed_checkpoints) was absorbed into
    # AssetManagementSystem.flush_checkpoint - one feedstock pull now
    # serves both the cache write and the remote upload leg.

    def load_checkpoint(self, checkpoint_id: str) -> dict[str, object]:
        """
        Unfold one checkpoint's world into the live runtime (boot verb).

        Purpose:
            Public seat of the restore engine: replays the checkpoint's world
            through the public runtime verbs in canon order (all-or-nothing;
            shortfalls reported, never silently under-built). A checkpoint
            needs no other one (0.2.8356, GitHub #512). Only a part that an
            older version has saved is first folded with those before it in its
            line.

        Contract:
            NEVER OVER SOMETHING THAT IS THERE (0.2.8359, GitHub #499): the load is
            refused before it builds anything when a frame of a recorded name is
            alive, empty or not, when a recorded class or function is bound already,
            when a module that an agent has written is loaded with other code, or
            when the checkpoint holds a Nexus or a MutationResearch and the live one
            is active. The error names each of them and how to clear it. So load
            before the program builds anything, or end what is in the way first. A
            frame stays after its last root has ended
            (`Aether().find_frame(name).cleanup()`).
            A LOAD THAT FAILS LEAVES NOTHING BEHIND (GitHub #517): everything that it
            has built is taken back, its frames included. Nexus and MutationResearch
            are off again, with what they held before the load. Only the recorded
            settings of the Aether stay, when the program had given it none; its own
            replace them.
            The owned loader builds a world-scoped `LoadPlan`, claims
            Aether's load authority for the replay span, refuses blocker
            verdicts before activation, and always releases authority.
            Successful payloads include the additive, detached `admission`
            view alongside the restore report.
            Callers must quiesce lesser/SpellSpace acquisition, return and lineage
            changes during live restore; those pool cycles are not drained by
            transaction load authority.

        Args:
            checkpoint_id:
                ULID identity of the checkpoint to load.

        Returns:
            Dict[str, object]:
                The detached RestoreReport payload (status, built counts,
                shortfall entries, identity translation map).

        Raises:
            RuntimeError:
                If crystallizer is cleaned or not yet active, the checkpoint
                can't be rebuilt here, something that it brings is there already,
                or a replay stage failed (after teardown; original error
                chained).
            KeyError:
                If no checkpoint exists under `checkpoint_id`.
        """
        self.check_cleaned()
        self._require_activated()
        # S4: every load runs the loader's mediated admission pipeline
        # (plan -> gated engine -> adjudicated payload; blockers refuse
        # before any replay). Payload gains the additive "admission" key.
        return self._crystal_loader_system.load_checkpoint(checkpoint_id)

    def _require_configured(self) -> None:
        """
        Require that a configuration has been installed.

        Returns:
            None.

        Raises:
            RuntimeError:
                If no configuration is installed.
        """
        self.check_cleaned()
        if not self._configured or self._configuration is None:
            raise RuntimeError("Crystallizer is not configured.")

    def _require_activated(self) -> None:
        """
        Require that crystallizer is active.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the root is not activated.
        """
        self.check_cleaned()
        if not self._activated:
            raise RuntimeError("Crystallizer is not activated.")
