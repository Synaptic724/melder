from threading import RLock
from typing import Callable, Dict, Iterable, Optional, Set, List, Tuple, TYPE_CHECKING, ClassVar


# Melder imports
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.init_helpers import InitHelpers
if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.utilities.logger.safe_logger import SafeLogger


class _ConduitRiskState:
    """
    Per-conduit bucket of risk-tracking state.

    The outer `RiskManager` keeps one of these for each registered conduit so it
    can separate:
    - which spell indexes the conduit currently knows about
    - which of those spell indexes are structurally risky
    - which are resolution-risky for that specific conduit at the spell level
    - which are resolution-risky at the root level: a published root-level
      verdict that is not `valid` (0.2.8335)
    - which late-bind windows of the conduit's Book are open, by request id
    - which spellbook should have its validation-required flag updated, and
      that Book's public id

    Contract:
        - One bucket per registered conduit; buckets never span conduits.
        - Structural and resolution risk are tracked SEPARATELY because they
          have different scopes (frame-global versus conduit-local).
        - Spell-level and root-level resolution risk are tracked separately as
          well: a `valid` at one level never closes the other level's key.
        - The three risk sets hold lineage ids (SpellIndex ids), or
          `spell:<id>` for a verdict that could not be folded onto a lineage;
          `open_windows` holds window request ids only.
        - `spellbook_id` is the Book's write-once `Spellbook.id`, captured at
          construction, so the manager can find every bucket of one Book.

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
        The tracked facts map exactly onto the two-axis validity model this
        package is built around. Which spell indexes a conduit KNOWS ABOUT
        bounds the question; structural risk mirrors frame-global
        `SpellSystemState`; resolution risk mirrors per-conduit
        `ConduitResolutionState`, one set per verdict level; the open windows
        hold a Book's flag up while a late bind is in flight; and the
        spellbook pointer is where the distilled answer lands.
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
        "spellbook_id",
        "lineages",
        "risky_structural",
        "risky_resolution",
        "risky_root_resolution",
        "open_windows",
    ]

    def __init__(self, spellbook: Spellbook) -> None:
        """
        Initialize one conduit-local risk bucket.

        Args:
            spellbook: Owning Spellbook used to toggle validation-required state.

        Contract:
        - Starts with empty spell-index, risk and window sets.
        - Retains the live spellbook reference so later risk refreshes can push
          validation-required state back onto the conduit owner, and records
          the Book's public `id` once, so the manager files the bucket under
          its Book.

        Raises:
            RuntimeError: If the spellbook has been cleaned (`Spellbook.id`
                checks it).

        Returns:
            None.
        """
        self.spellbook: Spellbook = spellbook
        self.spellbook_id: str = spellbook.id
        self.lineages: Set[str] = set()
        self.risky_structural: Set[str] = set()
        self.risky_resolution: Set[str] = set()
        self.risky_root_resolution: Set[str] = set()
        self.open_windows: Set[str] = set()


class RiskManager(Cleanable):
    """
    DevOps risk tracking for meld validation gating.

    `RiskManager` is the conduit-local risk aggregator that feeds back into the
    spellbook-level "validation required" signal used by Meld-facing runtime
    flows. It does not validate spells itself. Instead, it watches validity
    state changes and folds them into one operational question per conduit:

    "Does this conduit currently own or see any SpellIndex whose state means meld
    should not be trusted without another validation pass?"

    Risk model (the open reasons of each conduit bucket):
    - structural risk is tracked by SpellIndex id
    - resolution risk is tracked by conduit-local SpellIndex id or spell id key,
      at two levels that never share a key (0.2.8335): spell-level verdicts, and
      root-level verdicts - a root-level key exists only once a root-level
      verdict that is not `valid` was published for it
    - a late-bind window is a reason of its own, owned by the window's request
      id (`open_window_reason` / `close_window_reason`)
    - any non-`SpellValidity.valid` state is treated as risky
    - a retired verdict (`on_resolution_verdicts_retired`) returns every conduit
      tracking its lineage to "waiting for a check"
    - the owning spellbook is marked as requiring validation while a window is
      open or a risk set holds a key that is not excluded; a SpellIndex whose
      state carries `SpellState.non_resolvable` (its selected version is a
      resolvable=False definition) is excluded, and its risk stays tracked in the
      sets; a `spell:<id>` key and a window are never excluded

    Operational role:
    - register conduits and the spells they currently expose
    - react to structural and per-conduit resolution validity changes
    - keep conduit-local risk buckets current
    - compute one validation-required flag per spellbook from the open reasons
      and write it under the manager lock, in the lock hold of the change that
      called for it; the manager is the flag's only computed writer
    - announce to its listeners when a lineage has nothing left to check in a
      Book, or left the Book or the frame

    The lineage-settled announcement:
    - A lineage is open in a Book while some bucket of that Book holds it in its
      structural, spell-level or root-level set. Window reasons and `spell:<id>`
      keys are no lineage reasons, and the `non_resolvable` exclusion is not
      applied: it decides the flag, not whether a reason is open.
    - `(book_id, lineage_id, LINEAGE_SETTLED_VALIDATED)` is announced when a
      change leaves the lineage with no open reason in the Book and it had one
      before the change.
    - `(book_id, lineage_id, LINEAGE_SETTLED_REMOVED)` is announced when
      `unregister_spell` leaves no bucket of the Book tracking the lineage (a
      disposal, a transfer out), and `(None, lineage_id,
      LINEAGE_SETTLED_REMOVED)` when its structural validity becomes
      `SpellValidity.CLEANED` (it left the frame).
    - `lineage_has_open_reason` answers the same per-Book predicate.
    - Announcements can repeat; listeners must be idempotent and read state
      rather than assume it.

    Threading:
    - Internal state is guarded by an `RLock`. Every flag write happens under
      it, so two writes for one Book are serialized and the later is computed
      from the later state; the Book's setter takes no lock and calls nothing
      back.
    - Lock order: registry lock -> manager lock. The manager never takes the
      registry lock while holding its own; under its lock it reads only its own
      maps and the registry's published `non_resolvable_index_ids`, which needs
      no lock.
    - Callers may invoke methods concurrently across conduits; updates are
      folded into conduit-local buckets under the manager lock.
    - Listeners run on the publishing thread with the manager lock released, in
      registration order; a listener's error is logged at ERROR and the next
      listener still runs.

    Lifecycle:
    - Owned by `DevOpsManager` and cleaned from that ownership boundary.
    - After cleanup, public methods fail through `check_cleaned()`.
    - Cleanup clears the buckets and both maps (kept empty), deletes the
      listeners and the borrowed registries under the lock, deletes the lock,
      and tears the logger down last.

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
        The two resolution levels keep separate keys because the meld gate
        reads the root-level verdict for a Phase-5 root: a spell-level `valid`
        that cleared a shared key would let the flag drop while the verdict the
        gate reads is still `gated`.
        `SpellSystemStates.unregister_index` notifies this manager to FORCE
        validation gating - removing a SpellIndex must never leave a stale "valid"
        verdict behind that meld could still act on - and every retirement of a
        version id's verdicts is reported here too, so a conduit that is not
        registered again does not keep the clean key of a verdict it no longer
        holds.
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
    # The outcomes a lineage-settled listener receives.
    LINEAGE_SETTLED_VALIDATED: ClassVar[str] = "validated"
    LINEAGE_SETTLED_REMOVED: ClassVar[str] = "removed"
    # The prefix of a resolution key that names a version id the registry could not fold onto a lineage.
    _SPELL_KEY_PREFIX: ClassVar[str] = "spell:"

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_spell_system_states",
        "_devops_information_registry",
        "_conduit_states",
        "_lineage_conduits",
        "_conduits_by_spellbook",
        "_lineage_settled_listeners",
        "_logger",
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
            devops_information_registry:
                The frame-owned DevOps information registry, borrowed.
        Raises:
            ValueError: If spell_system_states or devops_information_registry is None.

        Contract:
        - Starts with empty conduit-state, index-to-conduit and Book-to-conduit
          maps and no lineage-settled listener.
        - Treats `spell_system_states` as the source of truth for structural and
          resolution validity lookups.
        - Borrows the frame-owned dev-ops information registry for future
          risk/reporting consumers.
        - Does not snapshot spell state; all risk evaluation stays live against
          the supplied `SpellSystemStates` registry.
        - Owns a logger resolved through the hosted provider
          (`InitHelpers.resolve_channel_logger`), used to report a listener's
          error; it is torn down last in `cleanup`.

        Returns:
            None.
        """
        super().__init__()
        if spell_system_states is None:
            raise ValueError("spell_system_states cannot be None")
        if devops_information_registry is None:
            raise ValueError("devops_information_registry cannot be None")
        self._logger: SafeLogger = InitHelpers.resolve_channel_logger(
            self,
            groups=["dev_ops", "risk"],
            system_groups=["dev_ops", "aether"],
            channels="system",
        )
        self._lock: RLock = RLock()
        self._spell_system_states: SpellSystemStates = spell_system_states
        self._devops_information_registry: DevopsInformationRegistry = (
            devops_information_registry
        )
        self._conduit_states: Dict[str, _ConduitRiskState] = {}
        self._lineage_conduits: Dict[str, Set[str]] = {}
        # Every bucket of one Book, by the Book's public id: the per-Book settled test reads all of them.
        self._conduits_by_spellbook: Dict[str, Set[str]] = {}
        # Replaced whole under `_lock`, never mutated, so an announcement reads it once without the lock.
        self._lineage_settled_listeners: Tuple[Callable[[Optional[str], str, str], None], ...] = ()

    def cleanup(self) -> None:
        """
        Finalize the RiskManager and drop all tracking state.

        Contract:
        - Idempotent and lock-guarded: `_cleaned` is checked before the lock and
          again under it.
        - Clears the conduit buckets, the index-to-conduit map and the
          Book-to-conduit map, and keeps them empty rather than deleting them:
          a call that passed `check_cleaned()` before the cleanup and then waited
          for the lock finds no bucket and changes nothing.
        - Deletes the lineage-settled listeners and drops the borrowed
          `SpellSystemStates` and information-registry references under the
          lock, then deletes the lock, then cleans and deletes the logger last.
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
            self._conduits_by_spellbook.clear()
            del self._lineage_settled_listeners
            del self._spell_system_states
            del self._devops_information_registry
        del self._lock
        self._logger.cleanup()
        del self._logger

    @property
    def devops_information_registry(self) -> DevopsInformationRegistry:
        """
        Return the borrowed frame-owned dev-ops information registry.

        Returns:
            DevopsInformationRegistry:
                Borrowed topology/transaction registry for this frame.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.
        """
        self.check_cleaned()
        return self._devops_information_registry

    def register_conduit(self, conduit_id: str, spellbook: Spellbook) -> None:
        """
        Register a conduit with its Spellbook and initialize risk state.

        Contract:
        - Replaces any existing conduit risk state. The replaced bucket's open
          late-bind windows move to the new bucket: a window outlives a
          re-registration of its conduit and closes only through its own
          `close_window_reason`.
        - Creates the bucket before it seeds, so a spell registered meanwhile
          reaches it, then seeds it from every spell currently visible through
          the spellbook, including contracted visibility, with no flag write and
          no announcement per spell (`_register_spell_risk` with
          `publish=False`).
        - Writes the spellbook validation-required flag once, after seeding, so
          the spellbook immediately reflects current conduit risk and a conjure
          does not distil the flag once per visible spell. Nothing is written
          when a newer registration replaced the bucket meanwhile: that
          registration writes.
        - A seeding error propagates after the new bucket is removed and the
          Book's flag is written True, the safe value: every meld of the Book
          runs the gate until the conduit is registered again.
        - Announces `LINEAGE_SETTLED_VALIDATED` for each lineage the replaced
          bucket held open in its Book that the seeded bucket leaves with no
          open reason there.

        Args:
            conduit_id: Conduit identifier to track; empty means no-op.
            spellbook: Spellbook whose spells should be registered; None means
                no-op.
        Raises:
            RuntimeError: If this RiskManager or the spellbook has been cleaned.
            Exception: Whatever reading the spellbook's maps, a spell's selected
                version or its verdicts raises during the seeding, after the
                fail-safe above.

        Threading:
            The pop of the replaced bucket and the install of the new one are one
            lock hold; the seeding runs in the holds of `_register_spell_risk`;
            the flag write and the settled test are the final hold. Listeners run
            after it, with the lock released.

        Returns:
            None.
        """
        self.check_cleaned()
        if not conduit_id or spellbook is None:
            return
        state = _ConduitRiskState(spellbook)
        with self._lock:
            previous = self._pop_conduit_locked(conduit_id)
            before: Set[Tuple[str, str]] = set()
            if previous is not None:
                state.open_windows.update(previous.open_windows)
                before = {
                    (previous.spellbook_id, key)
                    for key in previous.risky_structural | previous.risky_resolution | previous.risky_root_resolution
                    if self._is_lineage_key(key)
                }
            self._conduit_states[conduit_id] = state
            self._conduits_by_spellbook.setdefault(state.spellbook_id, set()).add(conduit_id)

        # Register all known spells so initial risk is accurate, then write the flag
        # once: nobody can meld through this conduit before conjure returns it.
        seeded = False
        try:
            for spell in self._iter_spellbook_spells(spellbook):
                self._register_spell_risk(conduit_id, spell, publish=False)
            seeded = True
        finally:
            if not seeded:
                # A partial bucket never writes its gate: drop it and leave the Book on the safe value.
                with self._lock:
                    if self._conduit_states.get(conduit_id) is state:
                        self._pop_conduit_locked(conduit_id)
                        spellbook._set_spellbook_validation_required(True)

        with self._lock:
            if self._conduit_states.get(conduit_id) is not state:
                return
            self._write_flag_locked(state)
            settled = [pair for pair in before if not self._lineage_open_in_book_locked(*pair)]
        self._announce_settled(settled)

    def unregister_conduit(self, conduit_id: str) -> None:
        """
        Remove conduit tracking and clear its index-to-conduit mappings.

        Contract:
        - Removes the conduit risk bucket with its reasons, open windows
          included.
        - Removes the conduit from every index-to-conduit reverse map it
          currently participates in, and from its Book's bucket list.
        - Does not modify SpellSystemStates, writes no flag and announces
          nothing: it is the Book's teardown, and the lineages the Book owns
          leave the frame through `SpellSystemStates.unregister_index`, which
          announces `LINEAGE_SETTLED_REMOVED`.

        Args:
            conduit_id: Conduit identifier to remove; empty means no-op.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        if not conduit_id:
            return

        with self._lock:
            self._pop_conduit_locked(conduit_id)

    def register_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Register a spell into a conduit's risk tracking.

        Contract:
        - Adds the spell's SpellIndex to the conduit risk state.
        - Recomputes both structural and spell-level resolution risk for the
          spell based on live `SpellSystemStates` data. Root-level risk is never
          seeded: a root-level key exists only after a published root-level
          verdict.
        - Clears any stale `spell:<id>` key for the spell's current spell_id, at
          both resolution levels, before recomputing conduit-local risk.
        - Writes the spellbook validation-required flag in the lock hold of the
          update, and announces `LINEAGE_SETTLED_VALIDATED` when the update left
          the lineage with no open reason in the Book; the tracking itself is
          `_register_spell_risk`, and nothing is written when it tracked
          nothing.

        Args:
            conduit_id: Conduit identifier to update.
            spell: Spell instance to register.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            Exception: Whatever reading the spell's selected version, its
                structural state or its conduit verdict raises; nothing is
                swallowed.

        Returns:
            None.
        """
        self.check_cleaned()
        self._announce_settled(self._register_spell_risk(conduit_id, spell, publish=True))

    def unregister_spell(self, conduit_id: str, spell: Spell) -> None:
        """
        Remove a spell from a conduit's risk tracking.

        Contract:
        - Removes the spell's SpellIndex from the conduit risk state.
        - Clears the structural, spell-level and root-level risk markers tied to
          that SpellIndex, and the `spell:<id>` keys of the spell's own version
          id at both levels (`Spell.spell_id` stays readable after the Spell's
          cleanup).
        - Writes the spellbook validation-required flag in the same lock hold.
        - Announces `(book_id, lineage_id, LINEAGE_SETTLED_REMOVED)` when the
          call removed the lineage from this bucket and no bucket of the Book
          tracks it any more (a disposal, a transfer out); otherwise announces
          `LINEAGE_SETTLED_VALIDATED` when the removal left the lineage with no
          open reason in the Book and it had one before.
        - A second call for the same spell changes nothing and announces
          nothing.

        Args:
            conduit_id: Conduit identifier to update.
            spell: Spell instance to unregister.
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        if not conduit_id or spell is None:
            return

        lineage_id = self._resolve_lineage_id(spell)
        if not lineage_id:
            return
        spell_key = self._SPELL_KEY_PREFIX + spell.spell_id

        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            spellbook_id = state.spellbook_id
            was_open = self._lineage_open_in_book_locked(spellbook_id, lineage_id)
            was_tracked = lineage_id in state.lineages
            state.lineages.discard(lineage_id)
            state.risky_structural.discard(lineage_id)
            state.risky_resolution.discard(lineage_id)
            state.risky_root_resolution.discard(lineage_id)
            state.risky_resolution.discard(spell_key)
            state.risky_root_resolution.discard(spell_key)
            conduits = self._lineage_conduits.get(lineage_id)
            if conduits is not None:
                conduits.discard(conduit_id)
                if not conduits:
                    self._lineage_conduits.pop(lineage_id, None)
            self._write_flag_locked(state)
            left_book = was_tracked and not self._lineage_tracked_in_book_locked(spellbook_id, lineage_id)
            settled = (
                    was_open
                    and not left_book
                    and not self._lineage_open_in_book_locked(spellbook_id, lineage_id)
            )

        if left_book:
            self._announce(spellbook_id, lineage_id, self.LINEAGE_SETTLED_REMOVED)
        elif settled:
            self._announce(spellbook_id, lineage_id, self.LINEAGE_SETTLED_VALIDATED)

    def on_structural_validity_change(self, lineage_id: str, validity: Optional[SpellValidity]) -> None:
        """
        Update risk when structural validity changes for a SpellIndex.

        Contract:
        - Updates all conduits currently referencing the SpellIndex.
        - Applies the same validity transition to every conduit bucket that has
          registered that SpellIndex and writes each bucket's Book flag, all in
          one lock hold.
        - On `SpellValidity.valid`, announces `LINEAGE_SETTLED_VALIDATED` for
          each Book whose buckets the update left with no open reason for the
          lineage, which had one before.
        - On `SpellValidity.CLEANED`, announces `(None, lineage_id,
          LINEAGE_SETTLED_REMOVED)`: the lineage left the frame, whether or not a
          bucket tracks it.

        Args:
            lineage_id: SpellIndex id whose structural validity changed.
            validity: New structural validity (None treated as risky).
        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Threading:
            One hold of the manager lock covers every holder; listeners run after
            it, with the lock released.

        Returns:
            None.
        """
        self.check_cleaned()
        if not lineage_id:
            return
        with self._lock:
            holders = [self._conduit_states[conduit_id] for conduit_id in self._lineage_conduits.get(lineage_id, ())]
            before: Set[Tuple[str, str]] = set()
            if not self._is_risky(validity):
                before = {
                    (state.spellbook_id, lineage_id)
                    for state in holders
                    if self._lineage_open_in_book_locked(state.spellbook_id, lineage_id)
                }
            for state in holders:
                self._mark_risk(state.risky_structural, lineage_id, validity)
                self._write_flag_locked(state)
            settled = [pair for pair in before if not self._lineage_open_in_book_locked(*pair)]
        self._announce_settled(settled)
        if validity is SpellValidity.CLEANED:
            self._announce(None, lineage_id, self.LINEAGE_SETTLED_REMOVED)

    def on_resolution_validity_change(
            self,
            conduit_id: str,
            spell_id: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """
        Update spell-level risk when a per-conduit spell-level resolution verdict changes.

        Contract:
        - Treats resolution risk as conduit-local even when the same SpellIndex is
          visible elsewhere.
        - Prefers SpellIndex id tracking when the current spell id can be folded
          back onto a known SpellIndex; otherwise falls back to a spell-version key.
        - Touches the spell-level set only: a root-level reason of the same key
          stays as it is (0.2.8335).
        - Writes the conduit spellbook validation-required flag in the same lock
          hold, and announces `LINEAGE_SETTLED_VALIDATED` when a `valid` verdict
          left a lineage with no open reason in the Book.

        Args:
            conduit_id: Conduit identifier whose resolution validity changed.
            spell_id: Versioned spell id for the resolution update.
            validity: New resolution validity (None treated as risky).
        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            AttributeError: If the registry's spell-id map names a cleaned state
                for `spell_id` (a verdict for an old version id of a removed
                lineage).

        Returns:
            None.
        """
        self.check_cleaned()
        self._apply_resolution_verdict(conduit_id, spell_id, validity, root_level=False)

    def on_root_resolution_validity_change(
            self,
            conduit_id: str,
            root_id: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """
        Update root-level risk when a per-conduit root-level resolution verdict changes.

        Purpose:
            The root publishers of `ConduitResolutionState` (`set_root_validity`,
            `bulk_set_root_validity`) call this instead of the spell-level
            callback, so a root-level verdict keeps a key of its own (0.2.8335): a
            spell-level `valid` can no longer close a reason whose root-level
            verdict is still `gated`, the verdict the meld gate reads for a
            Phase-5 root.

        Contract:
        - Folds the root id onto its lineage, or onto `spell:<root_id>`, as the
          spell-level callback does, and touches the root-level set only.
        - A root-level key opens only here, with a verdict that is not `valid`;
          registration, seeding and retirement never create one.
        - Writes the flag in the same lock hold and announces
          `LINEAGE_SETTLED_VALIDATED` as `on_resolution_validity_change` does.

        Args:
            conduit_id: Conduit identifier whose root-level verdict changed.
            root_id: The root spell's versioned spell id.
            validity: New root-level validity (None treated as risky).
        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            AttributeError: As `on_resolution_validity_change`.

        Returns:
            None.
        """
        self.check_cleaned()
        self._apply_resolution_verdict(conduit_id, root_id, validity, root_level=True)

    def on_resolution_verdicts_retired(self, lineage_id: str) -> None:
        """
        Return every conduit tracking a lineage to "waiting for a check": its verdicts were retired.

        Purpose:
            `SpellSystemStates` retires a version id's per-conduit verdicts when the
            id re-enters or leaves the frame (`register_index`, `unregister_index`,
            `forget_spell_resolution_verdicts`) and reports the lineage here once
            per retirement. Without the report a conduit that is not registered
            again keeps the clean key of a verdict it no longer holds (0.2.8335).

        Contract:
            - Opens the lineage's spell-level reason in every bucket that tracks it
              and writes each such Book's flag; a root-level reason is never
              created here.
            - Announces nothing: it only opens reasons.
            - A lineage no bucket tracks, or an empty id, changes nothing.

        Args:
            lineage_id: The SpellIndex id whose verdicts were retired.

        Returns:
            None.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.

        Threading:
            Called by the registry under its own lock (registry -> manager, the
            order `register_index` uses for the gate it publishes); takes only the
            manager lock.
        """
        self.check_cleaned()
        if not lineage_id:
            return
        with self._lock:
            for conduit_id in self._lineage_conduits.get(lineage_id, ()):
                state = self._conduit_states[conduit_id]
                state.risky_resolution.add(lineage_id)
                self._write_flag_locked(state)

    def open_window_reason(self, conduit_id: str, window_id: str) -> None:
        """
        Open a late-bind window's reason on a conduit: the window's start.

        Purpose:
            A late bind's window holds its Book's flag up while it is open, so
            every meld of the Book takes the validation lane, where another
            thread's meld of a window spell is refused. The window is a reason of
            its own, owned by its request id: another window's start or end cannot
            clear it.

        Contract:
            - Adds `window_id` to the conduit bucket's open windows and writes the
              Book's flag, which is True while any window is open: a window reason
              is never excluded.
            - Idempotent: opening an open window changes nothing.
            - A conduit with no bucket (before conjure, after teardown) changes
              nothing.
            - The reason survives a re-registration of the conduit
              (`register_conduit`) and leaves only through `close_window_reason`
              with the same id, or with its bucket at `unregister_conduit`.
            - Announces nothing.

        Args:
            conduit_id: The conduit whose Book runs the window.
            window_id: The window's request id.

        Returns:
            None.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            TypeError: If either id is not a str.
            ValueError: If either id is empty or blank.

        Threading:
            One hold of the manager lock.
        """
        self.check_cleaned()
        self._require_text_id("conduit_id", conduit_id)
        self._require_text_id("window_id", window_id)
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            state.open_windows.add(window_id)
            self._write_flag_locked(state)

    def close_window_reason(self, conduit_id: str, window_id: str) -> None:
        """
        Close a late-bind window's reason on a conduit: the window's end.

        Contract:
            - Discards `window_id` from the conduit bucket's open windows and
              writes the Book's flag from the reasons left.
            - Closes only the reason opened with the same id; another window's
              reason stays open.
            - Idempotent: closing a closed or never-opened window changes nothing.
            - A conduit with no bucket changes nothing.
            - Announces nothing: window reasons are no lineage reasons.

        Args:
            conduit_id: The conduit whose Book ran the window.
            window_id: The window's request id.

        Returns:
            None.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            TypeError: If either id is not a str.
            ValueError: If either id is empty or blank.

        Threading:
            One hold of the manager lock.
        """
        self.check_cleaned()
        self._require_text_id("conduit_id", conduit_id)
        self._require_text_id("window_id", window_id)
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            state.open_windows.discard(window_id)
            self._write_flag_locked(state)

    def lineage_has_open_reason(self, spellbook_id: str, lineage_id: str) -> bool:
        """
        Return whether a lineage has an open reason in a Book.

        Purpose:
            The predicate behind the lineage-settled announcement, for the
            incident producers: read right after they open an incident, so a
            reason that closed before the incident existed cannot leave it open,
            and before they name a dependent, which they name only when its
            lineage has an open reason in its own Book.

        Contract:
            - True when some bucket of the Book holds the lineage in its
              structural, spell-level or root-level set.
            - Raw reasons: window reasons and `spell:<id>` keys do not count, and
              the `non_resolvable` exclusion is not applied.
            - False for a Book or a lineage the manager does not know.
            - Changes nothing.

        Args:
            spellbook_id: The Book's public id (`Spellbook.id`).
            lineage_id: The SpellIndex id.

        Returns:
            bool: True while the lineage waits for a check in the Book.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            TypeError: If either id is not a str.
            ValueError: If either id is empty or blank.

        Threading:
            Reads under the manager lock; calls out to nothing.
        """
        self.check_cleaned()
        self._require_text_id("spellbook_id", spellbook_id)
        self._require_text_id("lineage_id", lineage_id)
        with self._lock:
            return self._lineage_open_in_book_locked(spellbook_id, lineage_id)

    def add_lineage_settled_listener(self, listener: Callable[[Optional[str], str, str], None]) -> None:
        """
        Register a listener told when a lineage has nothing left to check in a Book, or left it.

        Purpose:
            DevOpsManager registers the incidents' listener once both managers
            exist, so an incident resolves when its spell has nothing left to check
            in its Book, or its lineage leaves the Book or the frame.

        Contract:
            - The listener is called as `listener(spellbook_id, lineage_id,
              outcome)`: `outcome` is `LINEAGE_SETTLED_VALIDATED` or
              `LINEAGE_SETTLED_REMOVED`, and `spellbook_id` is None for a lineage
              that left the frame.
            - A listener already registered is not added twice; listeners are
              called in registration order.
            - Listeners are called with the manager lock released, on the
              publishing thread. A listener may call any RiskManager or registry
              read; it must not hold a lock of its own across a call into either.
            - A listener's error is logged at ERROR with its traceback and the
              next listener still runs: the flag was written before the
              announcement, and no reason changes.
            - Announcements can repeat: listeners must be idempotent.

        Args:
            listener: The callable to register.

        Returns:
            None.

        Raises:
            RuntimeError: If this RiskManager has been cleaned.
            TypeError: If `listener` is not callable.

        Threading:
            The listener tuple is replaced whole under the manager lock and never
            mutated, so an announcement reads it once without the lock.
        """
        self.check_cleaned()
        if not callable(listener):
            raise TypeError(
                "RiskManager.add_lineage_settled_listener takes a callable listener(spellbook_id, lineage_id, "
                f"outcome); got {type(listener).__name__}. Pass a function or a bound method."
            )
        with self._lock:
            if listener not in self._lineage_settled_listeners:
                self._lineage_settled_listeners = self._lineage_settled_listeners + (listener,)

    # ------------------------------------------------------------------ #
    # Internal helpers                                                   #
    # ------------------------------------------------------------------ #
    def _pop_conduit_locked(self, conduit_id: str) -> Optional[_ConduitRiskState]:
        """
        Remove one conduit's bucket and every map entry naming it; the caller holds `_lock`.

        The body of `unregister_conduit`, shared with `register_conduit`, which
        replaces a bucket in the same lock hold.

        Contract:
            - Pops the bucket, removes the conduit from the index-to-conduit set of
              every lineage it tracks (dropping a set left empty) and from its
              Book's entry in the Book-to-conduit map (dropping an entry left
              empty).
            - Writes no flag and announces nothing: the bucket's reasons, windows
              included, leave with it.

        Args:
            conduit_id: Conduit whose bucket is removed.

        Returns:
            Optional[_ConduitRiskState]: The removed bucket, or None when the
            conduit had none.
        """
        state = self._conduit_states.pop(conduit_id, None)
        if state is None:
            return None
        for lineage_id in state.lineages:
            conduits = self._lineage_conduits.get(lineage_id)
            if conduits is None:
                continue
            conduits.discard(conduit_id)
            if not conduits:
                self._lineage_conduits.pop(lineage_id, None)
        book_conduits = self._conduits_by_spellbook.get(state.spellbook_id)
        if book_conduits is not None:
            book_conduits.discard(conduit_id)
            if not book_conduits:
                self._conduits_by_spellbook.pop(state.spellbook_id, None)
        return state

    def _register_spell_risk(self, conduit_id: str, spell: Spell, *, publish: bool) -> List[Tuple[str, str]]:
        """
        Track one spell's SpellIndex in a conduit's risk bucket.

        The body of `register_spell`, shared with `register_conduit`, which seeds
        every visible spell with `publish=False` and writes the flag once.

        Contract:
            - Adds the SpellIndex to the bucket and to the index-to-conduit map,
              drops a stale `spell:<id>` key for the selected version at both
              resolution levels, and recomputes the SpellIndex's structural and
              spell-level resolution risk from the live registry - both updates in
              one lock hold. Root-level risk is never seeded.
            - With `publish`, writes the Book's flag in that hold and returns the
              (Book id, lineage id) pair when the update closed the lineage's last
              open reason in the Book; without it, writes nothing and returns [].
            - Returns [] and changes nothing when the conduit id or the spell is
              missing, the spell has no SpellIndex (cleaned), or the conduit has
              no bucket.

        Args:
            conduit_id: Conduit whose bucket is updated.
            spell: Spell whose SpellIndex is tracked.
            publish: Whether to write the flag and run the settled test.

        Returns:
            List[Tuple[str, str]]: The settled (Book id, lineage id) pairs, for the
            caller to announce with the lock released.

        Raises:
            Exception: Whatever reading the selected version id, the structural
                state or the conduit verdict raises; nothing is swallowed.

        Threading:
            Two holds of the manager lock: the tracking, then the risk update. The
            validities are read between them, outside the lock, because those reads
            take the registry's and the conduit state's locks.
        """
        if not conduit_id or spell is None:
            return []

        lineage_id = self._resolve_lineage_id(spell)
        if not lineage_id:
            return []

        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return []
            if lineage_id not in state.lineages:
                state.lineages.add(lineage_id)
                conduits = self._lineage_conduits.setdefault(lineage_id, set())
                conduits.add(conduit_id)
            spell_id = spell.spell_index.selected_spell_id
            if spell_id:
                spell_key = self._SPELL_KEY_PREFIX + spell_id
                state.risky_resolution.discard(spell_key)
                state.risky_root_resolution.discard(spell_key)

        structural = self._get_structural_validity(spell)
        resolution = self._get_resolution_validity(conduit_id, spell)
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return []
            pair = (state.spellbook_id, lineage_id)
            was_open = publish and self._lineage_open_in_book_locked(*pair)
            self._mark_risk(state.risky_structural, lineage_id, structural)
            self._mark_risk(state.risky_resolution, lineage_id, resolution)
            if not publish:
                return []
            self._write_flag_locked(state)
            if was_open and not self._lineage_open_in_book_locked(*pair):
                return [pair]
            return []

    def _iter_spellbook_spells(self, spellbook: Spellbook) -> List[Spell]:
        """
        Collect all spells currently visible through the spellbook.

        The result intentionally includes both locally owned and contracted
        spells so initial conduit risk registration starts from the same visible
        surface that meld can later observe.

        Contract:
            - Reads `spellbook._spells` and every map in
              `spellbook._contracted_spells`; a live Book always holds both.
            - Returns a detached list, because the seeding that iterates it runs
              with no lock while the Book's maps may change.
            - Nothing is swallowed (0.2.8335): an error reading a map propagates to
              `register_conduit`, which removes the partial bucket and writes the
              Book's flag True.

        Args:
            spellbook: The Book whose visible spells seed a conduit bucket.

        Returns:
            List[Spell]: The Book's own spells, then its contracted spells.

        Raises:
            Exception: Whatever reading the Book's maps raises - with the GIL off,
                a concurrent mutation of a map, which is read without the Book
                lock.
        """
        spells: List[Spell] = list(spellbook._spells.values())
        for spell_map in spellbook._contracted_spells.values():
            spells.extend(spell_map.values())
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

    def _apply_resolution_verdict(
            self,
            conduit_id: str,
            spell_id: str,
            validity: Optional[SpellValidity],
            *,
            root_level: bool,
    ) -> None:
        """
        Apply one resolution verdict to the spell-level or the root-level set of a conduit bucket.

        The shared body of `on_resolution_validity_change` (spell level) and
        `on_root_resolution_validity_change` (root level).

        Contract:
            - Folds `spell_id` onto its lineage through the registry's spell-id
              map, or onto `spell:<spell_id>` when the id names no registered
              state; the lookup runs before the manager lock is taken, because it
              takes the registry lock.
            - Adds the key to the level's set when the verdict is risky and
              discards it otherwise, then writes the Book's flag, in one lock hold.
            - Announces `LINEAGE_SETTLED_VALIDATED` when a verdict that is not
              risky closed a lineage key's last open reason in the Book.
            - An empty conduit id or spell id, or a conduit with no bucket,
              changes nothing.

        Args:
            conduit_id: The conduit whose verdict changed.
            spell_id: The verdict's versioned spell id (a root id at the root level).
            validity: The new verdict (None treated as risky).
            root_level: True for the root-level set, False for the spell-level set.

        Returns:
            None.

        Raises:
            AttributeError: If the registry's spell-id map names a cleaned state.
        """
        if not conduit_id or not spell_id:
            return
        lineage_id = self._resolve_lineage_id_from_spell_id(spell_id)
        key = lineage_id if lineage_id else self._SPELL_KEY_PREFIX + spell_id
        with self._lock:
            state = self._conduit_states.get(conduit_id)
            if state is None:
                return
            spellbook_id = state.spellbook_id
            was_open = (
                    not self._is_risky(validity)
                    and self._is_lineage_key(key)
                    and self._lineage_open_in_book_locked(spellbook_id, key)
            )
            self._mark_risk(state.risky_root_resolution if root_level else state.risky_resolution, key, validity)
            self._write_flag_locked(state)
            settled = was_open and not self._lineage_open_in_book_locked(spellbook_id, key)
        if settled:
            self._announce(spellbook_id, key, self.LINEAGE_SETTLED_VALIDATED)

    def _validation_required_locked(self, state: _ConduitRiskState) -> bool:
        """
        Compute one bucket's gate, the value its Book's flag must hold; the caller holds `_lock`.

        Contract:
            - True while a window reason is open: a window is never excluded.
            - False when no risk set holds a key; nothing else is read.
            - Otherwise True unless every key of the structural, spell-level and
              root-level sets is a SpellIndex flagged `non_resolvable`
              (`_has_unexcluded_risk`); a `spell:<id>` key is never excluded.
            - Computed from the sets at every write, never kept as a count: the
              exclusion set changes without a reason event of its own.

        Args:
            state: The bucket whose gate is computed.

        Returns:
            bool: True when the Book must take the validation lane.

        Raises:
            RuntimeError: If the frame's registry has been cleaned (its
                `non_resolvable_index_ids` checks it).
        """
        if state.open_windows:
            return True
        if not (state.risky_structural or state.risky_resolution or state.risky_root_resolution):
            return False
        return self._has_unexcluded_risk(
            state.risky_structural | state.risky_resolution | state.risky_root_resolution
        )

    def _write_flag_locked(self, state: _ConduitRiskState) -> None:
        """
        Write one bucket's gate onto its Book; the caller holds `_lock`.

        Contract:
            - The computed write of a Book's validation flag (the other write is
              the safe True of `register_conduit` when its seeding fails), made in
              the lock hold of the change that called for it.
            - The Book's `_set_spellbook_validation_required` takes no lock and
              calls nothing back, so the manager lock is the only lock held while
              it runs. Nothing is swallowed.

        Args:
            state: The bucket whose Book flag is written.

        Returns:
            None.
        """
        state.spellbook._set_spellbook_validation_required(self._validation_required_locked(state))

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
            risky_keys: The conduit's structural, spell-level and root-level risk
                keys.

        Returns:
            bool: True when some key is not in the published set; False when
            every key is a flagged SpellIndex.

        Raises:
            RuntimeError: If the frame's registry has been cleaned.

        Threading:
            Called under the manager lock; takes no lock. The registry replaces
            the set under its lock before it publishes the event that runs a
            write, so a write caused by a registration reads the set that
            registration wrote.
        """
        return not risky_keys <= self._spell_system_states.non_resolvable_index_ids

    def _lineage_open_in_book_locked(self, spellbook_id: str, lineage_id: str) -> bool:
        """
        Return whether some bucket of a Book holds a lineage reason; the caller holds `_lock`.

        Contract:
            - Reads the structural, spell-level and root-level sets of every bucket
              filed under the Book. Window reasons and `spell:<id>` keys are no
              lineage reasons, and the `non_resolvable` exclusion is not applied.
            - False for a Book with no bucket.

        Args:
            spellbook_id: The Book's public id.
            lineage_id: The lineage key.

        Returns:
            bool: True while the lineage has an open reason in the Book.
        """
        for conduit_id in self._conduits_by_spellbook.get(spellbook_id, ()):
            state = self._conduit_states[conduit_id]
            if (
                    lineage_id in state.risky_structural
                    or lineage_id in state.risky_resolution
                    or lineage_id in state.risky_root_resolution
            ):
                return True
        return False

    def _lineage_tracked_in_book_locked(self, spellbook_id: str, lineage_id: str) -> bool:
        """
        Return whether some bucket of a Book tracks a lineage in its `lineages`; the caller holds `_lock`.

        Contract:
            - The membership test behind the `(book_id, lineage_id,
              LINEAGE_SETTLED_REMOVED)` announcement of `unregister_spell`.
            - False for a Book with no bucket.

        Args:
            spellbook_id: The Book's public id.
            lineage_id: The SpellIndex id.

        Returns:
            bool: True while a bucket of the Book still tracks the lineage.
        """
        for conduit_id in self._conduits_by_spellbook.get(spellbook_id, ()):
            if lineage_id in self._conduit_states[conduit_id].lineages:
                return True
        return False

    @classmethod
    def _is_lineage_key(cls, key: str) -> bool:
        """
        Return whether a risk key names a lineage rather than a version the registry could not fold.

        Args:
            key: A key of a structural or resolution risk set.

        Returns:
            bool: False for a `spell:<id>` key, True for a lineage (SpellIndex) id.
        """
        return not key.startswith(cls._SPELL_KEY_PREFIX)

    @classmethod
    def _mark_risk(cls, keys: Set[str], key: str, validity: Optional[SpellValidity]) -> None:
        """
        Open or close one reason in a risk set by its validity; the caller holds `_lock`.

        Args:
            keys: The bucket's structural, spell-level or root-level risk set.
            key: The lineage id or `spell:<id>` key.
            validity: The new validity (None treated as risky).

        Returns:
            None.
        """
        if cls._is_risky(validity):
            keys.add(key)
        else:
            keys.discard(key)

    def _announce_settled(self, pairs: Iterable[Tuple[str, str]]) -> None:
        """
        Announce `LINEAGE_SETTLED_VALIDATED` for each settled (Book id, lineage id) pair; never under `_lock`.

        Args:
            pairs: The pairs a change settled, computed in its lock hold.

        Returns:
            None.
        """
        for spellbook_id, lineage_id in pairs:
            self._announce(spellbook_id, lineage_id, self.LINEAGE_SETTLED_VALIDATED)

    def _announce(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """
        Call every lineage-settled listener with one announcement; never under `_lock`.

        Contract:
            - Reads the immutable listener tuple once and calls each listener in
              registration order, on this thread.
            - Documented best-effort logging: a listener's error is logged at ERROR
              with its traceback through the manager's logger, and the next
              listener still runs. Incidents are descriptive and must not perturb
              resolution: a raise here would fail the Phase 4 pass or the meld
              that published the verdict, and the Book's flag was already written.

        Args:
            spellbook_id: The Book's public id, or None for a lineage that left
                the frame.
            lineage_id: The SpellIndex id.
            outcome: `LINEAGE_SETTLED_VALIDATED` or `LINEAGE_SETTLED_REMOVED`.

        Returns:
            None.
        """
        for listener in self._lineage_settled_listeners:
            try:
                listener(spellbook_id, lineage_id, outcome)
            except Exception:
                self._logger.error(
                    f"Lineage-settled listener {listener!r} failed for lineage {lineage_id!r} in Book "
                    f"{spellbook_id!r} ({outcome}); the Book's validation flag is unaffected.",
                    "_announce",
                    exc_info=True,
                )

    @staticmethod
    def _require_text_id(name: str, value: object) -> None:
        """
        Refuse an id that is not a non-blank str.

        Args:
            name: The parameter's name, for the message.
            value: The id supplied.

        Returns:
            None.

        Raises:
            TypeError: When `value` is not a str.
            ValueError: When it is empty or whitespace only.
        """
        if not isinstance(value, str):
            raise TypeError(
                f"RiskManager: {name} must be a str id; got {type(value).__name__}. Pass the conduit id, the Book's "
                "id, the lineage (SpellIndex) id or the window's request id as a string."
            )
        if not value.strip():
            raise ValueError(f"RiskManager: {name} must be a non-empty id; got {value!r}.")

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
