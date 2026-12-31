import threading
from typing import TYPE_CHECKING, Callable, Container, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, \
    Set, Tuple, ClassVar, FrozenSet

# Melder imports
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.conduit_resolution_state import (
    ConduitResolutionState,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import SpellStateChangeReason
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import SpellSystemState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
    from melder.aether.spellbook.bind.spell_index import SpellIndex
    from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
    from melder.aether.spellbook.spell_compiler.system.system_diagnostic import SystemDiagnostic
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import (
        SpellLocalTopology,
    )

def _get_structural_risk_manager_callback(
        risk_manager: Optional[RiskManager],
) -> Optional[Callable[[str, Optional[SpellValidity]], None]]:
    """
    Return the typed structural-validity callback for a live `RiskManager`.

    Contract:
        - Returns `None` only when no collaborator is attached.
        - Otherwise returns the concrete
          `RiskManager.on_structural_validity_change(...)` callback.
    """
    if risk_manager is None:
        return None
    return risk_manager.on_structural_validity_change

class SpellSystemStates(Cleanable):
    """
    Per-frame registry for all SpellSystemState instances.

    This is the "control tower" object:

    - Owns the index: spell-index id -> SpellSystemState.
    - Keeps an auxiliary index: current_spell_id -> SpellSystemState
      (for convenience when you only know the version id).
    - Marks spell indexes for revalidation on their own SpellSystemState
      (gated, with a change reason and a flag), which the meld reads; the
      broad marks return the spell indexes they marked.
    - Tracks collection dependency indices per Spellbook so targeted
      revalidation can gate only local list[Frame] consumers.
    - Tracks SpellContract consumer indices per Spellbook so contract
      changes can dirty only relevant spell indexes.

    Intended lifecycle:

    - One instance per AethericFrame (owned by the frame and initialized
      alongside Spellbook / DevOpsManager).
    - Spellbook / SpellCrafter call:
        * `register_index(..., resolvable=..., binding_key=...)` when a new
          SpellIndex+Spell appears or an index selects another version (bind,
          notch, an ownership transfer), passing the selected version's
          `Spell.resolvable` and, at bind and notch, its binding key
        * `mark_dependents_for_revalidation(...)` after a notch, so every
          SpellIndex downstream of the notched one revalidates at its next meld
        * `update_dependencies(...)` after Phase 3/4 attaches dependency ids
        * `mark_structural_change(...)` when a spell index is rebound/mutated
    - `unregister_index` calls `compute_impact_closure(...)` to fan out
      impacted spell indexes. Nothing drains a worklist: the meld reads each
      lineage's state at its next meld (the dirty-index set that once
      duplicated those marks was removed at 0.2.8337, C4 of GitHub #209).

    Owned State:
        The primary index (spell-index id -> `SpellSystemState`), the auxiliary
        current-spell-id index, per-Spellbook collection
        dependency indices, per-Spellbook SpellContract consumer indices,
        the binding key each SpellIndex was registered under, the owner Book
        each SpellIndex was registered with (read through
        `owner_spellbook_id`), per-conduit `ConduitResolutionState` keyed by
        conduit_id, the published set of spell indexes flagged
        `SpellState.non_resolvable`, and the published map of the spell ids an
        open late bind has marked (`SpellState.late_bind_in_progress`) to the
        binding thread's id. The reverse edges and the contract consumers by
        binding key feed one downstream walk (`_walk_dependents_locked`),
        which `mark_dependents_for_revalidation` marks from and
        `dependents_of` only reads.

    Threading:
        Read on the meld hot path and written from binding, validation, and
        change-control flows, so mutation is serialized internally.
        `non_resolvable_index_ids` and `late_bind_thread_ids` are
        replaced whole under the lock and read without it.

    Lifecycle / Cleanup:
        One instance per `AethericFrame`, initialized alongside DevOpsManager.
        Unregistering a SpellIndex notifies `RiskManager` to force validation
        gating and retires the removed spell id's per-conduit resolution
        verdicts in every registered `ConduitResolutionState`, so a removed
        spell cannot leave a stale "valid" verdict behind on either axis.
        Registering an index retires any verdict already held for the version
        id it publishes, because spell ids are content-stable: a rebind of the
        same class mints the same id (the class's code) for a new Spell with
        no compiler artifact, and a verdict carried across that boundary would
        send the first meld of the replacement straight to the context builder
        with no plan to build from (the rebind-after-first-meld defect).
        Every retirement is reported to the RiskManager with its lineage
        (`RiskManager.on_resolution_verdicts_retired`, 0.2.8335), once per
        call and under the registry lock, so every conduit tracking the lineage
        waits for a check again instead of keeping the clean key of a verdict
        it no longer holds.
        Registering an index also records the selected version's resolution
        capability as `SpellState.non_resolvable` and publishes the flagged
        spell indexes as one immutable set (`non_resolvable_index_ids`), which
        RiskManager reads without a lock to leave a declared non-resolvable
        definition out of its Book's validation flag.

    Registration:
        MELDER KERNEL - guarded. Frame-owned control-plane state; users never
        touch it directly.

    Subsystem Context:
        The control tower of the frame. It holds STRUCTURAL validity (global,
        Phases 1-4) in `SpellSystemState`, while per-conduit RESOLUTION validity
        (Phases 5-11) lives in `ConduitResolutionState` keyed by conduit id.
        Those two axes are deliberately separate registries rather than one
        merged verdict.

    System Context:
        This registry is what makes LAZY revalidation possible instead of
        eager rebuild-the-world. `Meld._ensure_lineage_resolvable` reads
        validity at resolution time: UNKNOWN or GATED triggers a structural
        rerun under the per-spell lock, and an UNKNOWN/GATED per-conduit
        verdict triggers phases 5-11 for that conduit alone. Work is therefore
        paid at the first meld that actually needs it, by exactly the conduit
        that needs it.
        The reverse edges are the reason a mark can stay narrow.
        `direct_dependents` answers "what breaks if this changes", so a
        structural change fans out through `compute_impact_closure` to only the
        genuinely impacted spell indexes. The separate collection-dependency and
        contract-consumer indices narrow it further: rebinding a frame type
        dirties only local `list[Frame]` consumers, and satisfying a
        `SpellContract` dirties only that contract's consumers - not every
        spell in the book.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Per-frame registry for all SpellSystemState instances. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_frame",
        "_devops_information_registry",
        "_states_by_index_id",
        "_states_by_spell_id",
        "_local_topologies",
        "_resolution_by_conduit_id",
        "_index_owner_spellbook_id",
        "_collection_frames_by_index",
        "_collection_dependents_by_spellbook",
        "_contract_keys_by_index",
        "_contract_dependents_by_spellbook",
        "_binding_key_by_index",
        "_risk_manager",
        "_non_resolvable_index_ids",
        "_late_bind_thread_by_spell_id",
    ]

    # The watch key prefix of a single need that one provider answers: only a borrowed copy, which may give it a second
    # one, announces it (#581). The NUL keeps it apart from every frame key.
    _single_need_watch: ClassVar[str] = "\x00single:"
    # The watch key prefix of a need that two providers make ambiguous: a borrowed copy that leaves announces only
    # this, so that no other consumer is checked again for it (#581).
    _ambiguous_need_watch: ClassVar[str] = "\x00ambiguous:"

    def __init__(
            self,
            frame: AethericFrame,
            devops_information_registry: DevopsInformationRegistry,
    ) -> None:
        """
        Initialize the SpellSystemStates registry for a given AethericFrame.

        The frame is only stored as an opaque handle so higher layers can
        associate this registry with its owning frame; this class does not
        call back into the frame.

        Args:
            frame:
                The owning AethericFrame, borrowed: kept as the opaque handle above, and dropped, not
                cleaned, by cleanup().
            devops_information_registry:
                The frame's DevopsInformationRegistry, borrowed: exposed through
                `devops_information_registry`, and dropped, not cleaned, by cleanup().

        Contract:
            - Builds the lock and every map empty, publishes an empty non-resolvable set and an empty
              late-bind map, and attaches no RiskManager (`set_risk_manager` attaches one).
            - cleanup() cleans every SpellSystemState, local topology and ConduitResolutionState the maps
              hold at that point, then deletes the fields.

        Raises:
            ValueError:
                If `frame` is None, or `devops_information_registry` is None.

        Returns:
            None.
        """
        super().__init__()

        if frame is None:
            raise ValueError("frame cannot be None")
        if devops_information_registry is None:
            raise ValueError("devops_information_registry cannot be None")

        self._lock: threading.RLock = threading.RLock()
        self._frame: Optional[AethericFrame] = frame
        self._devops_information_registry: DevopsInformationRegistry = (
            devops_information_registry
        )

        self._states_by_index_id: Dict[str, SpellSystemState] = {}
        self._states_by_spell_id: Dict[str, SpellSystemState] = {}
        # Version-id keyed topologies captured during Phase 3.
        self._local_topologies: Dict[str, SpellLocalTopology] = {}
        # Per-conduit resolution state for Phases 5-7.
        self._resolution_by_conduit_id: Dict[str, ConduitResolutionState] = {}
        # Spellbook-scoped indices for collection dependencies (list[Frame]).
        self._index_owner_spellbook_id: Dict[str, str] = {}
        self._collection_frames_by_index: Dict[str, Set[str]] = {}
        self._collection_dependents_by_spellbook: Dict[str, Dict[str, Set[str]]] = {}
        # Spellbook-scoped indices for SpellContract dependents.
        self._contract_keys_by_index: Dict[str, Set[Tuple[str, str]]] = {}
        self._contract_dependents_by_spellbook: Dict[str, Dict[Tuple[str, str], Set[str]]] = {}
        # The binding key of each index's selected version (`register_index(binding_key=...)`): the contract key a
        # SpellContract consumer of that index declares, read by the downstream walk (`_mark_dependents_locked`).
        self._binding_key_by_index: Dict[str, Tuple[str, str]] = {}
        self._risk_manager: Optional[RiskManager] = None
        # The spell indexes whose state carries SpellState.non_resolvable, replaced
        # whole under `_lock` (`_publish_non_resolvable_membership_locked`) and
        # read without it (`non_resolvable_index_ids`), so it is never mutated.
        self._non_resolvable_index_ids: FrozenSet[str] = frozenset()
        # The spell ids an open late bind has marked (SpellState.late_bind_in_progress), each to the id of the
        # thread binding it. Replaced whole under `_lock` (`_publish_late_bind_mark_locked`) and read without it
        # (`late_bind_thread_ids`, the meld gate's check), so it is never mutated (#330, 2026-11-23).
        self._late_bind_thread_by_spell_id: Dict[str, int] = {}

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        """
        Cleanup all SpellSystemState instances and dispose internal indexes.

        Idempotent and lock-guarded:

        - Marks this registry as cleaned.
        - Calls cleanup() on every child SpellSystemState, local topology and conduit resolution state.
        - Clears its maps and deletes every reference, the lock last (two read without the lock keep empty tombstones).

        After cleanup(), the methods that call check_cleaned() raise RuntimeError; the others raise
        AttributeError at their first read of a deleted field (most read the lock first).

        Raises:
            Exception: A child's failing cleanup, at once; teardown stops there, the registry already marked cleaned.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return

            self._cleaned = True

            # Explicitly clean child state objects first.
            for state in list(self._states_by_index_id.values()):
                state.cleanup()
            self._states_by_index_id.clear()

            self._states_by_spell_id.clear()

            for topology in list(self._local_topologies.values()):
                topology.cleanup()
            self._local_topologies.clear()
            for resolution_state in list(self._resolution_by_conduit_id.values()):
                resolution_state.cleanup()
            self._resolution_by_conduit_id.clear()

            for book_map in list(self._collection_dependents_by_spellbook.values()):
                for dependents in list(book_map.values()):
                    dependents.clear()
                book_map.clear()
            self._collection_dependents_by_spellbook.clear()

            for frames in list(self._collection_frames_by_index.values()):
                frames.clear()
            self._collection_frames_by_index.clear()

            for contract_book_map in list(self._contract_dependents_by_spellbook.values()):
                for dependents in list(contract_book_map.values()):
                    dependents.clear()
                contract_book_map.clear()
            self._contract_dependents_by_spellbook.clear()

            for keys in list(self._contract_keys_by_index.values()):
                keys.clear()
            self._contract_keys_by_index.clear()

            self._binding_key_by_index.clear()

            self._index_owner_spellbook_id.clear()

            del self._states_by_index_id
            del self._states_by_spell_id
            del self._local_topologies
            del self._resolution_by_conduit_id
            del self._collection_dependents_by_spellbook
            del self._collection_frames_by_index
            del self._contract_dependents_by_spellbook
            del self._contract_keys_by_index
            del self._binding_key_by_index
            del self._index_owner_spellbook_id
            # A tombstone, not a delete: `non_resolvable_index_ids` is read without
            # the lock, so a read racing this cleanup must still find a set.
            self._non_resolvable_index_ids = frozenset()
            # The same for the late-bind map, which the meld gate reads without the lock.
            self._late_bind_thread_by_spell_id = {}
            del self._frame
            del self._devops_information_registry
            del self._risk_manager

        # Drop lock last
        del self._lock

    # ------------------------------------------------------------------
    # Registration / lookup
    # ------------------------------------------------------------------
    def register_index(
            self,
            spell_index: SpellIndex,
            owner_spellbook_id: Optional[str] = None,
            *,
            resolvable: Optional[bool] = None,
            binding_key: Optional[Tuple[str, str]] = None,
            late_bind_thread_id: Optional[int] = None,
    ) -> SpellSystemState:
        """
        Ensure a SpellSystemState exists for the given spell index and return it.

        Behaviour:
        - If this is the first time we see `spell_index.id`, create a new
          SpellSystemState with `spell_index.selected_spell_id` as the current_spell_id.
        - If it already exists, update its current_spell_id to match
          `spell_index.selected_spell_id`.
        - Update the spell-id index so `get_by_spell_id(...)` can resolve
          by current version id.
        - Record the owning Spellbook id for targeted, spellbook-scoped
          collection revalidation.
        - Mark the spell index as structurally gated with reason
          SpellStateChangeReason.register_or_rebind, the mark its next meld reads.
        - Retire every per-conduit resolution verdict already held for
          `spell_index.selected_spell_id` (`_forget_resolution_verdicts_locked`),
          so a version id that re-enters the frame - a rebind of the same
          class at the same address after `cleanup_spell`, a notch back to a
          member that was active before, a transfer - is resolved again by each
          conduit before it is built there. A first-time id has no verdict to
          drop. Either way the retirement is reported to the RiskManager with
          the SpellIndex id as the lineage (0.2.8335), so every conduit tracking
          the lineage waits for a check again. The report runs before the
          capability below is published, so the flag it writes may read the
          previous exclusion set; the gate this call publishes next, or the
          republish when the flag changed while gated, writes the flag again
          from the new set.
        - Record the selected version's resolution capability as the
          `SpellState.non_resolvable` flag (`_record_selected_capability`)
          before the index is gated, so the RiskManager callback that the gate
          publishes already sees it: `resolvable=False` sets the flag,
          `resolvable=True` clears it, and None keeps it only while the index
          still selects the version the state tracked - a new state, or another
          selection with no stated capability, clears it, so an exclusion
          recorded for one version never covers another.
        - When that write changed the flag and the index was already `gated`,
          the gate publishes nothing (`set_validity` publishes only a changed
          validity), so publish the current validity again
          (`SpellSystemState._republish_validity`): every conduit holding the
          SpellIndex refreshes its Book flag with the new flag - a borrower whose
          copy came back by reactivation was never re-registered with RiskManager
          until 0.2.8333 (C9 of GitHub #209); since then
          `Spellbook._reactivate_contracted_spell` registers it, and this publish
          still reaches every holder.
        - Keep the published set of flagged spell indexes in step with the flag
          (`_publish_non_resolvable_membership_locked`), also before the gate
          publishes, so the refresh that event runs reads the new set.
        - Record `binding_key` as the SpellIndex's binding key when one is given;
          None keeps the key recorded before. The downstream walk
          (`mark_dependents_for_revalidation`) reaches the SpellContract
          consumers of a SpellIndex through this key, because a consumer declares
          the key, not an edge to the SpellIndex.
        - Mark a late bind when `late_bind_thread_id` is given (#330,
          2026-11-23): the state gains `SpellState.late_bind_in_progress` and the
          selected spell id is published in `late_bind_thread_ids` with that
          thread id, in the same locked section, so a meld that can read the
          state can read the mark. `Spellbook.bind` passes it for a bind after
          conjure and calls this before its Book maps publish the spell. None
          leaves an existing mark as it is.

        This is intended to be called from Spellbook.bind(...) or equivalent.

        Args:
            spell_index:
                The index whose selected version is (re)registered.
            owner_spellbook_id:
                The owning Spellbook's id, recorded for the spellbook-scoped
                collection and contract indices; None leaves the recorded owner
                as it is.
            resolvable:
                The selected version's `Spell.resolvable`, or None when the
                caller does not state it (a registration that keeps the
                selection, such as the ownership transfer's disable step).
            binding_key:
                The selected version's normalized `(frame_key, binding_key)` -
                `Spell._key`, the form `SpellContract.canonical_key` takes - or
                None to keep the recorded key (bind and notch pass it; the
                ownership transfer's registrations keep the SpellIndex's key).
            late_bind_thread_id:
                The id (`threading.get_ident()`) of the thread whose bind window
                registers this version after its Book was conjured, or None for
                any other registration.

        Returns:
            SpellSystemState:
                The SpellIndex's live state.

        Raises:
            TypeError:
                If `resolvable` is neither None nor a bool, `binding_key` is
                neither None nor a pair of strings, or `late_bind_thread_id` is
                neither None nor an int; nothing is registered.
            RuntimeError:
                If the index selects no version.

        Threading:
            Runs under the registry lock. The capability write and the gate take
            the state's lock inside it (registry -> state), and the RiskManager
            callbacks - the retirement report among them - run inside the
            registry lock, outside the state lock (registry -> RiskManager).
        """
        if resolvable is not None and type(resolvable) is not bool:
            raise TypeError(
                "register_index(resolvable=...) takes the selected version's Spell.resolvable (a bool) or None; "
                f"got {type(resolvable).__name__}. Pass spell.resolvable for the version the index selects."
            )
        if binding_key is not None and not (
                type(binding_key) is tuple
                and len(binding_key) == 2
                and type(binding_key[0]) is str
                and type(binding_key[1]) is str
        ):
            raise TypeError(
                "register_index(binding_key=...) takes the selected version's normalized (frame_key, binding_key) "
                f"pair of strings or None; got {binding_key!r}. Pass spell._key for the version the index selects."
            )
        if late_bind_thread_id is not None and type(late_bind_thread_id) is not int:
            raise TypeError(
                "register_index(late_bind_thread_id=...) takes the binding thread's id (an int, threading.get_ident()) "
                f"or None; got {type(late_bind_thread_id).__name__}."
            )
        index_id = spell_index.id
        current_id = spell_index.selected_spell_id
        if current_id is None:
            raise RuntimeError("spell_index.selected_spell_id is unavailable during registration.")

        with self._lock:
            state = self._states_by_index_id.get(index_id)
            if state is None:
                state = SpellSystemState(index_id, current_id)
                if self._risk_manager is not None:
                    state._set_risk_manager(self._risk_manager)
                self._states_by_index_id[index_id] = state
                selection_kept = False
            else:
                # Whether the state already tracked this version decides what a
                # registration with no stated capability does to the flag.
                selection_kept = state.current_spell_id == current_id
                # Keep current version id in sync
                state.update_current_spell_id(current_id)

            # Refresh the spell-id index as well
            self._states_by_spell_id[current_id] = state

            # The version id is (re)entering the frame: no conduit may keep a
            # resolution verdict recorded for an earlier life of the same id.
            self._forget_resolution_verdicts_locked(
                current_id,
                lineage_id=index_id,
                change_reason=SpellStateChangeReason.register_or_rebind,
            )

            if owner_spellbook_id is not None:
                existing_owner = self._index_owner_spellbook_id.get(index_id)
                if existing_owner is not None and existing_owner != owner_spellbook_id:
                    self._remove_index_from_collection_index(existing_owner, index_id)
                    self._remove_index_from_contract_index(existing_owner, index_id)
                    self._collection_frames_by_index.pop(index_id, None)
                self._index_owner_spellbook_id[index_id] = owner_spellbook_id

            if binding_key is not None:
                self._binding_key_by_index[index_id] = binding_key

            # The selected version's capability, written before the gate below
            # publishes, so the RiskManager callback it runs already sees it.
            flag_changed = self._record_selected_capability(state, resolvable, selection_kept)
            self._publish_non_resolvable_membership_locked(
                index_id, state.has_flag(SpellState.non_resolvable)
            )
            if late_bind_thread_id is not None:
                # The late-bind mark (#330): flag-only on the state, published beside it in the same locked section.
                state.update_flags(flags_to_add=(SpellState.late_bind_in_progress,))
                self._publish_late_bind_mark_locked(current_id, late_bind_thread_id)
            gate_was_closed = state.validity is SpellValidity.gated

            # Any (re)binding is treated as structural change.
            state.mark_structural_change(change_reason=SpellStateChangeReason.register_or_rebind)

            if flag_changed and gate_was_closed:
                # Already gated, so the gate published nothing: tell the conduits
                # holding this SpellIndex about the changed flag here.
                state._republish_validity()

            return state

    @staticmethod
    def _record_selected_capability(
            state: SpellSystemState,
            resolvable: Optional[bool],
            selection_kept: bool,
    ) -> bool:
        """
        Write the selected version's capability as `SpellState.non_resolvable`; caller holds `_lock`.

        Contract:
            - False adds the flag; True removes it.
            - None keeps the flag only when `selection_kept` (the state already
              tracked this version): a new state or another selection removes it,
              so an exclusion recorded for one version never covers another.
            - Flag-only (`SpellSystemState.update_flags`); publishes nothing.

        Args:
            state:
                The SpellIndex's live state.
            resolvable:
                The selected version's `Spell.resolvable`, or None.
            selection_kept:
                Whether the state already tracked the selected version.

        Returns:
            bool:
                True when the flag changed.
        """
        if resolvable is False:
            return state.update_flags(flags_to_add=(SpellState.non_resolvable,))
        if resolvable is True or not selection_kept:
            return state.update_flags(flags_to_remove=(SpellState.non_resolvable,))
        return False

    def _publish_non_resolvable_membership_locked(self, index_id: str, member: bool) -> None:
        """
        Put `index_id` in or out of the published set of flagged spell indexes; caller holds `_lock`.

        Contract:
            - `member` is whether the SpellIndex's state carries
              `SpellState.non_resolvable` now; the set follows it.
            - The set is replaced, never mutated, so a reader keeps a consistent
              snapshot; nothing is replaced when the membership already matches.

        Args:
            index_id:
                Spell-index id (`SpellIndex.id`).
            member:
                Whether the SpellIndex belongs in the set.

        Returns:
            None.
        """
        published = self._non_resolvable_index_ids
        if (index_id in published) == member:
            return
        self._non_resolvable_index_ids = (published | {index_id}) if member else (published - {index_id})

    def get_by_index_id(self, index_id: str) -> Optional[SpellSystemState]:
        """
        Lookup a SpellSystemState by spell-index id.

        This is the primary spell-index-first lookup path for callers that already
        have a `SpellIndex.id`.

        Args:
            index_id:
                Spell-index id (`SpellIndex.id`); an empty id returns None without reading the registry.

        Returns:
            - The SpellSystemState instance for this spell index, or
            - None if no state has been registered for the id.

        Raises:
            AttributeError:
                If the registry has been cleaned and `index_id` is not empty: cleanup deletes the lock and the
                maps, and the lock is read first.

        Threading:
            Reads under the registry lock; calls out to nothing.
        """
        if not index_id:
            return None
        with self._lock:
            return self._states_by_index_id.get(index_id)

    def get_by_spell_id(self, spell_id: str) -> Optional[SpellSystemState]:
        """
        Lookup a SpellSystemState by current spell version id.

        This is a convenience when the caller only knows the version id
        (for example, `SpellIndex.selected_spell_id`) and wants to find the associated
        spell-index state without resolving the index id separately.

        Args:
            spell_id:
                Spell version id; an empty id returns None without reading the registry.

        Returns:
            - The SpellSystemState instance, or
            - None if no state is currently indexed for that spell id.

        Raises:
            AttributeError:
                If the registry has been cleaned and `spell_id` is not empty: cleanup deletes the lock and the
                maps, and the lock is read first.

        Threading:
            Reads under the registry lock; calls out to nothing.
        """
        if not spell_id:
            return None
        with self._lock:
            return self._states_by_spell_id.get(spell_id)

    def owner_spellbook_id(self, index_id: str) -> Optional[str]:
        """
        Return the id of the Book a SpellIndex was registered with as its owner.

        Purpose:
            The public read of the owner-Book map (0.2.8335): the incident
            producers pin an incident to the Book that owns the lineage, and the
            lineage-settled announcement is per Book.

        Contract:
            - Answers what `register_index(owner_spellbook_id=...)` recorded: a
              registration naming another owner moves it, one naming None keeps
              it, and `unregister_index` drops it.
            - None for an empty id, an unknown id, or an index registered without
              an owner.
            - Changes nothing and publishes nothing.

        Args:
            index_id:
                Spell-index id (`SpellIndex.id`).

        Returns:
            Optional[str]:
                The owner Book's public id (`Spellbook.id`), or None.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or
                while waiting for its lock.

        Threading:
            Reads under the registry lock; calls out to nothing.
        """
        self.check_cleaned()
        if not index_id:
            return None
        with self._lock:
            self.check_cleaned()
            return self._index_owner_spellbook_id.get(index_id)

    def index_has_flag(self, index_id: str, flag: SpellState) -> bool:
        """
        Return whether the SpellIndex registered under `index_id` carries `flag`.

        Purpose:
            The per-index flag read. It reads the registry rather than a held
            state reference, so a SpellIndex removed meanwhile answers False.
            RiskManager does not probe per key: for `SpellState.non_resolvable` it
            reads the set this registry publishes (`non_resolvable_index_ids`).

        Contract:
            - False for an empty id or an id with no registered state.
            - Otherwise the state's `has_flag(flag)`, read under the registry
              lock. A state leaves the registry before it is cleaned
              (`unregister_index` pops it first; `cleanup` cleans under this
              lock), so the state read here is live.

        Args:
            index_id:
                Spell-index id (`SpellIndex.id`).
            flag:
                The SpellState member to look for.

        Returns:
            bool:
                True when the registered state carries the flag.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`).

        Threading:
            Registry lock, then the state's lock - the registry's only order. The
            registry lock is reentrant, so a caller already holding it may call
            this.
        """
        self.check_cleaned()
        if not index_id:
            return False
        with self._lock:
            self.check_cleaned()
            state = self._states_by_index_id.get(index_id)
            if state is None:
                return False
            return state.has_flag(flag)

    @property
    def non_resolvable_index_ids(self) -> FrozenSet[str]:
        """
        Return the spell indexes whose state carries `SpellState.non_resolvable`.

        Purpose:
            RiskManager's exclusion set: a risky key in it is left out of its
            Book's validation flag, with one subset test per refresh instead of a
            registry probe per key.

        Contract:
            - Exactly the registered spell indexes whose state carries the flag:
              `register_index` puts a SpellIndex in or out right after it writes the
              flag and before its gate publishes, and `unregister_index` takes it
              out, so a removed SpellIndex is never in it.
            - The set is replaced whole, never mutated; the caller may keep the
              returned set as a snapshot.

        Returns:
            FrozenSet[str]:
                The published set; empty when nothing is flagged.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`).

        Threading:
            Lock-free, one reference read. A read racing a registration sees the
            set from before or after it, and the RiskManager refresh that the
            registration publishes reads the new one. A read racing cleanup finds
            the empty tombstone set, never a missing attribute.
        """
        self.check_cleaned()
        return self._non_resolvable_index_ids

    @property
    def late_bind_thread_ids(self) -> Dict[str, int]:
        """
        Return the spell ids an open late bind has marked, each to the id of the thread binding it.

        Purpose:
            The meld gate's read (`Meld._refuse_open_late_bind`, #330, 2026-11-23):
            while a late bind's window is open, a meld on another thread that reaches
            one of the window's spells is refused, and the binding thread's own melds
            pass. One lock-free reference read answers both, and an empty map - no
            late bind open in the frame - answers at once.

        Contract:
            - Exactly the spell ids whose state carries
              `SpellState.late_bind_in_progress`: `register_index(...,
              late_bind_thread_id=...)` adds one in the section that sets the flag,
              and `clear_late_bind_marks` and `unregister_index` take it out with
              the flag.
            - The map is replaced whole, never mutated: the caller may keep the
              returned map as a snapshot and must not mutate it.

        Returns:
            Dict[str, int]:
                Spell id -> binding thread id (`threading.get_ident()`); empty
                when no late bind is open.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`).

        Threading:
            Lock-free, one reference read. A read racing a mark or a clear sees the
            map from before or after it. A late bind publishes its mark before its
            Book maps publish the spell, so a meld that found the spell reads a map
            that holds it. A read racing cleanup finds the empty tombstone map.
        """
        self.check_cleaned()
        return self._late_bind_thread_by_spell_id

    def clear_late_bind_marks(self, spell_ids: Iterable[str]) -> None:
        """
        End the late-bind marks of the given spell ids: their window is over.

        Purpose:
            `Spellbook._end_bind_window` calls this when the outermost bind window
            ends, committed or not - after the compile that follows a commit (#362) -
            so the window's spells meld like any other again (#330, 2026-11-23).

        Contract:
            - For each spell id, removes `SpellState.late_bind_in_progress` from the
              state registered under it (flag-only: no validity changes and nothing
              is published) and takes the id out of `late_bind_thread_ids`.
            - An id with no registered state, or not marked, is skipped: a lineage
              disposed meanwhile (`cleanup_spell`) already left both.
            - The published map is replaced once, after the loop.

        Args:
            spell_ids:
                The spell ids the window marked.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`).

        Threading:
            Runs under the registry lock and takes each state's lock under it
            (registry -> state, the registry's only order).
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            published = self._late_bind_thread_by_spell_id
            remaining: Optional[Dict[str, int]] = None
            for spell_id in spell_ids:
                state = self._states_by_spell_id.get(spell_id)
                if state is not None:
                    state.update_flags(flags_to_remove=(SpellState.late_bind_in_progress,))
                if spell_id in published:
                    if remaining is None:
                        remaining = dict(published)
                    remaining.pop(spell_id, None)
            if remaining is not None:
                self._late_bind_thread_by_spell_id = remaining

    def _publish_late_bind_mark_locked(self, spell_id: str, thread_id: Optional[int]) -> None:
        """
        Put one spell id in or out of the published late-bind map; caller holds `_lock`.

        Contract:
            - An int publishes `spell_id -> thread_id`; None takes the id out.
            - The map is replaced, never mutated, so a lock-free reader keeps a
              consistent snapshot; nothing is replaced when it already matches.

        Args:
            spell_id:
                The marked version's spell id.
            thread_id:
                The binding thread's id, or None to remove the mark.

        Returns:
            None.
        """
        published = self._late_bind_thread_by_spell_id
        if thread_id is None:
            if spell_id not in published:
                return
            remaining = dict(published)
            remaining.pop(spell_id, None)
            self._late_bind_thread_by_spell_id = remaining
            return
        if published.get(spell_id) == thread_id:
            return
        updated = dict(published)
        updated[spell_id] = thread_id
        self._late_bind_thread_by_spell_id = updated

    # ------------------------------------------------------------------
    # Internal indexing helpers
    # ------------------------------------------------------------------

    def _remove_index_from_collection_index(
            self,
            spellbook_id: str,
            index_id: str,
    ) -> None:
        """
        Remove one spell index from the spellbook-scoped collection-dependency index.

        This is the cleanup side of the list[Frame]-dependent reverse index.
        When a spell index changes owners or is removed, every collection-frame key
        previously associated with that index must be detached so stale
        spellbook-level revalidation targets do not survive.
        """
        if not spellbook_id or not index_id:
            return

        frames = self._collection_frames_by_index.get(index_id)
        if not frames:
            return

        book_index = self._collection_dependents_by_spellbook.get(spellbook_id)
        if not book_index:
            return

        for frame_key in frames:
            dependents = book_index.get(frame_key)
            if dependents is None:
                continue
            dependents.discard(index_id)
            if not dependents:
                book_index.pop(frame_key, None)

        if not book_index:
            self._collection_dependents_by_spellbook.pop(spellbook_id, None)

    def _remove_index_from_contract_index(
            self,
            spellbook_id: str,
            index_id: str,
    ) -> None:
        """
        Remove one spell index from the spellbook-scoped contract-dependent index.

        This is the companion cleanup path for `SpellContract` reverse-index
        state. It detaches every contract key previously recorded for the
        spell index and removes empty spellbook buckets when the last dependent is
        gone.
        """
        keys = self._contract_keys_by_index.pop(index_id, None)
        if not keys:
            return

        book_index = self._contract_dependents_by_spellbook.get(spellbook_id)
        if not book_index:
            return

        for contract_key in keys:
            dependents = book_index.get(contract_key)
            if dependents is None:
                continue
            dependents.discard(index_id)
            if not dependents:
                book_index.pop(contract_key, None)

        if not book_index:
            self._contract_dependents_by_spellbook.pop(spellbook_id, None)

    # ------------------------------------------------------------------
    # Dependency wiring (Phase 3/4 integration)
    # ------------------------------------------------------------------
    def update_dependencies(self, spell_index: SpellIndex, dependency_ids: Iterable[str]) -> None:
        """
        Attach direct dependency ids for this spell index and update reverse edges.

        `dependency_ids` are generic "spell ids" (version or index ids) - the
        SpellCrafter / Spellbook decides the semantics. This manager only
        cares about connectivity, not the type system.

        Behaviour:
        - Ensure there is a SpellSystemState for this spell index (create if missing).
        - Compute the delta between previous and new dependency sets.
        - Remove reverse edges from dependencies we no longer reference.
        - Add reverse edges for new dependencies.
        - Mark this spell index as gated due to dependency change.

        Args:
            spell_index:
                The index whose dependencies are replaced: its `id` keys the state, and its
                `selected_spell_id` seeds a state created here.
            dependency_ids:
                The full new set of direct dependency ids; empty entries are dropped. Reverse edges are
                added and removed only on the dependencies the spell-id map holds.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the index has no registered state and `spell_index.selected_spell_id` is None.
            ValueError:
                If a state must be created and the index id or the selected spell id is empty
                (`SpellSystemState` refuses an empty id).
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps, and the lock is read
                first.
            Exception:
                Whatever the attached RiskManager's `on_structural_validity_change` raises when the
                dependency-change gate changes the state's validity (RuntimeError once that RiskManager is
                cleaned); the new edges and the gate are stored by then. An index already gated publishes
                nothing.

        Threading:
            Runs under the registry lock; each state call takes that state's lock inside it (registry ->
            state). The RiskManager publication runs inside the registry lock and outside the state lock
            (registry -> RiskManager).
        """
        index_id = spell_index.id
        new_deps = {d for d in (dependency_ids or []) if d}

        with self._lock:
            state = self._states_by_index_id.get(index_id)
            if state is None:
                # Defensive: create on first use if not present
                current_id = spell_index.selected_spell_id
                if current_id is None:
                    raise RuntimeError(
                        "spell_index.selected_spell_id is unavailable during dependency update."
                    )
                state = SpellSystemState(index_id, current_id)
                if self._risk_manager is not None:
                    state._set_risk_manager(self._risk_manager)
                self._states_by_index_id[index_id] = state

            old_deps = set(state.direct_dependencies)

            # Remove reverse edges for dependencies no longer referenced
            removed = old_deps - new_deps
            for dep_id in removed:
                dep_state = self._states_by_spell_id.get(dep_id)
                if dep_state is not None:
                    dep_state.remove_dependent(index_id)

            # Attach new dependencies and update reverse edges
            state.attach_dependencies(new_deps)
            for dep_id in new_deps:
                dep_state = self._states_by_spell_id.get(dep_id)
                if dep_state is not None:
                    dep_state.add_dependent(index_id)

            # Mark this spell index gated due to dependency changes
            state.mark_dependency_change()

    # ------------------------------------------------------------------
    # Structural marks and impact queries (each mark gates the lineage state the meld reads)
    # ------------------------------------------------------------------
    def mark_structural_change(
            self,
            spell_index: SpellIndex,
            reason: SpellStateChangeReason = SpellStateChangeReason.structure_changed,
    ) -> None:
        """
        Mark a spell index as structurally changed.

        Typical triggers:
        - New version promoted.
        - Class/method profile changed.
        - Binding semantics changed in a way that affects structure.

        Behaviour:
        - Ensure a SpellSystemState exists for the spell index.
        - Mark it structurally gated with the provided reason.

        Args:
            spell_index:
                The index to gate: its `id` keys the state, and its `selected_spell_id` seeds a state created
                here.
            reason:
                The change reason recorded on the state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the index has no registered state and `spell_index.selected_spell_id` is None.
            ValueError:
                If a state must be created and the index id or the selected spell id is empty
                (`SpellSystemState` refuses an empty id).
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps, and the lock is read
                first.
            Exception:
                Whatever the attached RiskManager's `on_structural_validity_change` raises when the gate
                changes the state's validity (RuntimeError once that RiskManager is cleaned); the gate is
                stored by then. An index already gated publishes nothing.

        Threading:
            Runs under the registry lock; the gate takes the state's lock inside it (registry -> state), and
            the RiskManager publication runs inside the registry lock and outside the state lock (registry ->
            RiskManager).
        """
        index_id = spell_index.id
        with self._lock:
            state = self._states_by_index_id.get(index_id)
            if state is None:
                current_id = spell_index.selected_spell_id
                if current_id is None:
                    raise RuntimeError(
                        "spell_index.selected_spell_id is unavailable during structural change."
                    )
                state = SpellSystemState(index_id, current_id)
                if self._risk_manager is not None:
                    state._set_risk_manager(self._risk_manager)
                self._states_by_index_id[index_id] = state

            state.mark_structural_change(change_reason=reason)

    def compute_impact_closure(self, root_index_ids: Iterable[str]) -> Set[str]:
        """
        Compute the transitive closure of impacted spell indexes downstream.

        Args:
            root_index_ids:
                Spell-index ids that changed *directly* (e.g., newly promoted or
                structurally altered). Empty ids are skipped. It is iterated twice
                (the walk, then the root set), so pass a collection: a one-shot
                iterator would leave the root set empty and mark the roots too.

        Behaviour:
        - Walk reverse edges (`direct_dependents`) starting from each root.
        - Build a set of all spell indexes that depend (directly or indirectly)
          on any of the roots.
        - For each impacted spell index:
            * Roots: left in their existing structural state (already gated).
            * Non-roots: marked as transitively dirty (impacted_by_dependency).

        Returns:
            A set of all impacted spell-index ids, including the roots. Ids with
            no registered state are included; they are not walked from or marked.

        Raises:
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps, and the lock is read
                first.
            Exception:
                Whatever the attached RiskManager's `on_structural_validity_change` raises when marking a
                non-root changes its validity (RuntimeError once that RiskManager is cleaned). The marking
                stops there: the indexes marked before it stay marked, the rest are not marked.

        Threading:
            Runs under the registry lock (`unregister_index` calls it holding that lock, which is reentrant).
            Each state read or mark takes the state's lock inside it (registry -> state), and the RiskManager
            publications run inside the registry lock and outside the state lock (registry -> RiskManager).
        """
        impacted: Set[str] = set()
        worklist: List[str] = [index_id for index_id in root_index_ids if index_id]

        with self._lock:
            while worklist:
                current = worklist.pop()
                if current in impacted:
                    continue
                impacted.add(current)

                state = self._states_by_index_id.get(current)
                if state is None:
                    continue

                dependents = state.direct_dependents
                for dependent_id in dependents:
                    if dependent_id not in impacted:
                        worklist.append(dependent_id)

            # Mark all impacted spell indexes as dirty; roots remain
            # structurally gated, others become transitively gated.
            root_set = set(root_index_ids)
            for index_id in impacted:
                state = self._states_by_index_id.get(index_id)
                if state is None:
                    continue

                if index_id in root_set:
                    # Already marked structurally gated; leave as-is.
                    pass
                else:
                    state.mark_transitively_dirty()

        return impacted

    def mark_dependents_for_revalidation(self, index_ids: Iterable[Optional[str]]) -> Set[str]:
        """
        Mark for revalidation every index downstream of `index_ids`, by registry edge or by contract key.

        Purpose:
            A notch changes what every dependent of the notched index resolves: a dependent's plan names the
            old version, and the topology it expands may too. `Spellbook._apply_notch` calls this with the
            notched index, so each dependent's next meld rechecks its structure and rebuilds against the
            versions now active (contract_recheck_on_notch_2026_10_16, D2). A whole check calls it as well, with the
            spells that it finds broken and those that were broken before it (0.2.8367, GitHub #535). Mark only: no
            plan, context or object is touched here.

        Contract:
            - The walk starts from the given indexes (the seeds) and follows, from every index it reaches,
              the reverse dependency edges (`direct_dependents`, recorded by Phase 3's `update_dependencies`) and
              the SpellContract consumers, in every Spellbook of the frame, of the binding key that index was
              registered under (`register_index(binding_key=...)`) - a contract consumer declares a key, not an
              edge. A SpellIndex with no recorded key is followed by its edges only.
            - An index reached by an edge gets `mark_transitively_dirty()` (gated, `impacted_by_dependency`,
              transitively dirty); one reached as a contract consumer gets rule 2's contract mark (gated,
              `contract_unvalidated`, not transitively dirty); one reached both ways gets the contract mark,
              then the edge mark.
            - Seeds are never marked (each caller gates its seeds for their own change), and a dependent with
              no registered state is passed over. Each index is visited once, so a cycle of edges or contracts
              terminates.
            - `set_validity` publishes a validity only when it changes, so a walk over indexes already gated
              publishes nothing.
            - The traversal (`_walk_dependents_locked`) is shared with `dependents_of`, which answers the
              same set without marking it.

        Args:
            index_ids:
                Spell-index ids whose change starts the walk; empty and None ids are ignored.

        Returns:
            Set[str]:
                The spell-index ids this call marked, seeds excluded; empty when nothing is downstream.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Runs under the registry lock; each mark takes the state's lock inside it (registry -> state) and
            publishes to RiskManager inside the registry lock and outside the state lock, the order every
            registry mark takes. It takes no Book, conduit, ward or contract lock, so a caller may hold those.
        """
        self.check_cleaned()
        seeds = {index_id for index_id in index_ids if index_id}
        if not seeds:
            return set()
        with self._lock:
            self.check_cleaned()
            return self._mark_dependents_locked(seeds)

    def dependents_of(self, index_ids: Iterable[str]) -> Set[str]:
        """
        Return every index downstream of `index_ids`, by registry edge or by contract key, marking nothing.

        Purpose:
            The read-only form of the downstream walk (0.2.8335): an incident producer names the dependents of
            a broken spell from it without re-gating anything, so a check never changes what it reports on.

        Contract:
            - The walk `mark_dependents_for_revalidation` takes (`_walk_dependents_locked`): from every index
              it reaches, the reverse dependency edges (`direct_dependents`) and the SpellContract consumers,
              in every Spellbook of the frame, of the binding key that index was registered under; each index
              visited once, so a cycle terminates.
            - The answer is exactly the set the marking walk would mark: seeds excluded, and an index with no
              registered state left out.
            - Marks nothing: no validity, flag or change reason changes, and no RiskManager callback runs.
            - Empty and None ids are ignored; with no usable seed the answer is empty.

        Args:
            index_ids:
                Spell-index ids whose dependents are wanted.

        Returns:
            Set[str]:
                The spell-index ids downstream of the seeds, seeds excluded; empty when nothing is downstream.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Runs under the registry lock; the walk reads each state's reverse edges under that state's lock
            (registry -> state, as the marking walk does). Calls out to nothing.
        """
        self.check_cleaned()
        seeds = {index_id for index_id in index_ids if index_id}
        if not seeds:
            return set()
        with self._lock:
            self.check_cleaned()
            edge_reached, contract_reached = self._walk_dependents_locked(seeds)
            return {
                index_id
                for index_id in (edge_reached | contract_reached) - seeds
                if index_id in self._states_by_index_id
            }

    def takers_of(self, index_id: str) -> Set[str]:
        """
        Return the indexes built directly with the class of `index_id`, marking nothing (GitHub #387).

        Purpose:
            `cleanup_spell` names each class that takes the class it removes; what is built further up isn't named.

        Contract:
            - The first step of the downstream walk (`_walk_dependents_locked`) and no further: the reverse
              dependency edges (`direct_dependents`) and the SpellContract consumers, in every Spellbook of the frame,
              of the binding key the index was registered under.
            - The index itself is left out, as is one with no registered state.
            - Marks nothing.

        Args:
            index_id:
                The spell-index id of the class.

        Returns:
            Set[str]:
                The spell-index ids that take it.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Runs under the registry lock; reads the state's reverse edges under its own lock (registry -> state).
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            takers: Set[str] = set()
            state = self._states_by_index_id.get(index_id)
            if state is not None:
                takers.update(state.direct_dependents)
            binding_key = self._binding_key_by_index.get(index_id)
            if binding_key is not None:
                for book_index in self._contract_dependents_by_spellbook.values():
                    takers.update(book_index.get(binding_key, ()))
            takers.discard(index_id)
            return {taker for taker in takers if taker in self._states_by_index_id}

    def _walk_dependents_locked(
            self,
            seeds: Set[str],
            visible_spell_ids: Optional[Container[str]] = None,
    ) -> Tuple[Set[str], Set[str]]:
        """
        Walk downstream of `seeds` without marking anything; the caller holds `_lock`.

        Purpose:
            The one traversal behind `_mark_dependents_locked` (which marks what it returns) and
            `dependents_of` (which only reads it), so the names and the marks never drift apart.

        Contract:
            - Follows reverse edges and the contract consumers of each reached index's binding key, across
              every Spellbook, visiting each index once (see `mark_dependents_for_revalidation`).
            - Reports how each index was reached: by edge, by contract key, or both. Seeds can appear in either
              set when a cycle reaches them; callers drop them. Indexes with no registered state are reported
              too; callers skip them.
            - With `visible_spell_ids`, an index whose current version isn't in it is neither reported nor followed
              (0.2.8367, GitHub #532). A plan only takes in what its Book sees, so the walk stays inside that Book's
              world, however many others build on the same seeds.
            - Changes nothing.

        Args:
            seeds:
                Non-empty spell-index ids the walk starts from.
            visible_spell_ids:
                The ids of the active versions that one Book sees. None, the default, follows every index.

        Returns:
            Tuple[Set[str], Set[str]]:
                (edge_reached, contract_reached): the ids reached by a reverse edge, and the ids reached as a
                contract consumer.
        """
        edge_reached: Set[str] = set()
        contract_reached: Set[str] = set()
        visited: Set[str] = set(seeds)
        worklist: List[str] = list(seeds)
        while worklist:
            current = worklist.pop()
            followers: List[str] = []
            state = self._states_by_index_id.get(current)
            if state is not None:
                dependents = state.direct_dependents
                if visible_spell_ids is not None:
                    dependents = self._select_visible_locked(dependents, visible_spell_ids)
                edge_reached.update(dependents)
                followers.extend(dependents)
            binding_key = self._binding_key_by_index.get(current)
            if binding_key is not None:
                for book_index in self._contract_dependents_by_spellbook.values():
                    consumers = book_index.get(binding_key)
                    if consumers and visible_spell_ids is not None:
                        consumers = self._select_visible_locked(consumers, visible_spell_ids)
                    if consumers:
                        contract_reached.update(consumers)
                        followers.extend(consumers)
            for follower in followers:
                if follower not in visited:
                    visited.add(follower)
                    worklist.append(follower)
        return edge_reached, contract_reached

    def _select_visible_locked(self, index_ids: Iterable[str], visible_spell_ids: Container[str]) -> Set[str]:
        """
        Return those of `index_ids` whose current version one Book sees; the caller holds `_lock`.

        Contract:
            - An index counts when it has a registered state, and that state's current version is in
              `visible_spell_ids`. One without a state is left out.
            - Changes nothing.

        Args:
            index_ids:
                Spell-index ids to choose from.
            visible_spell_ids:
                The ids of the active versions that the Book sees.

        Returns:
            Set[str]: The visible ones, in a set of their own.
        """
        visible: Set[str] = set()
        for index_id in index_ids:
            state = self._states_by_index_id.get(index_id)
            if state is not None and state.current_spell_id in visible_spell_ids:
                visible.add(index_id)
        return visible

    def _mark_dependents_locked(
            self,
            seeds: Set[str],
            owner_spellbook_id: Optional[str] = None,
            visible_spell_ids: Optional[Container[str]] = None,
    ) -> Set[str]:
        """
        Walk downstream of `seeds` and mark every index reached; the caller holds `_lock`.

        Purpose:
            The one body behind `mark_dependents_for_revalidation` (a notch), the walk-on of
            `mark_contract_dependents_dirty` (a contract change) and `mark_dependents_on_borrowed_consumers`, so all
            three fan out the same way.

        Contract:
            - Follows reverse edges and the contract consumers of each reached index's binding key, across
              every Spellbook, visiting each index once (see `mark_dependents_for_revalidation`); the
              traversal is `_walk_dependents_locked`, the one `dependents_of` reads.
            - Marks after the walk, so an index's mark knows every way it was reached: the contract mark
              first, then the edge mark. Seeds are never marked; indexes with no registered state are
              skipped, and so are those of other Books when `owner_spellbook_id` names one.

        Args:
            seeds:
                Non-empty spell-index ids the walk starts from.
            owner_spellbook_id:
                The Book whose indexes are marked. None, the default, marks those of every Book.
            visible_spell_ids:
                Keeps the walk inside what one Book sees (`_walk_dependents_locked`). None, the default, follows
                every index.

        Returns:
            Set[str]:
                The spell-index ids marked.
        """
        edge_reached, contract_reached = self._walk_dependents_locked(seeds, visible_spell_ids)

        marked: Set[str] = set()
        for index_id in (edge_reached | contract_reached) - seeds:
            state = self._states_by_index_id.get(index_id)
            if state is None:
                continue
            if owner_spellbook_id is not None and self._index_owner_spellbook_id.get(index_id) != owner_spellbook_id:
                continue
            if index_id in contract_reached:
                state.set_validity(
                    SpellValidity.gated,
                    change_reason=SpellStateChangeReason.contract_unvalidated,
                    flags_to_add=[SpellState.contract_unvalidated],
                    transitively_dirty=False,
                )
            if index_id in edge_reached:
                state.mark_transitively_dirty()
            marked.add(index_id)
        return marked

    # ------------------------------------------------------------------
    # Introspection helpers
    # ------------------------------------------------------------------
    def iter_states(self) -> List[SpellSystemState]:
        """
        Return a snapshot of all registered spell-index states.

        Returns:
            A list of `SpellSystemState` objects. The list is detached from the
            underlying registry dict so callers cannot accidentally keep a
            live iterator into internal state.
        """
        with self._lock:
            return list(self._states_by_index_id.values())

    @property
    def devops_information_registry(self) -> DevopsInformationRegistry:
        """
        Return the borrowed frame-owned dev-ops information registry.

        Returns:
            DevopsInformationRegistry:
                Borrowed topology/transaction registry for this frame.
        """
        return self._devops_information_registry

    # ------------------------------------------------------------------
    # Per-conduit resolution state (Phases 5-7)
    # ------------------------------------------------------------------
    def get_conduit_resolution_state(self, conduit_id: str) -> Optional[ConduitResolutionState]:
        """
        Retrieve the per-conduit resolution state for a given conduit id.

        This is the read path for conduit-local Phase 5-7 state. It does not
        create a missing state object; callers that need create-or-return
        behavior should use `get_or_create_conduit_resolution_state(...)`.

        Args:
            conduit_id:
                Conduit identifier used as the resolution-state key.
        Returns:
            Optional[ConduitResolutionState]:
                The resolution state if present; otherwise None.
        """
        with self._lock:
            return self._resolution_by_conduit_id.get(conduit_id)

    def get_or_create_conduit_resolution_state(self, conduit_id: str) -> ConduitResolutionState:
        """
        Retrieve or create the per-conduit resolution state for a conduit id.

        This is the single creation gateway for conduit-local Phase 5-7 state.
        The returned object is the live `ConduitResolutionState` owned by this
        registry, so later writes to spell validity, root validity, diagnostics,
        and dirty state all converge on the same conduit bucket.

        Args:
            conduit_id:
                Conduit identifier used as the resolution-state key.
        Contract:
            - Returns the existing live state object when the conduit has
              already been registered in the resolution registry.
            - Creates a new state object on first use and wires the current
              `RiskManager` into it so conduit-local verdict changes keep
              risk tracking in sync.
            - Never returns a detached copy.
        Returns:
            ConduitResolutionState:
                The resolution state instance for this conduit.
        Raises:
            ValueError:
                If conduit_id is empty.
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and
                the maps, so the first read of either raises.
        """
        with self._lock:
            state = self._resolution_by_conduit_id.get(conduit_id)
            if state is None:
                state = ConduitResolutionState(conduit_id)
                if self._risk_manager is not None:
                    state._set_risk_manager(self._risk_manager)
                self._resolution_by_conduit_id[conduit_id] = state
            return state

    def unregister_index(self, spell_index: SpellIndex) -> Optional[SpellSystemState]:
        """
        Remove a spell index and its indices from this registry.

        Behaviour:
        - Compute impact closure before removing the spell index, so dependents
          are marked as gated/dirty for revalidation.
        - Remove the spell-index entry from `_states_by_index_id`.
        - Remove the current spell id entry from `_states_by_spell_id`.
        - Take the SpellIndex out of the published set of flagged spell indexes,
          and its current spell id out of the published late-bind map (#330): a
          lineage disposed while its bind window is open leaves no mark behind.
        - Remove the local topology entry for the current spell id. The topology itself is not cleaned:
          a reader that took it from `get_local_topology` may still be reading it, with no lock, so
          dropping it leaves it to that reader (see `register_local_topology`).
        - Remove collection/contract indices for the owning spellbook, and
          forget the SpellIndex's binding key.
        - Detach this spell index from reverse-dependency edges.
        - Retire the current spell id's resolution verdicts in every registered
          `ConduitResolutionState` (`_forget_resolution_verdicts_locked`), so no
          conduit answers `valid` for a definition that no longer exists, and a
          later bind under the same content-stable id starts unresolved. The
          retirement is reported to the RiskManager with the SpellIndex id as
          the lineage, in both branches - a state still registered, or none
          (0.2.8335).
        - Notify RiskManager so spellbooks referencing this spell index require validation.
        - Cleanup the removed SpellSystemState.

        Args:
            spell_index: Spell index to unregister (required).
        Returns:
            Optional[SpellSystemState]:
                The removed SpellSystemState instance, or None if it was not present.
        Raises:
            AttributeError: If spell_index is None (its `id` is read first).
            AttributeError: If the registry has been cleaned: cleanup deletes the lock and the maps, so the
                first read of either raises.
        """
        index_id = spell_index.id
        removed_state: Optional[SpellSystemState] = None
        current_spell_id: Optional[str] = None
        owner_spellbook_id: Optional[str] = None
        dependencies: Set[str] = set()
        with self._lock:
            if index_id in self._states_by_index_id:
                self.compute_impact_closure([index_id])
            removed_state = self._states_by_index_id.pop(index_id, None)
            if removed_state is None:
                # Still clear the spell-id index if it points to this spell index.
                current_spell_id = spell_index.selected_spell_id
                if current_spell_id and self._states_by_spell_id.get(current_spell_id) is not None:
                    self._states_by_spell_id.pop(current_spell_id, None)
                if current_spell_id:
                    self._publish_late_bind_mark_locked(current_spell_id, None)
                    self._forget_resolution_verdicts_locked(
                        current_spell_id,
                        lineage_id=index_id,
                        change_reason=SpellStateChangeReason.cleaned_up_spell,
                    )
                self._binding_key_by_index.pop(index_id, None)
                return None

            current_spell_id = removed_state.current_spell_id
            # A removed SpellIndex is never in the published flagged set, nor its spell id in the late-bind map.
            self._publish_non_resolvable_membership_locked(index_id, False)
            if current_spell_id:
                self._publish_late_bind_mark_locked(current_spell_id, None)

            if current_spell_id and self._states_by_spell_id.get(current_spell_id) is removed_state:
                self._states_by_spell_id.pop(current_spell_id, None)

            if current_spell_id:
                self._local_topologies.pop(current_spell_id, None)

            owner_spellbook_id = self._index_owner_spellbook_id.pop(index_id, None)
            self._binding_key_by_index.pop(index_id, None)

            if owner_spellbook_id is not None:
                self._remove_index_from_collection_index(owner_spellbook_id, index_id)
                self._remove_index_from_contract_index(owner_spellbook_id, index_id)
                self._collection_frames_by_index.pop(index_id, None)

            dependencies = removed_state.direct_dependencies

            # The definition is leaving the frame: retire its per-conduit
            # resolution verdicts so no conduit keeps a stale `valid` under its
            # content-stable id (a rebind would inherit it and skip phases 5-11).
            if current_spell_id:
                self._forget_resolution_verdicts_locked(
                    current_spell_id,
                    lineage_id=index_id,
                    change_reason=SpellStateChangeReason.cleaned_up_spell,
                )

            # Detach reverse edges from dependencies that still exist.
            for dep_id in dependencies:
                dep_state = self._states_by_spell_id.get(dep_id)
                if dep_state is None:
                    dep_state = self._states_by_index_id.get(dep_id)
                if dep_state is not None:
                    dep_state.remove_dependent(index_id)

            callback = _get_structural_risk_manager_callback(self._risk_manager)

        if callback is not None:
            callback(
                index_id,
                SpellValidity.CLEANED,
            )
        removed_state.cleanup()
        return removed_state

    def set_risk_manager(self, risk_manager: Optional[RiskManager]) -> None:
        """
        Attach one `RiskManager` to the registry and all live child state
        objects.

        This is the propagation point that keeps newly attached risk tracking
        coherent across both frame-level spell-index state and per-conduit
        resolution state.

        Args:
            risk_manager:
                The RiskManager to publish to, or None to detach. States and conduit states created later are
                given it too, and the registry's own publications go to it: verdict retirements, and the
                CLEANED validity `unregister_index` reports.

        Contract:
            - Replays nothing: only publications made after this call reach the new RiskManager.

        Raises:
            Exception: Whatever a child's `_set_risk_manager` raises, at once; the children after it keep
                their previous RiskManager. Until 0.2.8343 a failed attach was swallowed.
            AttributeError: If the registry has been cleaned: cleanup deletes the lock and the maps, and the
                lock is read first.

        Threading:
            Runs under the registry lock. `SpellSystemState._set_risk_manager` and
            `ConduitResolutionState._set_risk_manager` each only store the reference, under no lock of their
            own.

        Returns:
            None.
        """
        with self._lock:
            self._risk_manager = risk_manager
            for state in self._states_by_index_id.values():
                state._set_risk_manager(risk_manager)
            for resolution_state in self._resolution_by_conduit_id.values():
                resolution_state._set_risk_manager(risk_manager)

    def drop_conduit_resolution_state(self, conduit_id: str) -> None:
        """
        Remove and cleanup the per-conduit resolution state for one conduit id.

        Args:
            conduit_id: Conduit identifier to remove.

        Contract:
        - This is the teardown side of `get_or_create_conduit_resolution_state(...)`.
        - No-op if the conduit has no registered resolution state.
        - Removes the state from the registry before cleaning it, so no later lookup observes it half-cleaned.

        Raises:
            Exception: The removed state's failing cleanup, raised with the state already out of the registry.

        Returns:
            None.
        """
        if not conduit_id:
            return
        with self._lock:
            state = self._resolution_by_conduit_id.pop(conduit_id, None)
            if state is not None:
                state.cleanup()

    def forget_spell_resolution_verdicts(
            self,
            spell_id: str,
            *,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> int:
        """
        Retire one spell id's resolution verdicts in every registered conduit.

        Purpose:
            The per-conduit axis of SpellIndex retirement. `unregister_index` and
            `register_index` call the locked form of this verb themselves; this
            public form serves callers that retire or re-gate a version id
            without touching the structural registry.

        Contract:
            - Calls `ConduitResolutionState.forget_spell(spell_id, ...)` on every
              live conduit state under the registry lock, so a conduit dropped
              concurrently (`drop_conduit_resolution_state`) is either already
              gone from the registry or still live for the whole call.
            - Leaves every other id's verdicts, the conduit diagnostics and the
              structural `SpellSystemState` registry untouched.
            - Reports the retirement to the attached `RiskManager` with the
              lineage the spell-id map names for the id (0.2.8335), so every
              conduit tracking it waits for a check again; an id the map does
              not know reports nothing. The conduit states themselves notify
              nobody; see `ConduitResolutionState.forget_spell`.

        Args:
            spell_id:
                Versioned spell id whose verdicts are retired frame-wide.
            change_reason:
                Reason recorded on each conduit state that held a verdict.

        Returns:
            int:
                Number of conduit states that held a verdict for the id.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), or the
                RiskManager the report reaches has been.

        Threading:
            Holds the registry lock across the per-conduit calls and the report;
            each state takes only its own lock and runs no callback, and the
            report takes only the RiskManager's lock, so the orders taken are
            registry -> conduit state and registry -> RiskManager.
        """
        self.check_cleaned()
        if not spell_id:
            return 0
        with self._lock:
            state = self._states_by_spell_id.get(spell_id)
            return self._forget_resolution_verdicts_locked(
                spell_id,
                lineage_id=state.spell_index_id if state is not None else None,
                change_reason=change_reason,
            )

    def _forget_resolution_verdicts_locked(
            self,
            spell_id: str,
            *,
            lineage_id: Optional[str],
            change_reason: Optional[SpellStateChangeReason],
    ) -> int:
        """
        Retire one spell id's verdicts in every live conduit state and report the lineage; caller holds `_lock`.

        Contract:
            - Caller holds `self._lock` and has already read a registry map under
              it, so the maps exist: cleanup deletes them under the same lock,
              and a read of a deleted map raises AttributeError.
            - Visits the live `ConduitResolutionState` objects in registry order
              and calls `forget_spell` on each. A state is cleaned only after
              `drop_conduit_resolution_state` or `cleanup` has popped it from
              the registry under this same lock, so every state visited here is
              live; `forget_spell` raising `RuntimeError` would mean that
              invariant broke, and it is left to raise.
            - Then, when a RiskManager is attached and `lineage_id` is known,
              calls `RiskManager.on_resolution_verdicts_retired(lineage_id)` once
              (0.2.8335) - also when no conduit state held a verdict, so every
              conduit tracking the lineage returns to "waiting for a check". The
              RiskManager is optional by wiring (`set_risk_manager` may pass
              None).
            - Returns how many states held a verdict for the id.

        Args:
            spell_id:
                Versioned spell id whose verdicts are retired.
            lineage_id:
                The SpellIndex id the version belongs to, or None when the
                caller cannot name one (an id the spell-id map does not know);
                None reports nothing.
            change_reason:
                Reason recorded on each conduit state that held a verdict.

        Returns:
            int:
                Number of conduit states that held a verdict for the id.

        Raises:
            RuntimeError:
                If the attached RiskManager has been cleaned.
        """
        forgotten = 0
        for resolution_state in self._resolution_by_conduit_id.values():
            if resolution_state.forget_spell(spell_id, change_reason=change_reason):
                forgotten += 1
        if lineage_id and self._risk_manager is not None:
            # Under the registry lock, the order `register_index` uses for the gate it publishes; the
            # RiskManager only opens reasons here, so it announces nothing and calls nothing back.
            self._risk_manager.on_resolution_verdicts_retired(lineage_id)
        return forgotten

    def iter_conduit_resolution_states(self) -> Iterator[ConduitResolutionState]:
        """
        Iterate over a snapshot of all registered per-conduit resolution states.

        Returns a detached iterator over the live state objects currently
        registered. The iterator itself is snapshot-based, but the contained
        `ConduitResolutionState` objects are still the owned live instances.

        Returns:
            Iterator[ConduitResolutionState]:
                Snapshot iterator over registered resolution states.
        """
        with self._lock:
            return iter(list(self._resolution_by_conduit_id.values()))

    def set_conduit_spell_validity(
            self,
            conduit_id: str,
            spell_id: str,
            validity: SpellValidity,
            *,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> None:
        """
        Publish one conduit-local spell-validity verdict.

        This is the narrow write path used when a validator or resolver has a
        verdict for one spell as seen through one conduit. The write is scoped
        to `ConduitResolutionState`; it does not change the spell index's global
        structural validity in `SpellSystemState`.

        Contract:
            - Creates the conduit bucket on first use.
            - Overwrites the previous verdict for this conduit/spell pair.
            - Lets `ConduitResolutionState` mark the conduit bucket dirty and
              notify `RiskManager` when the verdict changes.

        Returns:
            None.
        """
        state = self.get_or_create_conduit_resolution_state(conduit_id)
        state.set_spell_validity(spell_id, validity, change_reason=change_reason)

    def bulk_set_conduit_spell_validity(
            self,
            conduit_id: str,
            validity_map: Mapping[str, SpellValidity],
            *,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> None:
        """
        Publish a whole conduit-local spell-validity map.

        This is the batched companion to `set_conduit_spell_validity(...)`,
        used when a validator has already computed the full spell-level verdict
        map for one conduit and wants to publish it as one logical update.

        Contract:
            - Creates the conduit bucket on first use.
            - Replaces individual spell verdicts entry-by-entry through the
              owned `ConduitResolutionState`.
            - Dirty tracking and risk notifications are delegated to the
              conduit-state object so batched writes stay consistent with
              scalar writes.

        Returns:
            None.
        """
        
        state = self.get_or_create_conduit_resolution_state(conduit_id)
        state.bulk_set_spell_validity(validity_map, change_reason=change_reason)

    def set_conduit_root_validity(
            self,
            conduit_id: str,
            root_id: str,
            validity: SpellValidity,
            *,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> None:
        """
        Publish one conduit-local root-validity verdict.

        Root validity is tracked separately because some DevOps and validation
        flows reason specifically about root readiness, not only individual
        spell entries. This method is the scalar write path for that
        root-oriented view.

        Contract:
            - Creates the conduit bucket on first use.
            - Updates only conduit-local root state; it does not mutate the
              frame-level spell-index registry.
            - Delegates dirty tracking and risk propagation to the owned
              `ConduitResolutionState`.

        Returns:
            None.
        """
        state = self.get_or_create_conduit_resolution_state(conduit_id)
        state.set_root_validity(root_id, validity, change_reason=change_reason)

    def bulk_set_conduit_root_validity(
            self,
            conduit_id: str,
            validity_map: Mapping[str, SpellValidity],
            *,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> None:
        """
        Publish a whole conduit-local root-validity map.

        This is the batched companion to `set_conduit_root_validity(...)`,
        used when a caller already has a whole root-validity map ready to
        publish for one conduit.

        Contract:
            - Creates the conduit bucket on first use.
            - Applies all supplied root verdicts through the owned
              `ConduitResolutionState`.
            - Keeps batched root updates consistent with the scalar root write
              path for dirty tracking and risk propagation.

        Returns:
            None.
        """
        state = self.get_or_create_conduit_resolution_state(conduit_id)
        state.bulk_set_root_validity(validity_map, change_reason=change_reason)

    def record_conduit_diagnostics(
            self,
            conduit_id: str,
            diagnostics: Sequence[SystemDiagnostic],
    ) -> None:
        """
        Replace the diagnostic snapshot for one conduit-local resolution state.

        The supplied diagnostics replace the previous conduit-local diagnostic
        snapshot for that resolution state. This is the publish point used when
        a validation pass has produced the current set of conduit-scoped
        `SystemDiagnostic` entries.

        Contract:
            - Creates the conduit bucket on first use.
            - Replaces the prior diagnostic list; it does not append.
            - Leaves global spell-index validity unchanged because diagnostics here
              are scoped to conduit-local resolution state.

        Returns:
            None.
        """
        state = self.get_or_create_conduit_resolution_state(conduit_id)
        state.record_diagnostics(diagnostics)

    def clear_conduit_diagnostics(self, conduit_id: str) -> None:
        """
        Clear conduit-local diagnostics for one conduit id.

        Missing conduit-state entries are ignored so teardown and reset flows
        can clear diagnostics without pre-checking for presence.

        Contract:
            - Does not create a conduit bucket just to clear it.
            - Clears only conduit-local diagnostics; spell/root verdicts remain
              untouched.

        Returns:
            None.
        """
        state = self.get_conduit_resolution_state(conduit_id)
        if state is None:
            return
        state.clear_diagnostics()

    def mark_conduit_dirty(
            self,
            conduit_id: str,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> None:
        """
        Mark one conduit-local resolution state as dirty.

        This is the coarse-grained "this conduit view needs another validation
        pass" signal for the per-conduit registry. It is useful when a caller
        knows the conduit snapshot is stale even if it does not yet have the
        final per-spell or per-root verdict deltas.

        Contract:
            - Creates the conduit bucket on first use.
            - Marks only conduit-local resolution state dirty; it leaves every
              lineage's own structural state as it is.

        Threading:
            Looks the state up and marks it under one hold of the registry's lock,
            under which `drop_conduit_resolution_state` ends it. Until 0.2.8369 the
            mark came after the lock, and raised when that root ended in between
            (GitHub #545).

        Returns:
            None.
        """
        with self._lock:
            state = self.get_or_create_conduit_resolution_state(conduit_id)
            state.mark_dirty(change_reason=change_reason)

    def clear_conduit_dirty(self, conduit_id: str, validated_at: float) -> None:
        """
        Mark one conduit-local resolution state as clean after validation.

        Missing conduit-state entries are ignored so validation cleanup can call
        this method idempotently.

        Contract:
            - Does not create a conduit bucket just to clear it.
            - Records the supplied validation timestamp on the existing
              conduit-state object.

        Returns:
            None.
        """
        state = self.get_conduit_resolution_state(conduit_id)
        if state is None:
            return
        state.clear_dirty(validated_at)

    def mark_readers_of_change(
            self,
            *,
            spellbook_id: str,
            arrived_keys: Iterable[str],
            departed_keys: Iterable[str],
            changed_index_ids: Iterable[str],
            visible_spell_ids: Container[str],
    ) -> Set[str]:
        """
        Mark every class of one Book that a class arriving or leaving can break or free, and what is built on it.

        Purpose:
            One place works out what a change touches, from what arrived and what left, so that no operation picks its
            own marks and misses a reader (GitHub #385, #386, #210, #541; design #531).

        Contract:
            - The readers are the Book's watchers of an arrived address name (collections, waiting inputs and classes
              resolved to one provider) and of a departed one (classes refused over several providers, collections),
              and the classes the Book sees built on a changed class itself, by edge or SpellContract.
            - Above a reader the Book owns, everything built on it is marked too, in any Book; above a borrowed
              reader, only what the Book sees: a borrower's change doesn't re-judge its lender's classes.
            - A reader that this Book owns is gated, so it runs its structural phases again, unless it is one of the
              changed classes itself, which was just compiled; every reader's verdicts are retired, in every conduit
              that holds one, so its next meld or check judges it anew.

        Args:
            spellbook_id:
                The Book that saw the change.
            arrived_keys:
                Address names (frame names, class names under a frame) that gained a class.
            departed_keys:
                Address names that lost one.
            changed_index_ids:
                The indexes of the classes that arrived or left.
            visible_spell_ids:
                The spell_ids that the Book sees, its own and borrowed.

        Returns:
            Set[str]:
                The indexes marked.

        Raises:
            RuntimeError: If the registry has been cleaned.

        Threading:
            Runs under the registry lock; the walk reads each state's reverse edges under that state's lock.
        """
        self.check_cleaned()
        arrived = {key for key in arrived_keys if key}
        departed = {key for key in departed_keys if key}
        changed = {index_id for index_id in changed_index_ids if index_id}
        with self._lock:
            self.check_cleaned()
            book_index = self._collection_dependents_by_spellbook.get(spellbook_id, {})
            readers: Set[str] = set()
            for key in arrived:
                readers.update(book_index.get(key, ()))
                readers.update(book_index.get(self._single_need_watch + key, ()))
            for key in departed:
                readers.update(book_index.get(key, ()))
                readers.update(book_index.get(self._ambiguous_need_watch + key, ()))
            edge_reached, contract_reached = self._walk_dependents_locked(changed, visible_spell_ids)
            readers.update(edge_reached, contract_reached)
            owned = {index_id for index_id in readers
                     if self._index_owner_spellbook_id.get(index_id) == spellbook_id}
            above_owned_edges, above_owned_contracts = self._walk_dependents_locked(owned)
            above_edges, above_contracts = self._walk_dependents_locked(readers - owned, visible_spell_ids)
            marked: Set[str] = set()
            for index_id in readers | above_owned_edges | above_owned_contracts | above_edges | above_contracts:
                state = self._states_by_index_id.get(index_id)
                if state is None:
                    continue
                if (index_id in readers and index_id not in changed
                        and self._index_owner_spellbook_id.get(index_id) == spellbook_id):
                    state.mark_dependency_change(change_reason=SpellStateChangeReason.dependencies_changed)
                self._forget_resolution_verdicts_locked(
                    state.current_spell_id, lineage_id=index_id,
                    change_reason=SpellStateChangeReason.dependencies_changed)
                marked.add(index_id)
            return marked

    def mark_collection_dependents_dirty(
            self,
            *,
            spellbook_id: str,
            frame_keys: Iterable[str],
            change_reason: Optional[SpellStateChangeReason] = None,
            borrowed_copy: bool = False,
            departed_copy: bool = False,
    ) -> Set[str]:
        """
        Mark collection and OVERRIDE_REQUIRED consumers dirty within one Spellbook.

        This is the targeted fan-out path used when a spell's local topology
        changes collection membership. Instead of dirtying every spell index in
        the frame, the method consults the spellbook-scoped reverse index and
        only marks spell indexes that consume one of the affected collection
        frame keys.

        The historical collection index also tracks reference-only required inputs:
        provider selection can change even though they have no executable dependency IDs.

        Args:
            spellbook_id:
                Owning Spellbook id used to scope the collection index.
            frame_keys:
                Frame keys whose collection memberships changed.
            change_reason:
                Optional change reason override; defaults to dependencies_changed.
            borrowed_copy:
                A borrowed copy arrived under these keys. It may give a single need a second provider, so the consumers
                whose single need one provider answers are marked too, and their next meld raises for two (#581). A
                member's own late bind doesn't: a need that works keeps its provider.
            departed_copy:
                A borrowed copy under these keys left. Only the consumers that two providers made ambiguous are marked,
                so that one of them works again (#581).
        Contract:
            - Fan-out is limited to the owning spellbook scope.
            - Each impacted spell index is marked through
              `SpellSystemState.mark_dependency_change(...)`.
            - Missing spellbook buckets or frame keys are treated as no-op.
        Returns:
            Set[str]: Spell-index ids marked dirty by this call.
        """
        if not spellbook_id:
            return set()

        impacted: Set[str] = set()
        frame_key_set = {key for key in frame_keys if key}
        if not frame_key_set:
            return impacted
        if borrowed_copy:
            frame_key_set |= {self._single_need_watch + key for key in frame_key_set}
        if departed_copy:
            frame_key_set = {self._ambiguous_need_watch + key for key in frame_key_set}

        if change_reason is None:
            change_reason = SpellStateChangeReason.dependencies_changed

        with self._lock:
            book_index = self._collection_dependents_by_spellbook.get(spellbook_id)
            if not book_index:
                return impacted

            for frame_key in frame_key_set:
                dependents = book_index.get(frame_key)
                if not dependents:
                    continue
                for index_id in list(dependents):
                    state = self._states_by_index_id.get(index_id)
                    if state is None:
                        continue
                    state.mark_dependency_change(change_reason=change_reason)
                    impacted.add(index_id)

        return impacted

    def mark_contract_dependents_dirty(
            self,
            *,
            spellbook_id: str,
            contract_keys: Optional[Iterable[Tuple[str, str]]] = None,
            change_reason: Optional[SpellStateChangeReason] = None,
    ) -> Set[str]:
        """
        Mark SpellContract consumers dirty for a specific Spellbook scope.

        This is the targeted invalidation path for late-bound `SpellContract`
        consumers. It uses the spellbook-scoped reverse index built from local
        topology so a contract change can gate only the spell indexes that actually
        consume that contract.

        Args:
            spellbook_id:
                Owning Spellbook id used to scope the contract index.
            contract_keys:
                Canonical contract keys to invalidate. When None, all
                SpellContract dependents for the spellbook are marked dirty.
            change_reason:
                Optional change reason override; defaults to contract_unvalidated.
        Contract:
            - Fan-out is limited to the owning spellbook scope.
            - When `contract_keys` is None, every contract consumer recorded for
              the spellbook is invalidated.
            - Impacted spell indexes are gated with the `contract_unvalidated` flag
              rather than marked transitively dirty, because the topology did
              not change; only contract truth must be recomputed.
            - The mark walks on (`_mark_dependents_locked`, D2 of
              contract_recheck_on_notch_2026_10_16): whatever depends on a
              consumer it marks - by registry edge, or as a contract consumer of
              that consumer's binding key in any Spellbook - is marked for
              revalidation too, so a dependent built against the old provider
              rebuilds at its next meld.
        Returns:
            Set[str]: The consumers this call gated (the spell indexes the walk-on
            marked are not included).
        """
        if not spellbook_id:
            return set()

        impacted: Set[str] = set()

        if change_reason is None:
            change_reason = SpellStateChangeReason.contract_unvalidated

        with self._lock:
            book_index = self._contract_dependents_by_spellbook.get(spellbook_id)
            if not book_index:
                return impacted

            key_iter: Iterable[Tuple[str, str]]
            if contract_keys is None:
                key_iter = book_index.keys()
            else:
                key_iter = [
                    key
                    for key in contract_keys
                    if key
                ]

            for contract_key in key_iter:
                dependents = book_index.get(contract_key)
                if not dependents:
                    continue
                for index_id in dependents:
                    state = self._states_by_index_id.get(index_id)
                    if state is None:
                        continue
                    state.set_validity(
                        SpellValidity.gated,
                        change_reason=change_reason,
                        flags_to_add=[SpellState.contract_unvalidated],
                        transitively_dirty=False,
                    )
                    impacted.add(index_id)

            if impacted:
                self._mark_dependents_locked(impacted)

        return impacted

    def mark_dependents_on_borrowed_consumers(
            self,
            *,
            spellbook_id: str,
            contract_keys: Iterable[Tuple[str, str]],
            visible_spell_ids: Container[str],
    ) -> Set[str]:
        """
        Mark what one Book builds on SpellContract consumers that it has borrowed, for a change of those contracts.

        Purpose:
            A plan asks the Book of the melded spell for the provider of every contract in it, also of one that a
            borrowed spell declares. `mark_contract_dependents_dirty` covers the consumers that the Book owns. A
            borrowed one is filed under its owner's Book, so nothing marked what this Book builds on it, and a
            provider that came later was only found by a whole check (0.2.8367, GitHub #532).

        Contract:
            - Starts from every consumer of `contract_keys` that another Book owns and that this one sees, and walks
              downstream of them as a notch does (`_walk_dependents_locked`), inside what this Book sees.
            - Marks only what `spellbook_id` owns, so its next meld rebuilds. The borrowed consumer itself, and what
              its owner or anybody else builds on it, keep their plans: those ask another Book.
            - Costs a look at each Book of the frame, at each consumer of the keys, and at what stands on those that
              this Book sees.

        Args:
            spellbook_id:
                The Book in which the providers changed.
            contract_keys:
                Canonical keys of those contracts.
            visible_spell_ids:
                The ids of the active versions that this Book sees, its own and the borrowed ones.

        Returns:
            Set[str]: The spell-index ids marked.

        Raises:
            RuntimeError: If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Runs under the registry lock; each mark takes the state's lock inside it. The caller holds no Book lock.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            borrowed: Set[str] = set()
            for owner_id, book_index in self._contract_dependents_by_spellbook.items():
                if owner_id != spellbook_id:
                    for contract_key in contract_keys:
                        borrowed.update(book_index.get(contract_key, ()))
            seeds = self._select_visible_locked(borrowed, visible_spell_ids)
            if not seeds:
                return seeds
            return self._mark_dependents_locked(seeds, spellbook_id, visible_spell_ids)

    def register_local_topology(
            self,
            spell_index: SpellIndex,
            topology: SpellLocalTopology,
    ) -> None:
        """
        Register or replace the local constructor topology for the given spell.

        This is called by :class:`SpellCrafter` during Phase 3 and is the
        primary entry point for building higher-level blueprints in phases 5-7.
        It also refreshes the frame-key sensitivity index used for targeted
        list[Frame] and OVERRIDE_REQUIRED revalidation within the owning Spellbook scope.

        Contract:
            - Stores the live topology object under `spell_index.selected_spell_id`.
            - Replaces any previous topology registered for the same promoted
              spell id.
            - Rebuilds the spellbook-scoped collection and contract reverse
              indexes for the spell index when owner information is available.
            - Does not synthesize an owner spellbook id if the spell index has not
              yet been associated with a spellbook.

        Args:
            spell_index:
                The index whose selected version the topology describes: its `selected_spell_id` keys the
                topology, and its `id` keys the reverse indexes and the owner lookup.
            topology:
                The Phase 3 local topology. The registry owns its map entry, not the object's lifetime:
                `get_local_topology` and `get_local_topology_by_id` hand the object out by reference, and
                their readers - the meld's planned-dependency walk, the site-graph build, Phase 5-6
                strategies, Nexus publication, error rendering - read it after the lock is released. So a
                topology replaced here, or popped by `unregister_index`, is dropped without being
                cleaned, by design: cleaning it could hand such a reader a cleaned object, and the notch
                revert even registers back the very object it saved (`Spellbook._revert_refused_notch`).
                It holds only a tuple and a dict, so its readers release it. cleanup() cleans every
                topology still in the map, when no reader is left (the owner's decision of 2026-12-20,
                GitHub #209).

        Returns:
            None.

        Raises:
            RuntimeError:
                If `spell_index.selected_spell_id` is None; nothing is stored.
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps, and the lock is read
                first.

        Threading:
            Runs under the registry lock. It writes only the topology map and the two reverse indexes, so it
            publishes nothing and calls no RiskManager.
        """
        with self._lock:
            spell_id = spell_index.selected_spell_id
            if spell_id is None:
                raise RuntimeError(
                    "spell_index.selected_spell_id is unavailable during topology registration."
                )
            self._local_topologies[spell_id] = topology
            owner_spellbook_id = self._index_owner_spellbook_id.get(spell_index.id)
            if owner_spellbook_id is None:
                return
            collection_frames = self._extract_collection_frame_keys(topology)
            self._update_collection_index(
                spellbook_id=owner_spellbook_id,
                index_id=spell_index.id,
                frame_keys=collection_frames,
            )
            contract_keys = self._extract_contract_keys(topology)
            self._update_contract_index(
                spellbook_id=owner_spellbook_id,
                index_id=spell_index.id,
                contract_keys=contract_keys,
            )

    def get_local_topology(
            self,
            spell_index: SpellIndex,
    ) -> Optional[SpellLocalTopology]:
        """
        Return the local constructor topology for the given spell, if any.

        This is the object-oriented lookup path when the caller already has the
        live `SpellIndex`.

        Contract:
            - Returns the live topology object currently stored for
              `spell_index.selected_spell_id`.
            - Returns None if Phase 3 has not published a topology for that
              promoted spell id.
            - Does not clone the topology object: the caller shares it, and may
              read it after the lock is released. A later registration that
              replaces it does not clean it (see `register_local_topology`).

        Args:
            spell_index:
                The index whose selected version's topology is wanted.

        Returns:
            Optional[SpellLocalTopology]: The registered topology, or None.

        Raises:
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps.

        Threading:
            Reads under the registry lock.
        """
        with self._lock:
            spell_id = spell_index.selected_spell_id
            if spell_id is None:
                return None
            return self._local_topologies.get(spell_id)

    def get_local_topology_by_id(
            self,
            spell_id: str,
    ) -> Optional[SpellLocalTopology]:
        """
        Return the local constructor topology using a version-id key.

        This is the id-based lookup path for callers that only know the current
        spell version id.

        Contract:
            - Returns the live topology object currently stored for the spell id.
            - Returns None if no topology has been registered for that promoted
              version id.
            - Does not clone the topology object: the caller shares it, and may
              read it after the lock is released. A later registration that
              replaces it does not clean it (see `register_local_topology`).

        Args:
            spell_id:
                The version id the topology was registered under.

        Returns:
            Optional[SpellLocalTopology]: The registered topology, or None.

        Raises:
            AttributeError:
                If the registry has been cleaned: cleanup deletes the lock and the maps.

        Threading:
            Reads under the registry lock.
        """
        with self._lock:
            return self._local_topologies.get(spell_id)

    def local_topologies_by_spell_id(self) -> Dict[str, SpellLocalTopology]:
        """
        Return every registered local topology, keyed by the version id it was registered under.

        Purpose:
            The public read of the whole topology map, for callers that walk every topology - the
            occurrence-graph analyzer's graph-shape rows (since 0.2.8345, GitHub #209; until then it read
            the private map with no lock).

        Contract:
            - A copy of the map, taken under the registry lock: the caller may change it without touching
              the registry, and a later registration does not change it.
            - The topologies themselves are shared, not cloned (see `register_local_topology`).
            - Includes the topology of every version Phase 3 registered and nothing removed, parked
              versions' included.

        Returns:
            Dict[str, SpellLocalTopology]: Version id -> topology.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Reads under the registry lock; calls out to nothing.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return dict(self._local_topologies)

    def adjacency_rows(self) -> List[Tuple[str, Set[str], Optional[SpellLocalTopology]]]:
        """
        Return one row per registered lineage: its current spell id, its direct dependencies and its topology.

        Purpose:
            The read `SpellSystemAdjacencyBuilder` builds the frame-wide adjacency snapshot from (since
            0.2.8345, GitHub #209; until then the builder took this registry's private lock and read its
            private maps and each state's private fields).

        Contract:
            - One row per lineage in the state map, in its order: `(spell_id, dependencies, topology)`.
            - `spell_id` is the lineage's current spell id; `dependencies` is a copy of its direct
              dependency ids, the caller's to change; `topology` is the topology registered for that
              spell id, shared, not cloned, or None when none is registered.
            - Every writer of a lineage's spell id and dependencies (`register_index`,
              `update_dependencies`) holds the registry lock, so no row mixes two states of a lineage.

        Returns:
            List[Tuple[str, Set[str], Optional[SpellLocalTopology]]]: The rows.

        Raises:
            RuntimeError:
                If the registry has been cleaned (`check_cleaned`), before or while waiting for its lock.

        Threading:
            Reads under the registry lock; each state read takes that state's lock inside it (registry ->
            state). It calls out to nothing else.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            rows: List[Tuple[str, Set[str], Optional[SpellLocalTopology]]] = []
            for state in self._states_by_index_id.values():
                spell_id = state.current_spell_id
                rows.append((spell_id, state.direct_dependencies, self._local_topologies.get(spell_id)))
            return rows

    def _extract_collection_frame_keys(
            self,
            topology: SpellLocalTopology,
    ) -> Set[str]:
        """
        Extract selector-sensitive frame keys from a local topology.

        These frame keys feed the spellbook-scoped collection-dependent index
        used for targeted invalidation of list[Frame], OVERRIDE_REQUIRED and
        UNRESOLVED_INPUT consumers.

        Contract:
            - NORMAL collection sockets, OVERRIDE_REQUIRED inputs and
              UNRESOLVED_INPUT inputs participate.
            - A NORMAL single socket is watched under its expected type's frame key
              behind the single-need prefix, which only a borrowed copy announces
              (`mark_collection_dependents_dirty(borrowed_copy=True)`, #581).
            - An AMBIGUOUS_INPUT socket is watched behind the ambiguous-need prefix as
              well, which only a departing borrowed copy announces
              (`departed_copy=True`, #581).
            - Required and unresolved inputs are watched without creating
              construction dependency edges.
            - An UNRESOLVED_INPUT socket is watched under its expected type's frame
              key, so binding a matching provider later marks this consumer
              dependency-changed and its next meld re-resolves it into a NORMAL edge.
              A SpellMap socket (2026-11-16, GitHub #329) is watched under its
              SpellMap's frame key, so a spell bound under that frame re-gates it.
            - An AMBIGUOUS_INPUT socket is watched the same way (2026-10-04), so
              removing one of the competing providers re-gates the consumer.
            - An UNRESOLVED_INPUT socket is also watched under its
              `hidden_frame_keys` (2026-11-07, patch hidden_provider_2026_11_07):
              the addresses of the spells of its class a class lookup does not
              reach, which made Phase 4 refuse the consumer (HIDDEN_PROVIDER);
              a change announced at one of them (a notch of that index, for
              instance) re-gates the consumer, so a refusal whose cause moved
              away is re-checked at its next meld.
            - False-root declarations carry no dependency_key and therefore add no watcher.
            - The frame key is taken from `socket.dependency_key[0]`.
            - Returns a detached set suitable for index replacement.
        """
        frames: Set[str] = set()
        if topology is None:
            return frames
        for socket in topology.iter_sockets():
            if socket.socket_kind is SocketKind.NORMAL and not socket.is_collection:
                if socket.dependency_key is not None:
                    frames.add(self._single_need_watch + socket.dependency_key[0])
                continue
            if (
                    socket.socket_kind is not SocketKind.OVERRIDE_REQUIRED
                    and socket.socket_kind is not SocketKind.UNRESOLVED_INPUT
                    and socket.socket_kind is not SocketKind.AMBIGUOUS_INPUT
                    and not (socket.socket_kind is SocketKind.NORMAL and socket.is_collection)
            ):
                continue
            if socket.dependency_key is None:
                continue
            frames.add(socket.dependency_key[0])
            if socket.socket_kind is SocketKind.AMBIGUOUS_INPUT:
                frames.add(self._ambiguous_need_watch + socket.dependency_key[0])
            if socket.socket_kind is SocketKind.UNRESOLVED_INPUT:
                frames.update(socket.hidden_frame_keys)
        return frames

    def _extract_contract_keys(
            self,
            topology: SpellLocalTopology,
    ) -> Set[Tuple[str, str]]:
        """
        Extract `SpellContract` keys from a local topology.

        These keys feed the spellbook-scoped contract-dependent index used later
        for targeted invalidation of contract consumers.

        Contract:
            - Only SPELL_CONTRACT sockets participate.
            - Missing contract keys are ignored.
            - Returns a detached set suitable for index replacement.
        """
        keys: Set[Tuple[str, str]] = set()
        if topology is None:
            return keys
        for socket in topology.iter_sockets():
            if socket.socket_kind is not SocketKind.SPELL_CONTRACT:
                continue
            if socket.contract_key is None:
                continue
            keys.add(socket.contract_key)
        return keys

    def _update_collection_index(
            self,
            *,
            spellbook_id: str,
            index_id: str,
            frame_keys: Set[str],
    ) -> None:
        """
        Rebuild collection-dependent index membership for one spell index.

        This is the write side of the spellbook-scoped collection-dependent
        reverse index. It removes stale frame memberships for the spell index and
        then records the current frame-key set extracted from topology.

        Contract:
            - Treats `frame_keys` as the full desired membership for the
              spell index within the owning spellbook bucket.
            - Removes stale frame memberships before adding new ones so reverse
              lookups never retain dead spell-index references.
            - Deletes empty spellbook buckets and empty spell-index memberships.
        """
        existing_frames = self._collection_frames_by_index.get(index_id, set())
        removed = existing_frames - frame_keys
        added = frame_keys - existing_frames

        if removed:
            book_index = self._collection_dependents_by_spellbook.get(spellbook_id)
            if book_index is not None:
                for frame_key in removed:
                    dependents = book_index.get(frame_key)
                    if dependents is None:
                        continue
                    dependents.discard(index_id)
                    if not dependents:
                        book_index.pop(frame_key, None)
                if not book_index:
                    self._collection_dependents_by_spellbook.pop(spellbook_id, None)

        if added:
            book_index = self._collection_dependents_by_spellbook.setdefault(spellbook_id, {})
            for frame_key in added:
                dependents = book_index.setdefault(frame_key, set())
                dependents.add(index_id)

        if frame_keys:
            self._collection_frames_by_index[index_id] = set(frame_keys)
        else:
            self._collection_frames_by_index.pop(index_id, None)

    def _update_contract_index(
            self,
            *,
            spellbook_id: str,
            index_id: str,
            contract_keys: Set[Tuple[str, str]],
    ) -> None:
        """
        Rebuild contract-dependent index membership for one spell index.

        This is the write side of the spellbook-scoped contract-dependent
        reverse index. It removes stale contract-key memberships for the
        spell index and then records the current set extracted from topology.

        Contract:
            - Treats `contract_keys` as the full desired contract membership for
              the spell index within the owning spellbook bucket.
            - Removes stale contract memberships before adding new ones so
              contract invalidation cannot target dead consumers.
            - Deletes empty spellbook buckets and empty spell-index memberships.
        """
        existing_keys = self._contract_keys_by_index.get(index_id, set())
        removed = existing_keys - contract_keys
        added = contract_keys - existing_keys

        if removed:
            book_index = self._contract_dependents_by_spellbook.get(spellbook_id)
            if book_index is not None:
                for contract_key in removed:
                    dependents = book_index.get(contract_key)
                    if dependents is None:
                        continue
                    dependents.discard(index_id)
                    if not dependents:
                        book_index.pop(contract_key, None)
                if not book_index:
                    self._contract_dependents_by_spellbook.pop(spellbook_id, None)

        if added:
            book_index = self._contract_dependents_by_spellbook.setdefault(spellbook_id, {})
            for contract_key in added:
                dependents = book_index.setdefault(contract_key, set())
                dependents.add(index_id)

        if contract_keys:
            self._contract_keys_by_index[index_id] = set(contract_keys)
        else:
            self._contract_keys_by_index.pop(index_id, None)
