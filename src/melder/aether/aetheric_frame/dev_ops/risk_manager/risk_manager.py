from threading import RLock
from typing import Dict, Optional, Set, List, TYPE_CHECKING, ClassVar


# Melder imports
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
    from melder.aether.spellbook.spellbook import Spellbook


class _ConduitRiskState:
    """
    Per-conduit bucket of risk-tracking state.

    The outer `RiskManager` keeps one of these for each registered conduit so it
    can separate:
    - which spell indexes the conduit currently knows about
    - which of those spell indexes are structurally risky
    - which are resolution-risky for that specific conduit
    - which spellbook should have its validation-required flag updated

    Contract:
        - One bucket per registered conduit; buckets never span conduits.
        - Structural and resolution risk are tracked SEPARATELY because they
          have different scopes (frame-global versus conduit-local).

    Threading:
        Mutated only under the owning `RiskManager`'s `RLock`; it holds no lock
        of its own.

    Registration:
        Private helper of `RiskManager`; not part of any public surface.

    Subsystem Context:
        The per-conduit storage behind `RiskManager`'s distillation. The
        manager folds these buckets into one validation-required flag per
        spellbook.

    System Context:
        The four tracked facts map exactly onto the two-axis validity model
        this package is built around. Which spell indexes a conduit KNOWS ABOUT
        bounds the question; structural risk mirrors frame-global
        `SpellSystemState`; resolution risk mirrors per-conduit
        `ConduitResolutionState`; and the spellbook pointer is where the
        distilled answer lands.
        Keeping structural and resolution risk in separate sets - rather than
        one merged risky-index set - is what preserves the distinction at the
        aggregation layer. Merging them would make it impossible to tell
        whether a conduit is risky because the spell itself is broken
        everywhere or because THIS conduit cannot currently resolve it, which
        are different problems with different fixes.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Per-conduit bucket of risk-tracking state. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """
    __slots__ = [
        "spellbook",
        "lineages",
        "risky_structural",
        "risky_resolution",
    ]

    def __init__(self, spellbook: Spellbook) -> None:
        """
        Initialize one conduit-local risk bucket.

        Args:
            spellbook: Owning Spellbook used to toggle validation-required state.

        Contract:
        - Starts with empty spell-index and risk sets.
        - Retains the live spellbook reference so later risk refreshes can push
          validation-required state back onto the conduit owner.

        Returns:
            None.
        """
        self.spellbook: Spellbook = spellbook
        self.lineages: Set[str] = set()
        self.risky_structural: Set[str] = set()
        self.risky_resolution: Set[str] = set()


