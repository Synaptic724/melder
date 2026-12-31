

import threading
from copy import deepcopy
from typing import Dict, Iterator, List, Mapping, Optional, Tuple, Union

from melder.crystallizer.crystals.aether_crystal import AetherCrystal
from melder.crystallizer.crystals.aetheric_frame_crystal import AethericFrameCrystal
from melder.crystallizer.crystals.conduit_crystal import ConduitCrystal
from melder.crystallizer.crystals.crystallizer_crystal import (
    CrystallizerCrystal,
)
from melder.crystallizer.crystals.mutation_research_crystal import MutationResearchCrystal
from melder.crystallizer.crystals.cluster_crystal import (
    ClusterCrystal,
)
from melder.crystallizer.crystals.contract_crystal import (
    ContractCrystal,
)
from melder.crystallizer.crystals.spell_index_crystal import (
    SpellIndexCrystal,
)
from melder.crystallizer.crystals.recorded_unit_state import RecordedUnitState
from melder.crystallizer.crystals.nexus_crystal import NexusCrystal
from melder.crystallizer.crystals.spell_crystal import SpellCrystal
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal
from melder.utilities.general_base.cleanable import Cleanable

# Every kind of twin that a profile records.
RecordedTwin = Union[
    AetherCrystal,
    CrystallizerCrystal,
    NexusCrystal,
    MutationResearchCrystal,
    AethericFrameCrystal,
    SpellbookCrystal,
    ConduitCrystal,
    SpellIndexCrystal,
    SpellCrystal,
    ContractCrystal,
    ClusterCrystal,
]
# What the last capture made of one unit: the twin that it read, the custody location that a spell had (None for the
# other kinds), and the payload.
CapturedUnit = Tuple[RecordedTwin, Optional[str], Dict[str, object]]


