from abc import ABC, abstractmethod
from contextlib import AbstractContextManager, nullcontext
import inspect
from threading import RLock, get_ident
from typing import (
    TYPE_CHECKING,
    Optional,
    Dict,
    Set,
    Any,
    Callable,
    List,
    Tuple,
    Sequence,
    ClassVar,
    NoReturn,
    Union,
)


from melder.utilities.general_base.cleanable import Cleanable
# Melder Imports
from melder.utilities.helpers.general_helpers import SpellInputUtils
from melder.utilities.custom_exceptions.hook_execution_error import HookExecutionError
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import (
    SpellStateChangeReason,
)
from melder.aether.conduit.meld.creation_context.creation_context_rebuild import (
    CreationContextRebuild,
)
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
# The gate's incident producers (P3-P5, 0.2.8335) read these managers' class constants and `root_cause_of`.
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.spellbook.spell_compiler.system.system_diagnostic import (
    SystemDiagnostic,
    SystemDiagnosticSeverity,
)
if TYPE_CHECKING:
    from melder.aether.spellbook.spell_compiler.spell_compiler_system import (
        SpellCompilerSystem,
    )
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.spellbook.bind.spell_index import SpellIndex
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellSocketDescriptor
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_control_manager import ChangeControlManager
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.conduit_resolution_state import ConduitResolutionState
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
    from melder.aether.conduit.meld.creation_context.creation_context import CreationContext
    from melder.utilities.synchronization.creation_gate import CreationGate

