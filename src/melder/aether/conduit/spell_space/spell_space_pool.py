from typing import TYPE_CHECKING, Any, ClassVar, List, Optional, Set

from melder.aether.conduit.spell_space.spell_space import SpellSpace
from melder.utilities.general_base.abstract_elastic_pool import AbstractElasticPool

if TYPE_CHECKING:
    from melder.aether.conduit.creations.conduit_creations import (
        ConduitCreations,
    )
    from melder.aether.conduit.meld.conduit_meld import ConduitMeld
    from melder.aether.conduit.spell_space.spell_space_thread_state import (
        SpellSpaceThreadState,
    )


class SpellSpacePool(AbstractElasticPool[SpellSpace]):
    """
    Elastic pool for reusable `SpellSpace` objects.

    Purpose:
        Keep spellspace instances alive across repeated use so normal cleanup
        can recycle them instead of permanently destroying them each time.

    Contract:
        - Pool ownership is conduit-local in this slice.
        - Reused spellspaces stay attached to the configured conduit runtime.
        - Destruction uses the spellspace permanent cleanup lane.
        - Remembers every space that it has made until that space is destroyed,
          so that the conduit can end those that other threads still hold
          (`spaces_in_use`, 0.2.8357, GitHub #474). A space is written down when
          it's made, and not at each use, so entering and leaving one costs
          nothing more.

    Threading:
        Concurrency is inherited from `AbstractElasticPool`; this subclass adds
        no locking of its own. The set of spaces is only changed by single
        `add`, `discard` and `clear` calls, and read through a copy.

    Lifecycle / Cleanup:
        Owned by one conduit and torn down with it. Recycling a spellspace is
        NOT destruction - the scope's own store is cleared and the space is
        released back here, while the permanent cleanup lane is what actually
        destroys one.

    Registration:
        MELDER KERNEL - guarded. Constructed by the owning conduit; users reach
        spellspaces through `conduit.enter_spellspace()`, never through the pool.

    Subsystem Context:
        The reuse layer under `SpellSpace`, and the sibling of `ConduitPool`
        (which does the same for lesser conduit shells). Both exist because the
        objects they pool are request-frequency objects whose construction cost
        would otherwise be paid on every scope entry.

    System Context:
        Pooling a scope object is only safe because a pooled space knows it is
        not leased: `release()` sets its released flag, every acquisition clears
        it, and a released space refuses `meld` and `purge` with
        SpellSpaceScopeError. A handle kept across the recycle boundary therefore
        fails loudly instead of melding into an idle shell that the next request
        would be served. Using a handle after its space was leased again to
        another caller remains a caller contract violation. The same reasoning
        makes `pooled_lesser` a distinct `ConduitState` rather than just an idle
        `lesser`.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Elastic pool for reusable `SpellSpace` objects. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = AbstractElasticPool.__slots__ + [
        "_owner_conduit_creations",
        "_conduit_meld",
        "_owner_conduit_id",
        "_spellspace_registry",
        "_spellspace_stack_state",
        "_made",
    ]

    def __init__(
            self,
            *,
            owner_conduit_id: str,
            conduit_meld: ConduitMeld,
            owner_conduit_creations: ConduitCreations,
            spellspace_registry: set[SpellSpace],
            spellspace_stack_state: SpellSpaceThreadState,
            **kwargs: Any,
    ) -> None:
        """
        Initialize one conduit-local spellspace pool.

        Args:
            owner_conduit_id:
                Stable owner conduit id for pooled spellspaces.
            conduit_meld:
                Conduit-facing meld runtime used as the shared-core source for
                pooled spellspace meld objects.
            owner_conduit_creations:
                Conduit-owned creations manager used by pooled spellspaces
                when they need conduit-scoped routing.
            spellspace_registry:
                Conduit-owned registry used for spellspace bookkeeping.
            spellspace_stack_state:
                Conduit-owned per-thread active-scope stack holder injected
                into pooled spellspaces so each space can perform its own
                managed context-manager exit. Referenced, never owned, by the
                pool and its spellspaces.
            **kwargs:
                Elastic pool policy arguments forwarded to the base pool.

        Returns:
            None.
        """
        super().__init__(**kwargs)
        self._owner_conduit_id: str = owner_conduit_id
        self._conduit_meld: ConduitMeld = conduit_meld
        self._owner_conduit_creations: ConduitCreations = owner_conduit_creations
        self._spellspace_registry: set[SpellSpace] = spellspace_registry
        self._spellspace_stack_state: SpellSpaceThreadState = (
            spellspace_stack_state
        )
        # Every space that this pool has made and that isn't destroyed yet: idle ones and those in use.
        self._made: Set[SpellSpace] = set()

    def cleanup(self) -> None:
        """
        Destroy the idle spaces, and forget the others.

        Contract:
            - Idempotent, as the base pool's cleanup is.
            - A space that a thread still holds takes itself apart when that
              thread leaves it, and then asks the pool to forget it; so the empty
              set stays as a documented post-cleanup field.

        Returns:
            None.
        """
        super().cleanup()
        self._made.clear()

    def create_object(self, *args: Any, **kwargs: Any) -> SpellSpace:
        """
        Create one new spellspace owned by this pool's conduit runtime.

        Contract:
            Pool factory hook: constructs a fresh `SpellSpace` wired to this
            pool's owner conduit id, meld, creations, registry, and stack state,
            and remembers it until it is destroyed.
            Positional/keyword args are accepted for the pool-factory signature
            but not used.

        Args:
            *args:
                Ignored (pool-factory signature parity).
            **kwargs:
                Ignored (pool-factory signature parity).

        Returns:
            SpellSpace: A newly constructed spellspace bound to this pool.
        """
        space = SpellSpace(
            owner_conduit_id=self._owner_conduit_id,
            conduit_meld=self._conduit_meld,
            owner_conduit_creations=self._owner_conduit_creations,
            spellspace_registry=self._spellspace_registry,
            spellspace_pool=self,
            spellspace_stack_state=self._spellspace_stack_state,
        )
        self._made.add(space)
        return space

    def spaces_in_use(self) -> List[SpellSpace]:
        """
        Return the spaces that somebody holds right now, whichever thread it is.

        Purpose:
            For the end of the conduit, which ends them too (GitHub #474).

        Contract:
            - Every space that this pool has made, is not idle, and is not destroyed.
            - A copy: a space can be released or taken while the caller goes through it.

        Returns:
            List[SpellSpace]: Those spaces, in no particular order.
        """
        return [space for space in self._made.copy() if not space._released]

    def forget(self, space: SpellSpace) -> None:
        """
        Forget a space that is being destroyed.

        Args:
            space: The space; one that the pool doesn't know is fine.

        Returns:
            None.
        """
        self._made.discard(space)

    def prepare_object(
            self,
            obj: SpellSpace,
            *args: Any,
            track_registry: bool = True,
            **kwargs: Any,
    ) -> SpellSpace:
        """
        Reactivate one spellspace before use.

        Contract:
            Clears the space's released flag: the lease starts here.
            Manual-path reactivation hook: when `track_registry` is True, marks
            the spellspace registry-tracked and adds it to the shared registry;
            when False, leaves it untracked (the managed enter path tracks on
            the conduit-local stack instead). Returns the same object.
            An owner with temporary hooks supplies its current map on acquisition;
            unchanged owners need only one bool read, with no copying or lock.

        Args:
            obj:
                Idle spellspace being reactivated.
            *args:
                Ignored (pool-factory signature parity).
            track_registry:
                When True (default), register the spellspace for manual-path
                bookkeeping.
            **kwargs:
                Ignored (pool-factory signature parity).

        Returns:
            SpellSpace: The same, reactivated spellspace.
        """
        obj._released = False
        if self._conduit_meld._meld_hooks_modified:
            obj._meld._inherit_meld_hooks(self._conduit_meld)
        if track_registry:
            obj._registry_tracked = True
            obj._spellspace_registry.add(obj)
        return obj

    def acquire_untracked(self, *args: Any, **kwargs: Any) -> SpellSpace:
        """
        Acquire one managed spellspace without registry bookkeeping.

        Purpose:
            The managed `enter_spellspace()` path already tracks active
            spellspaces on the conduit-local stack, so it does not need the
            manual-path registry reactivation performed by `prepare_object()`.

        Contract:
            - Reuses one idle spellspace when available.
            - Creates one new spellspace when the idle pool is empty.
            - Returns the spellspace with `_registry_tracked == False`.
            - Performs no registry add and no `prepare_object(...)` call.
            - Uses one direct deque pop miss path instead of pre-checking idle
              state under an outer Python lock.
            - A reused Space adopts temporary owner hooks only when the owner's
              divergence bool is set. Construction handles the fresh path.
            - Clears a reused space's released flag: the lease starts here. A new
              space starts unreleased.
            - A miss records pressure for the elastic retention target
              (`_note_miss`), after the new space is built.
        """
        try:
            space = self._idle.pop()
        except IndexError:
            space = self.create_object(*args, **kwargs)
            self._note_miss()
            return space
        space._released = False
        if self._conduit_meld._meld_hooks_modified:
            space._meld._inherit_meld_hooks(self._conduit_meld)
        return space

    def acquire(
            self,
            *args: Any,
            track_registry: bool = True,
            **kwargs: Any,
    ) -> SpellSpace:
        """
        Acquire one spellspace through the conduit-local fast path.

        Purpose:
            Keep the base acquire contract while making the direct deque pop
            the first operation and skipping the base's advisory in-use
            counter. (Through 0.2.8233 this said the pools were built with a
            fixed `baseline_idle == max_idle`; their retention is elastic now.)

        Contract:
            - Reuses one idle spellspace when available.
            - Creates one new spellspace when the idle pool is empty.
            - Preserves manual-path registry tracking when `track_registry=True`.
            - Leaves managed-path spellspaces untracked in the registry when
              `track_registry=False`.
            - Uses one direct deque pop miss path instead of pre-checking idle
              state under an outer Python lock.
            - A miss records pressure for the elastic retention target
              (`_note_miss`), after the new space is built.
        """
        try:
            pooled_space = self._idle.pop()
        except IndexError:
            pooled_space = self.create_object(*args, **kwargs)
            self._note_miss()
        return self.prepare_object(
            pooled_space,
            *args,
            track_registry=track_registry,
            **kwargs,
        )

    def destroy_object(self, obj: SpellSpace) -> None:
        """
        Permanently destroy one spellspace that should not be retained.

        Contract:
            Pool destroy hook: runs the spellspace's `permanent_cleanup()`, so
            it is not returned to idle storage.

        Args:
            obj:
                Spellspace to permanently tear down.

        Returns:
            None.
        """
        obj.permanent_cleanup()

    def release(self, obj: SpellSpace) -> None:
        """
        Return one spellspace to idle storage or destroy it.

        Contract:
            - Uses the conduit-local fast path: when at most `baseline_idle`
              spellspaces are idle after the append, the return ends there.
            - Marks the space released first; it refuses `meld` and `purge` until
              its next acquisition.
            - Assumes trusted private callers do not double-return the same
              spellspace shell; SpellSpace cleanup and recycle return early for a
              space that is already released.
            - Appends the returned spellspace first.
            - Above `baseline_idle`, `_rebalance_after_return()` keeps it while
              the idle set is within the elastic target, stretches the target
              under recent pressure, applies a due decay step, and destroys
              the oldest surplus spellspaces (through 0.2.8233: one overflow
              eviction against a target fixed at 20).

        Returns:
            None.
        """
        obj._released = True
        # Hot path (one release per managed scope): one read of the idle deque
        # serves the append and the baseline check; only a return into the
        # elastic band (more than `baseline_idle` idle) reads the clock.
        idle = self._idle
        idle.append(obj)
        if len(idle) <= self._baseline_idle:
            return
        self._rebalance_after_return()