class PersistenceProfile(Cleanable):
    """
    One recorded world: the flat, level-mapped twin store for a single profile.

    Purpose:
        Hold the digital-twin record of one world under one profile name. The
        "default" profile is the live mirror (emissions land on the ACTIVE
        profile, which starts as "default"); named profiles are saved worlds
        (bootstraps / kits). Storage follows the aetheric_frame pattern: flat
        maps per level with parent-reference edges on the twins, never nested
        twin objects. The owner hierarchy is presented at the API:

            AetherCrystal
              -> MutationResearchCrystal & NexusCrystal & AethericFrameCrystal
                -> SpellbookCrystal
                  -> SpellCrystal (bind signatures + module custody)
                     & ConduitCrystal

    Contract:
        - Replace-on-emit: recording a twin replaces the prior twin for
          that identity wholesale and cleans the displaced object. Readers see
          whole-object state rather than in-place mutation, but must fetch
          fresh for each use instead of retaining a long-lived twin reference.
        - The L3 spell node IS the SpellCrystal: it carries both the bind
          signatures (binding_name / spellframe / existence / permissions /
          rebindability) and the module-world custody in one object.
        - Spell custody is keyed by `SpellCrystal.custody_key`: the spell id
          under process-wide ids, "<spell_id>@<frame>" under per-frame ids,
          so one spell id bound in several frames keeps one crystal per frame
          (0.2.8214).
        - Emission sequence: a counter that goes up with every record and
          removal. Nothing else is kept of them. Until 0.2.8355 a journal named
          each one, and grew for as long as the program ran (GitHub #512).
        - Whole captures (0.2.8356, GitHub #512): `capture_whole()` returns
          everything that is recorded now, and nothing that was removed. The
          payload of a unit is made once and handed out again until the unit is
          recorded anew, so checkpoints share it. Payloads are plain values with
          nothing to end, and nobody may change one.
        - `checkpoint_count` numbers the checkpoints from 1, for each profile
          object, so in every process anew, and again after `clear()`.
        - L3 rule (documented for the restore engine): spell crystals replay
          as binds before their spellbook's conduit twin; link edges last.

    Threading:
        One instance RLock serializes all record/clear operations. Twin
        objects themselves are immutable-after-init (SpellCrystal carries its
        own internal lock).

    Lifecycle / Cleanup:
        Owned by exactly one `PersistenceSystem`; checkpoint crystals are
        detached snapshots and never own profiles. Cleanup releases every live
        twin held by this profile, lets go of the captured payloads, which stay
        whole for the checkpoints that share them, clears the state surfaces, and
        deletes the profile lock last.

    Registration:
        MELDER KERNEL - guarded (internal manifest). Owned by
        `PersistenceSystem`; Melder constructs it, never a user, and it is never a bind
        target. access=internal.

    Subsystem Context:
        The per-profile content of THE RECORD: one recorded world's flat, level-mapped
        twin store, owned by `PersistenceSystem`. The ACTIVE profile is the live mirror
        (emissions land here, starting as "default"); named profiles are saved worlds
        (bootstraps / kits). `PersistenceCrystal` seals what it holds at one moment into the
        ledger.

    System Context:
        Crystallizer layer of the boot order (position 2, after
        Aether|AetherUtilitySystem). Replace-on-emit into insertion-ordered maps is what
        makes a recorded world replayable in order; twins carry parent-reference edges in
        flat maps (never nested objects), mirroring the AethericFrame ownership hierarchy
        so the loader can rebuild the world top-down on restore.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. One recorded world: the flat, level-mapped twin store for a single
        profile. Melder kernel machinery: read it to understand the runtime, do not drive it
        directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_profile_name",
        "_lock",
        "_emission_sequence",
        "_checkpoint_count",
        "_captured_units",
        "_aether_crystal",
        "_crystallizer_crystal",
        "_nexus_crystal",
        "_mutation_research_crystal",
        "_nexus_state",
        "_mutation_research_state",
        "_frame_crystals_by_name",
        "_spellbook_crystals_by_id",
        "_conduit_crystals_by_id",
        "_spell_index_crystals_by_index_id",
        "_contract_crystals_by_contract_id",
        "_cluster_crystals_by_cluster_id",
        "_spell_crystals_by_spell_id",
        "_inactive_spell_crystals_by_spell_id",
    ]

    def __init__(self, profile_name: str) -> None:
        """
        Initialize one empty profile store.

        Contract:
            Starts with the emission and checkpoint counters at zero, no captured
            payload, empty level maps, and no singleton state observations.
            Construction creates no twin and performs no disk or remote
            operation.

        Args:
            profile_name:
                The profile's name ("default" is the initial live mirror;
                any other name is a saved or user-created world).

        Returns:
            None.

        Raises:
            ValueError:
                If `profile_name` is empty.
        """
        super().__init__()
        if not profile_name:
            raise ValueError(
                "PersistenceProfile requires a non-empty profile_name."
            )
        self._profile_name: str = profile_name
        self._lock: threading.RLock = threading.RLock()
        self._emission_sequence: int = 0
        self._checkpoint_count: int = 0
        # What the last capture made, by kind and key. The twins are held only to tell whether a unit was recorded anew.
        self._captured_units: Dict[Tuple[str, str], CapturedUnit] = {}
        self._aether_crystal: Optional[AetherCrystal] = None
        self._crystallizer_crystal: Optional[CrystallizerCrystal] = None
        self._nexus_crystal: Optional[NexusCrystal] = None
        self._mutation_research_crystal: Optional[MutationResearchCrystal] = None
        # State switches for the two singletons tracked by state instead of
        # eviction (None = never recorded; see RecordedUnitState contract).
        self._nexus_state: Optional[RecordedUnitState] = None
        self._mutation_research_state: Optional[RecordedUnitState] = None
        self._frame_crystals_by_name: Dict[str, AethericFrameCrystal] = {}
        self._spellbook_crystals_by_id: Dict[str, SpellbookCrystal] = {}
        self._conduit_crystals_by_id: Dict[str, ConduitCrystal] = {}
        self._spell_index_crystals_by_index_id: Dict[str, SpellIndexCrystal] = {}
        self._contract_crystals_by_contract_id: Dict[str, ContractCrystal] = {}
        self._cluster_crystals_by_cluster_id: Dict[str, ClusterCrystal] = {}
        # Custody maps, keyed by SpellCrystal.custody_key: the spell id under
        # process-wide ids, "<spell_id>@<frame>" under per-frame ids (0.2.8214;
        # the map names predate the frame-scoped key).
        self._spell_crystals_by_spell_id: Dict[str, SpellCrystal] = {}
        self._inactive_spell_crystals_by_spell_id: Dict[str, SpellCrystal] = {}

    def cleanup(self) -> None:
        """
        Clean every held twin, then release owned fields (lock last).

        Contract:
            - Idempotent and terminal; cleans every currently held twin.
            - Singleton slots, level maps, state switches, counters and captured
              payloads are then deleted; the lock is deleted last.
            - Sealed `PersistenceCrystal` snapshots are not owned here and
              survive profile cleanup in the system ledger.

        Threading:
            Serialized by the profile lock. No record/clear operation may race
            with teardown.

        Lifecycle / Cleanup:
            Invoked by profile deletion, system cleanup, or profile replacement
            ownership paths; displaced twins have already followed the same
            child-cleanup rule individually.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._cleanup_all_twins()
        del self._profile_name
        del self._emission_sequence
        del self._checkpoint_count
        del self._captured_units
        del self._aether_crystal
        del self._crystallizer_crystal
        del self._nexus_crystal
        del self._mutation_research_crystal
        del self._nexus_state
        del self._mutation_research_state
        del self._frame_crystals_by_name
        del self._spellbook_crystals_by_id
        del self._conduit_crystals_by_id
        del self._spell_index_crystals_by_index_id
        del self._contract_crystals_by_contract_id
        del self._cluster_crystals_by_cluster_id
        del self._spell_crystals_by_spell_id
        del self._inactive_spell_crystals_by_spell_id
        del self._lock

    @property
    def profile_name(self) -> str:
        """
        Return this profile's name.

        Returns:
            str:
                The profile name.
        """
        self.check_cleaned()
        return self._profile_name

    def record(self, twin: Cleanable) -> None:
        """
        Record one emitted twin into this profile (typed dispatch).

        Purpose:
            The single sink entry: dispatch on the twin's concrete type and
            replace-on-emit into the matching level map. This is what
            `Crystallizer.emit(...)` will call for the active profile.

        Contract:
            - Replace-on-emit; the displaced twin (if any) is cleaned.
            - Counts the emission. The replay order is that of the level maps, in
              which a twin that replaces another keeps its place.
            - Unknown twin types are a caller bug: raises TypeError with the
              received type named.

        Args:
            twin:
                One twin instance from the persistence crystal family
                (SpellCrystal is the L3 spell node).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
            TypeError:
                If `twin` is not a member of the twin family.
        """
        self.check_cleaned()
        with self._lock:
            if isinstance(twin, AetherCrystal):
                previous_aether = self._aether_crystal
                if previous_aether is not None and not previous_aether.cleaned:
                    previous_aether.cleanup()
                self._aether_crystal = twin
            elif isinstance(twin, CrystallizerCrystal):
                # The recorder's own policy twin (self-emitted at
                # crystallizer activation); root-singleton semantics.
                previous_crystallizer = self._crystallizer_crystal
                if (
                        previous_crystallizer is not None
                        and not previous_crystallizer.cleaned
                ):
                    previous_crystallizer.cleanup()
                self._crystallizer_crystal = twin
            elif isinstance(twin, NexusCrystal):
                previous_nexus = self._nexus_crystal
                if previous_nexus is not None and not previous_nexus.cleaned:
                    previous_nexus.cleanup()
                self._nexus_crystal = twin
            elif isinstance(twin, MutationResearchCrystal):
                previous_mr = self._mutation_research_crystal
                if previous_mr is not None and not previous_mr.cleaned:
                    previous_mr.cleanup()
                self._mutation_research_crystal = twin
            elif isinstance(twin, AethericFrameCrystal):
                self._replace_mapped(self._frame_crystals_by_name, twin.frame_name, twin)
            elif isinstance(twin, SpellbookCrystal):
                self._replace_mapped(self._spellbook_crystals_by_id, twin.spellbook_id, twin)
            elif isinstance(twin, ConduitCrystal):
                self._replace_mapped(self._conduit_crystals_by_id, twin.conduit_id, twin)
            elif isinstance(twin, SpellIndexCrystal):
                self._replace_mapped(self._spell_index_crystals_by_index_id, twin.index_id, twin)
            elif isinstance(twin, ContractCrystal):
                self._replace_mapped(self._contract_crystals_by_contract_id, twin.contract_id, twin)
            elif isinstance(twin, ClusterCrystal):
                self._replace_mapped(self._cluster_crystals_by_cluster_id, twin.cluster_id, twin)
            elif isinstance(twin, SpellCrystal):
                self._record_spell_crystal_locked(twin, active=True)
            else:
                raise TypeError(
                    "PersistenceProfile.record received an unsupported twin "
                    "type: {0}. Supported: the persistence crystal family "
                    "(SpellCrystal is the L3 spell node).".format(
                        type(twin).__name__
                    )
                )
            self._count_emission()

    def record_spell_crystal(self, crystal: SpellCrystal, active: bool) -> None:
        """
        Record one custody crystal into the active or inactive location.

        Purpose:
            Mirror the spellbook's own active/parked split: active binds
            record into the active location, staged (bind_inactive) binds
            record into the inactive location.

        Contract:
            - Replace-on-emit across BOTH locations: any prior crystal under
              the same custody key is cleaned wherever it lived; one frame's
              copy never displaces another frame's (0.2.8214).

        Args:
            crystal:
                The custody crystal to record.
            active:
                Which location receives it.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._record_spell_crystal_locked(crystal, active=active)
            self._count_emission()

    def record_spell_activity(self, custody_key: str, active: bool) -> None:
        """
        Move one spell's crystal between the active/inactive locations.

        Purpose:
            The record-side mirror of the runtime park/promote flip
            (`_deactivate_owned_spell` / `_reactivate_owned_spell`).

        Contract:
            - Addresses one custody key, so under per-frame ids only the named
              frame's copy moves (0.2.8214).
            - Tolerates missing custody (activity for a spell the record
              never held): the flip is counted, and nothing moves.
            - A spell that moves goes to the end of its new location. A
              checkpoint says of every spell in which of the two it is.

        Args:
            custody_key:
                The flipped crystal's record key (`SpellCrystal.custody_key`).
            active:
                True = promoted to active; False = parked inactive.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if active:
                crystal = self._inactive_spell_crystals_by_spell_id.pop(custody_key, None)
                if crystal is not None:
                    self._spell_crystals_by_spell_id[custody_key] = crystal
            else:
                crystal = self._spell_crystals_by_spell_id.pop(custody_key, None)
                if crystal is not None:
                    self._inactive_spell_crystals_by_spell_id[custody_key] = crystal
            self._count_emission()

    def remove_spell_crystal(self, custody_key: str) -> None:
        """
        Evict one spell's custody from the record entirely.

        Purpose:
            The record-side mirror of true spell removal (the spell-cleanup
            route, `Spellbook.cleanup_spell`; through 0.2.8317 also the public
            `cleanup_and_remove_spell`): custody LEAVES both locations so a
            restore never over-builds a world that shed spells.

        Contract:
            - Addresses one custody key, so under per-frame ids only the named
              frame's copy leaves (0.2.8214).
            - Tolerates missing custody; counts the removal either way.

        Args:
            custody_key:
                The removed crystal's record key (`SpellCrystal.custody_key`).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            for location in (
                    self._spell_crystals_by_spell_id,
                    self._inactive_spell_crystals_by_spell_id,
            ):
                crystal = location.pop(custody_key, None)
                if crystal is not None and not crystal.cleaned:
                    crystal.cleanup()
            self._count_emission()

    def remove_conduit_crystal(self, conduit_id: str) -> None:
        """Retire one conduit record without evicting its shared Book or siblings.

        Contract:
            Missing/already removed records are tolerated, and each call is counted.
            Sealed history stays immutable. Supporting
            ancestry is carried inside the removed twin and needs no separate sweep.
        Args:
            conduit_id: Record-local identity of the retired scope.
        Returns:
            None.
        Raises:
            RuntimeError: The profile is cleaned.
        Threading:
            Removal, displaced-twin cleanup and counting share the profile lock.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._conduit_crystals_by_id.pop(conduit_id, None)
            if twin is not None and not twin.cleaned:
                twin.cleanup()
            self._count_emission()

    def remove_spellbook_subtree(self, spellbook_id: str) -> None:
        """
        Evict one spellbook's ENTIRE record subtree.

        Purpose:
            The record-side mirror of whole-spellbook death in a live world
            (root-conduit teardown reaches Spellbook.cleanup(); the frame
            cascade arrives through the same lane). The book twin, every
            conduit twin parented to it, and every spell custody crystal
            assigned to it leave the record together so restore never
            rebuilds a dead book's world.

        Contract:
            - Sweep is by parent-edge match: ConduitCrystal.spellbook_id and
              SpellCrystal.spellbook_id equal to `spellbook_id`, across BOTH
              custody locations.
            - Tolerates a book that never recorded.
            - Counts as one emission, however much leaves with the book.

        Args:
            spellbook_id:
                The dead spellbook's identity.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._remove_spellbook_subtree_locked(spellbook_id)

    def remove_frame_crystal(self, frame_name: str) -> None:
        """
        Evict one dead frame's twin plus any remaining book subtrees.

        Purpose:
            The record-side mirror of frame death in a live world
            (AethericFrame.cleanup detaches the frame from the live Aether).
            The frame's conduits/spellbooks normally evicted themselves
            during the frame's own teardown cascade; the by-frame book
            sweep here is the tolerant net for anything that slipped a
            gated cascade.

        Contract:
            - Tolerates a frame that never recorded.
            - Remaining books sweep through the same subtree eviction as
              direct book death, which counts each book, and then the frame
              itself counts once.

        Args:
            frame_name:
                The dead frame's canonical name.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._frame_crystals_by_name.pop(frame_name, None)
            if twin is not None and not twin.cleaned:
                twin.cleanup()
            remaining_book_ids = [
                spellbook_id
                for spellbook_id, crystal in (
                    self._spellbook_crystals_by_id.items()
                )
                if crystal.frame_name == frame_name
            ]
            for spellbook_id in remaining_book_ids:
                self._remove_spellbook_subtree_locked(spellbook_id)
            cluster_ids = [
                cluster_id
                for cluster_id, crystal in (
                    self._cluster_crystals_by_cluster_id.items()
                )
                if crystal.frame_name == frame_name
            ]
            for cluster_id in cluster_ids:
                crystal = self._cluster_crystals_by_cluster_id.pop(cluster_id)
                if not crystal.cleaned:
                    crystal.cleanup()
            self._count_emission()

    def record_nexus_state(self, state: RecordedUnitState) -> None:
        """
        Flip the recorded Nexus lifecycle switch (twin retained).

        Purpose:
            Nexus disable/re-enable keeps its installed configuration, so
            its twin stays; this switch is the truth restore reads.

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._nexus_state = state
            self._count_emission()

    def record_mutation_research_state(self, state: RecordedUnitState) -> None:
        """
        Flip the recorded MutationResearch lifecycle switch (twin retained).

        Args:
            state:
                The new recorded state.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._mutation_research_state = state
            self._count_emission()

    def remove_spell_index_crystal(self, index_id: str) -> None:
        """
        Evict one destroyed index's membership twin from the record.

        Contract:
            - Tolerates an index that never recorded; counts either way.

        Args:
            index_id:
                The destroyed index's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._spell_index_crystals_by_index_id.pop(index_id, None)
            if twin is not None and not twin.cleaned:
                twin.cleanup()
            self._count_emission()

    def remove_contract_crystal(self, contract_id: str) -> None:
        """
        Evict one severed contract's relationship twin from the record.

        Contract:
            - Tolerates a contract that never recorded; counts either way.

        Args:
            contract_id:
                The severed contract's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._contract_crystals_by_contract_id.pop(contract_id, None)
            if twin is not None and not twin.cleaned:
                twin.cleanup()
            self._count_emission()

    def remove_cluster_crystal(self, cluster_id: str) -> None:
        """
        Evict one deleted cluster's twin from the record.

        Contract:
            - Tolerates a cluster that never recorded; counts either way.

        Args:
            cluster_id:
                The deleted cluster's record-local ULID key.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._cluster_crystals_by_cluster_id.pop(cluster_id, None)
            if twin is not None and not twin.cleaned:
                twin.cleanup()
            self._count_emission()

    def _remove_spellbook_subtree_locked(self, spellbook_id: str) -> None:
        """
        Internal

        Evict one book subtree under the held lock (see the public verb).

        Contract:
            - Caller holds `self._lock`.
            - Counts the removal itself, so a frame-level sweep counts as much
              as direct book death.

        Args:
            spellbook_id:
                The dead spellbook's identity.

        Returns:
            None.
        """
        book = self._spellbook_crystals_by_id.pop(spellbook_id, None)
        if book is not None and not book.cleaned:
            book.cleanup()
        conduit_ids = [
            conduit_id
            for conduit_id, crystal in self._conduit_crystals_by_id.items()
            if crystal.spellbook_id == spellbook_id
        ]
        for conduit_id in conduit_ids:
            crystal = self._conduit_crystals_by_id.pop(conduit_id)
            if not crystal.cleaned:
                crystal.cleanup()
        index_ids = [
            index_id
            for index_id, crystal in (
                self._spell_index_crystals_by_index_id.items()
            )
            if crystal.spellbook_id == spellbook_id
        ]
        for index_id in index_ids:
            crystal = self._spell_index_crystals_by_index_id.pop(index_id)
            if not crystal.cleaned:
                crystal.cleanup()
        # Defense net: contracts touching the swept conduits leave too
        # (the live path evicts via the _remove_contract seam; this covers
        # gated-off cascades so no relationship outlives its endpoints).
        swept_conduit_ids = set(conduit_ids)
        contract_ids = [
            contract_id
            for contract_id, crystal in (
                self._contract_crystals_by_contract_id.items()
            )
            if crystal.conduit_a_id in swept_conduit_ids
            or crystal.conduit_b_id in swept_conduit_ids
        ]
        for contract_id in contract_ids:
            crystal = self._contract_crystals_by_contract_id.pop(contract_id)
            if not crystal.cleaned:
                crystal.cleanup()
        for location in (
                self._spell_crystals_by_spell_id,
                self._inactive_spell_crystals_by_spell_id,
        ):
            spell_ids = [
                spell_id
                for spell_id, crystal in location.items()
                if crystal.spellbook_id == spellbook_id
            ]
            for spell_id in spell_ids:
                crystal = location.pop(spell_id)
                if not crystal.cleaned:
                    crystal.cleanup()
        self._count_emission()

    def _record_spell_crystal_locked(self, crystal: SpellCrystal, active: bool) -> None:
        """
        Record one crystal under the held lock (shared by record paths).

        Contract:
            - Caller holds `self._lock`, and counts the emission.
            - Displaces + cleans any prior crystal under the same custody key
              from both locations. The new one goes to the end of its location.

        Args:
            crystal:
                The custody crystal to record.
            active:
                Which location receives it.

        Returns:
            None.
        """
        for location in (
                self._spell_crystals_by_spell_id,
                self._inactive_spell_crystals_by_spell_id,
        ):
            previous = location.pop(crystal.custody_key, None)
            if previous is not None and not previous.cleaned:
                previous.cleanup()
        target = (
            self._spell_crystals_by_spell_id
            if active
            else self._inactive_spell_crystals_by_spell_id
        )
        target[crystal.custody_key] = crystal

    def get_spell_crystal(
            self,
            spell_id: str,
            frame_name: Optional[str] = None,
    ) -> SpellCrystal:
        """
        Return the custody crystal recorded for one spell.

        Purpose:
            The runtime-facing custody lookup: loaders and MR fetch a
            spell's crystal fresh on each use (the profile is the single
            owner; replace-on-emit cleans displaced crystals, so holders
            must not retain long-lived references).

        Contract (0.2.8214: custody is keyed per frame under per-frame ids):
            - With `frame_name`, that frame's key ("<spell_id>@<frame_name>")
              answers first.
            - Then the exact key: a bare spell id (a process-wide record,
              where the frame is not part of the key) or a full custody key.
            - Without `frame_name`, a spell id recorded only under
              frame-scoped keys answers with its lowest key, active copies
              before inactive ones; with `frame_name`, another frame's copy
              never answers.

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
                If the profile has been cleaned.
            KeyError:
                If no crystal answers; the message reports the recorded count
                so callers can self-correct.
        """
        self.check_cleaned()
        with self._lock:
            keys = [spell_id]
            if frame_name is not None:
                keys.insert(0, SpellCrystal.compose_custody_key(spell_id, frame_name))
            for key in keys:
                crystal = self._spell_crystals_by_spell_id.get(key)
                if crystal is None:
                    crystal = self._inactive_spell_crystals_by_spell_id.get(key)
                if crystal is not None:
                    return crystal
            if frame_name is None:
                prefix = spell_id + "@"
                for location in (
                        self._spell_crystals_by_spell_id,
                        self._inactive_spell_crystals_by_spell_id,
                ):
                    matches = [key for key in location if key.startswith(prefix)]
                    if matches:
                        return location[min(matches)]
            raise KeyError(
                "No spell crystal recorded for spell_id {0!r}{1} in "
                "profile {2!r} ({3} crystals recorded).".format(
                    spell_id,
                    "" if frame_name is None else " in frame {0!r}".format(frame_name),
                    self._profile_name,
                    len(self._spell_crystals_by_spell_id),
                )
            )

    def describe_spell_crystals(self) -> Dict[str, Dict[str, object]]:
        """
        Return every recorded custody crystal as a detached payload map.

        Purpose:
            The impact-engine read seam (S3): blast-radius questions need
            the WHOLE custody surface at once, not per-spell lookups.
            Payloads only - no twin object escapes (record law).

        Contract:
            - Covers BOTH custody maps; each payload gains the additive
              "custody_state" key ("active" | "inactive").
            - Detached describe() dicts; mutating them never touches the
              record.

        Returns:
            Dict[str, Dict[str, object]]:
                custody key (the spell id, or "<spell_id>@<frame>" under
                per-frame ids) -> crystal describe() payload + custody_state.

        Raises:
            RuntimeError: If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            payloads: Dict[str, Dict[str, object]] = {}
            for spell_id, crystal in (
                    self._spell_crystals_by_spell_id.items()
            ):
                payload = crystal.describe()
                payload["custody_state"] = "active"
                payloads[spell_id] = payload
            for spell_id, crystal in (
                    self._inactive_spell_crystals_by_spell_id.items()
            ):
                payload = crystal.describe()
                payload["custody_state"] = "inactive"
                payloads[spell_id] = payload
            return payloads

    def capture_index_graft(self, index_id: str) -> Dict[str, object]:
        """
        Capture one spell_index's full graft record (S-graft lane).

        Purpose:
            The graft unit is the INDEX (owner ruling): all member spells
            active + parked, their custody payloads, and the selection -
            one versioned, JSON-safe dict the GraftRunner re-integrates
            into a LIVE host book. Storage is the caller's choice (mesh
            handlers, formations, plain files).

        Contract:
            - Detached payloads only (no twin escapes).
            - Members missing custody report under "members_without_
              custody" instead of raising (shortfall honesty; the runner
              refuses those members at graft time).
            - Each member's custody is the copy recorded for the index's own
              Book: under per-frame ids another frame's Book may hold the same
              spell id (0.2.8214). The members map stays keyed by spell id.

        Args:
            index_id:
                The recorded index identity.

        Returns:
            Dict[str, object]:
                {record_version, manifest, "graft_kind": "spell_index",
                 index_id, "index_payload", "members": {spell_id: {"payload",
                 "custody_state"}}, "members_without_custody": [ids]}.

        Raises:
            RuntimeError: If the profile has been cleaned.
            KeyError: If no index twin is recorded under `index_id`.
        """
        from melder.crystallizer.persistence.record_version import (
            RecordVersion,
        )
        from melder.crystallizer.persistence.save_manifest import SaveManifest

        self.check_cleaned()
        with self._lock:
            twin = self._spell_index_crystals_by_index_id.get(index_id)
            if twin is None:
                raise KeyError(
                    "No spell_index crystal recorded under {0!r} "
                    "({1} recorded).".format(
                        index_id,
                        len(self._spell_index_crystals_by_index_id),
                    )
                )
            index_payload = twin.describe()
            members: Dict[str, Dict[str, object]] = {}
            missing: List[str] = []
            for spell_id in list(index_payload.get("member_spell_ids", [])):
                crystal, custody_state = self._find_book_custody_locked(
                    str(spell_id), index_payload.get("spellbook_id")
                )
                if crystal is None:
                    missing.append(str(spell_id))
                    continue
                members[str(spell_id)] = {
                    "payload": crystal.describe(),
                    "custody_state": custody_state,
                }
            return SaveManifest.stamp(RecordVersion.stamp({
                "graft_kind": "spell_index",
                "index_id": str(index_id),
                "index_payload": index_payload,
                "members": members,
                "members_without_custody": missing,
            }))

    def _find_book_custody_locked(
            self,
            spell_id: str,
            spellbook_id: object,
    ) -> Tuple[Optional[SpellCrystal], str]:
        """
        Internal

        Find the custody crystal one Book holds for a spell id, under the held lock.

        Contract:
            - Caller holds `self._lock`.
            - Matches the crystal's spell id and parent edge, active location
              first, so a spell id recorded in several frames (per-frame ids,
              0.2.8214) answers the named Book's copy.
            - Falls back to the exact key (a process-wide record keyed by the
              spell id), whichever Book holds it.

        Args:
            spell_id:
                The member's spell SHA.
            spellbook_id:
                The index's owning Book.

        Returns:
            Tuple[Optional[SpellCrystal], str]:
                The crystal (None when absent) and its location, "active" or
                "inactive".
        """
        for location_name, location in (
                ("active", self._spell_crystals_by_spell_id),
                ("inactive", self._inactive_spell_crystals_by_spell_id),
        ):
            for crystal in location.values():
                if crystal.id == spell_id and crystal.spellbook_id == spellbook_id:
                    return crystal, location_name
        for location_name, location in (
                ("active", self._spell_crystals_by_spell_id),
                ("inactive", self._inactive_spell_crystals_by_spell_id),
        ):
            crystal = location.get(spell_id)
            if crystal is not None:
                return crystal, location_name
        return None, "active"

    def describe_mutation_research_record(self) -> Optional[Dict[str, object]]:
        """
        Return the recorded MutationResearch twin payload, when one exists.

        Purpose:
            The MR hydration read: the root pulls the recorded composition
            (twin `describe()` form) at activation to rebuild its research
            registry from the record. A detached dict is returned - the
            twin object never escapes the profile.

        Returns:
            Optional[Dict[str, object]]:
                The recorded twin's `describe()` payload, or None when the
                profile has never recorded the MR twin.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            twin = self._mutation_research_crystal
            if twin is None or twin.cleaned:
                return None
            return twin.describe()

    def describe(self) -> Dict[str, object]:
        """
        Return a detached structural summary of this profile.

        Returns:
            Dict[str, object]:
                Profile name, per-level counts, singleton presence flags,
                and the current emission sequence.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return {
                "profile_name": self._profile_name,
                "emission_sequence": self._emission_sequence,
                "has_aether_crystal": self._aether_crystal is not None,
                "has_nexus_crystal": self._nexus_crystal is not None,
                "has_mutation_research_crystal":
                    self._mutation_research_crystal is not None,
                "nexus_state": (
                    self._nexus_state.name
                    if self._nexus_state is not None else None
                ),
                "mutation_research_state": (
                    self._mutation_research_state.name
                    if self._mutation_research_state is not None else None
                ),
                "frame_count": len(self._frame_crystals_by_name),
                "spellbook_count": len(self._spellbook_crystals_by_id),
                "conduit_count": len(self._conduit_crystals_by_id),
                "spell_index_count":
                    len(self._spell_index_crystals_by_index_id),
                "contract_count":
                    len(self._contract_crystals_by_contract_id),
                "cluster_count":
                    len(self._cluster_crystals_by_cluster_id),
                "spell_crystal_count": len(self._spell_crystals_by_spell_id),
                "inactive_spell_crystal_count":
                    len(self._inactive_spell_crystals_by_spell_id),
            }

    # NOTE (2026-07-11, S1 load-scope maturity, owner ruling): the
    # compose_frame_subtree / compose_conduit_subtree NotImplementedError
    # placeholders that lived here were DELETED, not implemented - zero
    # callers tree-wide, and capture_formation_slice is the composer that
    # actually shipped (formation records + the LoadAdmission synthetic
    # window replaced the imagined tree-view shape).

    def clear(self) -> None:
        """
        Clean and drop every held twin, resetting the profile to empty.

        Contract:
            - The profile object itself stays live (reusable); only content
              resets. This is the profile-scoped form of `clear_bootstrap`.
            - The counters reset with the content, so the next checkpoint is
              number 1 again. Checkpoints that were sealed before keep their
              payloads.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._cleanup_all_twins()
            self._emission_sequence = 0
            self._checkpoint_count = 0
            self._captured_units = {}
            # State switches are recorded content too: a cleared profile
            # must not report a previous world's singleton lifecycle.
            self._nexus_state = None
            self._mutation_research_state = None


    @property
    def checkpoint_count(self) -> int:
        """
        Return how many checkpoints were sealed from this profile.

        Contract:
            - Counts since this object began, or since the last `clear()`. What has
              left the memory or the folder meanwhile counts, too. So the next
              checkpoint's number never repeats one.

        Returns:
            int:
                0 before the first checkpoint, and after `clear()`.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._checkpoint_count

    def count_checkpoint(self) -> None:
        """
        Count one more checkpoint, once it's sealed.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the profile has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._checkpoint_count += 1

    def capture_whole(self) -> Dict[str, Dict[str, Dict[str, object]]]:
        """
        Capture everything that this profile holds now, as payloads by kind and key.

        Purpose:
            The checkpoint mechanic (0.2.8356, GitHub #512). A checkpoint that
            holds the whole world can be loaded alone, so nothing that happens to
            another one can harm it.

        Contract:
            - Every recorded unit with its complete state, and nothing that was
              removed. A spell's payload says in `custody_location` whether it's
              "active" or "inactive", and a state switch stands under its state's
              name.
            - A payload is made once, as a copy that shares nothing with the twin.
              Until the unit is recorded anew, or a spell changes its location,
              every capture hands out the same object. The maps around the payloads
              are new each time.
            - The caller changes no payload: earlier checkpoints hold it, too.
            - Within a kind, the units come in the order of the record, which is
              the order in which a load builds them.

        Returns:
            Dict[str, Dict[str, Dict[str, object]]]:
                Kind -> key -> payload. A kind without a unit is missing.

        Raises:
            RuntimeError:
                If the profile has been cleaned.

        Threading:
            Holds the profile lock, so an emission waits until the capture is
            done. That takes about 1 ms for 1,000 spells of which few have
            changed.
        """
        self.check_cleaned()
        with self._lock:
            captured: Dict[Tuple[str, str], CapturedUnit] = {}
            world: Dict[str, Dict[str, Dict[str, object]]] = {}
            for kind, key, twin, location in self._recorded_units():
                known = self._captured_units.get((kind, key))
                if known is None or known[0] is not twin or known[1] != location:
                    payload = deepcopy(twin.describe())
                    if location is not None:
                        payload["custody_location"] = location
                    known = (twin, location, payload)
                captured[(kind, key)] = known
                world.setdefault(kind, {})[key] = known[2]
            # The payloads of units that are gone go with the old map.
            self._captured_units = captured
            for kind, state, root in (
                    ("nexus_state", self._nexus_state, self._nexus_crystal),
                    ("mutation_research_state", self._mutation_research_state, self._mutation_research_crystal),
            ):
                if state is not None:
                    # The key carries the state; the twin stays when its unit is switched off or ended.
                    world[kind] = {state.name: {"state": state.name, "twin_present": root is not None}}
            return world

    def _recorded_units(self) -> Iterator[Tuple[str, str, RecordedTwin, Optional[str]]]:
        """
        Step over every unit that is recorded now.

        Contract:
            - Caller holds `self._lock` until the last one, because this reads the
              live maps.
            - The singletons come first, under the key "root", then the level maps
              from the frames to the clusters, each in its own order.

        Yields:
            Tuple[str, str, RecordedTwin, Optional[str]]:
                Kind, key and twin, and for a spell its custody location, "active"
                or "inactive".
        """
        roots: List[Tuple[str, Optional[RecordedTwin]]] = [
            ("aether", self._aether_crystal),
            ("crystallizer", self._crystallizer_crystal),
            ("nexus", self._nexus_crystal),
            ("mutation_research", self._mutation_research_crystal),
        ]
        for kind, root in roots:
            if root is not None:
                yield kind, "root", root, None
        levels: List[Tuple[str, Optional[str], Mapping[str, RecordedTwin]]] = [
            ("frame", None, self._frame_crystals_by_name),
            ("spellbook", None, self._spellbook_crystals_by_id),
            ("conduit", None, self._conduit_crystals_by_id),
            ("spell_index", None, self._spell_index_crystals_by_index_id),
            ("spell_crystal", "active", self._spell_crystals_by_spell_id),
            ("spell_crystal", "inactive", self._inactive_spell_crystals_by_spell_id),
            ("contract", None, self._contract_crystals_by_contract_id),
            ("cluster", None, self._cluster_crystals_by_cluster_id),
        ]
        for kind, location, units in levels:
            for key, twin in units.items():
                yield kind, key, twin, location

    def capture_formation_slice(
            self,
            conduit_id: Optional[str] = None,
            frame_name: Optional[str] = None,
    ) -> Dict[str, Dict[str, Dict[str, object]]]:
        """
        Capture one LIVE formation slice (owner feature: scoped snapshots).

        Purpose:
            Users keep the formations they like: a conduit formation
            (the conduit subtree, its required named/root ancestry, shared Book
            custody/indexes and touching contracts) or a frame
            formation (the frame posture + every book subtree on it +
            its clusters). The slice is CURRENT-STATE payloads only and
            restores through a manufactured single-window chain.

        Contract:
            - Exactly one scope argument must be supplied.
            - Payloads are fully detached describe() forms; custody
              payloads annotate custody_location from the live maps.
            - Contract/link peers OUTSIDE the slice ride along as
              recorded references (restore shortfalls them; the
              persistence analyzer pre-flights them).
            - Named lesser anchors retain their normal root and named ancestors;
              unnamed support travels inside the selected twins. A root anchor
              includes its named descendants. No unrelated sibling subtree is added.

        Args:
            conduit_id:
                Conduit-scope anchor (mutually exclusive with
                frame_name).
            frame_name:
                Frame-scope anchor.

        Returns:
            Dict[str, Dict[str, Dict[str, object]]]:
                {kind: {key: payload}} for the slice.

        Raises:
            RuntimeError: If the profile has been cleaned.
            ValueError: If zero or both scope arguments are supplied.
            KeyError: If the anchor names no recorded twin.
        """
        self.check_cleaned()
        if (conduit_id is None) == (frame_name is None):
            raise ValueError(
                "capture_formation_slice requires exactly one scope: "
                "conduit_id OR frame_name."
            )
        with self._lock:
            payloads: Dict[str, Dict[str, Dict[str, object]]] = {}

            def put(kind: str, key: str, payload: Dict[str, object]) -> None:
                payloads.setdefault(kind, {})[key] = payload

            def capture_book_subtree(spellbook_id: str) -> None:
                book = self._spellbook_crystals_by_id.get(spellbook_id)
                if book is not None and not book.cleaned:
                    put("spellbook", spellbook_id, book.describe())
                for index_id, index in (
                        self._spell_index_crystals_by_index_id.items()
                ):
                    if index.cleaned:
                        continue
                    index_payload = index.describe()
                    if index_payload.get("spellbook_id") == spellbook_id:
                        put("spell_index", index_id, index_payload)
                for location_name, store in (
                        ("active", self._spell_crystals_by_spell_id),
                        ("inactive", self._inactive_spell_crystals_by_spell_id),
                ):
                    for spell_id, custody in store.items():
                        if custody.cleaned:
                            continue
                        custody_payload = custody.describe()
                        if custody_payload.get("spellbook_id") != spellbook_id:
                            continue
                        custody_payload["custody_location"] = location_name
                        put("spell_crystal", spell_id, custody_payload)

            def capture_contracts_touching(conduit_ids: List[str]) -> None:
                for contract_id, contract in (
                        self._contract_crystals_by_contract_id.items()
                ):
                    if contract.cleaned:
                        continue
                    contract_payload = contract.describe()
                    if (
                            contract_payload.get("conduit_a_id") in conduit_ids
                            or contract_payload.get("conduit_b_id")
                            in conduit_ids
                    ):
                        put("contract", contract_id, contract_payload)

            if conduit_id is not None:
                conduit = self._conduit_crystals_by_id.get(conduit_id)
                if conduit is None or conduit.cleaned:
                    raise KeyError(
                        "No recorded conduit twin for id {0!r}; the "
                        "formation anchor must be a recorded conduit "
                        "(check describe_profile()).".format(conduit_id)
                    )
                conduit_payload = conduit.describe()
                selected_ids = self._formation_conduit_ids(conduit_id, conduit_payload)
                for selected_id in selected_ids:
                    put("conduit", selected_id, self._conduit_crystals_by_id[selected_id].describe())
                capture_book_subtree(
                    str(conduit_payload.get("spellbook_id"))
                )
                capture_contracts_touching(selected_ids)
                return payloads

            frame = self._frame_crystals_by_name.get(str(frame_name))
            if frame is None or frame.cleaned:
                raise KeyError(
                    "No recorded frame twin named {0!r}; frame-scoped "
                    "formations need the frame posture in the record "
                    "(dynamic frames emit at their configuration "
                    "freeze).".format(frame_name)
                )
            put("frame", str(frame_name), frame.describe())
            frame_conduit_ids: List[str] = []
            for spellbook_id, book in (
                    self._spellbook_crystals_by_id.items()
            ):
                if book.cleaned:
                    continue
                if book.describe().get("frame_name") != frame_name:
                    continue
                capture_book_subtree(spellbook_id)
                for cid, conduit in self._conduit_crystals_by_id.items():
                    if conduit.cleaned:
                        continue
                    conduit_payload = conduit.describe()
                    if conduit_payload.get("spellbook_id") == spellbook_id:
                        put("conduit", cid, conduit_payload)
                        frame_conduit_ids.append(cid)
            for cluster_id, cluster in (
                    self._cluster_crystals_by_cluster_id.items()
            ):
                if cluster.cleaned:
                    continue
                cluster_payload = cluster.describe()
                if cluster_payload.get("frame_name") == frame_name:
                    put("cluster", cluster_id, cluster_payload)
            capture_contracts_touching(frame_conduit_ids)
            return payloads

    def _formation_conduit_ids(self, anchor_id: str, anchor: Dict[str, object]) -> List[str]:
        """Select a conduit subtree plus the explicit ancestors required to replay it.

        Contract:
            Called with the profile lock held. Reads only recorded values: the
            record never imports a loader/analyzer or inspects the live world.
            Anonymous support remains inside named twins, so no unrelated unnamed
            row or cleanup obligation is introduced. Named ancestors must be present.
        Args:
            anchor_id: Recorded root or named lesser selected by the caller.
            anchor: Its detached value payload.
        Returns:
            List[str]: Explicit selected ids in stable record order.
        Raises:
            ValueError: A selected named scope depends on an unrecorded named/root ancestor.
        """
        selected = {anchor_id}
        book_id = anchor.get("spellbook_id")
        anchor_configuration = dict(anchor.get("configuration_payload", {}))
        root_anchor = anchor_configuration.get("conduit_state", "normal") == "normal"
        for conduit_id, twin in self._conduit_crystals_by_id.items():
            if twin.cleaned or twin.spellbook_id != book_id:
                continue
            configuration = twin.configuration_payload
            lineage = list(configuration.get("lineage_ancestors", []))
            if (
                    conduit_id == anchor_id
                    or (root_anchor and configuration.get("root_conduit_id") == anchor_id)
                    or any(ancestor.get("conduit_id") == anchor_id for ancestor in lineage)
            ):
                selected.add(conduit_id)
                for ancestor in lineage:
                    ancestor_id = str(ancestor["conduit_id"])
                    if ancestor.get("conduit_name") is not None or ancestor.get("parent_conduit_id") is None:
                        if ancestor_id not in self._conduit_crystals_by_id:
                            raise ValueError(f"Formation requires unrecorded named/root ancestor {ancestor_id!r}.")
                        selected.add(ancestor_id)
        return [conduit_id for conduit_id in self._conduit_crystals_by_id if conduit_id in selected]

    def _replace_mapped(
            self,
            target_map: Dict[str, Cleanable],
            key: str,
            twin: Cleanable,
    ) -> None:
        """
        Replace one keyed twin in a level map under the held lock.

        Contract:
            - Caller holds `self._lock`, and counts the emission.
            - The displaced twin (if any) is cleaned before replacement. The new
              one takes its place in the map's order.

        Args:
            target_map:
                The level map to write into.
            key:
                Identity key within the level.
            twin:
                Replacement twin.

        Returns:
            None.
        """
        previous = target_map.get(key)
        if previous is not None and not previous.cleaned:
            previous.cleanup()
        target_map[key] = twin

    def _count_emission(self) -> None:
        """
        Count one emission or removal.

        Contract:
            - Caller holds `self._lock`.

        Returns:
            None.
        """
        self._emission_sequence += 1

    def _cleanup_all_twins(self) -> None:
        """
        Clean every held twin and reset all level containers.

        Contract:
            - Caller holds `self._lock` (or is inside cleanup()).

        Returns:
            None.
        """
        if self._aether_crystal is not None and not self._aether_crystal.cleaned:
            self._aether_crystal.cleanup()
        self._aether_crystal = None
        if (
                self._crystallizer_crystal is not None
                and not self._crystallizer_crystal.cleaned
        ):
            self._crystallizer_crystal.cleanup()
        self._crystallizer_crystal = None
        if self._nexus_crystal is not None and not self._nexus_crystal.cleaned:
            self._nexus_crystal.cleanup()
        self._nexus_crystal = None
        if (
                self._mutation_research_crystal is not None
                and not self._mutation_research_crystal.cleaned
        ):
            self._mutation_research_crystal.cleanup()
        self._mutation_research_crystal = None
        for level_map in (
                self._frame_crystals_by_name,
                self._spellbook_crystals_by_id,
                self._conduit_crystals_by_id,
                self._spell_index_crystals_by_index_id,
                self._contract_crystals_by_contract_id,
                self._cluster_crystals_by_cluster_id,
                self._spell_crystals_by_spell_id,
                self._inactive_spell_crystals_by_spell_id,
        ):
            for twin in level_map.values():
                if not twin.cleaned:
                    twin.cleanup()
            level_map.clear()
