from typing import TYPE_CHECKING, Optional, Dict, Any, Callable, ClassVar, Union

from melder.aether.conduit.meld.meld import Meld
from melder.aether.spellbook.existence.existence import Existence

if TYPE_CHECKING:
    from melder.aether.conduit.creations.conduit_creations import ConduitCreations
    from melder.aether.conduit.creations.creations import Creations
    from melder.aether.conduit.creations.cluster_creations import ClusterCreations
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.spellbook.spell import Spell


class ConduitMeld(Meld):
    """
    Concrete conduit-facing meld front door.

    Purpose:
        Own the conduit-caller runtime storage surface while reusing the shared
        lookup, validation, and compiler logic in the abstract `Meld` base.

    Contract:
        - Uses one conduit-owned `ConduitCreations` store for caller-local
          `unique_per_conduit` and `many` storage.
        - Uses the shared store each broad-lived existence names: the Spell
          owner's `owner_creations` for `unique`, the lineage-root store
          (`_root_creations`) for `unique_per_conduit_lineage`, and the
          cluster's team store (`_cluster_creations.resolved_store()`, served
          while the cluster has an elected leader) for
          `unique_per_conduit_cluster`.
        - Rejects `requires_spellspace_request` spells because the conduit door
          is not allowed to fabricate request-local spellspace scope.
        - Never owns spellspace-local `Creations`; that boundary belongs to
          `SpellSpaceMeld`.

    Owned State:
        None of its own. `__slots__` is deliberately empty - the creation-store
        surface (`_conduit_creations`, `_root_creations`, `_cluster_creations`,
        `_spellspace_creations`) is constructed and cleaned on the base `Meld`.
        This door adds behaviour, not storage.

    Threading:
        Inherits the base door's concurrency posture, including the
        epoch-guarded fast-door registry. Hot path under free-threaded 3.14t.

    Lifecycle / Cleanup:
        Constructed by `Conduit.__init__` and cleaned as part of conduit
        teardown; the stores it reads are torn down by the base.

    Registration:
        MELDER KERNEL - guarded. Constructed only inside `Conduit.__init__`;
        never user-instantiated and never bindable.

    Subsystem Context:
        One of the two concrete doors over the abstract `Meld` core, paired
        with `SpellSpaceMeld`. This is the door `Conduit.meld(...)` reaches.
        All shared lookup, validation, and compiler logic stays on the base, so
        the two doors differ ONLY in which creation stores they route to.

    System Context:
        The refusal in the contract above is the load-bearing behaviour. A
        `requires_spellspace_request` spell asks for request-local scope, and
        this door has no spellspace to give it. It could invent one - and that
        is precisely what must not happen, because the caller would receive an
        instance whose lifetime silently disagrees with its declared
        `Existence`. Refusing keeps the scoping model honest: a spellspace-scoped
        instance is reachable only through a leased `SpellSpace`, which refuses
        to meld once it is released to its pool. (Corrected 2026-09-28: this said
        the space checks that it is the ACTIVE spellspace; there is no such
        check.) The store split it does own is the ordinary case: caller-local
        existences (`unique_per_conduit`, `many`) use the conduit's own store,
        while broader-lived ones resolve against shared storage - the Spell
        owner's store for `unique`, the lineage root's for
        `unique_per_conduit_lineage`, the cluster's team store for
        `unique_per_conduit_cluster` - so peers in a cluster or lineage
        genuinely observe the same instance.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Concrete conduit-facing meld front door. Melder kernel machinery: read
        it to understand the runtime, do not drive it directly.
    """

    # The creation-store surface (`_conduit_creations` / `_root_creations` /
    # `_cluster_creations` / `_spellspace_creations`) and its construction +
    # cleanup live on the base `Meld`. This door adds no store slots of its own.
    __slots__: list[str] = []

    def __init__(
            self,
            *,
            conduit_creations: "ConduitCreations",
            spellbook: "Spellbook",
            conduit_id: Optional[str] = None,
            resolution_conduit_id: Optional[str] = None,
            dynamic_environment: bool = False,
            meld_hooks: Optional[Dict[str, list[Callable[..., Any]]]] = None,
    ) -> None:
        """
        Initialize one conduit-facing meld front door.

        The creation-store surface lives on the base `Meld`; this door only
        forwards its conduit-owned registry as `conduit_creations`. The base
        defaults `_root_creations` to it (repointed for lessers by `Conduit`),
        and leaves `_cluster_creations` (the cluster facade) and
        `_spellspace_creations` (None on the conduit path) to be assigned / left
        post-construction.

        Args:
            conduit_creations:
                Conduit-owned live creation registry used for caller-local
                `unique_per_conduit` and `many` storage.
            spellbook:
                Spellbook providing the shared lookup and spell metadata maps.
            conduit_id:
                Identity of the conduit using this front door.
            resolution_conduit_id:
                Identity used for per-conduit resolution-state lookups. Lesser
                conduits typically pass the root conduit id here.
            dynamic_environment:
                True when the owning conduit runs in dynamic mode.
            meld_hooks:
                Optional conduit-owned meld hook mapping.

        Returns:
            None.
        """
        super().__init__(
            spellbook=spellbook,
            conduit_id=conduit_id,
            resolution_conduit_id=resolution_conduit_id,
            dynamic_environment=dynamic_environment,
            meld_hooks=meld_hooks,
            conduit_creations=conduit_creations,
        )

    def cleanup(self) -> None:
        """
        Release conduit-facing state.

        The creation-store references now live on the base `Meld`, which drops
        them (and the rest of the shared core) under its own lock.

        Returns:
            None.
        """
        super().cleanup()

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
        Retire a target's creations through the authorized conduit store.

        Purpose:
            Own conduit-specific purge orchestration alongside this door's
            existing conduit-specific resolution behavior.

        Contract:
            - Shared discovery returns the existing registered definition; a
              spell_id names one version - this conduit's Book's own or a borrowed
              copy, active or parked - so a version a notch parked is purged from
              the store its existence selects without a notch back
              (STORY-2026-10-25-probe_and_purge_reach_every_version).
            - `_get_purge_creations` applies conduit lifetime/authority rules.
            - The chosen Creations performs synchronized removal and disposal.
            - No SpellSpace is inferred, entered, or cleared by this door.
            - Registrations and compiled contexts remain available for re-meld.

        Args:
            spell: Canonical id string, class/function reference or application instance.
            spell_name: Optional logical name forwarded by the public facade.
            spellframe: Optional frame/type for ordinary binding discovery.
            binding_name: Optional binding name within the selected frame.
            purge_all: True retires the full target entry. False requires an
                instance and retires only that object from the selected store.

        Returns:
            int: Removed creation count, or zero for an empty authorized entry.

        Raises:
            ValueError: If no usable selector is supplied, or False has no instance.
            KeyError: If no version this conduit can see carries the spell_id, or
                normal meld discovery cannot find the target.
            TypeError: If purge_all is not a bool.
            RuntimeError: If cleaned, a cluster has no elected leader, the caller
                lacks the required local/root/leader authority, or a `unique`
                version has no owner store.
            ExceptionGroup: Disposal failures after selected entries are removed.

        Threading / Lifecycle:
            Creations uses the same writer locks as construction and releases
            them before disposal. Existing caller references are not revoked;
            in-flight later registrations are outside this retirement operation.
        """
        target_spell = self._resolve_purge_spell(
            spell=spell,
            spell_name=spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
            purge_all=purge_all,
        )
        creations = self._get_purge_creations(target_spell)
        return creations.purge(
            target_spell,
            purge_all=purge_all,
            creation=spell if not purge_all else None,
        )

    def _get_purge_creations(self, spell: Spell) -> Creations:
        """
        Select and authorize the conduit store for one discovered definition.

        Contract:
            - Many and per-conduit lifetimes use this caller's local store.
            - Unique uses the Spell owner, lineage uses this lineage's root,
              and cluster uses the cluster's team store.
            - Shared-store purge requires the actual `_conduit_id` to hold the
              authority: to own the store for unique and lineage, and to be the
              elected leader recorded on the cluster facade for cluster (the
              team store belongs to the cluster, so its owner id is the
              cluster's, 0.2.8237). A lesser's `_resolution_conduit_id` grants no
              authority.
            - SpellSpace lifetime is refused even when a space is active.
            - A `unique` version with no owner store - its owner stamp failed when
              its Book was conjured, which the conjure logged - is refused with a
              RuntimeError naming it (R6 of
              STORY-2026-10-25-probe_and_purge_reach_every_version); until then the
              store read raised AttributeError.
            - A managed spell (`Existence.managed_spell_quantity`) uses this
              caller's own store, where `Creations.purge` returns 0 for it: its
              objects live in a pool, and purge is not part of the managed design
              (2026-10-15), so there is nothing to authorize.
            - Does not remove entries, take creation locks, or invoke callbacks.

        Args:
            spell: Existing definition obtained through this door's discovery.

        Returns:
            Creations: Existing store that this conduit may purge (a
                `ConduitCreations` except for the cluster's team store).

        Raises:
            RuntimeError: If the lifetime is unsupported here, the cluster is
                inert, the caller is not the required owner/root/leader, or a
                `unique` version has no owner store.

        Lifecycle:
            Uses current ownership/store references on every call. Ownership
            transfer, election and terminal cleanup keep their existing
            coordination requirements; this helper does not cache authority.
        """
        existence = spell.existence
        if existence in (Existence.many, Existence.unique_per_conduit, Existence.managed_spell_quantity):
            return self._conduit_creations
        if existence is Existence.unique_per_spell_space:
            raise RuntimeError(
                f"Cannot purge spell '{spell.spell_name}' from a conduit; "
                "call purge on the specific SpellSpace."
            )
        creations: Creations
        if existence is Existence.unique:
            creations = spell._owner_creations
            if creations is None:
                raise RuntimeError(
                    f"Cannot purge spell '{spell.spell_name}' ({spell.spell_id}): it has no owner store, so "
                    "nothing was ever stored for it. Its owner stamp failed when its Book was conjured (the "
                    "conjure logged the error). Dispose it with cleanup_spell and bind it again."
                )
            authority = "spell-owning conduit"
            authority_conduit_id = creations.owner_conduit_id
        elif existence is Existence.unique_per_conduit_lineage:
            creations = self._root_creations
            authority = "lineage root conduit"
            authority_conduit_id = creations.owner_conduit_id
        elif existence is Existence.unique_per_conduit_cluster:
            # The team store belongs to the cluster (0.2.8237), so its owner id is
            # the cluster's; the elected leader recorded on the facade holds the
            # purge authority.
            creations = self._cluster_creations.resolved_store()
            authority = "elected cluster leader"
            authority_conduit_id = self._cluster_creations.leader_conduit_id
        else:
            raise RuntimeError(f"Unsupported purge existence: {existence!r}.")
        if self._conduit_id != authority_conduit_id:
            raise RuntimeError(
                f"Cannot purge spell '{spell.spell_name}' ({spell.spell_id}) "
                f"from conduit '{self._conduit_id}'; the {authority} "
                f"'{authority_conduit_id}' must call purge."
            )
        return creations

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
            straight into the id-string fast lane below. All other entry
            modes are keyword-only.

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

        Contract:
            - Rejects spells that require a spellspace-local request context.
            - Refuses non-resolvable registrations before overrides, validation, hooks or execution.
              Only admitted immutable True versions can populate the success-only warm door.
            - Routes `unique_per_conduit` and `many` through the caller
              conduit's `ConduitCreations`.
            - Routes broader-lived existences through their shared stores:
              the Spell owner's `owner_creations` for `unique`, the lineage
              root for `unique_per_conduit_lineage`, the cluster's team store
              for `unique_per_conduit_cluster`.
            - Reuses the shared validation, resolution, and hook machinery
              provided by `Meld`.
            - Warm id-string melds may take the guarded fast meld door: after
              one successful normal-lane meld in non-dynamic, no-hooks,
              no-override posture, later identical requests execute through a
              memoized `(spell, context, epoch, existing-object flag)` entry validated
              per call by live guards (door-epoch compare covering the
              spell-level chokepoints, context identity, spellbook
              validation flag), with the executor read
              per hit through the live context slot so phase-11 hot-swapped
              doors are always honored. Any guard miss falls back to this
              normal lane and rebuilds the entry on success, so fast-lane
              results are always identical to normal-lane results.
            - An id-string meld with a non-empty dict override payload uses
              the same entry and guards and calls the live override door
              (2026-09-26); the full lane's override branch also builds the
              entry when the spell holds no mutation override. List/tuple
              payloads and empty dicts always take the full lane.
            - A warm plain id-string meld of an existing-object spell (entry
              flag set when the entry is built) returns the spell's
              `user_created_object` without calling the existing-creation door
              (2026-09-26); that door returns the same slot, so results are
              identical. Override payloads on an existing object still reach
              the override door and its refusal.
            - Name and class melds mint the second registry (2026-09-27): a
              successful meld of the shape `meld(None, spell_name="Name")`
              or `meld(Cls)` (no spellframe, no binding_name; classes only,
              never instances or callables) stores the same entry under
              `_fast_input_doors["Name"]` or `_fast_input_doors[Cls]` on
              the same two success arms. This door never reads that
              registry; the public front doors do, with this lane's guards,
              and fall back here on any miss.

        Returns:
            Optional[Any]:
                The resolved component instance (either reused or newly created)
                after all pre-/activation-/post-hooks have executed.

        Raises:
            MeldExecutionError:
                If the selected registration declares resolvable=False.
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
        # 1) Resolve the spell object from the Spellbook / SpellIndex.
        target_spell: Optional[Spell] = None
        fast_door_key: Optional[str] = None
        fast_input_key: Optional[Union[str, type]] = None
        if isinstance(spell, str):
            if spell_override is None:
                # Fast meld door: success-only memoized warm lane for id-string
                # melds. Every guard below is a live read of state maintained by
                # existing invalidation chokepoints, so a hit has zero staleness
                # window; any failed guard falls through to the normal lane,
                # which rebuilds the entry in place after it succeeds.
                fast_entry = self._fast_meld_doors.get(spell)
                if fast_entry is not None:
                    (
                        door_spell,
                        captured_context,
                        captured_epoch,
                        existing_object_entry,
                    ) = fast_entry
                    fast_executor = None
                    try:
                        # Guard ladder (live reads only):
                        # - meld-hooks map read live because it is shared by
                        #   reference and may be mutated in place
                        # - the door epoch replaces the old per-flag reads
                        #   (hook gate, switch fast_state, resolution flag):
                        #   every spell-level invalidation chokepoint bumps
                        #   `Spell._door_epoch`, so one int compare covers
                        #   them with one shared-object hop instead of three
                        #   (measured pure-door inflation 2.6x/4.2x at
                        #   threads=3/5 from shared-line traffic)
                        # - context identity covers context replacement (all
                        #   replacement funnels through
                        #   Spell._cleanup_creation_context, which also bumps)
                        # - the spellbook-wide validation flag stays a live
                        #   read: it is not a per-spell chokepoint
                        if (
                            not self._meld_hooks
                            and door_spell._door_epoch == captured_epoch
                            and door_spell._creation_context is captured_context
                            and not self._spellbook._spellbook_validation_required
                        ):
                            # The executor slot is read through the live
                            # context PER HIT, never captured in the entry:
                            # phase-11 hydration hot-swaps this slot in place
                            # on first execution (cold door -> hot door), and
                            # a captured reference would pin the cold-door
                            # wrapper forever.
                            fast_executor = (
                                captured_context
                                ._no_overrides_instance_executor
                            )
                    except AttributeError:
                        # Lifecycle-ambiguous read: a cleaned spell/switch/
                        # context has deleted slots. Treat as a guard miss so
                        # the normal lane produces the canonical error or
                        # rebuilds.
                        fast_executor = None
                    if fast_executor is not None:
                        # Instance-only door: no (instance, created) tuple is
                        # allocated and discarded on the warm fast lane.
                        if existing_object_entry:
                            # Existing object (2026-09-26): the door's whole
                            # body is this read, so it is done here without
                            # the door frame (unguarded, as in the door).
                            instance = door_spell.user_created_object
                        else:
                            instance = fast_executor(self)
                        if self._spellbook._cache_emit_required:
                            self._spellbook._emit_cache_file_if_required()
                        return instance
            elif type(spell_override) is dict and spell_override:
                # Override fast lane (2026-09-26): a non-empty dict payload
                # rides the same entry and guard ladder as the plain lane
                # above and calls the live override door. The full lane's
                # normalization returns such payloads as-is, and every gate
                # it would run is immutable per version or covered by these
                # guards (see `Meld._fast_meld_doors`). List/tuple payloads
                # and empty dicts need normalization: full lane.
                fast_entry = self._fast_meld_doors.get(spell)
                if fast_entry is not None:
                    (
                        door_spell,
                        captured_context,
                        captured_epoch,
                        _existing_object_entry,
                    ) = fast_entry
                    fast_executor = None
                    try:
                        if (
                            not self._meld_hooks
                            and door_spell._door_epoch == captured_epoch
                            and door_spell._creation_context is captured_context
                            and not self._spellbook._spellbook_validation_required
                        ):
                            # Read per hit: hydration swaps the slot in place.
                            fast_executor = captured_context._overrides_executor
                    except AttributeError:
                        # Cleaned spell/context: guard miss; the full lane
                        # produces the canonical error or rebuilds.
                        fast_executor = None
                    if fast_executor is not None:
                        instance = fast_executor(self, spell_override)[0]
                        if self._spellbook._cache_emit_required:
                            self._spellbook._emit_cache_file_if_required()
                        return instance
            fast_door_key = spell
            # Hot path: inline the dominant spell-id-pool hit so warm id-string
            # melds resolve with one dict read instead of one helper frame.
            target_spell = self._spell_id_pool.get(spell)
            if target_spell is None:
                target_spell = self._resolve_spell_by_id(spell)
        else:
            # Name/class registry key (2026-09-27): the two user shapes the
            # public front doors serve warm. Only str names and classes
            # (an instance would be keyed per object and kept alive).
            if spellframe is None and binding_name is None:
                if spell is None:
                    if type(spell_name) is str:
                        fast_input_key = spell_name
                elif spell_name is None and isinstance(spell, type):
                    fast_input_key = spell
            input_resolution_cache = self._input_resolution_cache
            cache_key = (spell_name, spell, spellframe, binding_name)
            try:
                cached_spell_id = input_resolution_cache.get(cache_key)
            except TypeError:
                # Unhashable spell/spellframe input: SKIP the cache entirely
                # (id-reuse aliasing fix, 2026-07-12). Raw id() keys outlive
                # their objects - CPython reuses a dead object's address, so
                # a later unhashable input could HIT the dead entry and meld
                # the wrong spell. Unhashable inputs are the rare lane
                # (classes/strings/Protocols all hash), so resolving them
                # uncached every call is the safe, cost-free answer.
                cache_key = None
                cached_spell_id = None
            if cached_spell_id is not None:
                target_spell = self._spell_id_pool.get(cached_spell_id)
                if target_spell is None:
                    try:
                        target_spell = self._resolve_spell_by_id(cached_spell_id)
                    except KeyError:
                        target_spell = None
            if target_spell is None:
                target_spell = self._resolve_spell(
                    spell=spell,
                    spell_name=spell_name,
                    spellframe=spellframe,
                    binding_name=binding_name,
                )
                if cache_key is not None:
                    self._remember_resolution(cache_key, target_spell.spell_id)
        # Capability is immutable per version; a rejected target can never mint a warm door.
        if not target_spell._resolvable:
            self._raise_non_resolvable_registration(target_spell)
        # 2) Caller overrides replace the stored mutation override payload.
        # Hot path: read the owned slot directly instead of paying the
        # `mutation_override` property descriptor per meld.
        if spell_override is None:
            override_map = target_spell._mutation_override
        else:
            override_map = self._normalize_spell_override(spell_override)

        # 3) SpellSystemState / SpellValidity gate + lazy revalidation.
        if self._spellbook._spellbook_validation_required:
            self._ensure_lineage_resolvable(target_spell, override_map)
        if target_spell.resolution_required:
            self._ensure_runtime_resolution_ready(target_spell)
        # After the checks that were owed, because they say anew whether the spell needs a spell space. Until 0.2.8362
        # the mark of an older check could decide (GitHub #471).
        if target_spell.requires_spellspace_request:
            raise RuntimeError(
                "{0} must be built from a spellspace.".format(
                    self._describe_spellspace_request_target(target_spell),
                )
            )

        meld_hooks = self._meld_hooks
        spell_hooks_enabled = target_spell._hooks_enabled
        # Captured BEFORE execution: if any invalidation chokepoint bumps the
        # epoch while this meld is executing, the entry built below carries
        # the pre-bump value, so the next fast-door attempt misses and
        # rebuilds instead of trusting a stale posture.
        door_epoch_at_entry = target_spell._door_epoch
        if not (meld_hooks or spell_hooks_enabled):
            # Dynamic spells carry their spell-index gate. They admit the
            # index ticket BEFORE reading the context and hold it through
            # execution, so a rebuild window cannot clean or replace the
            # context under this meld (2026-09-26). Automatic spells take the
            # unchanged lock-free lane below.
            creation_gate = target_spell._creation_gate
            if creation_gate is None:
                if target_spell._creation_context_switch.fast_state >= 2:
                    creation_context = target_spell._creation_context
                else:
                    creation_context = target_spell._get_or_build_creation_context()
                if creation_context is None:
                    raise RuntimeError("Spell returned no live CreationContext.")
            # Hot path: in non-dynamic mode dispatch the phase-11 runtime door
            # directly so the no-hooks lane skips the `execute_no_hooks`
            # wrapper frame. The executor reference is read through the live
            # context on this normal-lane pass; the only place it is retained
            # is the guarded fast-door entry built below, whose per-call
            # context-identity guard prevents a recompiled/cleaned context
            # from ever serving a stale executor.
            if creation_gate is not None:
                instance = self._execute_admitted(
                    target_spell,
                    creation_gate,
                    override_map,
                    False,
                )
            elif override_map is None:
                # Instance-only door: the no-hooks lane never builds the
                # (instance, created) tuple the hooks lane consumes.
                instance = creation_context._no_overrides_instance_executor(
                    self,
                )
                if fast_door_key is not None:
                    # Success-only fast-door memoization. This arm is exactly
                    # the fast-lane posture (non-dynamic, no hooks, no
                    # override payload), and execution above just succeeded,
                    # so the entry is built from proven-live collaborators.
                    # The executor is deliberately NOT stored: phase-11
                    # hydration hot-swaps the context executor slots in place
                    # on first execution, so the fast lane re-reads the slot
                    # per hit through the captured context. Reaching here with
                    # an existing entry means a guard missed; the write below
                    # is the in-place rebuild.
                    self._fast_meld_doors[fast_door_key] = (
                        target_spell,
                        creation_context,
                        door_epoch_at_entry,
                        # Existing-object flag (2026-09-26): warm hits of a
                        # flagged entry return the bound object. A bool, not
                        # the object, so a stale entry never keeps it alive.
                        target_spell.user_created_object is not None,
                    )
                elif fast_input_key is not None:
                    # Name/class shape (2026-09-27): the same entry, keyed by
                    # the name or class the caller passed, for the public
                    # front doors' warm lane. Same posture, same rebuild rule.
                    self._fast_input_doors[fast_input_key] = (
                        target_spell,
                        creation_context,
                        door_epoch_at_entry,
                        target_spell.user_created_object is not None,
                    )
            else:
                instance = creation_context._overrides_executor(
                    self,
                    override_map,
                )[0]
                if fast_door_key is not None and target_spell._mutation_override is None:
                    # Same posture as the no-override arm (non-dynamic, no
                    # hooks, success), so one entry serves both fast arms. A
                    # stored mutation override (dynamic spells only) never
                    # gets an entry, so the plain fast lane cannot skip it.
                    self._fast_meld_doors[fast_door_key] = (
                        target_spell,
                        creation_context,
                        door_epoch_at_entry,
                        # Existing-object flag (2026-09-26): warm hits of a
                        # flagged entry return the bound object. A bool, not
                        # the object, so a stale entry never keeps it alive.
                        target_spell.user_created_object is not None,
                    )
                elif fast_input_key is not None and target_spell._mutation_override is None:
                    # Name/class shape (2026-09-27): same rule, second registry.
                    self._fast_input_doors[fast_input_key] = (
                        target_spell,
                        creation_context,
                        door_epoch_at_entry,
                        target_spell.user_created_object is not None,
                    )
            # Hot path: inline the staged-cache flag check; the emit helper is
            # only entered when an emit is actually pending.
            if self._spellbook._cache_emit_required:
                self._spellbook._emit_cache_file_if_required()

            # 7) Return the resolved instance.
            return instance
        else:
            # 1) Execute pre-cast hooks (no instance context yet).
            self._execute_hooks(target_spell._pre_hooks, "pre_cast")
            self._fire_meld_hooks("on_meld_pre_resolve", target_spell)

            creation_gate = target_spell._creation_gate
            if creation_gate is not None:
                # Dynamic: one index ticket from before the context read until
                # the executor returns (see `Meld._execute_admitted`).
                instance, created = self._execute_admitted(
                    target_spell,
                    creation_gate,
                    override_map,
                    True,
                )
            else:
                if target_spell._creation_context_switch.fast_state >= 2:
                    creation_context = target_spell._creation_context
                else:
                    creation_context = target_spell._get_or_build_creation_context()
                if creation_context is None:
                    raise RuntimeError("Spell returned no live CreationContext.")
                instance, created = creation_context.execute(
                    self,
                    override_map,
                )

            if created:
                # Activation hooks fire only when the instance is newly created.
                self._execute_activation_hooks(target_spell._activation_hooks, instance)
                self._fire_meld_hooks("on_meld_activation", target_spell, instance)

            # 2) Execute post-cast hooks (still no arguments for now).
            self._execute_hooks(target_spell._post_hooks, "post_cast")
            self._fire_meld_hooks("on_meld_post_resolve", target_spell)
            if self._spellbook._cache_emit_required:
                self._spellbook._emit_cache_file_if_required()

            # 3) Return the resolved instance.
            return instance

    # Note: a dedicated `meld_id(spell_id, /)` fast entry briefly existed on
    # this door. It was removed in favor of the single `meld(...)` API:
    # `spell` rides the positional seat, so `meld(spell_id)` is the supported
    # minimal-arity warm call shape and reaches the same fast lane above.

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
            - Refuses non-resolvable registrations even when an existing object is stored.
            - Returns one already-live object or raises.
            - Supports only lifecycles that can resolve to one deterministic
              existing object.
            - Rejects spells that need a spell space on the conduit-facing door (`_refuse_spellspace_request`).
            - Reads caller-local conduit storage for `unique_per_conduit`, the
              Spell owner's `owner_creations` for `unique`, the lineage root for
              `unique_per_conduit_lineage` and the cluster's team store for
              `unique_per_conduit_cluster` (not live while no leader is elected).
            - Reads the resolved binding's own slot (`Spell.store_key`): the
              object a meld of this binding returns. A removed binding's object
              of the same spell id is never returned, though the live probes
              count it (STORY-2026-10-25-creations_store_slots_by_binding).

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
            MeldExecutionError:
                If the selected registration declares resolvable=False.
            ValueError:
                If the spell is not currently live.
            RuntimeError:
                If the spell lifecycle does not support unambiguous
                existing-object retrieval.
        """
        target_spell: Optional[Spell] = None
        if isinstance(spell, str):
            target_spell = self._resolve_spell_by_id(spell)
        else:
            input_resolution_cache = self._input_resolution_cache
            cache_key = (spell_name, spell, spellframe, binding_name)
            try:
                cached_spell_id = input_resolution_cache.get(cache_key)
            except TypeError:
                # Unhashable spell/spellframe input: SKIP the cache entirely
                # (id-reuse aliasing fix, 2026-07-12). Raw id() keys outlive
                # their objects - address reuse could serve a dead entry's
                # resolution to a different object. Resolve uncached.
                cache_key = None
                cached_spell_id = None
            if cached_spell_id is not None:
                target_spell = self._spell_id_pool.get(cached_spell_id)
                if target_spell is None:
                    try:
                        target_spell = self._resolve_spell_by_id(cached_spell_id)
                    except KeyError:
                        target_spell = None
            if target_spell is None:
                target_spell = self._resolve_spell(
                    spell=spell,
                    spell_name=spell_name,
                    spellframe=spellframe,
                    binding_name=binding_name,
                )
                if cache_key is not None:
                    self._remember_resolution(cache_key, target_spell.spell_id)

        if not target_spell._resolvable:
            self._raise_non_resolvable_registration(target_spell)
        if target_spell.is_existing_creation:
            if target_spell.user_created_object is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(target_spell.spell_id)
                )
            return target_spell.user_created_object

        self._refuse_spellspace_request(target_spell)

        existence = target_spell.existence
        spell_id = target_spell.spell_id
        caller_creations = self._conduit_creations

        if existence is Existence.many:
            raise RuntimeError(
                "meld_existing_spell is not supported for Existence.many."
            )

        if existence is Existence.unique_per_conduit:
            creation = caller_creations.get_creation(target_spell.store_key)
            if creation is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(spell_id)
                )
            return creation

        if existence in {
            Existence.unique,
            Existence.unique_per_conduit_cluster,
            Existence.unique_per_conduit_lineage,
        }:
            # Only `unique` resolves into the binding owner's _owner_creations.
            # cluster/lineage live in the meld-supplied store (cluster team store
            # / lineage root), mirroring the front-door store selection above.
            if existence is Existence.unique:
                store = target_spell._owner_creations
            elif existence is Existence.unique_per_conduit_lineage:
                store = self._root_creations
            else:  # unique_per_conduit_cluster
                store = (
                    self._cluster_creations.resolved_store()
                    if (
                        self._cluster_creations is not None
                        and self._cluster_creations.is_active()
                    )
                    else None
                )
            if store is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(spell_id)
                )
            creation = store.get_creation(target_spell.store_key)
            if creation is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(spell_id)
                )
            return creation

        raise RuntimeError(
            "meld_existing_spell is unsupported for existence '{0}'.".format(
                existence.name
            )
        )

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
              this conduit's Book can see, its own or a borrowed copy, active or
              parked (`_resolve_probe_target`); every other selector resolves as
              `meld(...)` does, to the version an index has active.
            - Inspects current live runtime storage only.
            - Never creates, registers, or mutates runtime objects.
            - Reports the query conduit context explicitly so callers know
              whether the answer came from this conduit's store or a shared
              store; `active_spellspace_id` is always None on this door.
            - Rejects spells that need a spell space on the conduit-facing door
              instead of pretending conduit-local storage can answer them
              (`_refuse_spellspace_request`).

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
        target_spell = self._resolve_probe_target(
            spell=spell,
            spell_name=spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
        )
        self._refuse_spellspace_request(target_spell)
        return self._describe_spell_live_creation_status(target_spell)

    def _refuse_spellspace_request(self, spell: Spell) -> None:
        """
        Refuse a spell that needs a spell space, in a call that only looks and runs no check.

        Purpose:
            `meld_existing_spell` and `describe_live_creation_status`, which `has_live_creation` asks, answer from this
            conduit's stores, and those can't hold an object that lives in a spell space.

        Contract:
            - A spell that is bound as `unique_per_spell_space` is always refused.
            - A spell that takes such an object is refused by the mark of its last check. While a new check is owed
              (`_is_stale`), that mark may be out of date, so it doesn't count: the call goes on, and says what is
              there, as for any other spell. The next meld checks, and sets the mark anew (0.2.8363, GitHub #471).

        Args:
            spell:
                The resolved spell.

        Raises:
            RuntimeError:
                If the spell must be built from a spell space.

        Returns:
            None.
        """
        if spell.existence is not Existence.unique_per_spell_space:
            if not spell.requires_spellspace_request or self._is_stale(spell):
                return
        raise RuntimeError(
            "{0} must be built from a spellspace.".format(
                self._describe_spellspace_request_target(spell),
            )
        )

    @staticmethod
    def _describe_spellspace_request_target(spell: Spell) -> str:
        """
        Build one human-facing spell descriptor for spellspace-request errors.

        Purpose:
            Surface a useful spell identity at conduit-facing rejection sites so
            callers see more than the opaque structural spell id.

        Contract:
            - Prefers the spell's human-facing `spell_name` when available.
            - Retains `spell_id` for unambiguous diagnostics.
            - Falls back cleanly when `spell_name` is empty.

        Args:
            spell:
                Resolved spell object being rejected on the conduit-facing
                spellspace-only path.

        Returns:
            str:
                Human-facing spell descriptor suitable for runtime error
                messages.
        """
        if spell.spell_name:
            return "Spell '{0}' (spell_id={1})".format(
                spell.spell_name,
                spell.spell_id,
            )
        return "Spell spell_id={0}".format(spell.spell_id)

    def _hands_out_stored_object(self, spell: Spell) -> bool:
        """
        As `Meld._hands_out_stored_object`; an object of a spell space is never this door's to hand out, so its probe,
        which doesn't know the existence, isn't asked.

        Args:
            spell: The spell, melded or taken as a part.

        Returns:
            bool: True when the object is there.

        Raises:
            RuntimeError: As `_describe_spell_live_creation_status` raises.
        """
        if spell.existence is Existence.unique_per_spell_space:
            return False
        return super()._hands_out_stored_object(spell)

    def _describe_spell_live_creation_status(self, spell: Spell) -> Dict[str, object]:
        """
        Return conduit-scoped live-creation status for one resolved spell.

        Purpose:
            Interpret one resolved spell against the conduit-facing storage
            rules so diagnostics and tooling can tell whether the spell is live
            in the caller conduit, in shared owner state, or only as an
            existing-creation object.

        Contract:
            - The count is every object the selected store holds under the
              spell id, whichever binding filed it
              (`Creations.count_spell_creations`;
              STORY-2026-10-25-creations_store_slots_by_binding): a class bound
              again under another existence or other disposal names keeps its
              spell id, and a removed binding's objects still alive there are
              the spell's too. `is_live` is a count above 0.
            - `many` and `unique_per_conduit` read from caller-local conduit
              storage; `many` objects without disposal methods are never
              tracked, so such a binding adds 0.
            - `unique` reads the Spell owner's `owner_creations`;
              `unique_per_conduit_lineage` the lineage-root store;
              `unique_per_conduit_cluster` the cluster's team store, and is
              not live while no leader is elected.
            - `managed_spell_quantity` reads the pool in the Spell owner's store
              (2026-10-15): live while the pool's count (objects alive, idle plus
              out) is above 0, `creation_count` that count, storage scope
              `"managed_pool"`; a version with no owner store or no pool yet is
              not live.
            - spellspace-request spells never reach this helper because the
              conduit-facing door rejects them earlier.
        """
        query_conduit_id = self._conduit_id
        if spell.is_existing_creation:
            return {
                "is_live": spell.user_created_object is not None,
                "spell_id": spell.spell_id,
                "spell_name": spell.spell_name,
                "existence": spell.existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "existing_creation",
                "storage_owner_conduit_id": None,
                "active_spellspace_id": None,
                "creation_count": 1 if spell.user_created_object is not None else 0,
            }

        existence = spell.existence
        spell_id = spell.spell_id
        caller_creations = self._conduit_creations

        if existence is Existence.many:
            creation_count = caller_creations.count_spell_creations(spell_id)
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "caller_conduit_many",
                "storage_owner_conduit_id": query_conduit_id,
                "active_spellspace_id": None,
                "creation_count": creation_count,
            }

        if existence is Existence.unique_per_conduit:
            creation_count = caller_creations.count_spell_creations(spell_id)
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "caller_conduit",
                "storage_owner_conduit_id": query_conduit_id,
                "active_spellspace_id": None,
                "creation_count": creation_count,
            }

        if existence in {
            Existence.unique,
            Existence.unique_per_conduit_cluster,
            Existence.unique_per_conduit_lineage,
        }:
            # Only `unique` lives in the binding owner's _owner_creations.
            # cluster/lineage live in the meld-supplied store (cluster team store
            # / lineage root); a cluster with no elected leader is simply not live.
            if existence is Existence.unique:
                store = spell._owner_creations
                storage_scope_kind = "owner_creations"
                storage_owner_conduit_id = spell._owner_conduit_id
            elif existence is Existence.unique_per_conduit_lineage:
                store = self._root_creations
                storage_scope_kind = "lineage_root"
                storage_owner_conduit_id = None
            else:  # unique_per_conduit_cluster
                store = (
                    self._cluster_creations.resolved_store()
                    if (
                        self._cluster_creations is not None
                        and self._cluster_creations.is_active()
                    )
                    else None
                )
                # The label predates the team store (0.2.8237: the store is the
                # cluster's, served while a leader is elected); it is kept because
                # it is a published diagnostics value.
                storage_scope_kind = "cluster_leader"
                storage_owner_conduit_id = None
            creation_count = (
                store.count_spell_creations(spell_id) if store is not None else 0
            )
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": storage_scope_kind,
                "storage_owner_conduit_id": storage_owner_conduit_id,
                "active_spellspace_id": None,
                "creation_count": creation_count,
            }

        if existence is Existence.managed_spell_quantity:
            return self._describe_managed_pool_status(spell, query_conduit_id)

        raise RuntimeError(
            "Unsupported existence '{0}' for live creation probe.".format(
                existence,
            )
        )
