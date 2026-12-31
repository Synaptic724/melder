import threading
from typing import TYPE_CHECKING, Any, Callable, ClassVar, Dict, Iterator, List, Optional, Sequence, Tuple, Type

if TYPE_CHECKING:
    from melder.aether.spellbook.bind.bind import BindLifecycleHooks
    from melder.aether.spellbook.spell import Spell


from melder.utilities.helpers.ulid_factory import new_ulid

# Melder imports
from melder.utilities.general_base.cleanable import Cleanable
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal


class SpellbookConfiguration(Cleanable):
    """
    Mutable build-time configuration surface for one spellbook/runtime context.

    `SpellbookConfiguration` is the central staging object for one Spellbook's
    rich local runtime behaviour. It owns the typed property map, idempotent
    keys, and the per-spellbook system hook registry that later runtime systems
    consume.

    It governs:
    * local Spellbook/runtime behaviour
    * disposal and phase-scheduler tuning
    * hook registration for Meld / Conduit / Link / Contract events
    * initial Bind callbacks, copied into each Book's independent registry

    Contract:
    - Properties are mutable only until the configuration is frozen.
    - Idempotent keys may be set once and then become immutable even before
      freeze.
    - Validation is explicit and freeze/finalize enforce it.
    - Thread-safe operations are serialized with the instance `RLock`.

    Registration:
        MELDER KERNEL - guarded. Created or adopted during `Spellbook.__init__`;
        users configure it directly, which is its whole purpose.

    Subsystem Context:
        The rich per-spellbook configuration, distinct from the NARROW
        `AethericFrameConfiguration` derived from it at conjure. It owns the
        typed property map, idempotent keys, and the system hook registry for
        Meld / Conduit / Link / Contract events.

    System Context:
        IDEMPOTENT KEYS are the unusual and important mechanism here: they may
        be set ONCE and then become immutable EVEN BEFORE FREEZE. That exists
        because some properties are adopted from a frame-shared configuration
        or established at first bind, and letting them be rewritten later would
        silently change the contract that earlier binds already committed to.
        Freeze is the second gate: configuration must be frozen before a Conduit
        can be created, so the conjure pipeline plans against values that cannot
        move underneath it. The crystallizer enforces the same discipline from
        the record side - a dynamic conjure over binds that ran while the
        configuration was still mutable is REFUSED, because a recorded world
        must never be born config-incoherent.
        Hooks living here rather than on the Spellbook is what makes them
        adoptable: a frame-shared configuration carries one hook registry for
        every book that adopts it.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Rich per-book configuration: typed properties, idempotent keys, and the
        Meld/Conduit/Link/Contract hook registry. Must be frozen before conjure. Idempotent keys
        lock after first set, even before freeze.
    """
    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_lock",
        "_aether_frame",
        "_frozen",
        "_properties",
        "available_properties",
        "_idempotent_keys",
        "_conduit_hooks",
        "_meld_hooks",
        "_bind_hooks",
    ]
    _EMPTY_BIND_HOOKS: ClassVar[BindLifecycleHooks] = ((), (), ())
    _ALLOWED_HOOKS: ClassVar[Tuple[str, ...]] = (
        # Meld pipeline hooks
        "on_meld_pre_resolve",
        "on_meld_post_resolve",

        # Conduit lifecycle hooks
        "on_conduit_pre_created",
        "on_conduit_post_created",
        "on_conduit_activated",
        "on_conduit_cleanup_start",
        "on_conduit_cleanup_complete",

        # Linking hooks
        "on_conduit_post_link",
        "on_conduit_post_unlink",

        # Contract hooks
        "on_contract_created",
        "on_contract_removed",
    )
    _CONDUIT_HOOK_NAMES: ClassVar[Tuple[str, ...]] = (
        "on_conduit_pre_created",
        "on_conduit_post_created",
        "on_conduit_activated",
        "on_conduit_cleanup_start",
        "on_conduit_cleanup_complete",
        "on_conduit_post_link",
        "on_conduit_post_unlink",
        "on_contract_created",
        "on_contract_removed",
    )
    _MELD_HOOK_NAMES: ClassVar[Tuple[str, ...]] = (
        "on_meld_pre_resolve",
        "on_meld_post_resolve",
    )
    def __init__(self, aether_frame: str = "default") -> None:
        """
        Initialize one configuration manager.

        Args:
            aether_frame (str): The name of the Aether frame this configuration is associated with (defaults to "default").
        Contract:
            - Starts unfrozen with disposal-priority enforcement set to False,
              available before defaults or validation; other properties start unset.
            - Seeds the allowed property/type map and idempotent-key set.
            - Starts with empty default/per-Book runtime hooks and Bind seeds.
              Callback objects are borrowed; this configuration never disposes them.

        Returns:
            None.
        """
        # Thread-safe lock for concurrent access
        super().__init__()
        self._id = new_ulid()
        self._lock = threading.RLock()
        self._aether_frame: str = aether_frame
        self._frozen = False

        # Private property dictionary; priority is available before a supplied
        # configuration reaches Bind.
        self._properties: Dict = {"enforce_priority_disposal_methods": False}
        self.available_properties: Dict[str, Type] = {
            "disposal": bool,
            "disposal_method_names": list,
            "enforce_priority_disposal_methods": bool,
            "phase_scheduler_workers_per_spellbook": int,
            "phase_scheduler_barrier_timeout_milliseconds": int,
            # Patch lane generalized_singleton_specialization_2026_07_01:
            # opt-in warm-tail singleton specialization for the generalized
            # no-overrides lane. Read ONCE at hydration time, never per meld.
            "generalized_singleton_specialization_enabled": bool,
        }

        # Properties that must remain immutable after conjure (idempotent laws of the system).
        self._idempotent_keys = {"disposal", "disposal_method_names"}
        # Priority stays writable during assembly so its eager default does not
        # prevent opt-in. The normal freeze boundary seals the selected value.

        # System hook registry (Meld / Conduit / Link / Contract).
        # Maps hook name -> list[Callable[..., Any]].
        #
        # This is per-SpellbookConfiguration and is intended to be wired into:
        #   - Meld pipeline (on_meld_pre_resolve / on_meld_post_resolve)
        #   - Conduit lifecycle (pre/post created, activated, cleanup start/complete)
        #   - Linking (on_conduit_post_link / on_conduit_post_unlink)
        #   - Contract events (on_contract_created / on_contract_removed)
        self._conduit_hooks: Dict[Optional[str], Dict[str, list[Callable[..., Any]]]] = {}
        self._meld_hooks: Dict[Optional[str], Dict[str, list[Callable[..., Any]]]] = {}
        self._bind_hooks: BindLifecycleHooks = self._EMPTY_BIND_HOOKS

    def cleanup(self) -> None:
        """
        Finalize the configuration and drop all owned registries.

        This method sets both the `cleaned` and `frozen` flags.

        Contract:
            - Idempotent and lock-guarded.
            - Clears property/type maps and hook registries.
            - Releases Bind seeds without changing Books already initialized from
              them or disposing the borrowed callback objects.
            - Prevents any future mutation or validation calls through
              `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration is already cleaned.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._frozen = True

            if self._properties is not None:
                self._properties.clear()
            del self._properties

            if self.available_properties is not None:
                self.available_properties.clear()
            del self.available_properties

            if self._conduit_hooks is not None:
                self._conduit_hooks.clear()
            if self._meld_hooks is not None:
                self._meld_hooks.clear()
            del self._conduit_hooks
            del self._meld_hooks
            del self._bind_hooks

    @property
    def aether_frame(self) -> str:
        """
        Return the name of the Aether frame this configuration was built for.

        Contract:
            - The `aether_frame` given at construction ("default" when omitted); it never changes.
            - When a Spellbook is handed a configuration and its frame has no shared configuration to adopt, it
              refuses one whose `aether_frame` is not the Spellbook's own frame, so this is the value to compare
              before handing a configuration over.

        Threading:
            Unsynchronized read of a value fixed at construction.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Returns:
            str: The frame name.

        Raises:
            RuntimeError: If the configuration has been cleaned.
        """
        self.check_cleaned()
        return self._aether_frame

    @property
    def frozen(self) -> bool:
        """
        Return whether this configuration has been frozen.

        Contract:
            - False while properties and hooks can still change; True once `freeze()` (or `finalize()` /
              `build()`) has succeeded. A configuration must be frozen before a Conduit is conjured from it.
            - Reading it changes nothing: it never freezes or validates.

        Threading:
            Reads under `self._lock`, the lock `freeze()` holds while it sets the flag.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Returns:
            bool: True when frozen.

        Raises:
            RuntimeError: If the configuration has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._frozen

    def set_property(self, key: str, value: Any) -> None:
        """
        Defines or overwrites a property in the configuration.

        - **Idempotent properties** (e.g., 'system_state') can only be set *once* before the configuration is cleaned.
        - **Non-idempotent properties** can be freely modified before the configuration is frozen.

        Args:
            key (str): The name of the property to set.
            value (Any): The value of the property.

        Raises:
            RuntimeError: If the configuration is cleaned or frozen.
            RuntimeError: If attempting to modify an idempotent property that is already set.
            TypeError: If `key` is not a string.
            ValueError: If local value validation fails.

        Returns:
            None.
        """
        self.check_cleaned()
        if self._frozen:
            raise RuntimeError("Cannot modify configuration after it is frozen.")

        if not isinstance(key, str):
            raise TypeError("Key must be a string.")
        if key not in self.available_properties:
            raise KeyError(f"Unknown SpellbookConfiguration property: '{key}'.")

        with self._lock:
            if key in self._idempotent_keys and key in self._properties:
                raise RuntimeError(f"Cannot modify idempotent property '{key}' once set.")

            if self._frozen:
                raise RuntimeError("Cannot modify configuration after it is frozen.")

            self._properties[key] = value

    def clear_properties(self) -> None:
        """
        Reset authored properties to the initial build-time state.

        The disposal-priority flag returns to False; all other properties are
        removed. The configuration remains available for reassembly before freeze.

        Raises:
            RuntimeError: If the configuration is cleaned or frozen.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            if self._frozen:
                raise RuntimeError("Cannot clear properties after configuration is frozen")
            self._properties.clear()
            self._properties["enforce_priority_disposal_methods"] = False

    def freeze(
            self,
            origin_spellbook_id: Optional[str] = None,
            origin_frame_name: Optional[str] = None,
            origin_dynamic: Optional[bool] = None,
            origin_bind_hook_names: Sequence[str] = (),
    ) -> None:
        """
        Freezes the configuration property system.

        Once frozen, no properties, including non-idempotent ones, can be modified.
        Validation is performed automatically upon freezing.

        Contract:
            - Freezing is this configuration's true activation, so it is
              the emission factor for the spellbook twin: when origin
              identity is supplied, the world is dynamic, and the
              crystallizer records, the twin spawns into the active
              persistence profile.
            - Standalone freezes (user finalize()/build() before any
              Spellbook adoption) carry no origin identity and emit
              nothing; the owning spellbook's conjure-time freeze supplies
              identity.

        Args:
            origin_spellbook_id:
                Owning spellbook identity, supplied by the spellbook's
                conjure-time freeze path; None for standalone freezes.
            origin_frame_name:
                Owning frame name (the twin's parent edge).
            origin_dynamic:
                Conjure-time dynamic posture; the twin emits only when
                True (the recorded lane).
            origin_bind_hook_names:
                Value-only stage markers supplied by the owning Book. Bind
                runtime registries remain owned by Book/Bind; configured seeds
                are initialization inputs, not the Book's current hook state.
                Standalone callers omit this argument.

        Raises:
            RuntimeError: If the configuration is cleaned.
            ValueError: If configuration validation fails prior to freezing (e.g., missing required properties).

        Returns:
            None.
        """
        self.check_cleaned()
        if self._frozen:
            # Origin-carrying re-freeze (the spellbook's conjure path): the
            # dynamic-mode bind guard requires user configurations to be
            # finalized BEFORE the first bind, so every legal recorded-lane
            # configuration arrives here already frozen. The freeze
            # transition itself is a no-op, but the twin emission must
            # still fire or recorded worlds never carry their spellbooks
            # (restore_engine_2026_07_07 round-trip finding).
            self._emit_spellbook_twin_when_recording(
                origin_spellbook_id, origin_frame_name, origin_dynamic, origin_bind_hook_names
            )
            return
        if not self.validate():
            raise ValueError("SpellbookConfiguration validation failed. Cannot freeze.")
        with self._lock:
            self._frozen = True
        self._emit_spellbook_twin_when_recording(
            origin_spellbook_id, origin_frame_name, origin_dynamic, origin_bind_hook_names
        )

    def _emit_spellbook_twin_when_recording(
            self,
            origin_spellbook_id: Optional[str],
            origin_frame_name: Optional[str],
            origin_dynamic: Optional[bool],
            origin_bind_hook_names: Sequence[str] = (),
    ) -> None:
        """
        Emit the spellbook twin when a freeze carries origin identity.

        Purpose:
            Configuration activation is the emission factor for the
            spellbook twin. Both freeze paths route here: the fresh freeze
            (conjure froze an unfrozen configuration) AND the origin-
            carrying re-freeze of a configuration the user legally
            finalized standalone before binds.

        Contract:
            - NO-OP without full origin identity or when the conjure
              posture is not dynamic (standalone finalize()/build() calls
              emit nothing; automatic-mode worlds are never recorded).
            - NO-OP before the crystallizer singleton boots or while it is
              not activated.
            - The payload carries plain values only: scalars pass through,
              collections stringify per element, everything else
              stringifies whole (lossy values surface as restore
              shortfalls, never as record corruption).
            - Bind-stage markers are supplied by the Book owner and combined
              with this configuration's existing hook names. Every emission
              replaces the complete book twin, including when hooks are cleared.

        Args:
            origin_spellbook_id:
                Owning spellbook identity; None for standalone freezes.
            origin_frame_name:
                Owning frame name (the twin's parent edge).
            origin_dynamic:
                Conjure-time dynamic posture; emission requires True.
            origin_bind_hook_names:
                Nonempty bind stages for this Book; callbacks are not serialized
                into the record. Empty means no current Book bind markers,
                even when configuration seeds were subsequently cleared on the Book.

        Returns:
            None.
        """
        if (
                origin_spellbook_id is not None
                and origin_frame_name is not None
                and origin_dynamic is True
        ):
        # Configuration activation is the emission factor: pull the
        # crystallizer singleton directly (guarding the pre-boot case,
        # where the singleton is not yet initialized and construction
        # requires the hosting Aether), emit when recording, then drop
        # the local handle.
            if Crystallizer._initialized:
                crystallizer = Crystallizer()
                if crystallizer.activated:
                    configuration_payload: Dict[str, object] = {}
                    for property_name, property_value in self._properties.items():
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
                    hook_names: List[str] = []
                    for hook_name in self.get_conduit_hooks(origin_spellbook_id):
                        hook_names.append("conduit:{0}".format(hook_name))
                    for hook_name in self.get_meld_hooks(origin_spellbook_id):
                        hook_names.append("meld:{0}".format(hook_name))
                    hook_names.extend(origin_bind_hook_names)
                    crystallizer.emit(
                        SpellbookCrystal(
                            spellbook_id=origin_spellbook_id,
                            frame_name=origin_frame_name,
                            configuration_payload=configuration_payload,
                            hook_names=hook_names,
                        )
                    )
                del crystallizer

    def validate(self) -> bool:
        """
        Validates that all configuration properties are present, correctly typed,
        and semantically valid.

        The validation pipeline is intentionally decomposed into small, focused
        helper methods to avoid an overly long and unmaintainable validate() method.

        Contract:
            - Checks the configuration's own coherence. It does not consult any
              spellbook, so passing here does not guarantee a given spellbook will
              accept the configuration.
            - Raises on violation rather than returning False.

        Threading:
            State transitions are applied under the configuration lock.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration has been cleaned.

        Returns:
            bool: True when every required property is present and coherent. Raises
                rather than returning False for a missing required property.
        """
        self.check_cleaned()

        self._validate_required_properties_exist()
        self._validate_required_property_types()
        self._validate_phase_scheduler_workers()

        return True

    # Opt-in properties: registered in `available_properties` so
    # `set_property` accepts them and validation checks their types, but NEVER hard-required.
    # Validation backfills the documented default when unset so defaults-free
    # fluent configurations (a supported public path) remain valid without
    # knowing about optional policy or optimization flags.
    _OPTIONAL_PROPERTY_DEFAULTS: ClassVar[Dict[str, Any]] = {
        "enforce_priority_disposal_methods": False,
        "generalized_singleton_specialization_enabled": False,
    }

    def _validate_required_properties_exist(self) -> None:
        """
        Ensures that all properties listed in `available_properties` are present.

        Contract:
            - Opt-in properties listed in `_OPTIONAL_PROPERTY_DEFAULTS` are
              backfilled with their documented defaults instead of raising, so
              configurations assembled without `load_default_dictionary()`
              never fail validation over optional policy or optimization flags.
            - Every other registered property remains hard-required.
        """
        for key, default_value in self._OPTIONAL_PROPERTY_DEFAULTS.items():
            if key not in self._properties:
                self._properties[key] = default_value
        for key in self.available_properties.keys():
            if key not in self._properties:
                raise ValueError(f"Missing required configuration property: '{key}'.")

    def _validate_required_property_types(self) -> None:
        """
        Performs generic type checking using `available_properties`.
        """
        for key, expected_type in self.available_properties.items():
            value = self._properties[key]

            # Normalize to tuple
            expected_types: tuple[Type[Any], ...]
            if isinstance(expected_type, tuple):
                expected_types = expected_type
            else:
                expected_types = (expected_type,)

            if not isinstance(value, expected_types):
                expected_names = ", ".join(t.__name__ for t in expected_types)
                raise ValueError(
                    f"Invalid type for property '{key}': "
                    f"expected {expected_names}, got {type(value).__name__}."
                )

    def _validate_phase_scheduler_workers(self) -> None:
        """
        Ensures the phase scheduler worker count is a valid integer >= 1.
        """
        workers = self._properties.get("phase_scheduler_workers_per_spellbook")

        if not isinstance(workers, int) or workers < 1:
            raise ValueError("phase_scheduler_workers must be a positive integer >= 1.")

    def validate_enums(self) -> bool:
        """
        Local rich configuration no longer owns enum-backed frame posture
        properties, so enum validation is a no-op.

        Returns:
            bool: True if all enum values are valid.

        Raises:
            RuntimeError: If the configuration is cleaned.
            ValueError: If a known enum property is set to an invalid type.
        """
        self.check_cleaned()
        return True

    def get_property(self, key: str) -> Any:
        """
        Return one configuration property value.

        Args:
            key (str): The name of the property.

        Returns:
            Any: The stored value (str, int, bool, Enum, etc.).

        Raises:
            RuntimeError: If the configuration is cleaned.
            KeyError: If the property does not exist in the configuration.

        Contract:
            - Returns the stored live value for the key.
            - Raises instead of silently defaulting when the key is missing.
        """
        self.check_cleaned()
        try:
            return self._properties[key]
        except KeyError:
            raise KeyError(f"Property '{key}' not found in Aether properties.")

    def has_property(self, key: str) -> bool:
        """
        Return whether a configuration property is currently defined.

        Args:
            key (str): The property name to check.

        Returns:
            bool: True if the property exists, False otherwise.

        Raises:
            RuntimeError: If the configuration is cleaned.
        """
        self.check_cleaned()
        return key in self._properties

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over configuration property keys.

        Returns:
            Iterator: Property names (keys) in the configuration.

        Contract:
            - Iterates the live property mapping.
            - Intended for build-time inspection/serialization, not stable
              snapshot semantics.
        """
        return iter(self._properties)

    def load_default_dictionary(self) -> None:
        """
        Load the standard default property set.

        This method sets sensible defaults for local rich-config properties.

        Contract:
            - Populates only missing local rich-config properties; existing
              explicit values are preserved.

        Raises:
            RuntimeError: If the configuration is cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        defaults = {
            "disposal": False,
            "disposal_method_names": [],
            "enforce_priority_disposal_methods": False,
            "phase_scheduler_workers_per_spellbook": 5,
            "phase_scheduler_barrier_timeout_milliseconds": 60000,
            "generalized_singleton_specialization_enabled": False,
        }
        for key, value in defaults.items():
            if key not in self._properties:
                self._properties[key] = value

    def load_recorded_dictionary(
            self,
            recorded_properties: Dict[str, Any],
    ) -> Dict[str, List[str]]:
        """
        Reload lane: apply one RECORDED property payload as configuration
        truth.

        Purpose:
            The restore/reload counterpart to `load_default_dictionary`.
            A sealed world must rebuild from its recorded values - never
            from present-day defaults, which drift - so this verb applies
            the recorded payload first and backfills ONLY required keys the
            record does not carry, reporting every deviation to the caller.

        Contract:
            - Recorded values win: each recorded key routes through
              `set_property` for registration/lifecycle checks; type checking
              occurs during the final validation/freeze.
            - A recorded key the property system refuses (unknown key or
              lifecycle/write-once violation) is skipped and returned under "rejected" as
              "key: reason"; nothing is silently coerced. The per-key
              exception capture is documented best-effort collection, not
              error swallowing - every refusal is surfaced to the caller.
              Invalid registered value types fail at the final validation.
            - Required keys absent from the record backfill through
              `load_default_dictionary` (populate-missing-only semantics)
              and each backfilled key is returned under "backfilled";
              nothing backfills silently.
            - An omitted disposal-priority flag still holding its eager False
              default is also reported as backfilled. An existing non-default
              True is preserved when the record has no replacement.
            - LOADS AND FREEZES in one motion: a reloaded configuration is
              sealed truth, so the verb validates and freezes internally
              before returning - callers never finalize a reload. The
              standalone freeze carries no origin identity (no twin
              emission); the owning spellbook's conjure-time freeze
              re-enters with identity and emits.

        Args:
            recorded_properties:
                Property name -> recorded value mapping (one sealed,
                JSON-safe configuration_payload - the cached-item shape).

        Returns:
            Dict[str, List[str]]:
                {"rejected": ["key: reason", ...] for refused recorded
                 values, "backfilled": [key, ...] for schema-default
                 fills}.

        Raises:
            RuntimeError: If the configuration is cleaned.
            ValueError: If the reloaded property set fails validation at
                the internal freeze.
        """
        self.check_cleaned()
        rejected: List[str] = []
        for key, value in dict(recorded_properties).items():
            try:
                self.set_property(key, value)
            except Exception as error:
                # Best-effort collection by contract: the refusal reason
                # rides back to the caller for shortfall reporting.
                rejected.append("{0}: {1}".format(key, error))
        present_before = set(self._properties.keys())
        if (
                "enforce_priority_disposal_methods" not in recorded_properties
                and self._properties["enforce_priority_disposal_methods"] is False
        ):
            # This default was supplied at init/clear rather than by the record;
            # include it in the existing schema-default accounting.
            present_before.remove("enforce_priority_disposal_methods")
        self.load_default_dictionary()
        backfilled = sorted(set(self._properties.keys()) - present_before)
        # Reload seals: load it in, freeze it - the reload lane never
        # hands back a mutable configuration.
        self.freeze()
        return {"rejected": rejected, "backfilled": backfilled}

    def add_bind_hooks(
            self,
            *,
            pre: Optional[Sequence[Callable[[Any], object]]] = None,
            activation: Optional[Sequence[Callable[[Spell], object]]] = None,
            post: Optional[Sequence[Callable[[Spell], object]]] = None,
    ) -> None:
        """
        Append initial registration callbacks for Books constructed from this config.

        Contract:
            Validates every callback before publishing any stage. Preserves order
            and duplicates. Each Book captures the immutable tuples once during
            construction; later configuration edits affect future Books only.
            Existing Books use their own add_bind_hooks/clear_bind_hooks methods.
            Callback objects are borrowed and never executed or disposed here.

        Args:
            pre: Ordered checks receiving the binding input reference.
            activation: Ordered callbacks receiving the unpublished Spell.
            post: Ordered callbacks receiving the registered Spell.

        Returns:
            None. None or an empty sequence adds no callbacks.

        Raises:
            TypeError: A stage is not iterable or contains a non-callable.
            RuntimeError: The configuration is frozen or cleaned.

        Threading:
            Tuple replacement and lifecycle checks use the configuration lock.
            No callback runs under that lock.
        """
        self.check_cleaned()
        additions: BindLifecycleHooks = (
            () if pre is None else tuple(pre),
            () if activation is None else tuple(activation),
            () if post is None else tuple(post),
        )
        for stage_name, callbacks in zip(("pre", "activation", "post"), additions):
            for callback in callbacks:
                if not callable(callback):
                    raise TypeError(f"Bind {stage_name} hooks must contain only callable objects.")
        with self._lock:
            self.check_cleaned()
            if self._frozen:
                raise RuntimeError("Cannot modify Bind hook defaults after configuration is frozen.")
            self._bind_hooks = (
                self._bind_hooks[0] + additions[0],
                self._bind_hooks[1] + additions[1],
                self._bind_hooks[2] + additions[2],
            )

    def clear_bind_hooks(self) -> None:
        """
        Clear initial Bind callbacks without changing any existing Book.

        Contract:
            Releases callback references without invoking them. An already-created
            Book retains its own immutable set. Empty defaults remain empty.

        Returns:
            None.

        Raises:
            RuntimeError: The configuration is frozen or cleaned.

        Threading:
            Replacement and lifecycle checks use the configuration lock.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            if self._frozen:
                raise RuntimeError("Cannot clear Bind hook defaults after configuration is frozen.")
            self._bind_hooks = self._EMPTY_BIND_HOOKS

    def get_bind_hooks(self) -> BindLifecycleHooks:
        """
        Return the immutable pre/activation/post seed set for Book initialization.

        Contract:
            Returns the current tuple without copying callback objects. Subsequent
            configuration or Book mutations replace tuples independently.

        Returns:
            BindLifecycleHooks: Three ordered tuples, empty by default.

        Raises:
            RuntimeError: The configuration is cleaned.

        Threading:
            Reads under the configuration lock; no callbacks are invoked.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return self._bind_hooks

    def with_bind_hooks(
            self,
            *,
            pre: Optional[Sequence[Callable[[Any], object]]] = None,
            activation: Optional[Sequence[Callable[[Spell], object]]] = None,
            post: Optional[Sequence[Callable[[Spell], object]]] = None,
    ) -> SpellbookConfiguration:
        """
        Append initial Bind callbacks and return this configuration for chaining.

        Args:
            pre: Ordered callbacks receiving the original binding reference.
            activation: Ordered callbacks receiving the unpublished Spell.
            post: Ordered callbacks receiving the registered Spell.

        Contract:
            Delegates validation and atomic publication to add_bind_hooks; it
            neither executes callbacks nor updates already-created Books.

        Returns:
            SpellbookConfiguration: This same instance.

        Raises:
            TypeError: A supplied stage contains invalid callbacks.
            RuntimeError: The configuration is frozen or cleaned.
        """
        self.add_bind_hooks(pre=pre, activation=activation, post=post)
        return self

    # ------------------------------------------------------------------
    # System hook API (Meld / Conduit / Link / Contract) – normal style
    # ------------------------------------------------------------------

    def add_hook(self, spellbook_id: Optional[str], hook_name: str, hook: Callable[..., Any]) -> None:
        """
        Register a single system hook under this configuration for a specific Spellbook.

        The registry is keyed as:

            _hooks[spellbook_id][hook_name] -> list[callables]

        Covered hook categories:
            * Meld pipeline hooks:
                - "on_meld_pre_resolve"
                - "on_meld_post_resolve"
            * Conduit lifecycle hooks:
                - "on_conduit_pre_created"
                - "on_conduit_post_created"
                - "on_conduit_activated"
                - "on_conduit_cleanup_start"
                - "on_conduit_cleanup_complete"
            * Linking hooks:
                - "on_conduit_post_link"
                - "on_conduit_post_unlink"
            * Contract hooks:
                - "on_contract_created"
                - "on_contract_removed"

        Args:
            spellbook_id (Optional[str]):
                The ID of the Spellbook these hooks belong to. This allows
                dynamic environments to register hooks per-Spellbook and later
                pull the appropriate hook sets when instantiating Conduits.
                None supplies a default for future Books. An explicit Book's
                list replaces the default list for the same event.
            hook_name (str):
                The canonical hook name to register. Must be one of: attr:`_ALLOWED_HOOKS`.
            hook (Callable[..., Any]):
                A callable to be invoked when the corresponding hook event fires.

        Raises:
            RuntimeError: If the configuration is cleaned or frozen.
            ValueError: If `hook_name` is unknown.
            TypeError: If `hook` is not callable.

        Returns:
            None.
        """
        self.check_cleaned()
        if self._frozen:
            raise RuntimeError("Cannot modify hooks after configuration is frozen.")

        if hook_name not in self._ALLOWED_HOOKS:
            raise ValueError(f"Unknown hook name: {hook_name!r}")

        if not callable(hook):
            raise TypeError("hook must be callable.")

        target_registry = (
            self._meld_hooks
            if hook_name in self._MELD_HOOK_NAMES
            else self._conduit_hooks
        )

        with self._lock:
            self.check_cleaned()
            if self._frozen:
                raise RuntimeError("Cannot modify hooks after configuration is frozen.")
            per_spellbook = target_registry.get(spellbook_id)
            if per_spellbook is None:
                per_spellbook = {}
                target_registry[spellbook_id] = per_spellbook

            hooks_list = per_spellbook.get(hook_name)
            if hooks_list is None:
                hooks_list = []
                per_spellbook[hook_name] = hooks_list

            hooks_list.append(hook)

    def add_hooks(self, spellbook_id: Optional[str] = None, **hooks: Any) -> None:
        """
        Register system hooks for one Spellbook or for future Books by default.

        Contract:
            Validates the complete batch before adding any callback. Omitted
            spellbook_id supplies defaults; explicit Book events replace the
            corresponding default event lists during setup. No live propagation.

        Each keyword argument maps a hook name to either:
            * A single callable, or
            * An iterable of callables.

        The internal registry shape is:

            _hooks[spellbook_id][hook_name] -> list[callables]

        Example:
            cfg.add_hooks("spellbook-123",
                on_meld_pre_resolve=trace_meld_enter,
                on_conduit_cleanup_complete=[cleanup_fn_1, cleanup_fn_2],
                on_contract_created=contract_observer,
            )

        Args:
            spellbook_id (Optional[str]):
                Book ID, or None for default hooks when the future ID is unknown.
            **hooks:
                Mapping of hook name -> callable or iterable[callable].

        Raises:
            RuntimeError: If the configuration is cleaned or frozen.
            ValueError: If any hook name is unknown.
            TypeError: If any value is not a callable or an iterable of callables.

        Returns:
            None.
        """
        self.check_cleaned()
        if self._frozen:
            raise RuntimeError("Cannot modify hooks after configuration is frozen.")

        normalized_hooks: Dict[str, list[Callable[..., Any]]] = {}
        for name, value in hooks.items():
            if name not in self._ALLOWED_HOOKS:
                raise ValueError(f"Unknown hook name: {name!r}")

            if value is None:
                continue

            if callable(value):
                normalized_hooks[name] = [value]
            else:
                try:
                    iterator = iter(value)
                except TypeError:
                    raise TypeError(
                        f"Value for hook '{name}' must be a callable or an iterable of callables."
                    )
                normalized_hooks[name] = list(iterator)
                for fn in normalized_hooks[name]:
                    if not callable(fn):
                        raise TypeError(
                            f"All entries for hook '{name}' must be callable."
                        )
        with self._lock:
            self.check_cleaned()
            if self._frozen:
                raise RuntimeError("Cannot modify hooks after configuration is frozen.")
            for name, callbacks in normalized_hooks.items():
                for callback in callbacks:
                    self.add_hook(spellbook_id, name, callback)

    def get_conduit_hooks(self, spellbook_id: str) -> Dict[str, list[Callable[..., Any]]]:
        """
        Retrieve the live conduit hook map for a specific Spellbook.

        Defaults registered under None apply when this Book has no event-specific
        list. Book-specific lists replace defaults for that event. Returns the
        sole live map when no merge is needed; otherwise returns a merged dict
        borrowing the configured lists. Callers must use local runtime hook APIs
        to change a live conduit without mutating configuration-owned lists.

        Shape:

            { hook_name: [callables...] }

        Args:
            spellbook_id (str):
                The ID of the Spellbook whose conduit hooks should be retrieved.

        Returns:
            Dict[str, list[Callable[..., Any]]]:
                Mapping of hook name -> list of callables currently registered
                for that Spellbook. Returns an empty dict if no conduit hooks exist.

        Raises:
            RuntimeError: If the configuration is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            defaults = self._conduit_hooks.get(None)
            per_spellbook = self._conduit_hooks.get(spellbook_id)
            if not defaults:
                return per_spellbook if per_spellbook is not None else {}
            if not per_spellbook:
                return defaults
            return {**defaults, **per_spellbook}

    def get_meld_hooks(self, spellbook_id: str) -> Dict[str, list[Callable[..., Any]]]:
        """
        Retrieve the live meld hook map for a specific Spellbook.

        Defaults registered under None apply when this Book has no event-specific
        list. Book-specific lists replace defaults for that event. Returns the
        sole live map when no merge is needed; otherwise returns a merged dict
        borrowing configured lists. Runtime changes must use Meld's local hooks.

        Args:
            spellbook_id (str):
                The ID of the Spellbook whose meld hooks should be retrieved.

        Returns:
            Dict[str, list[Callable[..., Any]]]:
                Mapping of hook name -> list of callables currently registered
                for that Spellbook. Returns an empty dict if no meld hooks exist.

        Raises:
            RuntimeError: If the configuration is cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            defaults = self._meld_hooks.get(None)
            per_spellbook = self._meld_hooks.get(spellbook_id)
            if not defaults:
                return per_spellbook if per_spellbook is not None else {}
            if not per_spellbook:
                return defaults
            return {**defaults, **per_spellbook}

    def get_hooks(self, spellbook_id: str) -> Dict[str, list[Callable[..., Any]]]:
        """
        Retrieve a merged detached hook map for compatibility callers.

        Contract:
            - Combines default hooks and this Book's event-specific lists. A
              Book-specific list replaces the default for the same event.
            - Returns a DETACHED MERGED VIEW of the conduit and meld hook maps -
              a new dict of new lists. Mutating the result does NOT change
              registered hooks; use `with_hook` / `with_hooks` for that.
            - An id with no registered hooks receives defaults, or an empty map
              when no defaults were configured.

        Threading:
            State transitions are applied under the configuration lock.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration has been cleaned.

        Returns:
            Dict[str, list[Callable[..., Any]]]:
                Detached merged view of conduit and meld hooks.

        Args:
            spellbook_id:
                Book whose effective Conduit and Meld events are requested.
        """
        self.check_cleaned()
        merged: Dict[str, list[Callable[..., Any]]] = {}
        with self._lock:
            conduit_hooks = self.get_conduit_hooks(spellbook_id)
            if conduit_hooks:
                for hook_name, hook_list in conduit_hooks.items():
                    merged[hook_name] = list(hook_list)
            meld_hooks = self.get_meld_hooks(spellbook_id)
            if meld_hooks:
                for hook_name, hook_list in meld_hooks.items():
                    merged[hook_name] = list(hook_list)
        return merged


    # ---------------------------
    # Fluent / Builder-style API
    # ---------------------------
    def with_phase_scheduler_workers(self, workers: int) -> "SpellbookConfiguration":
        """
        Set the number of worker threads used by the Resolution Phase Scheduler.
        Must be >= 1.

        A conjure runs its phases on these threads and ends them when it
        finishes. The checks after conjure (a meld that has to resolve,
        `validate_resolution()`) run on the calling thread (GitHub #622).

        Args:
            workers (int): Number of worker threads.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Validates the worker count before writing it.
            - Mutates the live configuration and returns `self`.
        """
        if not isinstance(workers, int) or workers < 1:
            raise ValueError("phase_scheduler_workers must be a positive integer.")
        self.set_property("phase_scheduler_workers_per_spellbook", workers)
        return self


    def with_phase_scheduler_barrier_timeout(self, timeout_milliseconds: int) -> "SpellbookConfiguration":
        """
        Set the barrier timeout in milliseconds used by the Resolution Phase Scheduler.
        Must be >= 0.

        It interrupts a phase that runs on the worker threads (conjure). A check
        on the calling thread looks at it between units only, so it can't
        interrupt one that never returns.

        Args:
            timeout_milliseconds (int): Barrier timeout in milliseconds.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Rejects zero and excessively large values up front.
            - Mutates the live configuration and returns `self`.
        """
        if not isinstance(timeout_milliseconds, int) or timeout_milliseconds < 0:
            raise ValueError("phase_scheduler_barrier_timeout_milliseconds must be a non-negative integer.")

        if timeout_milliseconds == 0:
            raise ValueError("phase_scheduler_barrier_timeout_milliseconds cannot be zero; use a positive integer.")

        if timeout_milliseconds > 300000:
            raise ValueError("phase_scheduler_barrier_timeout_milliseconds cannot exceed 300000 milliseconds (5 minutes).")

        self.set_property("phase_scheduler_barrier_timeout_milliseconds", timeout_milliseconds)
        return self

    def with_hook(self, spellbook_id: Optional[str], hook_name: str, hook: Callable[..., Any]) -> "SpellbookConfiguration":
        """
        Fluent

        Register a single system hook for a specific Spellbook and return "self".

        This is a fluent wrapper over: meth:`add_hook`, supporting all valid
        hook names defined in: attr:`_ALLOWED_HOOKS`.

        Example:
            (SpellbookConfiguration()
                .with_defaults()
                .with_hook("spellbook-123", "on_meld_pre_resolve", trace_meld_enter)
                .with_hook("spellbook-123", "on_conduit_cleanup_complete", cleanup_fn)
                .finalize())

        Contract:
            - REGISTERS ONE HOOK FOR ONE SPELLBOOK ID - the first parameter is the
              spellbook id, not the hook name. Hooks are per-spellbook, so the same
              configuration can carry different hooks for different books.
              An explicit None Book ID supplies defaults for future Books.
            - Fluent wrapper over `add_hook`; it delegates and returns `self`,
              adding no validation of its own. Hook names are validated against the
              allowed-hook set by the underlying call.
            - ADDITIVE: registering again appends rather than replacing, so calling
              it twice with the same callable registers it twice.
            - Refused once frozen.

        Threading:
            State transitions are applied under the configuration lock.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration has been cleaned.

        Returns:
            SpellbookConfiguration: This configuration, for fluent chaining.

        Args:
            spellbook_id:
                Book ID, or None to register a default event callback.
            hook_name:
                The lifecycle event to attach to.
            hook:
                The callable to invoke. Recorded by NAME only - the crystallizer
                cannot restore the function itself.
        """
        self.add_hook(spellbook_id, hook_name, hook)
        return self

    def with_hooks(self, spellbook_id: Optional[str] = None, **hooks: Any) -> "SpellbookConfiguration":
        """
        Fluent

        Register multiple system hooks for a specific Spellbook in one call
        and return "self".

        Each keyword argument maps a hook name to either:
            * A single callable, or
            * An iterable of callables.

        Example:
            (SpellbookConfiguration()
                .with_defaults()
                .with_hooks("spellbook-123",
                    on_meld_pre_resolve=trace_meld_enter,
                    on_conduit_pre_created=log_conduit_construction,
                    on_contract_created=[observer_1, observer_2],
                )
                .finalize())

        Contract:
            - REGISTERS MANY HOOKS FOR ONE SPELLBOOK ID in a single call; the first
              parameter is the spellbook id and each keyword is a hook name.
              Omitting the ID registers defaults for future Books.
            - Each keyword value may be a SINGLE CALLABLE or an ITERABLE OF
              CALLABLES; both shapes are accepted and flattened into the same
              registration.
            - ADDITIVE, like `with_hook` - it appends to whatever is already
              registered rather than replacing it.
            - Refused once frozen.

        Threading:
            State transitions are applied under the configuration lock.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration has been cleaned.

        Returns:
            SpellbookConfiguration: This configuration, for fluent chaining.

        Args:
            spellbook_id:
                Book ID, or None for default event callbacks.
            hooks:
                One or more callables to invoke, in registration order.
        """
        self.add_hooks(spellbook_id, **hooks)
        return self

    def with_defaults(self) -> "SpellbookConfiguration":
        """
        Fluent

        Load Melder’s standard defaults into this configuration and return `self`
        so you can keep chaining.

        Behaviour:
        - Sets local rich-config defaults:
          disposal=False, disposal_method_names=[],
          enforce_priority_disposal_methods=False.
        - Respects idempotency and immutability rules (raises if frozen or cleaned).

        Contract:
            - MUTATES THIS OBJECT and returns `self`; not a copying builder.
            - SEEDS ONLY WHAT IS MISSING. It delegates to
              `load_default_dictionary()`, which writes a default ONLY when the
              key is absent (`if key not in self._properties`). Values you set
              earlier are PRESERVED, not replaced.
            - Therefore it is NOT a reset. Calling it after configuring will not
              restore defaults - it will do nothing to any key you already set.
              Call it first if you want defaults underneath your overrides, or
              at any point if you only want the gaps filled.
            - Does NOT clear previously registered hooks - it seeds value defaults,
              not hook registrations.
            - Refused once frozen.

        Threading:
            State transitions are applied under the configuration lock.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`.

        Raises:
            RuntimeError: If the configuration has been cleaned.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).
        """
        self.load_default_dictionary()
        return self

    def with_disposal(self, enabled: bool = True) -> "SpellbookConfiguration":
        """
        Enable or disable disposal features and return `self`.

        Args:
            enabled: True to enable disposal semantics; False to disable.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Writes only the `disposal` flag.
            - Returns `self` for chaining.
        """
        self.set_property("disposal", enabled)
        return self

    def with_enforce_priority_disposal_methods(
            self,
            enabled: bool = True,
    ) -> SpellbookConfiguration:
        """
        Store the disposal-method group priority and return this configuration.

        Args:
            enabled: True places matching book methods before spell-only methods.
                False (the configuration default) places the book block last;
                it does not disable the book's contribution. In both modes,
                shared names occur only in the book block, in configuration order.

        Contract:
            - Stages policy only; does not match methods or invoke disposal.
            - Both groups keep their own order; shared names belong to the book.
            - May be changed during assembly; the existing freeze boundary seals it.
            - Bool type checking occurs during validate/finalize, without coercion.

        Threading:
            Uses set_property's existing configuration mutation lock.

        Raises:
            RuntimeError: If this configuration is frozen or cleaned.

        Returns:
            SpellbookConfiguration: This same instance for fluent chaining.
        """
        self.set_property("enforce_priority_disposal_methods", enabled)
        return self

    def with_disposal_method_names(self, names: list[str]) -> "SpellbookConfiguration":
        """
        Replace the entire list of disposal method names and return `self`.

        Example:
            cfg.with_disposal_method_names(["close", "cleanup"])

        Args:
            names: Full replacement list of method names (strings).

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Replaces the entire disposal-method list.
            - Type-checks the container before writing it.
        """
        if not isinstance(names, list):
            raise TypeError("disposal_method_names must be a list[str].")
        self.set_property("disposal_method_names", names)
        return self

    def add_disposal_methods(self, *names: str) -> "SpellbookConfiguration":
        """
        Append one or more disposal method names (deduplicated, order-preserving)
        and return `self`.

        Behaviour:
        - Initializes the list to [] if unset.
        - Preserves existing order; adds new names at the end if not already present.

        Args:
            *names: One or more method names to add.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Initializes the disposal-method list when absent.
            - Preserves order while deduplicating names.
        """
        current = self._properties.get("disposal_method_names", [])
        if not isinstance(current, list):
            raise ValueError("Internal error: 'disposal_method_names' is not a list.")
        seen = set(current)
        extended: list[str] = list(current)
        for nm in names:
            if not isinstance(nm, str):
                raise TypeError("All disposal method names must be strings.")
            if nm not in seen:
                extended.append(nm)
                seen.add(nm)
        self.set_property("disposal_method_names", extended)
        return self

    def finalize(self) -> "SpellbookConfiguration":
        """
        Validate and freeze, returning `self`.

        Returns:
            SpellbookConfiguration: This same configuration instance (for chaining).

        Contract:
            - Runs the full validation pipeline.
            - Freezes the configuration on success.
            - Returns `self` for chaining.
        """
        self.freeze()
        return self

    def build(self) -> "SpellbookConfiguration":
        """
        Fluent alias for `finalize()`.

        Contract:
            - Performs the same validation-and-freeze behaviour as `finalize()`.
            - Returns `self` for chaining.

        Returns:
            SpellbookConfiguration: This configuration, validated and frozen. Must be
                frozen before a Conduit can be conjured.
        """
        return self.finalize()


