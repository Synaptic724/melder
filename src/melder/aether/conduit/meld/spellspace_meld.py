from typing import TYPE_CHECKING, Optional, Dict, Any, Callable, ClassVar, Union

from melder.aether.conduit.meld.meld import Meld
from melder.aether.spellbook.existence.existence import Existence

if TYPE_CHECKING:
    from melder.aether.conduit.creations.conduit_creations import ConduitCreations
    from melder.aether.conduit.creations.creations import Creations
    from melder.aether.conduit.creations.cluster_creations import ClusterCreations
    from melder.aether.conduit.spell_space.spell_space import SpellSpace
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spellbook import Spellbook


class SpellSpaceMeld(Meld):
    """
    Concrete spellspace-facing meld front door.

    Purpose:
        Own the spellspace-specific entry semantics and route
        `unique_per_spell_space` work onto spellspace-owned storage directly.

    Contract:
        - Holds the owning spellspace object directly.
        - Holds both spellspace-owned creations and owner-conduit creations.
        - Leaves shared lookup, validation, and compiler logic on abstract
          `Meld`.
        - Routes `unique_per_spell_space` work into spellspace-local storage.
        - Tracks disposal-bearing `many` in spellspace-local storage too (the
          innermost scope); `purge` and the live-creation probe read `many`
          only there.
        - Routes conduit-owned or broader-lived existences through owner
          conduit or spell-owned shared storage as appropriate.

    Owned State:
        Only the spellspace object and two cached ids (`_spellspace`,
        `_spellspace_id`, `_owner_conduit_id`). Every creation store, including
        the spellspace scope store, is constructed and cleaned on the base
        `Meld`.

    Threading:
        Inherits the base door's concurrency posture, including the
        epoch-guarded fast-door registry.

    Lifecycle / Cleanup:
        Bound to one `SpellSpace` for that object's whole life: it stays with
        the space across pool leases and is cleaned when the space is
        permanently destroyed. A space released to its pool refuses `meld` and
        `purge` before this door is reached. Its stores are torn down by the
        base.

    Registration:
        MELDER KERNEL - guarded. Constructed by the owning `SpellSpace`; never
        user-instantiated and never bindable.

    Subsystem Context:
        The second of the two concrete doors over abstract `Meld`, paired with
        `ConduitMeld`. This is the ONLY door that can serve
        `unique_per_spell_space`, which is exactly why `ConduitMeld` refuses
        those spells instead of improvising a scope.

    System Context:
        This door exists because spellspace scope is the one Melder lifetime
        that is narrower than a conduit and is entered and exited explicitly.
        It holds BOTH the spellspace-local store and a reference to the owner
        conduit's store, and that dual grip is the point: a request-scoped
        instance must die with the spellspace, while a `unique_per_conduit`
        dependency resolved during that same request must NOT - it belongs to
        the conduit and has to outlive the request that happened to construct
        it. Routing every existence through one store would collapse that
        distinction and turn conduit-lived services into per-request garbage.
        Scope is enforced upstream too: every exit of a `SpellSpace` clears its
        spellspace-scoped instances before the space goes back to its pool, and
        a released space refuses `meld` and `purge`, so a stale handle cannot
        build into an idle shell that the next request would be served.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Concrete spellspace-facing meld front door. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """

    # The shared stores (`_conduit_creations` / `_root_creations` /
    # `_cluster_creations`) and the spellspace scope store
    # (`_spellspace_creations`) live on the base `Meld`. This door adds only the
    # spellspace object and the cached ids.
    __slots__ = [
        "_spellspace",
        "_spellspace_id",
        "_owner_conduit_id",
    ]

    def __init__(
            self,
            *,
            spellspace: "SpellSpace",
            spellspace_creations: "Creations",
            conduit_creations: "ConduitCreations",
            root_creations: "ConduitCreations",
            cluster_creations: "ClusterCreations",
            spellbook: "Spellbook",
            conduit_id: Optional[str] = None,
            resolution_conduit_id: Optional[str] = None,
            dynamic_environment: bool = False,
            meld_hooks: Optional[Dict[str, list[Callable[..., Any]]]] = None,
    ) -> None:
        """
        Initialize one spellspace-facing meld front door.

        Purpose:
            Bind one explicit request-local spellspace surface onto the shared
            meld runtime core without exposing conduit spellspace-stack logic to
            callers that already hold the spellspace object directly.

        Contract:
            - Captures both the spellspace-local creations registry and the
              owner-conduit creations registry.
            - Captures the owner conduit's lineage-root store so
              `unique_per_conduit_lineage` melds resolved from inside the
              spellspace land in the owner conduit's lineage root (a spellspace
              is not a lineage root itself); the door is handed this store at
              runtime.
            - References the owner conduit's cluster facade (owned by the
              conduit meld, not by this spellspace) so
              `unique_per_conduit_cluster` melds resolved from inside the
              spellspace resolve into the same team store the owner conduit's
              cluster serves; a spellspace created after election still sees
              the filled facade through this shared reference.
            - Caches the owning spellspace id and owner conduit id for later
              live-creation diagnostics.
            - Reuses the shared spellbook/lookup surfaces owned by `Meld`.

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
            root_creations=root_creations,
            cluster_creations=cluster_creations,
            spellspace_creations=spellspace_creations,
        )
        self._spellspace = spellspace
        self._spellspace_id = spellspace.id
        self._owner_conduit_id = spellspace.owner_conduit_id

    def cleanup(self) -> None:
        """
        Release spellspace-facing state.

        The shared stores and the spellspace scope store live on the base
        `Meld`, which drops them under its own lock; this door only releases the
        spellspace object and the cached ids it added.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return
            super().cleanup()
            del self._spellspace
            del self._spellspace_id
            del self._owner_conduit_id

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
        Retire creations belonging to this explicit SpellSpace only.

        Purpose:
            Keep request-local purge policy on the SpellSpace-facing door,
            independently of the broader stores available for normal resolution.

        Contract:
            - Uses shared discovery to find the registered definition; a spell_id
              names one version - the owner conduit's Book's own or a borrowed copy,
              active or parked - so this space's entries of a version a notch parked
              are purged without a notch back
              (STORY-2026-10-25-probe_and_purge_reach_every_version).
            - Accepts only many and unique_per_spell_space lifetimes.
            - Always delegates to `_spellspace_creations`; never to the owner
              conduit, Spell owner, lineage root, or cluster team store.
            - Creations owns locking, paired-map removal and recorded disposal.
            - Does not pop the managed stack, recycle this scope or recompile.

        Args:
            spell: Canonical id string, class/function reference or application instance.
            spell_name: Optional logical name forwarded by the public facade.
            spellframe: Optional frame/type for ordinary binding discovery.
            binding_name: Optional binding name within the selected frame.
            purge_all: True retires all retained local target entries. False
                requires an instance and retires only that object from this space.

        Returns:
            int: Removed local creation count, or zero if none are retained.

        Raises:
            ValueError: If no usable selector is supplied, or False has no instance.
            KeyError: If no version this space's Book can see carries the spell_id,
                or normal meld discovery cannot find the target.
            TypeError: If purge_all is not a bool.
            RuntimeError: If cleaned or the target has a broader lifetime.
            ExceptionGroup: Disposal failures after selected entries are removed.

        Threading / Lifecycle:
            Local retirement uses the store's writer lock and disposes after
            releasing it. Direct manual use needs no active stack entry. Managed
            scope ownership and pool-reuse rules remain the caller's existing
            lifecycle contract; this operation does not extend a scope's lease.
        """
        target_spell = self._resolve_purge_spell(
            spell=spell,
            spell_name=spell_name,
            spellframe=spellframe,
            binding_name=binding_name,
            purge_all=purge_all,
        )
        if target_spell.existence not in (Existence.many, Existence.unique_per_spell_space):
            raise RuntimeError(
                f"Cannot purge spell '{target_spell.spell_name}' "
                f"({target_spell.existence.name}) from a SpellSpace; "
                "purge it from its authorized conduit."
            )
        return self._spellspace_creations.purge(
            target_spell,
            purge_all=purge_all,
            creation=spell if not purge_all else None,
        )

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

        Returns:
            Optional[Any]:
                The resolved component instance (either reused or newly created)
                after all pre-/activation-/post-hooks have executed.

        Contract:
            - Routes `unique_per_spell_space` through the spellspace-local
              creations registry owned by this request object.
            - Refuses non-resolvable registrations before overrides, validation, hooks or execution.
              Only admitted immutable True versions can populate the success-only warm door.
            - Routes `unique_per_conduit` through the injected owner-conduit
              creations registry. A `many` object with disposal methods is
              tracked in this spellspace's scope store (the innermost active
              scope) and disposed at the scope's exit; one without disposal
              methods is not stored.
            - Routes broader-lived existences through spell-owned shared
              `owner_creations`.
            - Does not depend on the conduit's active spellspace stack once the
              caller already holds this explicit spellspace front door.
            - Warm id-string melds may take the guarded fast meld door: after
              one successful normal-lane meld in non-dynamic, no-hooks,
              no-override posture, later identical requests execute through a
              memoized `(spell, context, epoch, existing-object flag)` entry validated per call
              by live guards (hook state, context-switch state, context
              identity, validation/resolution flags), with the executor read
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
                                captured_context._no_overrides_instance_executor
                            )
                    except AttributeError:
                        # Lifecycle-ambiguous read: a cleaned spell/switch/
                        # context has deleted slots. Treat as a guard miss so
                        # the normal lane produces the canonical error or
                        # rebuilds.
                        fast_executor = None
                    if fast_executor is not None:
                        # Instance-only door: no (instance, created)
                        # tuple on the warm fast lane.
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
                    if len(input_resolution_cache) >= self._max_resolution_cache_size:
                        input_resolution_cache.pop(
                            next(iter(input_resolution_cache)),
                            None,
                        )
                    input_resolution_cache[cache_key] = target_spell.spell_id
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
            self._ensure_lineage_resolvable(target_spell)
        if target_spell.resolution_required:
            self._ensure_runtime_resolution_ready(target_spell)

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
            - Reads spellspace-local storage for `unique_per_spell_space`.
            - Reads owner-conduit storage for conduit-owned existences.
            - Reads spell-owned shared `owner_creations` for broader-lived
              existences.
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
                    if len(input_resolution_cache) >= self._max_resolution_cache_size:
                        input_resolution_cache.pop(
                            next(iter(input_resolution_cache)),
                            None,
                        )
                    input_resolution_cache[cache_key] = target_spell.spell_id

        if not target_spell._resolvable:
            self._raise_non_resolvable_registration(target_spell)
        if target_spell.is_existing_creation:
            if target_spell.user_created_object is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(target_spell.spell_id)
                )
            return target_spell.user_created_object

        existence = target_spell.existence
        spell_id = target_spell.spell_id
        if existence is Existence.many:
            raise RuntimeError(
                "meld_existing_spell is not supported for Existence.many."
            )

        # Each read is the resolved binding's own slot (`Spell.store_key`): what a meld of
        # it returns (STORY-2026-10-25-creations_store_slots_by_binding).
        if existence is Existence.unique_per_conduit:
            creation = self._conduit_creations.get_creation(target_spell.store_key)
            if creation is None:
                raise ValueError(
                    "Spell '{0}' is not live.".format(spell_id)
                )
            return creation

        if existence is Existence.unique_per_spell_space:
            creation = self._spellspace_creations.get_creation(target_spell.store_key)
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
            # / lineage root), mirroring the front-door store selection.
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
              this space's Book can see, its own or a borrowed copy, active or
              parked (`_resolve_probe_target`); every other selector resolves as
              `meld(...)` does, to the version an index has active.
            - Inspects current live runtime storage only.
            - Never creates, registers, or mutates runtime objects.
            - Reports the query conduit context explicitly so callers know the
              result is scoped to the current conduit and, where relevant, its
              active spellspace or shared owner-creation path.
            - Answers from spellspace-local, owner-conduit, or shared-owner
              storage according to the resolved spell's existence semantics.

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
        return self._describe_spell_live_creation_status(target_spell)


    def _describe_spell_live_creation_status(self, spell: Spell) -> Dict[str, object]:
        """
        Return structured live-creation status for one resolved spell.

        Purpose:
            Interpret the resolved spell's existence semantics against the
            current runtime storage state without creating anything.

        Contract:
            - The count is every object the selected store holds under the
              spell id, whichever binding filed it
              (`Creations.count_spell_creations`;
              STORY-2026-10-25-creations_store_slots_by_binding): a class bound
              again under another existence or other disposal names keeps its
              spell id, and a removed binding's objects still alive there are
              the spell's too. `is_live` is a count above 0.
            - `unique_per_spell_space` and `many` read from spellspace-local
              storage. A disposal-bearing `many` melded through this door is
              registered in the space's store (the innermost scope), the only
              store `purge` retires it from; a `many` without disposal methods
              is never tracked and reports 0. Before the 2026-09-28 fix `many`
              was read from the owner conduit's store, so what the space held
              was missed and a `many` melded through the conduit was counted.
            - `unique_per_conduit` reads from owner-conduit storage.
            - `unique` reads the Spell owner's `owner_creations`;
              `unique_per_conduit_lineage` the owner conduit's lineage-root
              store; `unique_per_conduit_cluster` the cluster's team store,
              and is not live while no leader is elected.
            - `managed_spell_quantity` reads the pool in the Spell owner's root
              store, as the conduit door does (2026-10-15): a managed object is
              never space-local, so `active_spellspace_id` is None.
            - Reports both `query_conduit_id` and `active_spellspace_id` so the
              caller can distinguish request-local versus broader scope state.

        Args:
            spell:
                Resolved spell object whose live creation state should be
                checked.

        Returns:
            Dict[str, object]: Structured status payload for the resolved
            spell.

        Raises:
            RuntimeError:
                If the spell advertises an unsupported or inconsistent
                existence/storage relationship.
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
        if existence is Existence.many:
            # Disposal-bearing `many` melded through this door lives in the
            # space's store (every emitter picks the innermost scope), and
            # `purge` retires it from there only, so the probe reads it there:
            # every binding's objects of the spell id
            # (STORY-2026-10-25-creations_store_slots_by_binding).
            creation_count = self._spellspace_creations.count_spell_creations(spell_id)
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "spellspace_many",
                "storage_owner_conduit_id": self._owner_conduit_id,
                "active_spellspace_id": self._spellspace_id,
                "creation_count": creation_count,
            }

        if existence is Existence.unique_per_conduit:
            creation_count = self._conduit_creations.count_spell_creations(spell_id)
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "owner_conduit",
                "storage_owner_conduit_id": self._owner_conduit_id,
                "active_spellspace_id": self._spellspace_id,
                "creation_count": creation_count,
            }

        if existence is Existence.unique_per_spell_space:
            creation_count = self._spellspace_creations.count_spell_creations(spell_id)
            return {
                "is_live": creation_count > 0,
                "spell_id": spell_id,
                "spell_name": spell.spell_name,
                "existence": existence.name,
                "query_conduit_id": query_conduit_id,
                "storage_scope_kind": "spellspace",
                "storage_owner_conduit_id": self._owner_conduit_id,
                "active_spellspace_id": self._spellspace_id,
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