class RiskManager(Cleanable):
    """
    DevOps risk tracking for meld validation gating.

    `RiskManager` is the conduit-local risk aggregator that feeds back into the
    spellbook-level "validation required" signal used by Meld-facing runtime
    flows. It does not validate spells itself. Instead, it watches validity
    state changes and folds them into one operational question per conduit:

    "Does this conduit currently own or see any SpellIndex whose state means meld
    should not be trusted without another validation pass?"

    Risk model:
    - structural risk is tracked by SpellIndex id
    - resolution risk is tracked by conduit-local SpellIndex id or spell id key
    - any non-`SpellValidity.valid` state is treated as risky
    - the owning spellbook is marked as requiring validation while either risk
      set holds a key that is not excluded; a SpellIndex whose state carries
      `SpellState.non_resolvable` (its selected version is a resolvable=False
      definition) is excluded, and its risk stays tracked in the sets

    Operational role:
    - register conduits and the spells they currently expose
    - react to structural and per-conduit resolution validity changes
    - keep conduit-local risk buckets current
    - push one distilled validation-required flag back onto each spellbook

    Threading:
    - Internal state is guarded by an `RLock`.
    - Callers may invoke methods concurrently across conduits; updates are
      folded into conduit-local buckets under the manager lock.

    Lifecycle:
    - Owned by `DevOpsManager` and cleaned from that ownership boundary.
    - After cleanup, public methods fail through `check_cleaned()`.

    Registration:
        MELDER KERNEL - guarded. Frame-owned control-plane service reached
        through `DevOpsManager`; never constructed by users.

    Subsystem Context:
        The AGGREGATOR of the control plane. `SpellSystemStates` holds the
        per-SpellIndex and per-conduit verdicts; this class folds many verdicts
        into ONE boolean per spellbook. It explicitly does not validate
        anything - it only watches and distils.

    System Context:
        The distillation exists because meld needs a cheap "should I even
        check?" signal. Asking `SpellSystemStates` per resolution whether ANY
        relevant SpellIndex is risky would be a scan; a single spellbook-level
        validation-required flag is one read. This is the same
        cheap-gate/rich-detail split as `SpellValidity` versus `SpellState`,
        applied one layer up.
        Treating any non-`valid` state as risky - including `unknown` - is
        deliberately conservative, and it is what makes the flag SAFE rather
        than merely fast. A never-validated SpellIndex is indistinguishable from a
        broken one until a pass runs, so optimism here would let meld trust
        something nobody has checked.
        Risk is bucketed PER CONDUIT for the same reason
        `ConduitResolutionState` exists: resolution risk is a property of a
        (SpellIndex, conduit) pair, so one conduit's gated SpellIndex must not mark a
        sibling conduit risky. Structural risk, being global, is tracked by
        SpellIndex id instead.
        `SpellSystemStates.unregister_index` notifies this manager to FORCE
        validation gating - removing a SpellIndex must never leave a stale "valid"
        verdict behind that meld could still act on.
        The one exclusion is declared, not inferred. A SpellIndex whose selected
        version was bound resolvable=False carries `SpellState.non_resolvable`,
        written by `SpellSystemStates.register_index`: it owes no resolution
        verdict, so its `unknown` never resolves, and every meld door refuses it
        before the gate. Counting it held its Book's flag up for good. The
        exclusion applies where the sets are distilled, never where they are
        filled, so a registration that clears the flag counts the kept risk
        again at once.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. DevOps risk tracking for meld validation gating. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_spell_system_states",
        "_devops_information_registry",
        "_conduit_states",
        "_lineage_conduits",
    ]

    def __init__(
            self,
            spell_system_states: SpellSystemStates,
            devops_information_registry: DevopsInformationRegistry,
    ) -> None:
        """
        Initialize the RiskManager.

        Args:
            spell_system_states:
                SpellSystemStates registry used to resolve SpellIndex ids and
                per-conduit resolution validity.
        Raises:
            ValueError: If spell_system_states is None.

        Contract:
        - Starts with empty conduit-state and index-to-conduit maps.
        - Treats `spell_system_states` as the source of truth for structural and
          resolution validity lookups.
        - Borrows the frame-owned dev-ops information registry for future
          risk/reporting consumers.
        - Does not snapshot spell state; all risk evaluation stays live against
          the supplied `SpellSystemStates` registry.

        Returns:
            None.
        """
        super().__init__()
        if spell_system_states is None:
            raise ValueError("spell_system_states cannot be None")
        if devops_information_registry is None:
            raise ValueError("devops_information_registry cannot be None")
        self._lock: RLock = RLock()
        self._spell_system_states: SpellSystemStates = spell_system_states
        self._devops_information_registry: DevopsInformationRegistry = (
            devops_information_registry
        )
        self._conduit_states: Dict[str, _ConduitRiskState] = {}
        self._lineage_conduits: Dict[str, Set[str]] = {}

    def cleanup(self) -> None:
        """
        Finalize the RiskManager and drop all tracking state.

        Contract:
        - Idempotent and lock-guarded.
        - Clears the conduit and index-to-conduit maps before dropping the
          `SpellSystemStates` reference.
        - Leaves future callers to fail through `check_cleaned()`.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            if self._conduit_states is not None:
                self._conduit_states.clear()
            if self._lineage_conduits is not None:
                self._lineage_conduits.clear()
            del self._spell_system_states
            del self._devops_information_registry
        del self._lock

    @property
    def devops_information_registry(self) -> DevopsInformationRegistry:
        """
        Return the borrowed frame-owned dev-ops information registry.

        Returns:
            DevopsInformationRegistry:
                Borrowed topology/transaction registry for this frame.
        """
        
        return self._devops_information_registry

    def register_conduit(self, conduit_id: str, spellbook: Spellbook) -> None:
        """
        Register a conduit with its Spellbook and initialize risk state.

        Contract:
        - Replaces any existing conduit risk state.
        - Seeds the conduit bucket from every spell currently visible through
          the spellbook, including contracted visibility.
        - Refreshes the spellbook validation-required flag once, after seeding
          (`_register_spell_risk` per spell, no refresh per spell), so the
          spellbook immediately reflects current conduit risk and a conjure
          does not distil the flag once per visible spell.

        Args:
            conduit_id: Conduit identifier to track.
            spellbook: Spellbook whose spells should be registered.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        if not conduit_id or spellbook is None:
            return
        self.unregister_conduit(conduit_id)
        with self._lock:
            state = _ConduitRiskState(spellbook)
            self._conduit_states[conduit_id] = state

        # Register all known spells so initial risk is accurate, then refresh
        # once: nobody can meld through this conduit before conjure returns it.
        for spell in self._iter_spellbook_spells(spellbook):
            self._register_spell_risk(conduit_id, spell)

        self._refresh_spellbook_flag(conduit_id)

    def unregister_conduit(self, conduit_id: str) -> None:
        """
        Remove conduit tracking and clear its index-to-conduit mappings.

        Contract:
        - Removes the conduit risk bucket.
        - Removes the conduit from every index-to-conduit reverse map it
          currently participates in.
        - Does not modify SpellSystemStates.

        Args:
            conduit_id: Conduit identifier to remove.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        
        if not conduit_id:
            return

        with self._lock:
            state = self._conduit_states.pop(conduit_id, None)
            if state is None:
                return
            lineages = list(state.lineages)
            for lineage_id in lineages:
                conduits = self._lineage_conduits.get(lineage_id)
                if conduits is None:
                    continue
                conduits.discard(conduit_id)
                if not conduits:
                    self._lineage_conduits.pop(lineage_id, None)

    def register_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Register a spell into a conduit's risk tracking.

        Contract:
        - Adds the spell's SpellIndex to the conduit risk state.
        - Recomputes both structural and resolution risk for the spell based on
          live `SpellSystemStates` data.
        - Clears any stale resolution key for the spell's current spell_id
          before recomputing conduit-local risk.
        - Refreshes the spellbook validation-required flag after the update;
          the tracking itself is `_register_spell_risk`, and nothing is
          refreshed when it tracked nothing.

        Args:
            conduit_id: Conduit identifier to update.
            spell: Spell instance to register.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        if self._register_spell_risk(conduit_id, spell):
            self._refresh_spellbook_flag(conduit_id)

    def unregister_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Remove a spell from a conduit's risk tracking.

        Contract:
        - Removes the spell's SpellIndex from the conduit risk state.
        - Clears both structural and resolution risk markers tied to that
          SpellIndex.
        - Refreshes the spellbook validation-required flag.

        Args:
            conduit_id: Conduit identifier to update.
            spell: Spell instance to unregister.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        
        if not conduit_id or spell is None:
            return

        lineage_id = self._resolve_lineage_id(spell)
        if not lineage_id:
            return

        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            state.lineages.discard(lineage_id)
            state.risky_structural.discard(lineage_id)
            state.risky_resolution.discard(lineage_id)
            conduits = self._lineage_conduits.get(lineage_id)
            if conduits is not None:
                conduits.discard(conduit_id)
                if not conduits:
                    self._lineage_conduits.pop(lineage_id, None)

        self._refresh_spellbook_flag(conduit_id)

    def refresh_spellbook_flag(self, conduit_id: str) -> None:
        """
        Recompute and push the owning Spellbook's validation-required flag for one conduit.

        Purpose:
            The public form of `_refresh_spellbook_flag`, for a Spellbook whose own
            state changed what the flag must be without a risk event: the end of a
            late-bind window, which held the flag up while it was open (#330,
            2026-11-23), asks for a refresh - after the compile that follows the
            window's commit (#362) - so the flag drops when nothing else keeps it
            up.

        Contract:
            - Reads the conduit's risk sets and writes the Book flag exactly as
              every risk event's refresh does; changes no risk set.
            - Does nothing for an empty id or a conduit with no bucket.

        Args:
            conduit_id: Conduit whose Spellbook flag is recomputed.

        Returns:
            None.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Threading:
            As `_refresh_spellbook_flag`: the sets are read under the manager lock
            and the Book's setter runs outside every lock.
        """
        self.check_cleaned()
        if not conduit_id:
            return
        self._refresh_spellbook_flag(conduit_id)

    def on_structural_validity_change(self, lineage_id: str, validity: Optional[SpellValidity]) -> None:
        """
        Update risk when structural validity changes for a SpellIndex.

        Contract:
        - Updates all conduits currently referencing the SpellIndex.
        - Applies the same validity transition to every conduit bucket that has
          registered that SpellIndex.
        - Refreshes the spellbook validation-required flag after each conduit
          update.

        Args:
            lineage_id: SpellIndex id whose structural validity changed.
            validity: New structural validity (None treated as risky).
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        
        if not lineage_id:
            return
        with self._lock:
            conduits = list(self._lineage_conduits.get(lineage_id, ()))
        for conduit_id in conduits:
            self._update_structural_risk(conduit_id, lineage_id, validity)
            self._refresh_spellbook_flag(conduit_id)

    def on_resolution_validity_change(
            self,
            conduit_id: str,
            spell_id: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """
        Update risk when per-conduit resolution validity changes.

        Contract:
        - Treats resolution risk as conduit-local even when the same SpellIndex is
          visible elsewhere.
        - Prefers SpellIndex id tracking when the current spell id can be folded
          back onto a known SpellIndex; otherwise falls back to a spell-version key.
        - Refreshes the conduit spellbook validation-required flag.

        Args:
            conduit_id: Conduit identifier whose resolution validity changed.
            spell_id: Versioned spell id for the resolution update.
            validity: New resolution validity (None treated as risky).
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        
        if not conduit_id or not spell_id:
            return
        lineage_id = self._resolve_lineage_id_from_spell_id(spell_id)
        key = lineage_id if lineage_id else f"spell:{spell_id}"
        self._update_resolution_risk(conduit_id, key, validity)
        self._refresh_spellbook_flag(conduit_id)

    # ------------------------------------------------------------------ #
    # Internal helpers                                                   #
    # ------------------------------------------------------------------ #
    def _register_spell_risk(self, conduit_id: str, spell: Spell) -> bool:
        """
        Track one spell's SpellIndex in a conduit's risk bucket without refreshing the Book flag.

        The body of `register_spell` before its refresh, shared with
        `register_conduit`, which seeds every visible spell and refreshes once.

        Contract:
            - Adds the SpellIndex to the bucket and to the index-to-conduit map,
              drops a stale `spell:<id>` key for the selected version, and
              recomputes the SpellIndex's structural and resolution risk from the
              live registry - what `register_spell` always did.
            - Returns False and changes nothing when the conduit id or the spell
              is missing, the spell has no SpellIndex (cleaned), or the conduit has
              no bucket.

        Args:
            conduit_id: Conduit whose bucket is updated.
            spell: Spell whose SpellIndex is tracked.

        Returns:
            bool: True when the bucket tracked the SpellIndex, so a refresh is due.
        """
        if not conduit_id or spell is None:
            return False

        lineage_id = self._resolve_lineage_id(spell)
        if not lineage_id:
            return False

        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return False
            if lineage_id not in state.lineages:
                state.lineages.add(lineage_id)
                conduits = self._lineage_conduits.setdefault(lineage_id, set())
                conduits.add(conduit_id)
            try:
                spell_id = spell.spell_index.selected_spell_id
            except Exception:
                spell_id = None
            if spell_id:
                state.risky_resolution.discard(f"spell:{spell_id}")

        self._update_structural_risk(conduit_id, lineage_id, self._get_structural_validity(spell))
        self._update_resolution_risk(conduit_id, lineage_id, self._get_resolution_validity(conduit_id, spell))
        return True

    def _iter_spellbook_spells(self, spellbook: Spellbook) -> List[Spell]:
        """
        Collect all spells currently visible through the spellbook.

        The result intentionally includes both locally owned and contracted
        spells so initial conduit risk registration starts from the same visible
        surface that meld can later observe.
        """
        spells: List[Spell] = []
        try:
            if spellbook._spells is not None:
                spells.extend(spellbook._spells.values())
            if spellbook._contracted_spells is not None:
                for spell_map in spellbook._contracted_spells.values():
                    spells.extend(spell_map.values())
        except Exception:
            pass
        return spells

    def _resolve_lineage_id(self, spell: Spell) -> Optional[str]:
        """
        Resolve the stable SpellIndex id for a spell, if available.

        Args:
            spell: Spell instance to inspect.
        Returns:
            Optional[str]: SpellIndex id or None if unavailable.
        """
        if spell._cleaned:
            return None
        else:
            return spell.spell_index.id
    def _resolve_lineage_id_from_spell_id(self, spell_id: str) -> Optional[str]:
        """
        Resolve a SpellIndex id from a current spell_id.

        This is the reverse lookup used when callers only have a current spell
        id but risk tracking needs to fold the event back onto the owning
        SpellIndex.

        Args:
            spell_id: Versioned spell id.
        Returns:
            Optional[str]: SpellIndex id or None if unavailable.
        """
        states = self._spell_system_states
        state = states.get_by_spell_id(spell_id)
        if state is None:
            return None
        return state.spell_index_id

    def _get_structural_validity(self, spell: Spell) -> Optional[SpellValidity]:
        """
        Return the spell's current structural validity classification.

        Args:
            spell: Spell instance to inspect.
        Returns:
            Optional[SpellValidity]:
                Structural validity when available, SpellValidity.CLEANED when the
                spell is cleaned, or SpellValidity.unknown when no SpellIndex state
                is available.
        """
        if spell._cleaned:
            return SpellValidity.CLEANED
        state = spell.system_state
        if state is None:
            return SpellValidity.unknown
        return state.validity

    def _get_resolution_validity(self, conduit_id: str, spell: Spell) -> Optional[SpellValidity]:
        """
        Return the spell's current per-conduit resolution validity.

        Structural validity is frame-wide, but resolution validity is conduit-
        local. This helper hides that lookup so the risk model can treat the two
        axes consistently.

        Args:
            conduit_id: Conduit identifier for resolution state lookup.
            spell: Spell instance to inspect.
        Returns:
            Optional[SpellValidity]: Resolution validity or unknown when unavailable.
        """
        resolution_state = self._spell_system_states.get_conduit_resolution_state(conduit_id)

        if resolution_state is None:
            return SpellValidity.unknown
        if spell._cleaned:
            return SpellValidity.unknown

        spell_id = spell.spell_index.selected_spell_id
        if spell_id is None:
            return SpellValidity.unknown

        return resolution_state.get_spell_validity(spell_id)


    def _update_structural_risk(
            self,
            conduit_id: str,
            lineage_id: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """
        Update the structural-risk set for one conduit/SpellIndex pair.

        Args:
            conduit_id: Conduit identifier to update.
            lineage_id: SpellIndex id to mark risky or safe.
            validity: Structural validity (None treated as risky).
        """
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            if self._is_risky(validity):
                state.risky_structural.add(lineage_id)
            else:
                state.risky_structural.discard(lineage_id)

    def _update_resolution_risk(
            self,
            conduit_id: str,
            lineage_key: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """
        Update the resolution-risk set for one conduit-local key.

        Resolution risk is tracked separately from structural risk because a
        SpellIndex can be structurally fine but still need conduit-local
        revalidation before meld may proceed.

        Args:
            conduit_id: Conduit identifier to update.
            lineage_key: SpellIndex id or spell id key for tracking.
            validity: Resolution validity (None treated as risky).
        """
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            if self._is_risky(validity):
                state.risky_resolution.add(lineage_key)
            else:
                state.risky_resolution.discard(lineage_key)

    def _refresh_spellbook_flag(self, conduit_id: str) -> None:
        """
        Push the current conduit risk state back onto the owning spellbook.

        The spellbook-facing `validation_required` flag is the outward signal of
        this manager. It is set while the conduit holds a risky key that is not
        excluded - a `spell:<id>` key, or a SpellIndex whose registered state does
        not carry `SpellState.non_resolvable` (`_has_unexcluded_risk`) - and
        cleared otherwise.

        Contract:
            - The risk sets are read, never changed: a flagged SpellIndex stays in
              them, so it counts again the moment a registration clears its flag.
            - The sets are snapshotted under the manager lock; the registry's
              published set of flagged spell indexes is read outside it, with no lock
              at all: the registry calls this manager under the registry lock, so
              the manager never takes the registry lock.
            - With both sets empty nothing else is read.
            - The Book's setter runs outside every lock; its failure is
              contained, as before.

        Threading:
            Two concurrent refreshes of one conduit can land their writes out of
            order - pre-existing: the value is computed, then written outside the
            lock. The subset test adds no lock and little time to that window.
        """
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None or state.spellbook is None:
                return
            risky_keys: Optional[Set[str]] = None
            if state.risky_structural or state.risky_resolution:
                risky_keys = state.risky_structural | state.risky_resolution
            spellbook = state.spellbook
        required = risky_keys is not None and self._has_unexcluded_risk(risky_keys)
        try:
            spellbook._set_spellbook_validation_required(required)
        except Exception:
            pass

    def _has_unexcluded_risk(self, risky_keys: Set[str]) -> bool:
        """
        Return whether any risky key still calls for validation.

        A SpellIndex whose registered state carries `SpellState.non_resolvable` is
        excluded: its selected version is a resolvable=False definition, which
        owes no resolution verdict and is refused at every meld door before the
        validation gate, so its risk says nothing about whether a meld may skip
        the gate. A `spell:<id>` key (a verdict not folded onto a SpellIndex) and a
        SpellIndex with no registered state (removed, and not yet dropped by
        `unregister_spell`) are never excluded.

        The registry publishes the flagged spell indexes as one immutable set
        (`SpellSystemStates.non_resolvable_index_ids`), so the answer is one
        subset test, with no Python work per key however many definitions the
        Book holds.

        Args:
            risky_keys: Snapshot of the conduit's structural and resolution risk
                keys.

        Returns:
            bool: True when some key is not in the published set; False when
            every key is a flagged SpellIndex.

        Raises:
            RuntimeError: If the frame's registry has been cleaned.

        Threading:
            Called without the manager lock; takes no lock. The registry replaces
            the set under its lock before it publishes the event that runs a
            refresh, so a refresh caused by a registration reads the set that
            registration wrote.
        """
        return not risky_keys <= self._spell_system_states.non_resolvable_index_ids

    @staticmethod
    def _is_risky(validity: Optional[SpellValidity]) -> bool:
        """
        Normalize the "is this validity risky?" decision.

        Args:
            validity: SpellValidity or None.
        Returns:
            bool: True when validity is None or not SpellValidity.valid.
        """
        if validity is None:
            return True
        return validity is not SpellValidity.valid