class Meld(Cleanable, ABC):
    """
    ## Meld: Spell Activation and Dependency Resolution

    Meld is the **shared runtime core** for spell activation and dependency
    resolution beneath concrete conduit-facing and spellspace-facing front
    doors.

    It is the runtime bridge between:
    - `Spellbook`, which owns spell metadata and lookup maps
    - SpellSystemStates / change-control state, which decide whether runtime
      resolution is allowed to continue

    Primary responsibilities:
    - resolve a target spell by spell id or normalized lookup key
    - provide the shared refusal diagnostic for non-resolvable registrations;
      concrete execution doors enforce capability while observational lookup remains available
    - normalize per-call override payloads
    - enforce structural validity and per-conduit resolution validity before
      instance access; a provider change marks its SpellContract consumers, so
      their next meld rebuilds the plan with the provider that is active then,
      or with none (no per-meld contract scan, 2026-10-16; an open contract
      stops no spell, 0.2.8367, GitHub #532)
    - before a plan compiles, refresh the structure of every stale dependency
      the plan expands (`_refresh_stale_dependencies`, 2026-10-16)
    - reuse existing creations when allowed, or dispatch into creation-context
      runtime lanes when construction is required
    - run pre-cast, activation, post-cast, and meld-level hooks when present
    - own the foundation runtime compiler system surface for later dynamic
      recompilation ownership work
    - own the per-door fast meld door registry (`_fast_meld_doors`): a plain
      success-only memoization dict, keyed by spell-id string, mapping to
      `(spell, captured_context, captured_epoch, existing_object_entry)`
      tuples used by the concrete doors' guarded warm fast lane. `captured_epoch`
      is the spell's `_door_epoch` read BEFORE the building meld executed;
      every spell-level invalidation chokepoint (hook attach, resolution
      invalidation, creation-context cleanup/reset) bumps the live epoch,
      so a hit needs one int compare plus the context-identity pin instead
      of re-reading each guard flag (shared-object traffic measured at
      2.6x/4.2x pure-door inflation at threads=3/5). The executor is
      deliberately not part of the entry: it is read per hit through the
      captured context's `_no_overrides_executor` slot because phase-11
      hydration hot-swaps that slot in place (cold door -> hot door) on
      first execution. The override arm (2026-09-26) reads the same entry
      for an id-string meld with a non-empty dict payload and calls the
      live `_overrides_executor` slot instead. `existing_object_entry` is
      True when the spell holds a bound object (`user_created_object`); the
      plain arm then returns that object without the door call (2026-09-26),
      since the existing-creation door returns the same slot. The flag keeps
      the check off every other spell's warm path, and it is a bool rather
      than the object so a stale entry never keeps a removed object alive.
      Four readers apply one guard ladder and both arms and must stay
      identical: `ConduitMeld.meld`, `SpellSpaceMeld.meld`,
      `Conduit.meld` (automatic id melds) and `SpellSpace.meld` (id melds,
      2026-09-26). Cardinality is bounded by
      construction because entries are inserted only after a successful
      full-lane meld (no-override or override branch, never for a spell
      holding a mutation override), so the keyspace is the bound-spell
      registry, not caller input. The registry is deleted in `cleanup()`.
    - own the second success-only registry, `_fast_input_doors`
      (2026-09-27): the same entry tuples keyed by what a user passes as
      `spell` - a registered-name string or a class object - so the
      public front doors serve `meld("Name")` and `meld(spell=Cls)`
      in one lookup instead of the door frame plus the name/class -> id
      lookup. The two concrete doors mint it on the same two success
      arms as the id registry (a str `spell` mints the id registry, a
      name or class shape mints this one; never both) and never read
      it: a front-door miss means the entry is absent or stale, so the
      door goes straight to its full lane, which re-mints. Only
      `Conduit.meld` and `SpellSpace.meld` read it, with the id lane's
      ladder and arms. Keys are restricted to `str` names and classes
      (`isinstance(spell, type)`): `SpellInputUtils.normalize_spell_name`
      keys an instance by its class name, so an instance key would be
      unbounded and would keep the instance alive; instances and
      callables keep the door path. Names live apart from the id
      registry so a registered name that equals another spell's id can
      never serve the id lane. A key comes to resolve to a different
      spell only after its holder was parked by notch (epoch bump,
      context cleared) or cleaned by removal (slots deleted, so the
      guard read raises AttributeError and misses); the frame's
      `LookupContainer.claim` refuses a second active spell per
      signature. Deleted in `cleanup()`, cleared by the upgrade route.

    High-level activation flow:
    1. Resolve the target spell from the requested identity inputs.
    2. Normalize per-call override payloads.
    3. Enforce validity/change-control gates, refresh the stale dependencies a
       compile will expand, and rerun lazy phases when needed.
    4. Reuse an existing creation or build through `CreationContext`.
    5. Fire activation and meld-level hooks when the route requires them.
    6. Return the final resolved instance.

    Threading:
        Concurrency-sensitive by nature: this is the hot path, and under
        free-threaded 3.14t the fast-door registry is read by many threads at
        once. The epoch design above is the concurrency answer - a warm hit
        costs one int compare plus an identity pin rather than re-reading each
        guard flag, because shared-object traffic was measured at 2.6x/4.2x
        pure-door inflation at 3 and 5 threads. Lazy revalidation takes the
        per-spell lock before re-running structural phases.

    Registration:
        MELDER KERNEL. Both subclasses (`ConduitMeld`, `SpellSpaceMeld`) are
        melder-internal and constructed only inside `Conduit.__init__`; there is no
        injection seam - no `meld=` kwarg, no factory hook.

    Subsystem Context:
        The abstract core beneath two concrete front doors. `ConduitMeld` is
        the conduit-caller door; `SpellSpaceMeld` is the spellspace door. The
        split exists purely to own DIFFERENT STORAGE - all lookup, validation,
        gating, and compiler logic lives here so the two doors cannot drift
        apart on resolution semantics. `Conduit.meld(...)` delegates here;
        `CreationContext` executes the construction lanes this class dispatches.

    System Context:
        This class is where the seven `Existence` modes stop being an enum and
        become storage routing. `unique_per_conduit` and `many` land in the
        caller's own `ConduitCreations`; `unique`, `unique_per_conduit_cluster`,
        and `unique_per_conduit_lineage` resolve against broader spell-owned or
        cluster-owned stores; `managed_spell_quantity` leases from its owner root's
        pool; `unique_per_spell_space` goes only through the spellspace door. So `ConduitMeld` REFUSES a
        `requires_spellspace_request` spell rather than improvising a scope -
        fabricating request-local scope from the conduit door would silently
        produce an instance with the wrong lifetime, which is far worse than a
        refusal.
        Meld is also the gate, not just the resolver: it enforces structural
        validity, per-conduit resolution validity, and change-control
        dirty-root state BEFORE any instance is handed back, and re-runs the
        lazy phases when a SpellIndex's validity is UNKNOWN or GATED. A change
        of the provider a SpellContract consumer resolves marks the consumer,
        and its next meld rebuilds the plan; a satisfied contract costs no
        per-meld scan (rule 2, 2026-10-16), and an open one is a missing input
        for which the plan asks (0.2.8367, GitHub #532; until then it kept the
        consumer gated). Before a plan compiles, the gate
        refreshes the structure of every stale dependency the plan expands, so
        no plan is compiled over a dependency's stale topology (D2).

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. ## Meld: Spell Activation and Dependency Resolution. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = [
        "_lock",
        "_conduit_id",
        "_resolution_conduit_id",
        "_dynamic_environment",
        "_spellbook",
        "_owned_spells",
        "_contracted_spells",
        "_spells_by_id",
        "_contracted_spells_by_id",
        "_spell_id_pool",
        "_lookup_owned_spells",
        "_lookup_contracted_spells",
        "_input_resolution_cache",
        "_max_resolution_cache_size",
        "_change_control_manager_by_frame",
        "_meld_hooks",
        "_baseline_meld_hooks",
        "_meld_hooks_modified",
        "_spell_compiler_system",
        "_fast_meld_doors",
        "_fast_input_doors",
        # Canonical creation-store surface (both concrete doors inherit these).
        "_conduit_creations",
        "_root_creations",
        "_cluster_creations",
        "_spellspace_creations",
    ]
    # The end of every `spell_broken` summary a check records (Settled Choice 11 of patch
    # incidents_and_change_records_2026_12_15): a fix that does not re-gate the spell needs `validate_resolution()`.
    # `Conduit._record_broken_spells` (producer P7) ends its summaries with the same text.
    BROKEN_SPELL_TAIL: ClassVar[str] = (
        "it stays broken until its cause is fixed and a check passes - after a fix that does not re-gate it (such as "
        "disposing one of two competing providers), run validate_resolution()."
    )
    def __init__(
            self,
            spellbook: Spellbook,
            conduit_id: Optional[str] = None,
            resolution_conduit_id: Optional[str] = None,
            dynamic_environment: bool = False,
            meld_hooks: Optional[Dict[str, list[Callable[..., Any]]]] = None,
            conduit_creations=None,
            root_creations=None,
            cluster_creations=None,
            spellspace_creations=None,
    ) -> None:
        """
        Initialize the shared meld runtime core.

        Purpose:
            Capture the immutable spellbook-facing lookup surfaces and the
            conduit-facing runtime metadata that every concrete meld front door
            needs in order to resolve spells, validate runtime readiness, and
            delegate into creation-context execution.

        Contract:
            - Stores direct references to the spellbook's owned and contracted
              lookup maps rather than copying them.
            - Normalizes `resolution_conduit_id` to `conduit_id` when the
              caller does not provide a different root-resolution identity.
            - Creates one per-meld input-resolution cache used by the concrete
              `meld(...)` front doors.
            - Stores the meld-hooks mapping by reference when supplied so shared
              hook updates stay visible without additional synchronization.
            - Starts on that baseline with no local divergence. Pooled runtimes
              track temporary hook references with one bool, read only at lease
              boundaries; ordinary meld dispatch remains unchanged.
            - Owns the canonical creation-store surface (`_conduit_creations`,
              `_root_creations`, `_cluster_creations` facade,
              `_spellspace_creations`); concrete subclasses pass their values in
              and may repoint/assign them post-construction.

        Args:
            spellbook:
                The registry of all known spell configurations. Meld keeps
                direct references to internal spell, lookup, and spell_id
                maps to perform fast, consistent lookups.
            conduit_id:
                Optional identifier for the owning conduit. When supplied,
                this tracks the owning conduit identity.
            resolution_conduit_id:
                Optional identifier used for per-conduit resolution/change-control
                state lookups. For lesser conduits this should be the root conduit id.
            dynamic_environment:
                True when the owning conduit runs in dynamic mode. This flag is
                propagated into creation-context construction so runtime context
                policy can branch by mode without re-reading conduit state.
            meld_hooks:
                Optional hook map passed by Conduit. When provided, Meld stores
                this map by reference so shared hook mutations are immediately
                visible without re-copying.

        Threading:
            - Creates one internal `RLock` used by cleanup and lazy compiler
              helper creation.
            - Assumes the spellbook maps themselves are already protected by the
              owning runtime's synchronization rules.

        Returns:
            None.
        """
        super().__init__()

        self._lock = RLock()
        self._conduit_id: Optional[str] = conduit_id
        self._resolution_conduit_id: Optional[str] = (
            resolution_conduit_id if resolution_conduit_id is not None else conduit_id
        )
        self._dynamic_environment: bool = bool(dynamic_environment)
        self._spellbook: Spellbook = spellbook
        # Spellbook references (used for resolution)
        self._owned_spells: Dict[SpellIndex, Spell] = spellbook._spells
        self._contracted_spells: Dict[str, Dict[SpellIndex, Spell]] = (
            spellbook._contracted_spells
        )
        self._spells_by_id: Dict[str, Spell] = spellbook._spells_by_id
        self._contracted_spells_by_id: Dict[str, Dict[str, Spell]] = spellbook._contracted_spells_by_id
        self._spell_id_pool: Dict[str, Spell] = spellbook._spell_id_pool

        self._lookup_owned_spells: Dict[tuple, SpellIndex] = spellbook._lookup_spells
        self._lookup_contracted_spells: Dict[str, Dict[tuple, SpellIndex]] = (
            spellbook._lookup_contracted_spells
        )
        # Foundation runtime compiler owner surface for later spell compiler
        # ownership decomposition.
        self._spell_compiler_system: Optional[SpellCompilerSystem] = None

        # Front-door resolution caches.
        self._input_resolution_cache: Dict[tuple[Any, Any, Any, Any], str] = {}
        self._max_resolution_cache_size: int = 2048

        # Change-control state.
        self._change_control_manager_by_frame: Dict[str, ChangeControlManager] = {}

        # Optional hook map pulled from Configuration (via Conduit).
        # This is stored by reference when provided.
        self._baseline_meld_hooks: Dict[str, list[Callable[..., Any]]] = (
            meld_hooks if meld_hooks is not None else {}
        )
        self._meld_hooks: Optional[Dict[str, list[Callable[..., Any]]]] = self._baseline_meld_hooks
        self._meld_hooks_modified: bool = False

        # Fast meld door registry: success-only memoization of warm id-string
        # melds. Entries are (spell, captured_context, captured_epoch,
        # existing_object_entry) tuples built by the concrete doors only after
        # one full normal-lane meld succeeded for that spell id, and validated
        # per hit by a live
        # guard ladder (context identity, validation/resolution flags, hook
        # state). The executor is read per hit through the captured context
        # slot because phase-11 hydration hot-swaps it in place. Plain dict on
        # purpose: per-op dict atomicity covers the access pattern, racing
        # first-builds converge last-write-wins, and cardinality is
        # registry-bounded by the success-only insertion rule.
        self._fast_meld_doors: Dict[
            str,
            Tuple[Spell, CreationContext, int, bool],
        ] = {}
        # Name/class registry (2026-09-27): the same entries keyed by the
        # registered-name string or class object a user passes as `spell`.
        # Minted by the concrete doors on their success arms, read by the
        # public front doors only. Plain dict for the same reasons; keys
        # are restricted to str names and classes (see the class docstring).
        self._fast_input_doors: Dict[
            Union[str, type],
            Tuple[Spell, CreationContext, int, bool],
        ] = {}

        # Canonical creation-store surface. `_conduit_creations` is the owning
        # conduit's store (`unique_per_conduit` / `many`); `_root_creations` is
        # the lineage-root store (defaults to the conduit store for a root
        # conduit, repointed for lessers); `_cluster_creations` holds the
        # ClusterCreations facade (resolved at the front door via
        # `resolved_store()`, assigned post-construction by the owning conduit);
        # `_spellspace_creations` is the active spellspace scope store and is
        # None on the conduit path.
        self._conduit_creations = conduit_creations
        self._root_creations = (
            root_creations if root_creations is not None else conduit_creations
        )
        self._cluster_creations = cluster_creations
        self._spellspace_creations = spellspace_creations

    def cleanup(self) -> None:
        """
        Permanently retire the shared meld runtime core.

        Contract:
            - Idempotent: repeated calls are safe.
            - Thread-safe: guarded by the internal lock.
            - Clears spellbook map references, front-door caches (including the
              fast meld door registry), change-control manager cache, and
              optional compiler-system helper.
            - Drops the meld's references to the creation stores it holds; the
              registries themselves are owned by the conduit / spellspace surface
              and are not cleaned here.
            - After cleanup, this meld instance no longer exposes any live
              runtime lookup surface and must not be reused.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return

            self._cleaned = True

            # Clear spellbook references
            del self._owned_spells
            del self._contracted_spells
            del self._spells_by_id
            del self._contracted_spells_by_id
            del self._spell_id_pool
            del self._lookup_owned_spells
            del self._lookup_contracted_spells
            del self._spellbook
            del self._conduit_id
            del self._resolution_conduit_id
            del self._dynamic_environment
            del self._meld_hooks
            del self._baseline_meld_hooks
            del self._meld_hooks_modified
            del self._input_resolution_cache
            del self._max_resolution_cache_size
            del self._change_control_manager_by_frame
            # Fast-door entries hold spell/context/executor/creations refs;
            # dropping the dict here is the owner-driven release point.
            del self._fast_meld_doors
            del self._fast_input_doors
            if self._spell_compiler_system is not None:
                self._spell_compiler_system.cleanup()
            del self._spell_compiler_system
            # Drop the canonical creation-store references (the registries
            # themselves are owned by the conduit / spellspace, not the meld).
            del self._conduit_creations
            del self._root_creations
            del self._cluster_creations
            del self._spellspace_creations

    @abstractmethod
    def meld(
            self,
            spell: Optional[Union[str, object]] = None,
            *,
            spell_name: Optional[str] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
            spell_override: Optional[Union[dict, list, tuple]] = None,
    ) -> Optional[Any]:
        """
        Entry point for resolving and activating a spell (component) within this Conduit.

        This method orchestrates the full lifecycle: resolution, reuse, instantiation,
        hook execution, and registration.

        Call shape:
            `spell` is the only positional parameter, so the dominant warm
            pattern is the cheapest possible call: `meld(spell_id)` passes
            one positional argument with no keyword marshaling and routes
            straight into the id-string fast lane. All other entry modes
            (`spell_name`, `spellframe`, `binding_name`, `spell_override`)
            are keyword-only.

        Args:
            spell (str | object | None):
                The primary spell identifier (first positional parameter).
                - If a **string**, treated as the unique `spell_id` (the SHA256 of
                  the registered object's code that `bind` returned).
                - If an **object** (e.g., a class or function), used together with
                  `spellframe` and `binding_name` to form the DI identity key via the
                  `SpellInputUtils` normalization helpers.
            spell_name (str):
                spell_name of the spell to meld (keyword-only).

                When provided without an explicit spell or spellframe, this is
                treated as the **logical name key** used by the resolution pipeline.
                In other words, meld(spell_name=\"MyService\") becomes equivalent
                to a name-based lookup driven by the Spellbook / SpellIndex mappings.
            spellframe (str | object | None):
                Optional Spellframe / Protocol / class used as the primary DI identity.
                Often redundant if `spell` is the class/protocol itself. Spellframes
                act as grouping keys (interfaces, protocol frames, string categories)
                under which multiple spells may be bound.
            binding_name (str | None):
                Optional binding name, used alongside `spell` or `spellframe` to create
                a unique lookup key within a given frame. If omitted, the default
                binding (e.g. `"__default__"`) is used internally.
            spell_override (dict | list | tuple | None):
                Optional override payload attached to the meld call. This payload
                represents **per-call overrides** (constructor arguments, factory
                inputs, etc.) and is normalized into a dictionary by
                :meth:`_normalize_spell_override`.
                The payload is rejected when the resolved spell disables
                override-capable runtime posture.

        Returns:
            Optional[Any]:
                The resolved component instance (either reused or newly created)
                after all pre-/activation-/post-hooks have executed.

        Raises:
            ValueError:
                If none of `spell_name`, `spell`, or `spellframe` are provided.
            KeyError:
                If the spell cannot be resolved by the provided inputs.
            NotImplementedError:
                If the spell type (e.g., class-based DI) or existence mode is not
                yet supported for construction/registration.
            HookExecutionError:
                If a pre-cast, activation, or post-cast hook fails.
            RuntimeError:
                For unexpected internal state issues (e.g., missing object after
                ID resolution, unsupported Creations manager, attempting to
                meld a broken spell, or passing `spell_override` to a spell
                that has overrides disabled).
        """
        raise NotImplementedError("Concrete Meld subclasses must implement meld().")

    # Note: a dedicated `meld_id(spell_id, /)` fast entry briefly existed on
    # this surface. It was removed in favor of the single `meld(...)` API:
    # `spell` now rides the positional seat, so `meld(spell_id)` is the
    # supported minimal-arity warm call shape and no second public resolution
    # method is required.

    @abstractmethod
    def meld_existing_spell(
            self,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[Union[str, object]] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
    ) -> Any:
        """
        Return an already-live object for one resolved spell or fail.

        Purpose:
            Provide a cold-path reuse-only runtime operation that resolves
            spell identity the same way `meld(...)` does but never creates.

        Contract:
            - Reuses the same spell identity inputs accepted by `meld(...)`.
            - Never enters any creation path.
            - Returns one already-live object or raises.
            - Supports only lifecycles that can resolve to one deterministic
              existing object.
            - Concrete subclasses decide which live storage surface counts as
              "existing" for the caller: conduit-owned, spellspace-owned, or
              owner-conduit/shared storage.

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
            Any: Existing live runtime object for the resolved spell.

        Raises:
            ValueError:
                If the spell is not currently live.
            RuntimeError:
                If the spell lifecycle does not support unambiguous
                existing-object retrieval.
        """
        raise NotImplementedError(
            "Concrete Meld subclasses must implement meld_existing_spell()."
        )

    @abstractmethod
    def purge(
            self,
            spell: Optional[Union[str, object]] = None,
            *,
            spell_name: Optional[str] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
            purge_all: bool = True,
    ) -> int:
        """
        Define the retirement contract implemented by each concrete Meld door.

        Purpose:
            Keep conduit and SpellSpace purge orchestration on the concrete
            door that owns the corresponding scope rules.

        Contract:
            - Concrete doors use `_resolve_purge_spell` for shared discovery.
            - Each door authorizes and selects its existing creation store.
            - Creations owns the removal locks and recorded disposal work, and
              retires every binding's slot of the spell id in that store, each
              with its own record (STORY-2026-10-25-creations_store_slots_by_binding).
            - Discovery never creates an instance or compiles a dependency graph.

        Args:
            spell: Canonical id string, class/function reference or application instance.
            spell_name: Logical name forwarded by the public facade.
            spellframe: Optional frame/type used for binding lookup.
            binding_name: Optional binding name within that frame.
            purge_all: True retires the target's retained entries. False retires
                only the supplied instance from the authorized store.

        Returns:
            int: Number of retired creations, or zero when the selected store
            contains none for the resolved target.

        Raises:
            NotImplementedError: If a subclass calls this abstract body rather
                than implementing its own scope-specific purge operation.
        """
        raise NotImplementedError(
            "Concrete Meld subclasses must implement purge()."
        )

    def _resolve_purge_spell(
            self,
            *,
            spell: Optional[Union[str, object]],
            spell_name: Optional[str],
            spellframe: Optional[Union[str, object]],
            binding_name: Optional[str],
            purge_all: bool,
    ) -> Spell:
        """
        Discover a purge target through the existing meld lookup machinery.

        Purpose:
            Share selector validation and discovery without moving either
            concrete door's scope policy into this base class.

        Contract:
            - A spell_id (a str `spell`) resolves to the exact version this door's
              Book can see - its own or a borrowed copy, active or parked - through
              `_resolve_probe_target` (STORY-2026-10-25-probe_and_purge_reach_every_version);
              every other selector uses `_resolve_spell` unchanged, which names the
              version an index has active, as meld does.
            - Returns the already-registered internal definition, never an
              application instance and never a newly constructed definition.
            - Inspects an application instance to obtain its class reference,
              then submits that reference to the existing spell lookup.
            - Explicit selectors remain available; no stored-object search or
              automatic binding/frame recovery is performed during discovery.
            - False requires an instance so retirement never guesses one.
            - Does not select a store, authorize a scope, compile, or dispose.

        Args:
            spell: Canonical id string, class/function reference or application instance.
            spell_name: Optional logical name from the public facade.
            spellframe: Optional frame/type used by ordinary meld discovery.
            binding_name: Optional named binding within that frame.
            purge_all: True selects the whole binding; False requires an instance.

        Returns:
            Spell: Existing definition visible to this Meld door.

        Raises:
            RuntimeError: If this Meld has been cleaned.
            TypeError: If purge_all is not a bool.
            ValueError: If no usable selector is supplied, or False has no instance.
            KeyError: If no version this door's Book can see carries the spell_id,
                or ordinary meld discovery cannot find the binding.

        Threading / Lifecycle:
            Uses the same lookup maps as meld; a spell_id the active maps miss is
            read once more under the Book lock (`_resolve_visible_version_by_id`),
            which is released before the door takes any store, slot or spell lock.
            Structural changes keep their existing coordination contract; this
            helper owns no new state or lock.
        """
        self.check_cleaned()
        if not isinstance(purge_all, bool):
            raise TypeError("purge_all must be a bool.")
        if spell is not None and not (
            isinstance(spell, str) or inspect.isclass(spell) or inspect.isroutine(spell)
        ):
            # Discovery uses the class; the concrete door retains the original
            # reference separately for Creations when single removal is requested.
            spell = type(spell)
        elif not purge_all:
            raise ValueError(
                "purge_all=False requires an object instance. Pass that instance "
                "as spell, or use purge_all=True with a binding selector."
            )
        return self._resolve_probe_target(
            spell=spell,
            spell_name=spell_name,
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
        Report whether a resolved spell already has a live creation.

        Purpose:
            Provide one no-create probe that mirrors the identity-resolution
            behavior of `meld(...)` while stopping before any creation path is
            entered.

        Contract:
            - Uses the same root identity inputs as `meld(...)`.
            - A spell_id given as `spell` names one version: the exact version
              this door's Book can see, its own or a borrowed copy, active or
              parked (`_resolve_probe_target`), so a version a notch parked is
              answered for; every other selector resolves as `meld(...)` does, to
              the version an index has active.
            - Inspects current live runtime storage only.
            - Counts every binding's objects of the spell id in the relevant
              runtime scope: a class bound again under another existence or
              other disposal names keeps its spell id, and a removed binding's
              objects still alive there make the spell live
              (STORY-2026-10-25-creations_store_slots_by_binding).
            - Never creates, registers, or mutates runtime objects.
            - Returns `False` when the spell resolves correctly but has no live
              creation in the relevant runtime scope.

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
            ValueError:
                If none of `spell_name`, `spell`, or `spellframe` are
                provided.
            KeyError:
                If the spell cannot be resolved by the provided inputs.
            RuntimeError:
                If the probe encounters an unsupported or inconsistent runtime
                storage state.
        """
        status = self.describe_live_creation_status(
            spell_name=spell_name,
            spell=spell,
            spellframe=spellframe,
            binding_name=binding_name,
        )
        return bool(status["is_live"])

    @abstractmethod
    def describe_live_creation_status(
            self,
            spell_name: Optional[str] = None,
            *,
            spell: Optional[Union[str, object]] = None,
            spellframe: Optional[Union[str, object]] = None,
            binding_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        Return structured live-creation status for one resolved spell.

        Purpose:
            Provide a richer no-create status payload over the same lookup path
            used by `has_live_creation(...)` and `meld(...)`.

        Contract:
            - Uses the same root identity inputs as `meld(...)`.
            - A spell_id given as `spell` names one version: the exact version
              this door's Book can see, its own or a borrowed copy, active or
              parked (`_resolve_probe_target`), so a version a notch parked is
              answered for; every other selector resolves as `meld(...)` does, to
              the version an index has active.
            - Inspects current live runtime storage only. `creation_count`
              counts every binding's objects of the spell id in the selected
              store (`Creations.count_spell_creations`), and `is_live` is a
              count above 0.
            - Never creates, registers, or mutates runtime objects.
            - Reports enough caller-context metadata that higher-level tooling
              can tell whether the answer came from conduit-local, spellspace-
              local, existing-creation, or shared owner-created state.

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
            Dict[str, object]: Structured live-creation status payload.

        Raises:
            ValueError:
                If none of `spell_name`, `spell`, or `spellframe` are
                provided.
            KeyError:
                If the spell cannot be resolved by the provided inputs.
            RuntimeError:
                If the probe encounters an unsupported or inconsistent runtime
                storage state.
        """
        raise NotImplementedError(
            "Concrete Meld subclasses must implement describe_live_creation_status()."
        )

    @staticmethod
    def _describe_managed_pool_status(spell: Spell, query_conduit_id: str) -> Dict[str, object]:
        """
        Return the live-creation status of a managed spell from its owner store's pool.

        Purpose:
            One answer for both doors (2026-10-15): a managed object is leased
            from a pool in its owner root's store and is never conduit- or
            space-local, so `ConduitMeld` and `SpellSpaceMeld` report the same
            pool.

        Contract:
            - Reads `spell._owner_creations.get_managed_quantity(spell_id)`; a
              version with no owner store (not stamped yet) or no pool reports 0.
            - `is_live` when the pool's count is above 0; `creation_count` is the
              count (objects built and alive, idle plus out), read without a lock.
            - Never creates, leases or mutates anything.

        Args:
            spell: The resolved managed spell.
            query_conduit_id: The conduit the probe was asked through.

        Returns:
            Dict[str, object]: The status payload, storage scope `"managed_pool"`.
        """
        store = spell._owner_creations
        pool = store.get_managed_quantity(spell.spell_id) if store is not None else None
        count = pool.count if pool is not None else 0
        return {
            "is_live": count > 0,
            "spell_id": spell.spell_id,
            "spell_name": spell.spell_name,
            "existence": spell.existence.name,
            "query_conduit_id": query_conduit_id,
            "storage_scope_kind": "managed_pool",
            "storage_owner_conduit_id": spell._owner_conduit_id,
            "active_spellspace_id": None,
            "creation_count": count,
        }

    @staticmethod
    def _raise_non_resolvable_registration(spell: Spell) -> NoReturn:
        """
        Refuse direct resolution of one explicitly non-resolvable registration.

        Contract:
            - Called only on the failure branch of concrete execution doors.
            - Preserves the selected version's identity without searching for another provider.
            - Performs no validation, hook dispatch, construction or creation-store access.
            - Observational lookup and status probes do not call this helper.

        Args:
            spell: Selected registration whose immutable resolution capability is False.

        Raises:
            MeldExecutionError: Always, with target identity and supported resolution guidance.
        """
        raise MeldExecutionError(
            spell_id=spell.spell_id,
            spell_name=spell.spell_name,
            message=(
                "The selected registration is non-resolvable (resolvable=False) and cannot "
                "be melded or returned by reuse-only resolution. It remains available for "
                "discovery. Supply the application value through the consuming spell's "
                "override, or select a resolvable registration."
            ),
        )

    def _remember_resolution(self, cache_key: tuple[Any, Any, Any, Any], spell_id: str) -> None:
        """
        Internal

        Keep which spell an input led to, and stay within the cache's limit.

        Purpose:
            One place for the four doors that look inputs up. Until 0.2.8356 each of them made room by itself, without a
            lock: with several threads, looking for the oldest entry failed while another thread wrote ("dictionary
            changed size during iteration"), and the cache grew past its limit (GitHub #477).

        Contract:
            - Makes room by dropping the entries that were stored longest ago, then stores this one.
            - Called only for an input that was not in the cache. A lookup that finds its entry takes no lock.

        Args:
            cache_key: The input: spell name, spell, spellframe and binding name.
            spell_id: The spell that it led to.

        Returns:
            None.

        Threading:
            Under this Meld's lock, which is held for the few dictionary steps only.
        """
        with self._lock:
            while len(self._input_resolution_cache) >= self._max_resolution_cache_size:
                self._input_resolution_cache.pop(next(iter(self._input_resolution_cache)), None)
            self._input_resolution_cache[cache_key] = spell_id

    @staticmethod
    def _rebuild_window(spell: Spell) -> AbstractContextManager[object]:
        """
        Return the rebuild window a producer enters before taking `spell._lock`.

        Contract:
            - Dynamic ownership (`spell._creation_gate` set): a
              CreationContextRebuild over this one spell. It freezes the
              spell-index gate, drains admitted melds, and on exit publishes
              the rebuilt context (when the plan is present) before reopening.
            - Automatic ownership: a no-op context; automatic melds take no
              index ticket and are unchanged.
            - Phase 5 local resolution republishes only to its target
              (2026-09-19), so the target is the whole affected set.

        Args:
            spell: Spell whose phases are about to be rerun.

        Returns:
            AbstractContextManager[object]:
                The window to enter, outermost, before `spell._lock`.
        """
        if spell._creation_gate is None:
            return nullcontext()
        return CreationContextRebuild((spell,))

    def _execute_admitted(
            self,
            spell: Spell,
            creation_gate: CreationGate,
            override_map: Optional[Dict[str, Any]],
            with_created: bool,
    ) -> Any:
        """
        Run one dynamic meld's context read and execution under one index ticket.

        Purpose:
            Dynamic spells share one CreationContext across conduits, and a
            conduit-local rebuild replaces it. Holding the spell-index ticket
            from before the context read until the executor returns means a
            rebuild window either waits for this meld to finish or has finished
            before it reads, so the meld never uses a cleaned context or builds
            from a missing plan (2026-09-26).

        Contract:
            - Admits exactly one ticket and unregisters it exactly once, on
              success or failure. The context's own `execute*` wrappers (which
              admit again) are not used; their executor slots are called here.
            - After admission, a spell that became `resolution_required` while
              this meld was parked releases the ticket, runs the existing
              deferred path, and admits again (input-generation recheck).
            - `with_created` selects the hooks-lane result `(instance, created)`;
              otherwise the instance alone is returned.

        Args:
            spell: Target spell, already validated for this conduit.
            creation_gate: The spell's `_creation_gate`.
            override_map: Normalized overrides, or None.
            with_created: True for the hooks lane.

        Returns:
            Any:
                `(instance, created)` when `with_created`, else the instance.

        Raises:
            RuntimeError:
                When the gate is terminally closed, or when no context can be
                built or published.
            Exception:
                Executor and deferred-resolution failures propagate unchanged.
        """
        creation_gate.admit_ticket()
        while spell.resolution_required:
            creation_gate.unregister_ticket()
            self._ensure_runtime_resolution_ready(spell)
            creation_gate.admit_ticket()
        # The note that `CreationGate.calling_thread_is_inside` looks for: this thread holds a ticket now.
        # Behind the loop, because the ticket is given back while it runs.
        entered_gate = creation_gate
        try:
            # Warm read inlined (one lock-free state read and one slot read,
            # as the doors do); the cold path elects a builder via the spell.
            if spell._creation_context_switch.fast_state >= 2:
                creation_context = spell._creation_context
            else:
                creation_context = spell._get_or_build_creation_context()
            if with_created:
                if override_map is None:
                    return creation_context._no_overrides_executor(self)
                return creation_context._overrides_executor(self, override_map)
            if override_map is None:
                return creation_context._no_overrides_instance_executor(self)
            return creation_context._overrides_executor(self, override_map)[0]
        finally:
            creation_gate.unregister_ticket()

    def _ensure_lineage_resolvable(self, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """
        Ensure the spell is structurally valid enough to continue toward
        resolution.

        This is the main pre-resolution validity gate. It combines four
        responsibilities:

        - when the spell will compile at this meld (`_may_compile`), first
          refresh the structure of every stale dependency its plan expands
          (`_refresh_stale_dependencies`, D2 of 2026-10-16); a valid spell with
          a valid verdict reads no topology
        - rerun structural phases when its SpellIndex is unknown or gated, with
          the spell's own Book (`spell._spellbook`), as every other step here: a
          borrowed spell is checked against its lender's Book, whoever melds it
          first (GitHub #580; the melding conduit's Book lacked what only the
          lender borrowed, and the shared spell was rebuilt without it). A
          SpellContract consumer is `gated` once its provider has changed. One
          whose provider is gone passes as well: an open contract is a missing
          input, and the plan raises `UnresolvedInputError` when a meld needs it
          and nobody supplies it (0.2.8367, GitHub #532; until then the consumer
          stayed `gated`, and this gate refused it, also with an override)
        - gate the prior conduit-local resolution verdict after a structural
          rerun so changed dependency selection cannot retain an old executor
        - hand off to per-conduit resolution gating when structural validity is
          no longer the blocking issue; a `resolution_required` spell is left to
          the deferred lane, which every door runs right after this gate

        A satisfied SpellContract is not rechecked on every meld (rule 2,
        2026-10-16): the per-meld contract scan and its forced 5-11 rebuild are
        retired. The borrower Book's contracted-map mutators and the registry's
        downstream walk mark a consumer `gated` when the provider it resolves
        changes, and that state brings the consumer here.

        A spell another thread is late-binding is refused here before anything
        else, and so is a meld whose compile would reach one (#330,
        2026-11-23): the catch-up walk refuses a marked dependency it visits,
        and once the structural branch has run, a compile that follows walks
        the spell's planned dependencies first (`_refuse_planned_late_binds`).
        The late bind's own thread passes, so its window can meld what it binds.

        The gate's failures are incident producers in a dynamic frame (patch
        incidents_and_change_records_2026_12_15, 0.2.8335): the spell's own
        structural rerun pinning it invalid (P3), a stale dependency's refresh
        pinning that dependency (P4), and the full check failing at resolution
        (P5) open or refresh the lineage's `spell_broken` incident through
        `_report_broken_spell`, and the error raised gains a first line naming
        it. The gate decides exactly what it decided before; it never reads an
        incident, and a check that passes records nothing (the RiskManager's
        settled announcement resolves the incident).

        Threading:
            The catch-up runs first and holds no lock while it walks; it takes
            one stale dependency's rebuild window, then that dependency's lock,
            only while refreshing it. Structural reruns are serialized under
            `spell._lock` so concurrent meld calls do not race duplicate
            validation work. Under dynamic ownership the rerun first enters the
            spell's rebuild window (see `_rebuild_window`): the index gate is
            frozen and drained before the spell lock is taken, because Phase 3
            resets the shared context.

        Args:
            spell: The spell being melded.
            override_map: The meld's overrides by parameter name, or None. A borrowed class builds with parts its
                borrower holds, or with what is passed by name (GitHub #602, `_allowed_without_parts`).

        Raises:
            SpellbookValidationError: If structural or conduit-local validity
                cannot be promoted into a runnable state, or if a stale
                dependency comes out of its refresh broken or still not valid
                (the error then lists that dependency). In a dynamic frame, when
                the rerun pins the spell (or the refresh pins the dependency)
                invalid, or the full check fails at resolution, its first line
                names the incident recorded for it (`_report_broken_spell`); the
                report follows unchanged.
            MeldExecutionError: If change-control reports the root as dirty for
                the active resolution conduit, or the spell - or a dependency its
                compile would resolve - is being late-bound by another thread.
        """
        self._refuse_open_late_bind(spell)
        may_compile = self._may_compile(spell)
        if may_compile:
            self._refresh_stale_dependencies(spell)

        # Structural gating
        if self._gated_validation_required(spell):
            with self._rebuild_window(spell), spell._lock:
                if self._gated_validation_required(spell):
                    # Registered inside the window and the lock, so a cleanup never waits for a check that is still
                    # waiting itself (0.2.8351, GitHub #391).
                    with self._spellbook._aetheric_frame._running_checks.registered():
                        self._get_spell_compiler_system().run_structural_phases(
                            spell._spellbook,
                            spell,
                        )
                    # If structural validation produced errors, hard-pin to invalid and bail.
                    if spell.is_broken:
                        state = spell.system_state
                        if state is not None:
                            state.set_validity(SpellValidity.invalid)
                            # P3 (0.2.8335): the pinned failure is recorded - in a dynamic frame - as the lineage's
                            # `spell_broken` incident, and the error's first line names it.
                            raise self._report_broken_spell(
                                spell, consumer=None, failure_code=None, resolution_conduit_id=None, error=None,
                            )
                        raise SpellbookValidationError([spell])

                    refreshed_state = spell.system_state
                    if refreshed_state is None or refreshed_state.validity is not SpellValidity.valid:
                        raise SpellbookValidationError([spell])
                    self._force_resolution_revalidation(
                        spell, change_reason=SpellStateChangeReason.structure_changed,
                    )

        # A compile follows: its plan expands the topology the structural branch may just have rewritten, so a
        # dependency another thread is late-binding is refused before Phases 5-11 build over it (#330).
        if may_compile:
            self._refuse_planned_late_binds(spell)

        # Resolution gating (per-conduit)
        if not spell.resolution_required:
            self._ensure_resolution_resolvable(spell, override_map)
        elif spell._spellbook is not self._spellbook:
            # The deferred lane builds after this gate, so a borrowed class's parts are decided here (#602).
            self._allowed_without_parts(spell, override_map)

    @abstractmethod
    def _describe_spell_live_creation_status(self, spell: Spell) -> Dict[str, object]:
        """
        Return caller-specific live-creation status for one resolved spell.

        Contract:
            - Concrete subclasses must interpret the resolved spell against the
              caller-owned storage surfaces they front.
            - The returned payload should stay aligned with
              `describe_live_creation_status(...)` so `has_live_creation(...)`
              can trust the `is_live` field without knowing caller scope rules.
        """
        raise NotImplementedError(
            "Concrete Meld subclasses must implement _describe_spell_live_creation_status()."
        )

    def _ensure_runtime_resolution_ready(self, spell: Spell) -> None:
        """
        Ensure deferred runtime resolution is complete before context build.

        Contract:
            - Fast-path no-op when `resolution_required` is False.
            - When required, first refreshes the structure of the stale
              dependencies its pass will expand (`_refresh_stale_dependencies`),
              before its own window and lock; the gate leaves that catch-up to
              this lane for a flagged spell (2026-10-16).
            - Then runs exactly one target-local pass under the
              spell's rebuild window and lock: the deferred plan pass
              (`8-11`) for an existing creation or a spell that is its
              current Phase 5 root; otherwise the full target pass
              (`5-11`), which must leave the spell resolution-valid for the
              conduit (0.2.8215). A dependency first compiled only inside a
              consumer's plan has no Phase 5 root blueprint, and the 8-11
              pass skips such a spell.
            - On success: sets `resolution_complete=True` and
              `resolution_required=False`.
            - On failure: preserves `resolution_required=True` and
              `resolution_complete=False`, bumps `_door_epoch`, then
              re-raises.
            - Hard-fails when deferred resolution is required but no active
              resolution conduit id exists.

        Args:
            spell: Spell about to resolve through meld.

        Raises:
            RuntimeError: If no resolution conduit id is available.
            SpellbookValidationError: If a full target pass leaves the spell
                unresolved for the conduit, or a stale dependency comes out of
                its refresh broken or not valid (the error lists it). In a
                dynamic frame the own full pass failing - raising, or leaving
                the verdict not valid - is a P5 site (U25 of patch
                incidents_and_change_records_2026_12_15): its first line names
                the incident `_report_broken_spell` recorded.
            MeldExecutionError: If the spell, or a dependency its catch-up walk
                visits, is being late-bound by another thread (#330).
            Exception: Re-raises deferred resolution failures.
        """
        self._refuse_open_late_bind(spell)
        if spell.resolution_required:
            # The catch-up (D2) runs before this spell's window and lock; it takes
            # each stale dependency's own window and lock, one at a time.
            self._refresh_stale_dependencies(spell)
        failure: Optional[Tuple[SpellbookValidationError, Optional[List[SystemDiagnostic]]]] = None
        unresolved = False
        # Rebuild window first (dynamic only), then the spell lock: see
        # `_rebuild_window`. Phase 11 resets the shared context.
        with self._rebuild_window(spell), spell._lock:
            if not spell.resolution_required:
                return
            if spell.resolution_complete:
                spell.resolution_required = False
                return

            conduit_id = self._resolution_conduit_id
            if not conduit_id:
                raise RuntimeError(
                    "Deferred runtime resolution requires a resolution conduit id."
                )

            spellbook = spell._spellbook
            if spellbook is None:
                raise RuntimeError("Spell has no owning Spellbook surface.")
            try:
                if self._requires_own_target_pass(spell):
                    # No Phase 5 root blueprint: the 8-11 pass would skip this
                    # spell, so its own full target pass (5-11) builds its plan.
                    # Its failure, in either shape, is a P5 site (U25, 0.2.8335).
                    failure = self._run_target_pass(spellbook, conduit_id, spell)
                    unresolved = failure is None and self._is_left_unresolved(spell, conduit_id)
                else:
                    spellbook._run_deferred_resolution_phases_for_target_spell(
                        conduit_id,
                        spell,
                    )
            except Exception:
                self._mark_resolution_regressed(spell)
                raise

            if failure is None and not unresolved:
                spell.resolution_complete = True
                spell.resolution_required = False
                return
            self._mark_resolution_regressed(spell)
        # Reported with the class let go (#529).
        self._raise_reported_failure(spell, conduit_id, failure)

    @staticmethod
    def _mark_resolution_regressed(spell: Spell) -> None:
        """
        Put a spell back to owing its deferred resolution after that resolution failed.

        Args:
            spell: The spell, under its rebuild window and lock.

        Returns:
            None.
        """
        spell.resolution_complete = False
        spell.resolution_required = True
        # Invalidate fast-meld-door entries: resolution regressed.
        spell._door_epoch += 1

    def _requires_own_target_pass(self, spell: Spell) -> bool:
        """
        Decide whether a flagged spell needs its full target pass rather than
        the deferred 8-11 pass.

        Contract:
            - True for a constructed spell that is not its current Phase 5
              root. The 8-11 pass skips a spell without a Phase 5 root
              blueprint (`SpellbookCreationSystem._is_spell_plan_phase_eligible`),
              so only the full pass (5-11) builds its plan. That is the state
              of a dependency a consumer's target-local pass compiled only
              inside the consumer's plan and flagged
              (`SpellbookCreationSystem.flag_dependencies_without_own_plan`).
            - False for an existing creation (it never plans) and for a spell
              that is its current Phase 5 root (the 8-11 pass rebuilds its
              plan, as before 0.2.8215).
            - Reads compiler state only; mutates nothing.

        Args:
            spell: The flagged spell, under its rebuild window and lock.

        Returns:
            bool: True when the full target pass must run.
        """
        if spell.is_existing_creation:
            return False
        return not self._get_spell_compiler_system().is_current_spell_phase5_root(spell)

    def _check_for_validation(self, spell: Spell, book: Spellbook, *, refresh_structural: bool) -> None:
        """
        Internal

        Judge one class for `Conduit.validate_resolution`: held as a meld holds it, and resolved in `book`.

        Purpose:
            The check of a Book takes one class at a time through the meld's own gates (GitHub #531): the
            dependencies it plans on are refreshed, its structure reruns when stale (or when asked), and its full target
            pass runs in the conduit's Book, so that what a borrower lacks is found, as the check of the whole Book
            found it. Incidents are the check's to record, so nothing is reported here.

        Contract:
            - Under the spell's rebuild window, then `spell._lock`; a class that was cleaned, or has left `book`
              meanwhile (a link cut, a lender ending, a contract removed), is left alone. When classes leave `book`
              while this one is judged, its verdict is forgotten and no failure is raised: it stays owed.
            - With `refresh_structural`, a class of `book` runs its structural phases again; any class that a change
              made stale runs them in its own Book.
            - The conduit's verdicts of the class are forgotten before the pass, so the pass publishes each anew.

        Args:
            spell: The class.
            book: The conduit's Spellbook, which the class is resolved in.
            refresh_structural: Whether a class of `book` reruns its structural phases even when not stale.

        Raises:
            SpellbookValidationError: When the class fails its structural phases or its resolution.
            MeldExecutionError: With `late_bind_open` True when the class reaches another thread's open late bind.
            RuntimeError: When the meld has no resolution conduit id or the class no owning Book.

        Threading:
            Holds the class's window and lock, so a meld of it waits while melds of other classes go on.
        """
        conduit_id = self._resolution_conduit_id
        if not conduit_id:
            raise RuntimeError("A check requires a resolution conduit id.")
        if spell._spellbook is None:
            raise RuntimeError("Spell has no owning Spellbook surface.")
        self._refuse_open_late_bind(spell)
        # Only a cleanup or a lender's end, which take no transaction, can take classes off the Book during a check.
        visible = len(book._spell_id_pool)
        try:
            self._judge_for_validation(spell, book, conduit_id, refresh_structural=refresh_structural)
        except (PhaseExecutionError, SpellbookValidationError):
            if len(book._spell_id_pool) == visible:
                raise
        if len(book._spell_id_pool) != visible:
            # What this class was judged on may be gone, so it stays owed; the departure marked what it breaks.
            resolution_state = spell._spell_system_states.get_conduit_resolution_state(conduit_id)
            if resolution_state is not None:
                resolution_state.forget_spell(spell.spell_id)

    def _judge_for_validation(self, spell: Spell, book: Spellbook, conduit_id: str, *,
                              refresh_structural: bool) -> None:
        """
        Internal

        Refresh what a class plans on, then judge the class in its window: structure when stale, then its full pass.

        Args:
            spell: The class.
            book: The conduit's Spellbook, which the class is resolved in.
            conduit_id: The conduit whose verdicts are written.
            refresh_structural: Whether a class of `book` reruns its structural phases even when not stale.

        Raises:
            SpellbookValidationError: When the class fails its structural phases or its resolution.
            MeldExecutionError: With `late_bind_open` True when the class reaches another thread's open late bind.

        Threading:
            Holds the class's rebuild window and lock while it judges it.
        """
        self._refresh_stale_dependencies(spell)
        spell_system_states = spell._spell_system_states
        with self._rebuild_window(spell), spell._lock:
            if spell.cleaned or book._spell_id_pool.get(spell.spell_id) is not spell:
                return
            owner_book = spell._spellbook
            if refresh_structural and owner_book is book:
                spell_system_states.mark_structural_change(spell.spell_index)
            if self._is_stale(spell):
                self._check_structure(spell, owner_book)
            self._refuse_planned_late_binds(spell)
            resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
            if resolution_state is not None:
                resolution_state.forget_spell(spell.spell_id)
            if owner_book is not book:
                self._refuse_borrowed_without_parts(spell, book, conduit_id)
            book._run_resolution_phases_for_target_spell(conduit_id, spell)
            if book._spell_id_pool.get(spell.spell_id) is not spell:
                return
            self._refuse_reached_without_parts(conduit_id, spell)
            resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
            if self._get_resolution_validity(spell, resolution_state) is not SpellValidity.valid:
                raise SpellbookValidationError(
                    [spell], system_diagnostics=self._recorded_diagnostics(spell, conduit_id))

    def _refuse_borrowed_without_parts(self, spell: Spell, book: Spellbook, conduit_id: str) -> None:
        """
        Refuse a borrowed class in a check when the borrowing Book lacks a part it is built with (GitHub #602).

        Contract:
            - Runs no phase: a pass in the borrower's Book that fails clears the class's plan, which its owner and every
              other borrower build from.
            - Records the invalid verdict and the reasons for this conduit alone.

        Args:
            spell: The borrowed class.
            book: The borrowing Book.
            conduit_id: The conduit whose verdicts are written.

        Raises:
            SpellbookValidationError: When a part is missing, naming each.

        Threading:
            The caller holds the class's window and lock.
        """
        unheld = self._unheld_parts(spell, book)
        if not unheld:
            return
        findings = self._missing_part_findings(spell, unheld)
        self._refuse_borrowed_verdict(conduit_id, spell)
        spell._spell_system_states.record_conduit_diagnostics(conduit_id, findings)
        raise SpellbookValidationError([spell], system_diagnostics=findings)

    def _check_structure(self, spell: Spell, owner_book: Spellbook) -> None:
        """
        Internal

        Run a class's structural phases in its own Book, and raise when the class fails them.

        Args:
            spell: The class; its caller holds its window and lock.
            owner_book: The class's Spellbook.

        Raises:
            SpellbookValidationError: When the class is broken, or its structure isn't valid afterwards.
        """
        self._get_spell_compiler_system().run_structural_phases(owner_book, spell)
        state = spell.system_state
        if spell.is_broken:
            if state is not None:
                state.set_validity(SpellValidity.invalid)
            raise SpellbookValidationError([spell])
        if state is None or state.validity is not SpellValidity.valid:
            raise SpellbookValidationError([spell])

    def _is_left_unresolved(self, spell: Spell, conduit_id: str) -> bool:
        """
        Report whether a spell's own full target pass left it not resolution-valid for the conduit.

        Contract:
            - Reads the effective conduit-local verdict
              (`_get_resolution_validity`) after the pass; valid is False.
            - Anything else is True. A visibility failure records invalid
              verdicts and returns without raising; marking that spell complete
              would only move the failure into the CreationContext build. It is
              P5's second shape (0.2.8335), which `_raise_reported_failure`
              reports.
            - A borrowed class refused only for parts this Book lacks is False:
              the gate has already decided it (#602).
            - Reads only.

        Args:
            spell: The spell whose full target pass just ran, under its window and lock.
            conduit_id: The resolution conduit id the pass ran for.

        Returns:
            bool: True when the pass left the spell unresolved.
        """
        resolution_state = spell._spell_system_states.get_conduit_resolution_state(conduit_id)
        if self._get_resolution_validity(spell, resolution_state) is SpellValidity.valid:
            return False
        return not (spell._spellbook is not self._spellbook and self._unheld_parts(spell, self._spellbook))

    def _get_cached_change_control_manager(
            self,
            spellbook: Optional[Spellbook],
    ) -> Optional[ChangeControlManager]:
        """
        Return a cached change-control manager for the spellbook frame.

        Contract:
            - Returns None when spellbook/aether is unavailable.
            - Returns None when manager lookup fails.
            - Caches only non-None managers keyed by frame name.

        Args:
            spellbook:
                Spellbook owning the spell currently being validated.

        Returns:
            Optional[ChangeControlManager]:
                Change-control manager for the frame, or None.
        """
        if spellbook is None:
            return None

        frame_name = spellbook._aetheric_frame_name
        if frame_name is None:
            return None
        cache = self._change_control_manager_by_frame
        cached_manager = cache.get(frame_name)
        if cached_manager is not None:
            return cached_manager

        aether = spellbook._aether
        if aether is None:
            return None

        manager: Optional[ChangeControlManager] = None
        try:
            manager = aether._get_change_control_manager(frame_name)
        except Exception:
            return None

        if manager is not None:
            cache[frame_name] = manager

        return manager

    def _gated_validation_required(self, spell: Spell) -> bool:
        """
        Decide whether structural revalidation must run before meld continues.

        This helper is a decision gate only. It does not run phases itself. It
        interprets the current spell-system state plus change-control state and
        answers one question:

        "Is this SpellIndex eligible to continue as-is, or must meld force a
        structural validation pass first?"

        Decision rules:

        - `valid` -> safe to continue without structural rerun
        - `unknown` / `gated` -> structural rerun required
        - `invalid` / `disabled` / `CLEANED` -> hard validation failure
        - dirty root under change-control -> hard runtime block

        Raises:
            SpellbookValidationError: If the SpellIndex is already in a hard-fail
                state.
            MeldExecutionError: If change-control reports the root as dirty for
                the active conduit.
        """
        conduit_id = self._resolution_conduit_id
        if conduit_id:
            spellbook = spell._spellbook
            ccm = self._get_cached_change_control_manager(spellbook)
            if ccm is not None:
                spell_id = spell.spell_index.selected_spell_id
                if spell_id is None:
                    raise RuntimeError("SpellIndex.selected_spell_id is required for meld gating.")
                try:
                    if ccm.is_root_dirty(conduit_id, spell_id):
                        raise MeldExecutionError(
                            spell_id=spell_id,
                            spell_name=spell.spell_name,
                            message=(
                                f"Root '{spell_id}' is dirty under change-control; "
                                "revalidation required."
                            ),
                        )
                except MeldExecutionError:
                    raise
                except Exception:
                    # If change-control is unavailable, proceed with existing validity gate.
                    pass
        state = spell.system_state
        if state is None:
            return True

        validity = state.validity

        if validity is SpellValidity.valid:
            return False

        if validity is SpellValidity.unknown or validity is SpellValidity.gated:
            return True

        # invalid / disabled / CLEANED -> hard block, no attempt to resolve
        if (
                validity is SpellValidity.invalid
                or validity is SpellValidity.disabled
                or validity is SpellValidity.CLEANED
        ):
            if state is not None and SpellState.transfer_in_progress in state.flags:
                raise SpellbookValidationError([spell])
            raise SpellbookValidationError([spell])

        # Extremely defensive: any future enum value -> treat as not resolvable.
        raise SpellbookValidationError([spell])



    @staticmethod
    def _refusal_with_reasons(spell: Spell, resolution_state: Optional[ConduitResolutionState]
                              ) -> SpellbookValidationError:
        """
        Build the refusal of a class whose verdict is already invalid, with the reasons kept beside it (#522).

        Args:
            spell: The refused class.
            resolution_state: The conduit's verdicts, or None when the conduit has none.

        Returns:
            SpellbookValidationError: The refusal; it names the reasons when some were kept.
        """
        reasons = [] if resolution_state is None else resolution_state.spell_reasons(spell.spell_id)
        return SpellbookValidationError([spell], system_diagnostics=reasons or None)

    def _ensure_resolution_resolvable(self, spell: Spell,
                                      override_map: Optional[Dict[str, Any]] = None) -> None:
        """
        Ensure the spell is resolution-valid for the active conduit.

        Structural validity alone is not enough for meld. A spell can be
        structurally sound but still require conduit-local resolution work
        because phases 5-11 have not yet been completed for this conduit, or
        for its root conduit in lesser-lineage cases.

        This helper reads the active `ConduitResolutionState`, reruns
        conduit-scoped resolution phases when that state is unknown or gated,
        and hard-blocks invalid, disabled, or cleaned states.

        A rerun that fails is P5 (patch incidents_and_change_records_2026_12_15,
        0.2.8335): the target pass raising (`_run_target_pass`), or
        returning with the verdict still not valid, is reported through
        `_report_broken_spell` once the spell's window and lock are let go -
        in a dynamic frame it records the lineage's `spell_broken` incident,
        or, when the class fails only for what it is built on, the causes'
        incidents and one of the class pointing to them (#529). The hard
        blocks rerun nothing and record nothing.

        Args:
            spell: The spell being melded.
            override_map: As for `_ensure_lineage_resolvable`; it decides a borrowed class refused only for parts
                this Book lacks (GitHub #602).

        Raises:
            SpellbookValidationError: If conduit-scoped resolution cannot be
                promoted into a valid state. After a rerun in a dynamic frame
                its first line names the incident recorded for the failure.
        """
        spell_system_states = spell._spell_system_states
        conduit_id = self._resolution_conduit_id
        if not conduit_id:
            return
        resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
        resolution_validity = self._get_resolution_validity(spell, resolution_state)

        if resolution_validity is SpellValidity.valid:
            return

        if (
            resolution_validity is SpellValidity.invalid
            or resolution_validity is SpellValidity.disabled
            or resolution_validity is SpellValidity.CLEANED
        ):
            if (resolution_validity is SpellValidity.invalid and spell._spellbook is not self._spellbook
                    and self._allowed_without_parts(spell, override_map)):
                return
            raise self._refusal_with_reasons(spell, resolution_state)

        if resolution_validity is SpellValidity.unknown or resolution_validity is SpellValidity.gated:
            # Rebuild window first (dynamic only), then the spell lock: Phase 5
            # clears the plan and resets the shared context that other
            # conduits' admitted melds may be using. See `_rebuild_window`.
            with self._rebuild_window(spell), spell._lock:
                resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
                resolution_validity = self._get_resolution_validity(spell, resolution_state)
                if resolution_validity is SpellValidity.valid:
                    return
                if (
                        resolution_validity is SpellValidity.invalid
                        or resolution_validity is SpellValidity.disabled
                        or resolution_validity is SpellValidity.CLEANED
                ):
                    if (resolution_validity is SpellValidity.invalid and spell._spellbook is not self._spellbook
                            and self._allowed_without_parts(spell, override_map)):
                        return
                    raise self._refusal_with_reasons(spell, resolution_state)

                spellbook = spell._spellbook
                if spellbook is None:
                    raise RuntimeError("Spell has no owning Spellbook surface.")
                # P5, first shape (0.2.8335): the pass raising is kept, and reported below.
                failure = self._run_target_pass(spellbook, conduit_id, spell)

                if failure is None:
                    resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
                    resolution_validity = self._get_resolution_validity(spell, resolution_state)
                    if resolution_validity is SpellValidity.valid:
                        return
                    # A borrowed class refused only for parts this Book lacks is no broken class (#602).
                    if spell._spellbook is not self._spellbook and self._allowed_without_parts(spell, override_map):
                        return

            # Reported with the class let go: its causes are checked first, and a check holds one class (#529, #531).
            if failure is not None:
                self._raise_reported_failure(spell, conduit_id, failure)
            # P5, second shape: the pass returned and the verdict is still not valid (a visibility failure, for one).
            raise self._report_broken_spell(
                spell,
                consumer=None,
                failure_code=IncidentManager.CAUSE_RESOLUTION_NOT_VALID,
                resolution_conduit_id=conduit_id,
                error=None,
            )
        raise SpellbookValidationError([spell])

    def _may_compile(self, spell: Spell) -> bool:
        """
        Decide whether the spell will compile at this meld, so the gate must
        refresh its stale dependencies first.

        Contract:
            - False for a spell flagged `resolution_required`: the deferred
              lane, which every door runs right after the gate, compiles it and
              runs its own catch-up first (`_ensure_runtime_resolution_ready`),
              so the gate does not walk for it twice.
            - True when its SpellIndex has no registered state, or is `unknown` or
              `gated`: the structural branch reruns it and gates its verdict,
              so a 5-11 pass follows.
            - For a `valid` SpellIndex, True exactly when its effective verdict for
              the resolution conduit (`_get_resolution_validity`) is `unknown`
              or `gated`, the verdicts `_ensure_resolution_resolvable` rebuilds.
            - False otherwise: an `invalid`, `disabled` or `CLEANED` SpellIndex or
              verdict fails without compiling, and a valid spell with a valid
              verdict compiles nothing, so the gate stays two state reads.
            - Reads state only and mutates nothing.

        Args:
            spell: The spell being melded.

        Returns:
            bool: True when a compile follows at this meld.
        """
        if spell.resolution_required:
            return False
        state = spell.system_state
        if state is None:
            return True
        validity = state.validity
        if validity is SpellValidity.unknown or validity is SpellValidity.gated:
            return True
        if validity is not SpellValidity.valid:
            return False
        conduit_id = self._resolution_conduit_id
        if not conduit_id:
            return False
        resolution_state = spell._spell_system_states.get_conduit_resolution_state(conduit_id)
        verdict = self._get_resolution_validity(spell, resolution_state)
        return verdict is SpellValidity.unknown or verdict is SpellValidity.gated

    @staticmethod
    def _is_stale(spell: Spell) -> bool:
        """
        Report whether a dependency's structure is stale: its SpellIndex is
        registered and `gated` or `unknown`.

        Contract:
            - A registered SpellIndex that is `gated` or `unknown` needs phases 1-4
              before a plan that expands it compiles: a notch, a provider change
              or the registry's downstream walk left it so.
            - A spell with no registered state is not stale: Phase 5 drops an id
              without a registered state from a plan's scope.
            - `invalid`, `disabled` and `CLEANED` are not stale either; the
              compiling pass reports them as it always has.
            - Reads state only.

        Args:
            spell: A dependency the plan expands.

        Returns:
            bool: True when the dependency must be refreshed before the plan
                compiles.
        """
        state = spell.system_state
        if state is None:
            return False
        validity = state.validity
        return validity is SpellValidity.gated or validity is SpellValidity.unknown

    def _refresh_stale_dependencies(self, spell: Spell) -> None:
        """
        Refresh the structure of every stale dependency the spell's plan expands,
        before the plan compiles (D2, 2026-10-16).

        Purpose:
            A resolution pass never reruns a dependency's structural phases:
            Phase 8 expands each dependency through the topology that
            dependency's own last Phase 3 recorded, and Phase 5 drops a version
            id a notch took out of the pool. A plan compiled over the stale
            topology of a dependency two hops from a notch misses the parked
            version and records a visibility failure that keeps the spell
            refused. The catch-up reruns phases 1-4 of each stale dependency first
            and resets that dependency's own plan, so it rebuilds at its own next
            meld too.

        Contract:
            - Walks depth first from the spell's recorded topology
              (`_iter_planned_dependencies`) and visits each dependency once;
              the spell itself is never revisited, so a cycle ends the walk.
            - Refreshes a dependency (`_refresh_dependency_structure`) only when
              `_is_stale` says so, and reads its topology after the refresh, so
              the walk follows what the rerun Phase 3 recorded. A valid
              dependency is walked through, not refreshed: a stale dependency
              further down is still reached, once.
            - Hands every refresh `spell` as its consumer, so a dependency whose
              refresh fails records the melded spell among the dependents of
              its incident (P4, patch incidents_and_change_records_2026_12_15).
            - Resolves through the spell's Book (`spell._spellbook`, the Book
              its resolution pass compiles in) and the spell's registry at every
              depth.

        Threading:
            Holds no lock while walking; each refresh takes one dependency's
            rebuild window and lock and releases both before the walk goes on.
            A topology read takes the registry lock for the read only. The
            caller holds neither this spell's lock nor an index ticket.

        Args:
            spell: The spell about to compile.

        Raises:
            SpellbookValidationError: When a dependency comes out of its refresh
                broken or still not valid (the error lists that dependency; in a
                dynamic frame, a broken one's first line names its incident).
            MeldExecutionError: When a dependency the walk visits is being
                late-bound by another thread (#330): refused before it is
                refreshed, so nothing compiles it before its bind resolves.
            RuntimeError: When a dependency must be expanded or refreshed but its
                Book is unavailable.
        """
        spellbook = spell._spellbook
        spell_system_states = spell._spell_system_states
        visited = {spell.spell_id}
        pending = [spell]
        while pending:
            current = pending.pop()
            for dependency in self._iter_planned_dependencies(current, spellbook, spell_system_states):
                if dependency.spell_id in visited:
                    continue
                visited.add(dependency.spell_id)
                self._refuse_open_late_bind(dependency, consumer=spell)
                if self._is_stale(dependency):
                    self._refresh_dependency_structure(dependency, spell)
                pending.append(dependency)

    def _ready_to_judge(self, spell: Spell, holder: Spellbook) -> bool:
        """
        Report whether a borrowed class can be judged as it arrives: a meld of it would compile no structure, and the
        borrowing Book holds everything it is built on, so that a check of that Book judges it as a meld does
        (GitHub #592).

        Contract:
            - True only when the class's structure is valid and every planned dependency, at any depth, is current
              (`_is_stale`) and held by `holder`.
            - Reads states, topology and `holder`'s spells; compiles and refreshes nothing.

        Args:
            spell: The borrowed class.
            holder: The borrowing Book.

        Returns:
            bool: True when the class can be judged now.

        Raises:
            RuntimeError: When the class has a recorded topology but no Book to resolve it through.

        Threading:
            Holds no lock while walking; a topology read takes the registry lock for the read only.
        """
        state = spell.system_state
        if state is None or state.validity is not SpellValidity.valid:
            return False
        spellbook = spell._spellbook
        spell_system_states = spell._spell_system_states
        visited = {spell.spell_id}
        pending = [spell]
        while pending:
            for dependency in self._iter_planned_dependencies(pending.pop(), spellbook, spell_system_states):
                if dependency.spell_id in visited:
                    continue
                if self._is_stale(dependency) or dependency.spell_id not in holder._spell_id_pool:
                    return False
                visited.add(dependency.spell_id)
                pending.append(dependency)
        return True

    def _refuse_planned_late_binds(self, spell: Spell) -> None:
        """
        Refuse a compile whose plan would expand a dependency another thread is late-binding (#330, 2026-11-23).

        Purpose:
            The catch-up walk runs before the structural branch, over the topology the spell's last Phase 3
            recorded. When that branch reruns Phase 3, the new topology can resolve a spell a late bind on another
            thread has published but not committed - a class it waited for, a new member of a `list[...]` it
            gathers - and Phases 5-11 would then build over it. This walks the plan the compile is about to expand,
            and refuses before it does.

        Contract:
            - Returns at once when no late bind is open in the frame (`late_bind_thread_ids` empty), so a compile
              in a frame with no open late bind pays one empty-map read.
            - Otherwise walks the planned dependencies as `_refresh_stale_dependencies` walks them
              (`_iter_planned_dependencies`, depth first, each spell once; the spell itself is never revisited) and
              raises at the first one `_refuse_open_late_bind` refuses. Refreshes and mutates nothing.

        Args:
            spell: The spell about to compile.

        Raises:
            MeldExecutionError: When a planned dependency is being late-bound by another thread.
            RuntimeError: When the spell has a recorded topology but no Book to resolve it through.

        Threading:
            Holds no lock while walking; a topology read takes the registry lock for the read only.
        """
        spell_system_states = spell._spell_system_states
        if not spell_system_states.late_bind_thread_ids:
            return
        spellbook = spell._spellbook
        visited = {spell.spell_id}
        pending = [spell]
        while pending:
            current = pending.pop()
            for dependency in self._iter_planned_dependencies(current, spellbook, spell_system_states):
                if dependency.spell_id in visited:
                    continue
                visited.add(dependency.spell_id)
                self._refuse_open_late_bind(dependency, consumer=spell)
                pending.append(dependency)

    @staticmethod
    def _refuse_open_late_bind(spell: Spell, consumer: Optional[Spell] = None) -> None:
        """
        Refuse a meld that reaches a spell another thread is late-binding (#330, 2026-11-23).

        Purpose:
            A late bind - a bind after conjure - publishes its spell before its window has checked it: the window
            compiles the spell's Phases 1-4 only after its commit (#362, 0.2.8328). While it is open, a meld on
            another thread that compiled the spell, or built from it, would run on a definition not yet checked,
            whose check may still fail and leave it bound and broken. The owner's rule: such a meld is refused at
            once and its caller retries; the binding thread's own melds pass, so the window can use what it binds.

        Contract:
            - Reads `SpellSystemStates.late_bind_thread_ids` once. An empty map, no entry for `spell.spell_id`, or
              the calling thread's own id returns; any other thread's id raises.
            - The map is keyed by spell id, which a cleaned Spell keeps, so the check never reads the Spell's index
              (a `cleanup_spell` may have cleaned it).
            - `consumer` names the spell being melded when `spell` is a dependency its compile reaches; the error
              then names both, the consumer as the meld's root.
            - The error's `late_bind_open` is True, so `validate_resolution()` can tell this refusal from a failure
              and pass the class over (GitHub #531).

        Args:
            spell: The spell melded, or a dependency the meld's compile reaches.
            consumer: The melded spell when `spell` is its dependency; None when `spell` is the melded spell.

        Raises:
            MeldExecutionError: When another thread holds `spell` in an open late-bind window.

        Threading:
            Lock-free: one reference read of the published map and one dict read.
        """
        late_bind_thread_ids = spell._spell_system_states.late_bind_thread_ids
        if not late_bind_thread_ids:
            return
        binding_thread_id = late_bind_thread_ids.get(spell.spell_id)
        if binding_thread_id is None or binding_thread_id == get_ident():
            return
        if consumer is None:
            raise MeldExecutionError(
                spell_id=spell.spell_id,
                spell_name=spell.spell_name,
                message=(
                    f"'{spell.spell_name}' (spell_id {spell.spell_id}) is being late-bound by another thread: its "
                    f"bind has not finished its structural check yet, so nothing is built from it until the bind "
                    f"resolves. Meld again once that bind finishes; if the check fails, '{spell.spell_name}' stays "
                    f"bound and broken, and its melds raise SpellbookValidationError."
                ),
                late_bind_open=True,
            )
        raise MeldExecutionError(
            spell_id=consumer.spell_id,
            spell_name=consumer.spell_name,
            message=(
                f"Cannot meld '{consumer.spell_name}' now: its plan resolves '{spell.spell_name}' (spell_id "
                f"{spell.spell_id}), which is being late-bound by another thread: that bind has not committed yet, "
                f"so nothing is built from it until the bind resolves. Meld again once that bind finishes."
            ),
            late_bind_open=True,
        )

    def _iter_planned_dependencies(
            self,
            spell: Spell,
            spellbook: Optional[Spellbook],
            spell_system_states: SpellSystemStates,
    ) -> List[Spell]:
        """
        Return the dependencies a plan of `spell` expands, at the versions their
        indexes select now, as Phase 8 expands them.

        Contract:
            - Reads the topology Phase 3 last recorded for the spell's version
              (`get_local_topology_by_id`) before anything else; a spell with no
              recorded topology contributes no dependency and needs no Book.
            - Every socket's `target_spell_ids` is a dependency, as Phase 8's
              topology expansion takes it whatever the socket kind; a
              SPELL_CONTRACT socket with a `contract_key` adds the provider the
              Book's active contracted maps hold for that key (lookup map, then
              index, then copy - the path Phase 8 resolves a contract through).
            - Each dependency is taken to the version its SpellIndex selects now
              (`_current_in_pool`): a recorded id a notch superseded leads to
              the incoming version, and an id the Book's pool does not hold is
              skipped, as Phase 5 drops it.
            - May return one dependency twice (two sockets naming it); the caller's
              visited set keeps one.
            - Walks the outer contracted lookup map through a one-call snapshot;
              every other read is one dict get.

        Args:
            spell: The spell whose recorded topology is expanded.
            spellbook: The compiling Book (the melded spell's), whose pool and
                contracted maps the plan resolves through.
            spell_system_states: The frame's SpellIndex state registry.

        Returns:
            List[Spell]: The planned dependencies, current versions only.

        Raises:
            RuntimeError: When the spell has a recorded topology but no Book is
                available to resolve it through.
        """
        topology = spell_system_states.get_local_topology_by_id(spell.spell_id)
        if topology is None:
            return []
        if spellbook is None:
            raise RuntimeError("Spell has no owning Spellbook surface.")
        dependencies: List[Spell] = []
        for socket in topology.sockets:
            dependencies.extend(self._socket_parts(socket, spellbook, spell_system_states))
        return dependencies

    def _socket_parts(
            self,
            socket: SpellSocketDescriptor,
            spellbook: Spellbook,
            spell_system_states: SpellSystemStates,
    ) -> List[Spell]:
        """
        Return the parts that one parameter's socket takes, as `_iter_planned_dependencies` describes.

        Args:
            socket: The parameter's socket.
            spellbook: The compiling Book.
            spell_system_states: The frame's SpellIndex state registry.

        Returns:
            List[Spell]: The current versions the Book's pool holds.
        """
        spell_id_pool = spellbook._spell_id_pool
        parts: List[Spell] = []
        for target_spell_id in socket.target_spell_ids:
            target = self._current_in_pool(spell_system_states, spell_id_pool, target_spell_id)
            if target is not None:
                parts.append(target)
        contract_key = socket.contract_key
        if socket.socket_kind is not SocketKind.SPELL_CONTRACT or contract_key is None:
            return parts
        for conduit_id, lookup_map in list(spellbook._lookup_contracted_spells.items()):
            spell_index = lookup_map.get(contract_key)
            if spell_index is None:
                continue
            contracted_map = spellbook._contracted_spells.get(conduit_id)
            if contracted_map is None:
                continue
            provider = contracted_map.get(spell_index)
            if provider is None:
                continue
            target = self._current_in_pool(spell_system_states, spell_id_pool, provider.spell_id)
            if target is not None:
                parts.append(target)
        return parts

    def _unheld_parts(self, spell: Spell, holder: Spellbook,
                      skip_stored: bool = False) -> Dict[str, List[Spell]]:
        """
        Name, for each parameter of a borrowed class, the parts under it that the borrowing Book doesn't hold
        (GitHub #602).

        Contract:
            - A part is a planned dependency at any depth, as its owner's Book takes it.
            - Reads topology and the two Books' pools; changes nothing.

        Args:
            spell: The borrowed class.
            holder: The borrowing Book.
            skip_stored: True to leave out what lies under a held part whose object this scope is handed, because a
                meld builds neither it nor its own parts.

        Returns:
            Dict[str, List[Spell]]: Parameter name to the missing parts under it; empty when none is missing.

        Raises:
            RuntimeError: When a part's topology can't be resolved through its owner's Book.

        Threading:
            Holds no lock while walking; a topology read takes the registry lock for the read only.
        """
        owner_book = spell._spellbook
        states = spell._spell_system_states
        unheld: Dict[str, List[Spell]] = {}
        topology = states.get_local_topology_by_id(spell.spell_id)
        if topology is None or owner_book is None:
            return unheld
        for socket in topology.sockets:
            pending = self._socket_parts(socket, owner_book, states)
            seen: Set[str] = set()
            while pending:
                part = pending.pop()
                if part.spell_id in seen:
                    continue
                seen.add(part.spell_id)
                if part.spell_id not in holder._spell_id_pool:
                    unheld.setdefault(socket.param_name, []).append(part)
                elif skip_stored and self._hands_out_stored_object(part):
                    continue
                pending.extend(self._iter_planned_dependencies(part, owner_book, states))
        return unheld

    def _hands_out_stored_object(self, spell: Spell) -> bool:
        """
        Say whether a meld of the spell from this scope hands out an object that exists already, building nothing.

        Contract:
            - Never for `many` or a managed quantity, which may build at any meld.
            - Otherwise what the live-creation probe finds in the store that the meld would read.
            - Creates nothing.

        Args:
            spell: The spell, melded or taken as a part.

        Returns:
            bool: True when the object is there.

        Raises:
            RuntimeError: As `_describe_spell_live_creation_status` raises.
        """
        existence = spell.existence
        if existence is Existence.many or existence is Existence.managed_spell_quantity:
            return False
        return bool(self._describe_spell_live_creation_status(spell)["is_live"])

    def _missing_part_findings(self, spell: Spell, unheld: Dict[str, List[Spell]]) -> List[SystemDiagnostic]:
        """
        Build the reasons that refuse a borrowed class for the parts its borrower lacks, one for each parameter.

        Args:
            spell: The borrowed class.
            unheld: Parameter name to the missing parts, as `_unheld_parts` returns them.

        Returns:
            List[SystemDiagnostic]: ERROR findings with the code of a visibility gap, filed under the class.
        """
        return [
            SystemDiagnostic(
                code="visibility_gap_dependency_filtered",
                message=(
                    f"Spell '{spell.spell_name}' parameter '{param_name}' is built with "
                    f"{', '.join(sorted({part.spell_name for part in parts}))}, which is not visible to this "
                    f"Spellbook: borrow it (add_spell_to_contract) or its index (add_index_to_contract), "
                    f"or pass '{param_name}' by name."
                ),
                severity=SystemDiagnosticSeverity.ERROR,
                spell_id=spell.spell_id,
                root_id=None,
                source="BorrowedPartsGuard",
                details={"param_name": param_name,
                         "missing_dependency_ids": sorted(part.spell_id for part in parts)},
            )
            for param_name, parts in unheld.items()
        ]

    def _allowed_without_parts(self, spell: Spell, override_map: Optional[Dict[str, Any]]) -> bool:
        """
        Decide a meld of a borrowed class whose parts this Book may not all hold: it builds only with parts it holds
        (GitHub #602).

        Contract:
            - Every part held: there is nothing to decide, and False, so the caller's own refusal stands.
            - A part missing: True when the meld builds nothing with it, because the class's object is handed out as it
              is (#588), or a held part's object covers it, or every parameter it lies under is passed by name.
              Otherwise the meld is refused.

        Args:
            spell: The borrowed class.
            override_map: The meld's overrides by parameter name, or None.

        Returns:
            bool: True when the meld may go on although a part is missing.

        Raises:
            SpellbookValidationError: When the meld would build with a part this Book doesn't hold, naming each.

        Threading:
            The caller may hold the spell's window and lock; only topology and the scope's stores are read.
        """
        if not self._unheld_parts(spell, self._spellbook):
            return False
        if self._hands_out_stored_object(spell):
            return True
        needed = self._unheld_parts(spell, self._spellbook, skip_stored=True)
        if needed.keys() <= (override_map.keys() if override_map is not None else set()):
            return True
        raise SpellbookValidationError([spell], system_diagnostics=self._missing_part_findings(spell, needed))

    def _refuse_reached_without_parts(self, conduit_id: str, spell: Spell) -> None:
        """
        After a target pass, refuse for this conduit every borrowed class it reached that lacks a part here
        (GitHub #602).

        Contract:
            - A Book that has borrowed nothing holds all it has, so nothing is walked.
            - The pass's target and everything it is planned on, each class read through its own Book.
            - A pass in this Book takes a missing `SpellContract` provider as a missing input, and so marks a
              borrowed class valid; that class's own plan builds it with the provider that its owner holds.

        Args:
            conduit_id: The conduit whose verdicts the pass wrote.
            spell: The pass's target.

        Returns:
            None.

        Raises:
            RuntimeError: When a part's topology can't be resolved through its owner's Book.

        Threading:
            The caller holds the target's window and lock; only topology and pools are read.
        """
        if not self._spellbook._contracted_spells:
            return
        states = spell._spell_system_states
        pending: List[Spell] = [spell]
        seen: Set[str] = set()
        while pending:
            current = pending.pop()
            book = current._spellbook
            if current.spell_id in seen or book is None:
                continue
            seen.add(current.spell_id)
            if (book is not self._spellbook and current.spell_id in self._spellbook._spell_id_pool
                    and self._unheld_parts(current, self._spellbook)):
                self._refuse_borrowed_verdict(conduit_id, current)
            pending.extend(self._iter_planned_dependencies(current, book, states))

    def _refuse_borrowed_verdict(self, conduit_id: str, spell: Spell) -> None:
        """
        Mark a borrowed class as refused for this conduit, which lacks one of its parts, so that its melds come back
        to the gate (GitHub #602).

        Args:
            conduit_id: The conduit whose verdicts are written.
            spell: The borrowed class.

        Returns:
            None.
        """
        states = spell._spell_system_states
        states.bulk_set_conduit_spell_validity(
            conduit_id, {spell.spell_id: SpellValidity.invalid},
            change_reason=SpellStateChangeReason.validation_failed,
        )
        states.bulk_set_conduit_root_validity(
            conduit_id, {spell.spell_id: SpellValidity.invalid},
            change_reason=SpellStateChangeReason.validation_failed,
        )

    @staticmethod
    def _current_in_pool(
            spell_system_states: SpellSystemStates,
            spell_id_pool: Dict[str, Spell],
            spell_id: str,
    ) -> Optional[Spell]:
        """
        Return the active Spell of the SpellIndex a version id belongs to, from the
        compiling Book's pool, or None.

        Contract:
            - The registry maps every version id an index has selected to its
              SpellIndex (`get_by_spell_id`; a notch adds the incoming id and keeps
              the old one), so a superseded id leads to the index's current
              version id; an id the registry does not know is looked up as is.
            - Returns the pool's Spell for that id, or None when the Book's pool
              does not hold it (Phase 5 drops such an id from a scope).
            - Reads only.

        Args:
            spell_system_states: The frame's SpellIndex state registry.
            spell_id_pool: The compiling Book's active pool (`_spell_id_pool`).
            spell_id: A version id a topology or a contracted map recorded.

        Returns:
            Optional[Spell]: The SpellIndex's active Spell in the Book, or None.
        """
        state = spell_system_states.get_by_spell_id(spell_id)
        current_spell_id = state.current_spell_id if state is not None else spell_id
        return spell_id_pool.get(current_spell_id)

    def _refresh_dependency_structure(self, dependency: Spell, consumer: Spell) -> None:
        """
        Rerun phases 1-4 of one stale dependency with its owner Book and reset
        its own plan, so neither the compile that found it nor its own next meld
        uses a plan built before its SpellIndex went stale.

        Contract:
            - Enters the dependency's rebuild window, then its lock - the order
              every producer takes - and re-checks staleness under them: a
              dependency another meld refreshed meanwhile is left alone.
            - Runs the structural phases with the dependency's own Book
              (`dependency._spellbook`): a borrowed provider is refreshed by its
              lender's Book, which owns its compiler state.
            - Broken after the rerun: pins its SpellIndex `invalid`, as the gate
              pins a broken melded spell, and raises SpellbookValidationError
              listing the dependency. Still not `valid`, or unregistered: raises
              the same error. Nothing is reset in either case.
            - The pin is producer P4 (patch incidents_and_change_records_2026_12_15,
              0.2.8335): `_report_broken_spell` records - in a dynamic frame, under
              the dependency's window and lock - the dependency's `spell_broken`
              incident on its owner Book (its own Book when the registry
              records no owner), with `consumer` among its dependents when it
              has an open reason in its Book, and the error's first
              line says `consumer` cannot be melded and names the incident. A
              not-valid dependency that was not pinned records nothing.
            - Valid: an existing creation or a non-resolvable definition is
              left as it is (neither ever plans). Any other dependency is left
              owing its own resolution (`resolution_complete=False`,
              `resolution_required=True`, the flags every meld door reads); its
              CreationContext is cleaned, which moves its door epoch so no
              fast-door entry survives, and its Phase 5+ compiler state is
              cleared, so its next own meld in any conduit runs its full target
              pass (5-11) instead of serving a plan built over its old
              structure. The Phase-5-derived `requires_spellspace_request` is
              cleared with it, because it came from that old structure. The
              pass sets it anew, and the conduit door asks for it only after
              the pass (0.2.8363, GitHub #471).
            - Writes no verdict: the compiling pass publishes the new ones.

        Threading:
            Holds the dependency's window and lock for the rerun and the reset
            only; the caller holds no other spell lock and no index ticket.

        Args:
            dependency: The active Spell of a stale SpellIndex, found by the walk.
            consumer: The spell being melded whose walk found the dependency
                (`_refresh_stale_dependencies`' `spell`).

        Raises:
            SpellbookValidationError: When the dependency is broken or not valid
                after its rerun; a pinned one's first line names its incident in
                a dynamic frame.
            RuntimeError: When the dependency has no owning Book.
        """
        spell_compiler_system = self._get_spell_compiler_system()
        with self._rebuild_window(dependency), dependency._lock:
            if not self._is_stale(dependency):
                return
            dependency_book = dependency._spellbook
            if dependency_book is None:
                raise RuntimeError("Spell has no owning Spellbook surface.")
            # Registered inside the window and the lock, as the gate's own rerun is (0.2.8351, GitHub #391).
            with dependency_book._aetheric_frame._running_checks.registered():
                spell_compiler_system.run_structural_phases(dependency_book, dependency)
            state = dependency.system_state
            if dependency.is_broken:
                if state is not None:
                    state.set_validity(SpellValidity.invalid)
                    # P4 (0.2.8335): the pinned dependency's failure is recorded with the consumer among its dependents.
                    raise self._report_broken_spell(
                        dependency, consumer=consumer, failure_code=None, resolution_conduit_id=None, error=None,
                    )
                raise SpellbookValidationError([dependency])
            if state is None or state.validity is not SpellValidity.valid:
                raise SpellbookValidationError([dependency])
            if dependency.is_existing_creation or not dependency._resolvable:
                return
            dependency.resolution_complete = False
            dependency.resolution_required = True
            dependency._cleanup_creation_context()
            spell_compiler_system.clear_phase5_artifacts(dependency)

    def _run_target_pass(
            self,
            spellbook: Spellbook,
            conduit_id: str,
            spell: Spell,
    ) -> Optional[Tuple[SpellbookValidationError, Optional[List[SystemDiagnostic]]]]:
        """
        Run the spell's full target pass (Phases 5-11) and keep its SpellbookValidationError, P5's first shape, for
        the caller to report once it lets the spell go.

        Purpose:
            The one place the gate (`_ensure_resolution_resolvable`), the deferred lane's own target pass
            (`_ensure_runtime_resolution_ready`) and `_run_full_target_pass` run the pass, so its failure is recorded
            the same way at all three (patch incidents_and_change_records_2026_12_15, producer P5; U25). The report
            waits because it checks the classes the pass found faults in, one at a time (#529, #531).

        Contract:
            - Calls `spellbook._run_resolution_phases_for_target_spell(conduit_id, spell)`; a pass that returns is
              left to the caller, which reads the verdict it published.
            - A SpellbookValidationError - the conduit's resolution has an ERROR after its foundational phases - is
              returned with copies of what the conduit recorded for it (`_copy_recorded_diagnostics`), taken here:
              a later pass replaces the originals.
            - Any other error of the pass propagates unchanged.

        Args:
            spellbook: The spell's owning Book, which runs the pass.
            conduit_id: The resolution conduit id the pass runs for.
            spell: The target spell.

        Returns:
            Optional[Tuple[SpellbookValidationError, Optional[List[SystemDiagnostic]]]]: None when the pass raised no
            SpellbookValidationError; else the error and the copies, which `_raise_reported_failure` cleans.

        Raises:
            Exception: Whatever else the pass raises.

        Threading:
            The caller holds the spell's rebuild window and lock.
        """
        try:
            spellbook._run_resolution_phases_for_target_spell(conduit_id, spell)
            self._refuse_reached_without_parts(conduit_id, spell)
        except SpellbookValidationError as error:
            return error, self._copy_recorded_diagnostics(spell, conduit_id)
        return None

    def _copy_recorded_diagnostics(self, spell: Spell, conduit_id: Optional[str]) -> Optional[List[SystemDiagnostic]]:
        """
        Copy what a conduit recorded for its resolution, for a report made after the spell is let go.

        Contract:
            - None in an automatic Meld, which records nothing and reads nothing (Invariant 7), and without a conduit
              id.
            - None when the state can't be read, as after a frame teardown: the report reads it again and notes why.
            - An empty list when the conduit has no resolution state.

        Args:
            spell: The spell whose check failed; its registry holds the conduit's state.
            conduit_id: The resolution conduit, or None.

        Returns:
            Optional[List[SystemDiagnostic]]: Copies the caller owns and cleans up, or None.
        """
        if not self._dynamic_environment or conduit_id is None:
            return None
        try:
            resolution_state = spell._spell_system_states.get_conduit_resolution_state(conduit_id)
            return [] if resolution_state is None else resolution_state.copy_diagnostics()
        except RuntimeError:
            return None

    def _raise_reported_failure(
            self,
            spell: Spell,
            conduit_id: str,
            failure: Optional[Tuple[SpellbookValidationError, Optional[List[SystemDiagnostic]]]],
    ) -> NoReturn:
        """
        Report a failed full target pass of a spell that was let go, and raise its error.

        Contract:
            - With `failure` (P5's first shape): `_report_broken_spell` with failure code `RESOLUTION_NOT_VALID`, the
              conduit and the pass's copied diagnostics, which are cleaned afterwards. When it returns the pass's own
              error (an automatic Meld, a failure that only restates a broken dependency, a recording failure, which
              adds its note), that is raised as it is; otherwise the rebuilt error, whose first line names the
              incident, is raised chained from it.
            - Without it (P5's second shape): the report `_report_broken_spell` builds is raised.

        Args:
            spell: The spell whose pass failed.
            conduit_id: The resolution conduit the pass ran for.
            failure: The pass's error and diagnostics (`_run_target_pass`), or None for the second shape.

        Raises:
            SpellbookValidationError: Always.

        Threading:
            The caller holds no spell's window or lock: the report checks the causes, each under its own.
        """
        error: Optional[SpellbookValidationError] = None
        diagnostics: Optional[List[SystemDiagnostic]] = None
        if failure is not None:
            error, diagnostics = failure
        try:
            report = self._report_broken_spell(
                spell,
                consumer=None,
                failure_code=IncidentManager.CAUSE_RESOLUTION_NOT_VALID,
                resolution_conduit_id=conduit_id,
                error=error,
                recorded_diagnostics=diagnostics,
            )
        finally:
            for diagnostic in diagnostics or ():
                diagnostic.cleanup()
        if error is None:
            raise report
        if report is error:
            raise error
        raise report from error

    def _run_full_target_pass(self, spell: Spell) -> None:
        """
        Run the spell's full check - its full target pass - whatever verdicts it reads, for `Conduit._validate_pending`.

        Purpose:
            A meld runs the target pass only when the verdict it reads is `unknown` or `gated`. A notched version
            with no Phase-5 root blueprint of its own, whose spell-level verdict a consumer's pass already stamped
            valid, therefore never publishes again the root-level verdict its notch gated: its lineage never settles
            and its `validation_required` incident stays open (the known limit of
            component_patch_meld_resolution_runtime.md). `Conduit._validate_pending()` calls this after the gate's
            own calls, so the owed check runs and publishes every verdict it decides.

        Contract:
            - RuntimeError when the Meld has no resolution conduit id or the spell no owning Book, before anything
              runs (as the deferred lane refuses).
            - Under the spell's rebuild window, then `spell._lock` - the order every producer takes - runs the pass
              (`_run_target_pass`: its SpellbookValidationError is P5's first shape), then reads the effective
              verdict (`_is_left_unresolved`: not valid is P5's second shape); either is reported after the spell is
              let go (`_raise_reported_failure`).
            - Changes neither `resolution_required` nor `resolution_complete`: the deferred lane owns them.
            - Records nothing on success: the verdicts the pass publishes settle the lineage through the
              RiskManager's announcement, which resolves the incident.

        Args:
            spell: The active version of a lineage with an owed full check.

        Returns:
            None.

        Raises:
            RuntimeError: No resolution conduit id, or the spell has no owning Book.
            SpellbookValidationError: The pass failed or left the verdict not valid; in a dynamic frame its first
                line names the lineage's `spell_broken` incident (the `validation_required` one converted in place).
            Exception: Whatever else the pass raises.

        Threading:
            Holds the spell's rebuild window and lock for the pass and the verdict read, as the gate does, and not for
            the report; the caller holds a creation-gate ticket of its conduit and no spell lock.
        """
        conduit_id = self._resolution_conduit_id
        if not conduit_id:
            raise RuntimeError("A full target pass requires a resolution conduit id.")
        spellbook = spell._spellbook
        if spellbook is None:
            raise RuntimeError("Spell has no owning Spellbook surface.")
        with self._rebuild_window(spell), spell._lock:
            failure = self._run_target_pass(spellbook, conduit_id, spell)
            unresolved = failure is None and self._is_left_unresolved(spell, conduit_id)
        if failure is not None or unresolved:
            self._raise_reported_failure(spell, conduit_id, failure)

    def _report_broken_spell(
            self,
            broken: Spell,
            *,
            consumer: Optional[Spell],
            failure_code: Optional[str],
            resolution_conduit_id: Optional[str],
            error: Optional[SpellbookValidationError],
            recorded_diagnostics: Optional[Sequence[SystemDiagnostic]] = None,
    ) -> SpellbookValidationError:
        """
        Record a check the gate found failing as the lineage's `spell_broken` incident, and build the error to raise.

        Purpose:
            The gate's producers (patch incidents_and_change_records_2026_12_15, lifecycle P; P3 the spell's own
            structural rerun, P4 a stale dependency's refresh, P5 the full check failing at resolution) all end here,
            so every gate failure in a dynamic frame is recorded once, the same way, and its error names what was
            recorded. The gate decides exactly what it decided before.

        Contract:
            - Automatic Meld (`_dynamic_environment` False): records nothing (Invariant 7) and returns today's error
              - `error` itself when given, else `SpellbookValidationError([broken])`.
            - Dynamic Meld: the protocol's steps 1-4 run in `_record_broken_spell`, which records the incident of the
              class itself or, when it fails only for classes it is built on, their incidents and one of the class
              pointing to them (#529). When it records nothing - a P5 failure that only restates a broken dependency
              and finds no incident to point to (C4) - today's error is returned unchanged.
            - Recorded: returns a new error whose first line (`preface`) names the incident and its Book, for
              example "'Mid' (spell_id ...) failed its structural check at this meld; incident inc-3 is open for it
              on Spellbook <id> (devops_list_incidents in a Nexus capability or codegen room)."; the report follows
              unchanged, its own first line second: `SpellbookValidationError([broken], preface=...)` without
              `error`, or with it rebuilt from
              `error.broken_spells` with the diagnostics it read (as the notch rebuilds its report), for the site to
              raise chained from `error`.
            - P5's diagnostics are the copies the site took with the class still held (`recorded_diagnostics`), or
              are read here, inside the best-effort block (`_recorded_diagnostics`), when it gave none: a read that
              fails - a registry or state cleaned by a frame teardown - cannot replace the check's own error.
            - Best-effort (Invariant 9): an error of steps 1-4, the diagnostics read included, is not raised.
              Today's error is returned with one note,
              "The incident for '<name>' (spell_id <id>) could not be recorded: <type>: <message>", naming `broken`
              (the text every producer uses) - `error` itself takes it when given.
            - Meld never reads an incident: the only incident datum kept is the id the open returned, for the
              preface.

        Args:
            broken: The spell whose check failed (the melded spell for P3 and P5, the dependency for P4).
            consumer: For P4, the melded spell whose walk refreshed `broken`; None for P3 and P5.
            failure_code: `IncidentManager.CAUSE_RESOLUTION_NOT_VALID` for P5; None for a structural failure.
            resolution_conduit_id: For P5, the conduit whose resolution failed: its recorded diagnostics give the
                root cause and the C4 test, and its Meld's Book takes the incident; None for P3 and P4.
            error: For P5's first shape, the target pass's own SpellbookValidationError; otherwise None.
            recorded_diagnostics: For P5, copies of the conduit's diagnostics taken with the class held, or None to
                read them here. The caller cleans them up.

        Returns:
            SpellbookValidationError: The error the site raises - `error` itself when nothing new was built.

        Raises:
            Nothing: a recording failure becomes a note.

        Threading:
            Runs under the spell's window and lock (P3), the dependency's (P4), or none (P5, whose causes it checks,
            each under its own). The IncidentManager's lock is a leaf and the RiskManager and registry reads take
            their own locks only, so no lock order changes.
        """
        if not self._dynamic_environment:
            return error if error is not None else SpellbookValidationError([broken])
        diagnostics: Sequence[SystemDiagnostic] = ()
        try:
            diagnostics = (recorded_diagnostics if recorded_diagnostics is not None
                           else self._recorded_diagnostics(broken, resolution_conduit_id))
            summary, head = self._broken_spell_texts(broken, consumer=consumer, failure_code=failure_code)
            recorded = self._record_broken_spell(
                broken, consumer=consumer, summary=summary, failure_code=failure_code, diagnostics=diagnostics,
            )
        except Exception as recording_error:  # best-effort (Invariant 9): the check's own error stays the one raised
            report = error if error is not None else SpellbookValidationError([broken])
            report.add_note(
                f"The incident for '{broken.spell_name}' (spell_id {broken.spell_id}) could not be recorded: "
                f"{type(recording_error).__name__}: {recording_error}"
            )
            return report
        if recorded is None:
            return error if error is not None else SpellbookValidationError([broken])
        incident_id, spellbook_id = recorded
        preface = (
            f"{head}; incident {incident_id} is open for it on Spellbook {spellbook_id} (devops_list_incidents in a "
            "Nexus capability or codegen room)."
        )
        if error is None:
            return SpellbookValidationError([broken], preface=preface)
        return SpellbookValidationError(error.broken_spells, system_diagnostics=diagnostics, preface=preface)

    def _record_broken_spell(
            self,
            broken: Spell,
            *,
            consumer: Optional[Spell],
            summary: str,
            failure_code: Optional[str],
            diagnostics: Sequence[SystemDiagnostic],
            checked: Optional[Set[str]] = None,
    ) -> Optional[Tuple[str, str]]:
        """
        Run the producer protocol's steps 1-4 for one failed gate check (lifecycle P).

        Contract:
            - Every other class the diagnostics find a fault in (`IncidentManager.fault_sources`) gets its own
              incident first, from its own check (`_open_causes`), whether or not `broken` has a fault of its own
              (#529, D25).
            - A P5 failure with no fault of `broken`'s own and such a cause records `broken` as
              `impacted_by_dependency`, pointing to the cause's `spell_broken` incident, converting what its key
              holds; nothing else is done for it. When no cause has an incident, the steps below run.
            - C4: a P5 failure whose ERROR diagnostics naming `broken` all restate a broken dependency
              (`_restates_broken_dependency`), with no incident to point to, records nothing - a dependent is never
              converted into a root by its root's breakage.
            - Step 1, the pin. P5 (`failure_code` RESOLUTION_NOT_VALID): this Meld's Book - the conduit whose
              resolution failed keeps its verdict, and with it the reason that holds the flag up, in that Book's
              bucket (melder_0's ruling of 2026-12-15); for an owned spell it is the owner Book, for a borrowed one
              the borrower's. P3 and P4: the lineage's owner Book (`SpellSystemStates.owner_spellbook_id`) or, when
              the registry records no owner, `broken`'s own Book (`broken._spellbook.id`; for P4 the dependency's)
              - never nothing (melder_0's ruling of 2026-12-15, the rule of every producer). The dependents: the
              registry's read-only
              walk (`dependents_of`) plus, for P4, the consumer's lineage, in sorted index-id order, each paired with
              its owner Book or, with none recorded, the pinned Book, and kept only when
              `RiskManager.lineage_has_open_reason(that Book, lineage)` holds, so an unaffected consumer is never
              named.
            - Step 2: `IncidentManager.open_broken_spell_incident` on the pinned Book, the root cause from
              `IncidentManager.root_cause_of(broken, diagnostics=..., failure_code=...)`, no change id, found by
              "meld", the Meld's conduit (when it has one).
            - Step 3, the post-open check: when the lineage has no open reason left in that Book, the IncidentManager
              is told it settled there (`LINEAGE_SETTLED_VALIDATED`), so no incident stays open without a reason
              (Invariant 2).
            - The managers are reached through this Meld's Book's frame (`dev_ops_manager`), on failure paths only.

        Args:
            broken: The spell whose check failed.
            consumer: The P4 consumer, or None.
            summary: The incident's one-line summary (`_broken_spell_texts`).
            failure_code: The code when no recorded error names one.
            diagnostics: The resolution conduit's recorded diagnostics (P5), else empty.
            checked: The spell ids whose checks this report has run, so none runs twice; None for a new report.

        Returns:
            Optional[Tuple[str, str]]: (incident id, pinned Book id), or None when nothing was recorded (C4).

        Raises:
            Exception: Whatever a manager or registry read, or a cause's check, raises; `_report_broken_spell` turns
                it into a note.
        """
        own_fault, cause_ids = IncidentManager.fault_sources(broken.spell_id, diagnostics)
        causes: List[Tuple[str, str, str]] = []
        if cause_ids:
            checked_ids = set() if checked is None else checked
            checked_ids.add(broken.spell_id)
            causes = self._open_causes(cause_ids, checked_ids)
        spell_system_states = broken._spell_system_states
        lineage_id = broken.spell_index.id
        # P5 is pinned to this Meld's Book: the conduit whose resolution failed holds that verdict - and the reason
        # that keeps the flag up - in this Book, so the post-open check finds it (melder_0's ruling of 2026-12-15);
        # for an owned spell this is the owner Book. A structural failure (P3, P4) is pinned to the lineage's owner
        # Book, or - when the registry records no owner - to the reported spell's own Book, so no incident is lost.
        if failure_code == IncidentManager.CAUSE_RESOLUTION_NOT_VALID:
            spellbook_id = self._spellbook.id
        else:
            owner_id = spell_system_states.owner_spellbook_id(lineage_id)
            spellbook_id = owner_id if owner_id is not None else broken._spellbook.id
        dev_ops_manager = self._spellbook._aetheric_frame.dev_ops_manager
        incident_manager = dev_ops_manager.incident_manager
        risk_manager = dev_ops_manager.risk_manager
        conduit_ids = (self._conduit_id,) if self._conduit_id is not None else ()
        if causes and not own_fault:
            pointed = incident_manager.open_impacted_by_dependency_incident(
                spellbook_id=spellbook_id, spell_index_id=lineage_id, causes=causes, change_id=None,
                found_by=IncidentManager.FOUND_BY_MELD, conduit_ids=conduit_ids,
            )
            if pointed is not None:
                return pointed, spellbook_id
        if self._restates_broken_dependency(broken, diagnostics):
            return None
        candidates = spell_system_states.dependents_of((lineage_id,))
        if consumer is not None:
            candidates = candidates | {consumer.spell_index.id}
        dependents: List[Tuple[str, str]] = []
        for dependent_id in sorted(candidates):
            dependent_owner_id = spell_system_states.owner_spellbook_id(dependent_id)
            dependent_book_id = dependent_owner_id if dependent_owner_id is not None else spellbook_id
            if risk_manager.lineage_has_open_reason(dependent_book_id, dependent_id):
                dependents.append((dependent_book_id, dependent_id))
        root_cause_code, root_cause_details = IncidentManager.root_cause_of(
            broken, diagnostics=diagnostics, failure_code=failure_code,
        )
        incident_id = incident_manager.open_broken_spell_incident(
            spellbook_id=spellbook_id,
            spell_index_id=lineage_id,
            spell_id=broken.spell_id,
            spell_name=broken.spell_name,
            summary=summary,
            root_cause_code=root_cause_code,
            root_cause_details=root_cause_details,
            change_id=None,
            found_by=IncidentManager.FOUND_BY_MELD,
            conduit_ids=conduit_ids,
            dependents=dependents,
        )
        # The post-open check: a settlement announced between the failed check and the open is applied now.
        if not risk_manager.lineage_has_open_reason(spellbook_id, lineage_id):
            incident_manager.on_lineage_settled(spellbook_id, lineage_id, RiskManager.LINEAGE_SETTLED_VALIDATED)
        return incident_id, spellbook_id

    def _open_causes(self, cause_ids: Sequence[str], checked: Set[str]) -> List[Tuple[str, str, str]]:
        """
        Give each class that a failed check found a fault in its own incident, and name where those incidents are.

        Contract:
            - A cause with no unresolved `spell_broken` incident is checked as its own check does
              (`_check_cause`), once per report (`checked`).
            - A cause this Book doesn't hold is left out.

        Args:
            cause_ids: The other classes' spell ids, in the order the findings name them.
            checked: The spell ids this report has checked; the ones it checks are added.

        Returns:
            List[Tuple[str, str, str]]: `_cause_keys(cause_ids)` after the checks.

        Raises:
            Exception: Whatever a cause's check or recording raises.

        Threading:
            Called with no spell's window or lock held: a cause's check takes the cause's own, one at a time (#531).
        """
        incident_manager = self._spellbook._aetheric_frame.dev_ops_manager.incident_manager
        for cause_id in cause_ids:
            cause = self._spellbook._spell_id_pool.get(cause_id)
            if cause is None or cause_id in checked:
                continue
            if all(incident_manager.broken_spell_incident_id(book_id, lineage_id) is None
                   for book_id, lineage_id, _name in self._cause_keys((cause_id,))):
                checked.add(cause_id)
                self._check_cause(cause, checked)
        return self._cause_keys(cause_ids)

    def _cause_keys(self, cause_ids: Sequence[str]) -> List[Tuple[str, str, str]]:
        """
        Name where each cause's incident can stand: this Meld's Book, then the Book that owns its lineage.

        Contract:
            - A resolution failure (P5) is pinned to the Book whose check failed, a structural one to the lineage's
              owner; both are named, in that order.
            - A cause this Book doesn't hold is left out. Reads only.

        Args:
            cause_ids: The causes' spell ids.

        Returns:
            List[Tuple[str, str, str]]: (Book id, lineage id, spell name), per cause in the given order.
        """
        keys: List[Tuple[str, str, str]] = []
        for cause_id in cause_ids:
            cause = self._spellbook._spell_id_pool.get(cause_id)
            if cause is None:
                continue
            lineage_id = cause.spell_index.id
            owner_id = cause._spell_system_states.owner_spellbook_id(lineage_id)
            keys.append((self._spellbook.id, lineage_id, cause.spell_name))
            if owner_id is not None and owner_id != self._spellbook.id:
                keys.append((owner_id, lineage_id, cause.spell_name))
        return keys

    def _check_cause(self, cause: Spell, checked: Set[str]) -> None:
        """
        Check a class that another class's check found a fault in, as its own check does, and record what it finds.

        Purpose:
            What the cause's incident says is what a check of the cause finds, whichever class was melded first
            (#529).

        Contract:
            - `_check_for_validation`, resolved in this Meld's Book. A cause that passes records nothing.
            - A failing one is recorded by the same protocol (`_record_broken_spell`): a structural failure as P3
              records it, a resolution failure as P5 does with the pass's diagnostics.
            - A cause whose pass can't run (PhaseExecutionError) or that reaches another thread's open late bind is
              left alone: its own check comes with its first meld, or with that bind. So is a cause that this thread is
              inside a meld of (a constructor that melds again): its window would wait for that very meld (#473).

        Args:
            cause: The class.
            checked: The spell ids this report has checked.

        Returns:
            None.

        Raises:
            Exception: Whatever else the check or the recording raises.

        Threading:
            The caller holds no spell's window or lock; the check holds the cause's own.
        """
        gate = cause._creation_gate
        if gate is not None and gate.calling_thread_is_inside():
            return
        try:
            self._check_for_validation(cause, self._spellbook, refresh_structural=False)
            return
        except SpellbookValidationError:
            pass
        except PhaseExecutionError:
            return
        except MeldExecutionError as error:
            if not error.late_bind_open:
                raise
            return
        structural = cause.is_broken
        failure_code = None if structural else IncidentManager.CAUSE_RESOLUTION_NOT_VALID
        conduit_id = self._resolution_conduit_id
        diagnostics = [] if structural else (self._copy_recorded_diagnostics(cause, conduit_id) or [])
        try:
            summary, _head = self._broken_spell_texts(cause, consumer=None, failure_code=failure_code)
            self._record_broken_spell(
                cause, consumer=None, summary=summary, failure_code=failure_code, diagnostics=diagnostics,
                checked=checked,
            )
        finally:
            for diagnostic in diagnostics:
                diagnostic.cleanup()

    def _broken_spell_texts(
            self,
            broken: Spell,
            *,
            consumer: Optional[Spell],
            failure_code: Optional[str],
    ) -> Tuple[str, str]:
        """
        Return the incident summary and the error preface's head for one failed gate check.

        Contract:
            - P4 (`consumer` given): "'<dep>' (spell_id <id>) failed its structural check while a meld of
              '<consumer>' refreshed it; <tail>" and "Cannot meld '<consumer>': its dependency '<dep>' (spell_id
              <id>) failed its structural check".
            - P5 (`failure_code` is `RESOLUTION_NOT_VALID`): "'<name>' (spell_id <id>) failed its full check at a
              meld: its resolution for conduit <resolution conduit id> is not valid; <tail>" and "'<name>' (spell_id
              <id>) failed its full check at this meld".
            - P3 otherwise: "'<name>' (spell_id <id>) failed its structural check at a meld; <tail>" and "'<name>'
              (spell_id <id>) failed its structural check at this meld".
            - The tail is `BROKEN_SPELL_TAIL` (Settled Choice 11). `_report_broken_spell` ends the head with the
              incident and its Book. Both are one line.

        Args:
            broken: The spell whose check failed.
            consumer: The P4 consumer, or None.
            failure_code: The failure code passed to the producer.

        Returns:
            Tuple[str, str]: (summary, preface head).
        """
        named = f"'{broken.spell_name}' (spell_id {broken.spell_id})"
        if consumer is not None:
            return (
                f"{named} failed its structural check while a meld of '{consumer.spell_name}' refreshed it; "
                f"{self.BROKEN_SPELL_TAIL}",
                f"Cannot meld '{consumer.spell_name}': its dependency {named} failed its structural check",
            )
        if failure_code == IncidentManager.CAUSE_RESOLUTION_NOT_VALID:
            return (
                f"{named} failed its full check at a meld: its resolution for conduit {self._resolution_conduit_id} "
                f"is not valid; {self.BROKEN_SPELL_TAIL}",
                f"{named} failed its full check at this meld",
            )
        return (
            f"{named} failed its structural check at a meld; {self.BROKEN_SPELL_TAIL}",
            f"{named} failed its structural check at this meld",
        )

    @staticmethod
    def _restates_broken_dependency(spell: Spell, diagnostics: Sequence[SystemDiagnostic]) -> bool:
        """
        Report whether a failed full check only restates a broken dependency (C4, settled by melder_0, 2026-12-15).

        Contract:
            - True when at least one ERROR diagnostic names the spell - as its `spell_id` or its `root_id` - and every
              ERROR diagnostic naming it carries a restating code (`SpellbookValidationError.RESTATING_CODES`:
              `broken_spell_in_dag`, `root_not_viable`): the spell fails only because a spell it depends on is broken,
              whose own incident explains it.
            - False when no ERROR diagnostic names it (a structural failure, or a visibility failure, which records
              its ERROR under the missing dependency's id) or one of its own does.
            - Reads only.

        Args:
            spell: The target of the failed check.
            diagnostics: The resolution conduit's recorded diagnostics.

        Returns:
            bool: True when the failure only restates a broken dependency.
        """
        naming = [
            diagnostic
            for diagnostic in diagnostics
            if diagnostic.severity is SystemDiagnosticSeverity.ERROR
            and spell.spell_id in (diagnostic.spell_id, diagnostic.root_id)
        ]
        return bool(naming) and all(
            diagnostic.code in SpellbookValidationError.RESTATING_CODES for diagnostic in naming
        )

    @staticmethod
    def _recorded_diagnostics(spell: Spell, resolution_conduit_id: Optional[str]) -> Sequence[SystemDiagnostic]:
        """
        Return what a conduit recorded for its resolution, for a P5 report.

        Contract:
            - The diagnostics of the conduit's resolution state in the spell's registry
              (`ConduitResolutionState.list_diagnostics()`: a new list of the state's own diagnostics, replaced by
              every run); an empty tuple for P3 and P4 (no conduit id) and for a conduit with no resolution state.
            - Called only by `_report_broken_spell`, on its dynamic path and inside its best-effort block: an
              automatic Meld reads nothing, so its failure paths read exactly what they read before 0.2.8335, and a
              read that fails becomes the report's note instead of replacing the check's own error (Invariant 9).

        Args:
            spell: The spell whose check failed; its registry holds the conduit's state.
            resolution_conduit_id: The conduit whose resolution failed (P5), or None.

        Returns:
            Sequence[SystemDiagnostic]: The recorded diagnostics.

        Raises:
            RuntimeError: If the registry or the state was cleaned (frame teardown).
        """
        if resolution_conduit_id is None:
            return ()
        resolution_state = spell._spell_system_states.get_conduit_resolution_state(resolution_conduit_id)
        if resolution_state is None:
            return ()
        return resolution_state.list_diagnostics()

    def _force_resolution_revalidation(
            self,
            spell: Spell,
            *,
            change_reason: SpellStateChangeReason = SpellStateChangeReason.contract_unvalidated,
    ) -> None:
        """
        Force resolution validity to gated so revalidation runs in this conduit.

        Contract:
            - No-op if resolution state is unavailable.
            - Uses root validity when the spell is the root blueprint.
            - Uses spell validity for non-root spells.

        Args:
            spell: Spell to mark for resolution revalidation.
            change_reason: Why the compiled resolution must be rebuilt. The
                gate's structural branch passes `structure_changed`; the default
                `contract_unvalidated` stays for a caller that gates a verdict for
                a contract change (Meld has none since its per-meld contract scan
                was retired, 2026-10-16).
        """
        spell_system_states = spell._spell_system_states
        conduit_id = self._resolution_conduit_id
        if not conduit_id:
            return

        resolution_state = spell_system_states.get_conduit_resolution_state(conduit_id)
        if resolution_state is None:
            return

        spell_id = spell.spell_index.selected_spell_id
        if spell_id is None:
            raise RuntimeError("SpellIndex.selected_spell_id is required for resolution revalidation.")
        use_root = self._get_spell_compiler_system().is_current_spell_phase5_root(
            spell
        )

        if use_root:
            resolution_state.set_root_validity(
                spell_id,
                SpellValidity.gated,
                change_reason=change_reason,
            )
        else:
            resolution_state.set_spell_validity(
                spell_id,
                SpellValidity.gated,
                change_reason=change_reason,
            )

    def _get_resolution_validity(
            self,
            spell: Spell,
            resolution_state: Optional[ConduitResolutionState],
    ) -> Optional[SpellValidity]:
        """
        Return the effective conduit-local validity for this spell.

        Some spells should be judged against root validity rather than
        spell-local validity when they are the root blueprint for the current
        conduit-local resolution graph. This helper hides that distinction so
        callers can ask for one effective validity answer without duplicating
        root-detection logic.
        """
        if resolution_state is None:
            return SpellValidity.unknown

        spell_id = spell.spell_index.selected_spell_id
        if spell_id is None:
            return SpellValidity.unknown
        if self._get_spell_compiler_system().is_current_spell_phase5_root(spell):
            return resolution_state.get_root_validity(spell_id)

        return resolution_state.get_spell_validity(spell_id)

    def _get_spell_compiler_system(self) -> "SpellCompilerSystem":
        """
        Return the compiler-system helper, creating it on first demand.

        Purpose:
            Keep the heavy compiler/validation foundation off the hot lesser-
            conduit path until one actual validation or root-check path needs
            it. The module import itself is also deferred to this point so
            `import meld` does not pull the compiler package eagerly.

        Contract:
            - Creates exactly one SpellCompilerSystem per Meld instance.
            - Reuses the same helper for subsequent accesses.

        Returns:
            SpellCompilerSystem: Lazily created compiler-system helper.
        """
        compiler_system = self._spell_compiler_system
        if compiler_system is not None:
            return compiler_system
        with self._lock:
            compiler_system = self._spell_compiler_system
            if compiler_system is None:
                from melder.aether.spellbook.spell_compiler.spell_compiler_system import (
                    SpellCompilerSystem,
                )

                compiler_system = SpellCompilerSystem()
                self._spell_compiler_system = compiler_system
        return compiler_system


    @property
    def hooks_modified(self) -> bool:
        """
        Report whether this runtime uses temporary hooks instead of its baseline.

        Contract:
            Includes a Space borrowing its owner's local map, not just callbacks
            registered directly here. This is a diagnostic read under the existing
            Meld lock; pool paths inspect the bool under their lease ownership.

        Returns:
            bool: True when pool return must restore the baseline reference.

        Raises:
            RuntimeError: The runtime has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return self._meld_hooks_modified

    def _bind_meld_hook_baseline(self, hooks: Dict[str, list[Callable[..., Any]]]) -> None:
        """
        Attach a trusted baseline during initialization or quiesced graduation.

        Args:
            hooks: Stable dictionary owned by the current normal root.

        Contract:
            Replaces both references and clears divergence; never edits either
            dictionary. The caller owns quiescence. Callback objects are borrowed.

        Returns:
            None.
        """
        self._baseline_meld_hooks = hooks
        self._meld_hooks = hooks
        self._meld_hooks_modified = False

    def _inherit_meld_hooks(self, source: Meld) -> None:
        """
        Capture an immediate owner's current hooks for a new or acquired Space.

        Args:
            source: Live owner Meld whose baseline and effective map are borrowed.

        Contract:
            A temporary owner map marks this runtime for restoration even though
            it has not registered local callbacks itself. Compare the captured
            references, so an owner switching sources cannot leave a false clean
            flag on a captured local map. Caller exclusively owns this new lease.

        Returns:
            None. No callback containers are copied and no callback is invoked.
        """
        self._baseline_meld_hooks = source._baseline_meld_hooks
        self._meld_hooks = source._meld_hooks
        self._meld_hooks_modified = self._meld_hooks is not self._baseline_meld_hooks

    def _reset_pooled_meld_hooks(self) -> None:
        """
        Restore temporary hook state after current-lease disposal has finished.

        Contract:
            Called only when the pool's bool check reports divergence. Uses the
            existing mutation lock, restores one reference and clears one bool.
            Does not clear borrowed maps or dispose callable objects. Hook edits
            must finish before a caller hands its scope back to the pool.

        Returns:
            None.
        """
        with self._lock:
            self._meld_hooks = self._baseline_meld_hooks
            self._meld_hooks_modified = False

    def register_meld_hooks(
            self,
            hooks: Dict[str, Any],
            *,
            create_local_hooks: bool = True,
            overwrite: bool = False,
    ) -> None:
        """
        Register validated Meld callbacks locally or in a normal root's baseline.

        Args:
            hooks: Meld event names mapped to a callable or list/tuple of callables.
            create_local_hooks: True copies the effective map for this runtime.
                False publishes into a normal root's stable shared baseline and
                selects that baseline for the caller. Lesser/Space shared writes
                are refused; use their normal root for lineage-wide changes.
            overwrite: False appends in order. True replaces the selected Meld
                map; an empty replacement clears its callbacks.

        Contract:
            Validates the whole batch before publication. Local maps stay isolated;
            shared maps retain identity so existing inheritors see changes. Shared
            publication replaces event lists under the existing lock. Readers keep
            current per-event semantics; a multi-event update is not an operation-
            wide snapshot. Callbacks never execute under the mutation lock.

        Returns:
            None. Empty additive input is a no-op.

        Raises:
            RuntimeError: Cleaned runtime or shared update from a lesser/Space.
            ValueError: Unknown Meld event name.
            TypeError: Invalid mapping or non-callable entries.
        """
        self.check_cleaned()
        if not isinstance(hooks, dict):
            raise TypeError("Meld hooks must be a dictionary of event names to callbacks.")
        # Cold mutation path: local import avoids introducing a bootstrap cycle.
        from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration

        additions: Dict[str, list[Callable[..., Any]]] = {}
        for name, value in hooks.items():
            if name not in SpellbookConfiguration._MELD_HOOK_NAMES:
                raise ValueError(f"Unknown Meld hook name: {name!r}")
            if callable(value):
                additions[name] = [value]
            elif isinstance(value, (list, tuple)) and all(callable(item) for item in value):
                additions[name] = list(value)
            else:
                raise TypeError(f"Meld hook '{name}' must be a callable or list/tuple of callables.")
        if not additions and not overwrite:
            return
        if create_local_hooks:
            self.set_meld_hooks(additions, create_local_hooks=True, overwrite=overwrite)
            return
        if self._conduit_id != self._resolution_conduit_id or self._spellspace_creations is not None:
            raise RuntimeError("Shared Meld hooks must be changed through the normal root conduit.")
        with self._lock:
            self.check_cleaned()
            if overwrite:
                self._baseline_meld_hooks.clear()
            for name, callbacks in additions.items():
                if callbacks:
                    self._baseline_meld_hooks[name] = self._baseline_meld_hooks.get(name, []) + callbacks
            self._meld_hooks = self._baseline_meld_hooks
            self._meld_hooks_modified = False

    def set_meld_hooks(
            self,
            hooks: Optional[Dict[str, list[Callable[..., Any]]]],
            *,
            create_local_hooks: bool = False,
            overwrite: bool = False,
    ) -> None:
        """
        Install a hook map used by Meld-level hook firing.

        Expected shape: { hook_name: [callables] }.
        When create_local_hooks is False, the supplied map is stored by
        reference (no copy). When True, a local copy is created so changes
        do not propagate to other conduits.

        Local mode behavior:
            - overwrite=False (default): incoming hooks are merged into the
              current effective hook map.
            - overwrite=True: incoming hooks replace the local map.

        Reference mode remains an internal installation operation, not a shared
        root publication API. Both modes track divergence for pool restoration.
        Uses the existing lock only on this mutation path. To publish a root
        update to existing inheritors, use register_meld_hooks with
        create_local_hooks=False. Local copying snapshots the source mapping
        because a root writer may replace shared event entries concurrently.
        Empty event lists are omitted so clearing keeps the native no-hooks
        fast-door guard available without another dispatch flag.

        Args:
            hooks: Trusted event lists, or None to install no effective hooks.
            create_local_hooks: False borrows this exact reference; True creates
                independent callback containers for this runtime.
            overwrite: In local mode, replace the effective map when True;
                otherwise append to a copy. Ignored for reference installation.

        Returns:
            None.

        Raises:
            RuntimeError: This Meld runtime has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            if not create_local_hooks:
                self._meld_hooks = hooks
                self._meld_hooks_modified = hooks is not self._baseline_meld_hooks
                return

            local_hooks: Dict[str, list[Callable[..., Any]]] = {}
            if not overwrite and self._meld_hooks:
                for name, hook_list in self._meld_hooks.copy().items():
                    if not hook_list:
                        continue
                    local_hooks[name] = list(hook_list)
            if hooks:
                for name, hook_list in hooks.items():
                    if not hook_list:
                        continue
                    if overwrite:
                        local_hooks[name] = list(hook_list)
                    else:
                        local_hooks.setdefault(name, []).extend(hook_list)
            self._meld_hooks = local_hooks
            self._meld_hooks_modified = True

    def _fire_meld_hooks(self, hook_name: str, *args: Any) -> None:
        """
        Invoke one meld-level hook list by name.

        This is the dispatcher for conduit-supplied meld hooks such as
        pre-resolve, activation, and post-resolve notifications. Hook failures
        are normalized into `HookExecutionError` so callers see one stable
        hook-failure contract instead of arbitrary raw exceptions.
        """
        meld_hooks = self._meld_hooks
        if meld_hooks is None:
            return
        hook_list = meld_hooks.get(hook_name)
        if not hook_list:
            return
        for hook in hook_list:
            try:
                hook(*args)
            except Exception as e:
                hook_name_str = getattr(hook, "__name__", repr(hook))
                raise HookExecutionError(hook_name, hook_name_str, e) from e


    def _normalize_spell_override(
            self,
            spell_override: Optional[Union[dict, list, tuple]]
    ) -> Optional[dict[str, Any]]:
        """
        Normalize the spell_override input into a consistent dictionary format.

        The **override payload** is intended to represent *per-call* constructor
        / factory overrides for a given meld operation. This helper converts the
        user-facing shapes into a uniform internal representation that can be
        consumed by the Meld runtime codegen layer.

        Supported input shapes
        ----------------------

        * None:
            - No overrides are supplied; returns None.

        * dict:
            - Treated as keyword-style overrides:
              {"param_name": value, "other_param": other_value}.
            - Empty dict payloads are normalized to None (no overrides).
            - Non-empty dict payloads are returned AS-IS (no copy): the
              payload is consumed read-only downstream, so the legacy
              defensive shallow copy was removed as a documented hot-path
              decision. Callers must not mutate a payload after passing it.

        * list / tuple:
            - Treated as **positional argument** overrides.
            - These are stored under the special key "__args__" so that the
              runtime can distinguish them from keyword overrides:
              {"__args__": [arg0, arg1, ...]}.

        Any more sophisticated interpretation (e.g. mixing positional and keyword
        semantics, or nested override structures) can be layered on later, but the
        MVP is deliberately simple and explicit.

        Args:
            spell_override:
                The raw override payload supplied by the caller. Must be one of:
                None, dict, list, or tuple.

        Returns:
            Optional[dict[str, Any]]:
                A normalized dictionary representation of the overrides, or
                None if no overrides were supplied.

        Raises:
            TypeError:
                If spell_override is not one of the supported shapes.
        """
        if spell_override is None:
            return None

        if isinstance(spell_override, dict):
            if not spell_override:
                return None
            # Hot path: the payload is consumed read-only downstream (the
            # split helper builds new dicts when it reshapes, targeting only
            # reads, executors consume the socket-keyed map), so the legacy
            # defensive shallow copy was one dict allocation per override
            # meld protecting against a mutation that never happens.
            return spell_override

        if isinstance(spell_override, (list, tuple)):
            return {"__args__": list(spell_override)}

        raise TypeError(
            "[MELD] spell_override must be a dict, list, or tuple."
        )

    # Resolution helpers
    # ----------------------------------------------------------------------
    @staticmethod
    def _check_spell_index_id_call(
            verb: str,
            spell_index_id: object,
            spell: Optional[object],
            spell_id: Optional[str],
            spellframe: Optional[object],
            binding_name: Optional[str],
    ) -> None:
        """
        Internal

        Refuse a meld call that names its target by `spell_index_id` the wrong way.

        Purpose:
            The one argument check of the three doors that take `spell_index_id=` - `Conduit.meld`,
            `SpellSpace.meld` and `Conduit.managed_spell_meld` (TASK-2026-11-28-meld_by_spell_index_id, GitHub
            #346) - run before anything is read.

        Contract:
            - An index id names its target on its own: any of `spell`, `spell_id`, `spellframe` and
              `binding_name` given beside it is refused with ValueError naming them.
            - A non-str id is refused with TypeError naming its type.
            - Pure check: reads nothing else and mutates nothing.

        Args:
            verb: The door's name, for the messages ("meld", "managed_spell_meld").
            spell_index_id: The index id the caller passed (not None).
            spell: The `spell` the caller passed.
            spell_id: The `spell_id` the caller passed.
            spellframe: The `spellframe` the caller passed.
            binding_name: The `binding_name` the caller passed.

        Returns:
            None.

        Raises:
            ValueError: If another selector is given with `spell_index_id`.
            TypeError: If `spell_index_id` is not a string.
        """
        if spell is None and spell_id is None and spellframe is None and binding_name is None:
            # The well-formed call returns here without building anything; only a refusal composes its message.
            if type(spell_index_id) is str:
                return
            raise TypeError(f"{verb} `spell_index_id` must be a string; got {type(spell_index_id).__name__}.")
        others = [
            name
            for name, value in (
                ("spell", spell),
                ("spell_id", spell_id),
                ("spellframe", spellframe),
                ("binding_name", binding_name),
            )
            if value is not None
        ]
        given = ", ".join(f"`{name}`" for name in others)
        raise ValueError(
            f"{verb} accepts `spell_index_id` alone, but {given} {'was' if len(others) == 1 else 'were'} also given. "
            "An index id names the index whose active version is melded, so pass it without another selector, or "
            "leave it out and name the target the other way."
        )

    def _resolve_spell(
            self,
            *,
            spell: Optional[Any],
            spell_name: Optional[str],
            spellframe: Optional[Any],
            binding_name: Optional[str],
    ) -> Spell:
        """
        Internal

        Resolve an Spell using either:

        1. A direct spell_id string (the SHA256 of the registered object's code), or
        2. A logical identity tuple derived from
           (spellframe | spell, binding_name).

        This is the main entry point used by meld(); it delegates to
        more specific helpers for each resolution strategy.

        Args:
            spell:
                If a string, treated as the canonical spell_id.
                Otherwise treated as a class/function/instance used when
                deriving the logical spell key.
            spell_name:
                Optional explicit spell name to use when deriving the
                logical identity key. When provided without an explicit
                spell or spellframe, this name is treated as the
                logical frame key for resolution.
            spellframe:
                Optional spellframe / Protocol / interface used as part of
                the DI identity. If None, the spell’s own type/name is
                used by the normalization helper.
            binding_name:
                Optional binding name to discriminate multiple spells
                registered under the same spellframe.

        Contract (GitHub #408):
            - A class passed as `spell`, or as `spellframe`, is answered only by itself, a version of it or what is
              bound under it: the address finds the spell, and another class of the same name is not taken
              (`_is_another_class`).

        Returns:
            Spell:
                The resolved spell configuration object.

        Raises:
            KeyError:
                If no spell can be resolved for the provided inputs, or only another class of the asked class's
                name is bound there.
            ValueError:
                If resolution key normalization receives no spell identity source.
            RuntimeError:
                If the Spellbook maps are internally inconsistent (e.g.
                a lookup key resolves to a SpellIndex that has no
                corresponding spell object).
        """
        # 1) string spell treated as spell_id (SHA)
        if isinstance(spell, str):
            return self._resolve_spell_by_id(spell)

        # 2) Everything else (frame_key, binding_key) path

        # Decide what we use as "spell" for name-based resolution:
        # - if we have a concrete spell object (class/function), use that
        # - else if we have a spell_name string and no spellframe, resolve by name
        # - else spell remains None and spellframe must be non-None
        spell_for_name = spell
        if spell_for_name is None and spell_name is not None and spellframe is None:
            frame_key, bind_key = SpellInputUtils.make_spell_key_from_parts(
                spellframe=None,
                spell_name=spell_name,
                binding_name=binding_name,
            )
            lookup_key = (frame_key, bind_key)
            return self._resolve_spell_by_lookup_key(lookup_key)
        if spell_for_name is None and spell_name is not None:
            spell_for_name = spell_name

        frame_key, bind_key = SpellInputUtils.normalize_spell_key(
            spell=spell_for_name,
            spellframe=spellframe,
            binding_name=binding_name,
        )

        lookup_key = (frame_key, bind_key)
        resolved = self._resolve_spell_by_lookup_key(lookup_key)
        asked = spellframe if spellframe is not None else spell
        if isinstance(asked, type) and self._is_another_class(resolved, asked):
            raise KeyError(
                f"[MELD] No spell found for {asked.__module__}.{asked.__qualname__}: what is bound at "
                f"frame='{frame_key}', binding='{bind_key}' is not that class. A lookup by class takes only the "
                "class it passes, or a version of it."
            )
        return resolved

    @staticmethod
    def _is_another_class(resolved: Spell, asked: type) -> bool:
        """
        Return whether the spell found at a class's name is not that class (GitHub #408).

        Contract:
            - False when the spell's index has served `asked`: the class itself, a version of it, or a Protocol
              it is bound under.
            - Otherwise a spell bound bare is another class, or a function called like it.
            - A spell bound under a frame is another class only when its index has served a class of the same
              name, so a string frame spelled like the asked class still reaches its differently named class.

        Args:
            resolved: The spell the address holds.
            asked: The class the lookup passed.

        Returns:
            bool: True when the lookup must find nothing.

        Raises:
            None.
        """
        index = resolved.spell_index
        if index._has_served_unless_cleaned(asked):
            return False
        return resolved.spellframe is None or bool(index._namesakes_unless_cleaned(asked.__name__))

    def _resolve_spell_by_id(self, spell_id: str) -> Spell:
        """
        Resolve a spell by its current canonical spell id.

        This is the direct-id lookup path for callers that already know the
        exact current spell_id and do not need logical frame/binding
        normalization.

        Threading:
            Takes no lock. The borrowed maps are walked as a one-step copy, so a link or a sever on another thread,
            which adds or removes a peer's map, can't fail the walk (#589).

        Args:
            spell_id:
                The spell's spell_id - the SHA256 of the registered object's code.

        Returns:
            Spell:
                The resolved spell configuration object.

        Raises:
            KeyError:
                If no spell with the given spell_id exists in either
                the local or contracted spell maps.
        """
        # Local spells
        pooled_spell = self._spell_id_pool.get(spell_id)
        if pooled_spell is not None:
            return pooled_spell

        # Local spells
        if spell_id in self._spells_by_id:
            return self._spells_by_id[spell_id]

        # Contracted spells (per-conduit maps), copied in one step: a link or a sever may change the map of them.
        for spell_map in list(self._contracted_spells_by_id.values()):
            if spell_id in spell_map:
                return spell_map[spell_id]

        raise self._missing_spell_id_error(spell_id)

    def _missing_spell_id_error(self, spell_id: str) -> KeyError:
        """
        Internal

        Build the KeyError a meld door raises for a spell_id no active version carries.

        Purpose:
            A spell_id names one version (owner ruling, 2026-10-17), and a meld builds only an active one, so a
            meld of a version a notch parked misses. The miss says so when it is that case, and names the
            version's SpellIndex and the meld that reaches the version the index has active
            (TASK-2026-11-28-meld_by_spell_index_id, GitHub #346).

        Contract:
            - The text opens "[MELD] No spell found with spell_id: <id>", as it always has.
            - When the id is a version this door's Book can see parked - its own (`_inactive_spells`) or a borrowed
              copy (`_inactive_contracted_spells`) - one sentence follows: "'<Name>' (spell_id <id>) is a parked
              version of SpellIndex <index id>, and a meld builds only an active version." and the remedy - meld
              `spell_index_id='<index id>'` when the index has an active version this Book can meld (its own, or
              borrowed through an index link), notch the version active (its own; the only remedy when its index
              has no active version), or wait for the lender's notch back (a granted version).
            - When it isn't parked but is a version of an index this Book has something of from a lender, one
              sentence says that this version itself isn't lent (`block`, too small a permission, or never
              borrowed; D90).
            - Returns the error; the caller raises it. Mutates nothing.

        Args:
            spell_id: The spell_id the active reads missed.

        Returns:
            KeyError: The error to raise.

        Threading:
            Runs only after the active reads missed, and takes no Book lock: one `dict.get` on the Book's parked
            map, a one-call snapshot of its parked borrowed maps, and the parked version's index read under that
            version's own lock (`Spell._spell_index_unless_cleaned`), so no lock edge is added on a path that may
            hold a conduit's or an index's ticket.
        """
        missing = f"[MELD] No spell found with spell_id: {spell_id}"
        spellbook = self._spellbook
        for held_copies in list(spellbook._held_back_contracted_spells.values()):
            held = held_copies.get(spell_id)
            if held is not None:
                return KeyError(f"{missing}. '{held.spell_name}' is on loan here, but its lender blocks it now.")
        parked = spellbook._inactive_spells.get(spell_id)
        borrowed = False
        if parked is None:
            for parked_copies in list(spellbook._inactive_contracted_spells.values()):
                parked = parked_copies.get(spell_id)
                if parked is not None:
                    borrowed = True
                    break
        if parked is None:
            for loaned in self._indexes_on_loan():
                if loaned._has_spell_unless_cleaned(spell_id):
                    return KeyError(
                        f"{missing}. It is a version of SpellIndex {loaned.id}, which is on loan here, but this "
                        "version isn't lent: one its lender blocks, or with less than the link asks, never is, and "
                        "one borrowed by its id brings no other version of its index."
                    )
            return KeyError(missing)
        spell_index = parked._spell_index_unless_cleaned()
        if spell_index is None:
            return KeyError(missing)
        index_id = spell_index.id
        if not borrowed:
            if index_id in spellbook._spell_indexes_by_id:
                remedy = (
                    f"Meld spell_index_id='{index_id}' for the version that index has active, or notch this one "
                    "active first."
                )
            else:
                remedy = "That index has no active version: notch this one active first."
        elif index_id in spellbook._contracted_indexes:
            remedy = (
                f"Meld spell_index_id='{index_id}' for the version that index has active; only the index's lender "
                "can notch this one active."
            )
        else:
            remedy = (
                "Its lender granted this version, not its index, so it is melded here again once the lender notches "
                "back to it."
            )
        return KeyError(
            f"{missing}. '{parked.spell_name}' (spell_id {spell_id}) is a parked version of SpellIndex {index_id}, "
            f"and a meld builds only an active version. {remedy}"
        )

    def _resolve_visible_version_by_id(self, spell_id: str) -> Spell:
        """
        Internal

        Resolve a spell_id to the exact version this door's Book can see: owned or borrowed, active or parked.

        Purpose:
            The spell_id lookup of the doors that build nothing - purge and the live-creation probes
            (STORY-2026-10-25-probe_and_purge_reach_every_version). A version keeps its objects while a notch has
            it parked, under its own spell_id in the creation stores, so these doors reach it there. The doors
            that build or hand out an object keep `_resolve_spell_by_id`, which answers active versions only.

        Contract:
            - First the active read, unchanged: `_resolve_spell_by_id` - the active pool, the active versions and
              each lender's active copies - lock-free.
            - On its KeyError, one read of the Book's four id maps under the Book lock
              (`Spellbook._find_visible_version`): the Book's own versions and its borrowed copies, active and
              parked.
            - A spell_id neither read finds re-raises the active read's KeyError, so its type and text are the
              ones every meld door raises: "[MELD] No spell found with spell_id: <id>".
            - Never builds, registers or mutates anything.

        Args:
            spell_id: The spell_id of the version - the SHA256 `bind` or `bind_inactive` returned.

        Returns:
            Spell: The version the spell_id names.

        Raises:
            KeyError: If no version this door's Book can see carries the spell_id.
            RuntimeError: If the Spellbook has been cleaned.

        Threading:
            The active read takes no lock. The miss path takes the Book lock alone, holds it only for its dict
            reads and releases it before returning, so a caller that goes on to take a store, slot or spell lock
            (purge) never holds the Book lock with it. Under the Book lock a version is in exactly one map, so a
            probe or purge racing a notch to or from its version finds it.
        """
        try:
            return self._resolve_spell_by_id(spell_id)
        except KeyError as missing:
            visible = self._spellbook._find_visible_version(spell_id)
            if visible is None:
                raise missing
            return visible

    def _resolve_probe_target(
            self,
            *,
            spell: Optional[Union[str, object]],
            spell_name: Optional[str],
            spellframe: Optional[Union[str, object]],
            binding_name: Optional[str],
    ) -> Spell:
        """
        Internal

        Discover the target of a door that builds nothing: purge, or a live-creation probe.

        Purpose:
            Keep the two spell identities apart (owner ruling, 2026-10-17): a spell_id names one version, every
            other selector names an index's active version. Only the doors that build nothing reach a version a
            notch parked; meld keeps `_resolve_spell`.

        Contract:
            - A str `spell` is a spell_id: the exact version this door's Book can see, its own or a borrowed copy,
              active or parked (`_resolve_visible_version_by_id`).
            - Any other selector - a class or function, a name, spellframe and binding name - goes through
              `_resolve_spell` unchanged, to the version an index has active.
            - Never builds, registers or mutates anything.

        Args:
            spell: A spell_id string, or a class/function reference; None when another selector names the target.
            spell_name: Optional logical name.
            spellframe: Optional spellframe / Protocol / frame key.
            binding_name: Optional binding name within that frame.

        Returns:
            Spell: The registered version the selector names.

        Raises:
            KeyError: If nothing this door's Book can see matches the selector.
            ValueError: If key normalization receives no identity source.
            RuntimeError: If a lookup map is inconsistent, or the Spellbook has been cleaned.

        Threading:
            As `_resolve_visible_version_by_id` for a spell_id; lock-free for every other selector.
        """
        if isinstance(spell, str):
            return self._resolve_visible_version_by_id(spell)
        return self._resolve_spell(
            spell=spell,
            spell_name=spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
        )

    def _resolve_spell_by_lookup_key(
            self,
            lookup_key: tuple[str, str],
    ) -> Spell:
        """
        Resolve a spell by normalized logical identity key.

        The lookup order is:

        1. local Spellbook maps
        2. contracted-conduit maps

        This method is the orchestration point for that two-layer search and is
        responsible for turning "not found anywhere" into one stable `KeyError`
        contract.

        Args:
            lookup_key:
                A tuple (frame_key, binding_name) produced by
                SpellInputUtils.normalize_spell_key or
                SpellInputUtils.make_spell_key_from_parts.

        Returns:
            Spell:
                The resolved spell configuration object.

        Raises:
            KeyError:
                If no spell can be resolved for the given key in either
                the local or contracted spell maps.
            RuntimeError:
                If a SpellIndex is found for the key, but the
                associated spell object is missing from the expected map.
        """
        frame_key, bind_key = lookup_key

        # 1) Local lookup
        local_spell = self._resolve_local_by_lookup_key(lookup_key)
        if local_spell is not None:
            return local_spell

        # 2) Contracted lookup
        contracted_spell = self._resolve_contracted_by_lookup_key(lookup_key)
        if contracted_spell is not None:
            return contracted_spell

        # 3) Not found anywhere
        raise KeyError(
            f"[MELD] No spell found for frame='{frame_key}', binding='{bind_key}'."
            f"{self._withheld_version_note(lookup_key)}"
        )

    def _indexes_on_loan(self) -> list["SpellIndex"]:
        """
        Every SpellIndex that this Book has something of from a lender: an index link, or a borrowed copy.

        Returns:
            list[SpellIndex]: The indexes that aren't cleaned, one more than once when several loans name it.

        Threading:
            Runs only on a miss. Copies each borrowed map in one step and takes no Book lock.
        """
        spellbook = self._spellbook
        indexes = list(spellbook._contracted_indexes.values())
        for loans in (spellbook._contracted_spells_by_id, spellbook._inactive_contracted_spells):
            for copies in list(loans.values()):
                indexes.extend(spell._spell_index_unless_cleaned() for spell in list(copies.values()))
        return [index for index in indexes if index is not None and not index._cleaned]

    def _withheld_version_note(self, lookup_key: tuple[str, str]) -> str:
        """
        Why a name may miss although something of its index is on loan: the lender's active version isn't lent.

        Args:
            lookup_key: The (frame_key, binding_name) that missed.

        Returns:
            str: A sentence to add to the miss, or "" when no index on loan serves that address.

        Threading:
            Runs only on a miss. See `_indexes_on_loan`.
        """
        spellbook = self._spellbook
        for held_copies in list(spellbook._held_back_contracted_spells.values()):
            for held in list(held_copies.values()):
                if held._key == lookup_key:
                    return (
                        f" This conduit has it on loan, but its lender blocks it now (spell_id {held.spell_id})."
                    )
        for spell_index in self._indexes_on_loan():
            signature = spell_index.binding_signature
            if signature is None or (signature[1], signature[2]) != lookup_key:
                continue
            selected = spell_index.selected_spell_id
            if any(
                selected in copies
                for loans in (spellbook._contracted_spells_by_id, spellbook._inactive_contracted_spells)
                for copies in list(loans.values())
            ):
                continue
            return (
                f" This conduit has it on loan, but not the version its lender has active (spell_id {selected}). "
                "A version that its lender blocks, or with less than the link asks, isn't lent, and a version borrowed "
                "by its id doesn't follow a notch. The lender can notch a lent version active."
            )
        return ""

    def _resolve_local_by_lookup_key(
            self,
            lookup_key: tuple[str, str],
    ) -> Optional[Spell]:
        """
        Attempt local Spellbook resolution for one logical lookup key.

        Args:
            lookup_key:
                The logical identity key (frame_key, binding_name).

        Returns:
            Optional[Spell]:
                The resolved spell object if found locally, otherwise
                None.

        Raises:
            RuntimeError:
                If a SpellIndex is found in the local lookup map but
                the owned spell map does not contain the corresponding
                spell object, also once nothing is changing the maps.

        Threading:
            Takes no lock while the maps agree. A writer takes a spell out before its name, so a name with no spell
            behind it is read again under the Book lock, which every writer holds: then it is gone, or it has a spell
            (GitHub #618).
        """
        spell_index = self._lookup_owned_spells.get(lookup_key)
        if spell_index is None:
            return None

        result = self._owned_spells.get(spell_index)
        if result is None:
            with self._spellbook._lock:
                spell_index = self._lookup_owned_spells.get(lookup_key)
                if spell_index is None:
                    return None
                result = self._owned_spells.get(spell_index)
                if result is None:
                    raise RuntimeError(
                        f"[MELD] Local SpellIndex {spell_index} resolved for key "
                        f"{lookup_key}, but no spell object found."
                    )

        return result

    def _resolve_contracted_by_lookup_key(
            self,
            lookup_key: tuple[str, str],
    ) -> Optional[Spell]:
        """
        Attempt contracted-conduit resolution for one logical lookup key.

        This is the borrower/provider lookup path. It iterates through the
        per-conduit contracted maps until it finds a matching SpellIndex and
        then resolves that index back to the concrete spell object.

        Args:
            lookup_key:
                The logical identity key (frame_key, binding_name).

        Returns:
            Optional[Spell]:
                The resolved spell object if found among contracted
                spells, otherwise None.

        Raises:
            RuntimeError:
                If a contracted lookup map resolves a SpellIndex but:
                  * the spell map does not contain a spell object for
                     the resolved SpellIndex, also once nothing is changing the maps.

        Threading:
            Takes no lock while the maps agree. The borrowed maps are walked as a one-step copy, so a link or a sever on
            another thread, which adds or removes a peer's map, can't fail the walk (#589). A writer takes a spell out
            before its name, so a name with no spell behind it, a loan taken back between the two reads, is read again
            under the Book lock, which every writer holds (GitHub #618).
        """
        # If contracted lookup maps exist, we expect contracted spell maps
        # to exist as well. We only enforce this when we actually find a hit.
        for conduit_id, lookup_map in list(self._lookup_contracted_spells.items()):
            spell_index = lookup_map.get(lookup_key)
            if spell_index is None:
                continue

            spell_map = self._contracted_spells.get(conduit_id)
            if spell_map is None:
                continue
            result = spell_map.get(spell_index)
            if result is None:
                with self._spellbook._lock:
                    lookup_map = self._lookup_contracted_spells.get(conduit_id)
                    spell_map = self._contracted_spells.get(conduit_id)
                    spell_index = None if lookup_map is None else lookup_map.get(lookup_key)
                    if spell_index is None or spell_map is None:
                        continue
                    result = spell_map.get(spell_index)
                    if result is None:
                        raise RuntimeError(
                            f"[MELD] SpellIndex {spell_index} resolved for key "
                            f"{lookup_key} in conduit '{conduit_id}', but no "
                            f"spell object found."
                        )

            return result

        return None

    @staticmethod
    def _execute_hooks(
            hooks: Optional[Sequence[Callable[..., Any]]],
            phase: str,
    ) -> None:
        """
        Execute lifecycle hooks (e.g., pre-cast, post-cast) that do **not** take
        an instance context (zero-argument callables).

        Args:
            hooks (List[Callable]): The list of functions to execute.
            phase (str): The name of the lifecycle phase (for error reporting).

        Returns:
            None.

        Raises:
            HookExecutionError: Wraps any exception raised by a hook during execution.
        """
        if not hooks:
            return
        for hook in hooks:
            try:
                hook()
            except Exception as e:
                hook_name = getattr(hook, "__name__", repr(hook))
                raise HookExecutionError(phase, hook_name, e) from e

    @staticmethod
    def _execute_activation_hooks(
            hooks: Optional[Sequence[Callable[..., Any]]],
            instance: Any,
    ) -> None:
        """
        Execute activation hooks, passing the resolved component instance as context.

        Each activation hook is expected to accept at least one positional
        argument: the instance being activated.

        Args:
            hooks (List[Callable]): The list of functions to execute.
            instance (Any): The resolved component instance.

        Returns:
            None.

        Raises:
            HookExecutionError: Wraps any exception raised by a hook during execution.
        """
        if not hooks:
            return
        for hook in hooks:
            try:
                hook(instance)
            except Exception as e:
                hook_name = getattr(hook, "__name__", repr(hook))
                raise HookExecutionError("activation", hook_name, e) from e
