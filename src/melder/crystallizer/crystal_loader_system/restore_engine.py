

import functools
import importlib
import sys
import threading
from pathlib import Path
from typing import Any, Callable, ClassVar, Dict, List, Optional, Set, Tuple, Union, TYPE_CHECKING, cast

from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.permissions.lending_rule import LendingRule
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.crystallizer.crystal_analysis.conduit_hierarchy import ConduitHierarchy
from melder.crystallizer.crystals.spell_crystal import SpellCrystal

from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.custom_exceptions.phase_execution_error import (
    PhaseExecutionError,
)
from melder.utilities.custom_exceptions.phase_timeout_error import (
    PhaseTimeoutError,
)

if TYPE_CHECKING:
    from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
    from melder.aether.aetheric_frame.aetheric_frame_configuration import AethericFrameConfiguration
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.crystallizer.synthetic_module import SyntheticModule
    from melder.mutation_research.mutation_configuration import MutationResearchConfiguration
    from melder.mutation_research.mutation_research import MutationResearch
    from melder.nexus.configuration.nexus_configuration import NexusConfiguration
    from melder.nexus.nexus import Nexus
    from melder.utilities.synchronization.phase_scheduler import (
        PhaseScheduler,
    )


class RestoreReport(Cleanable):
    """
    Detached outcome record for one restore run.

    Purpose:
        Carry everything the caller needs to judge a restore honestly: what
        was built (counts by kind), what could NOT be rebuilt and why
        (shortfall entries), and how recorded identities map onto the fresh
        identities the rebuilt world minted (the old->new translation map).

    Guidance:
        Judge a restore from `status`, `failed_stage`, `preflight`, and
        `shortfalls` together. Built counts report successful actions, not proof
        that every recorded capability was reconstructable. Recorded runtime ids
        are diagnostic only; use `identity_map` to locate freshly minted live
        identities after a successful load.

    Contract:
        - Value-only state: strings, ints, plain dicts/lists. No live twin or
          runtime references, no locks, no callables.
        - Shortfalls are the honesty surface: anything the engine skipped is
          entered here; nothing is silently under-built.
        - Recorded ULIDs appear ONLY inside the translation map; they never
          escape into the rebuilt world (never-rehydrate-ULIDs policy).
        - Binding changes (record 4.3.0): a spell whose binding the receiving
          Book rebuilt differently from the record - another disposal order,
          say - is listed by custody key with its recorded and live binding
          hashes. It is information, never a shortfall: the receiving Book's
          policy is the restore's rule, and the spell_id (its code) is kept.

    Threading:
        One internal RLock serializes every mutator and reader (S4,
        parallel_restore_ulid_identity): the parallel driver's units report
        built counts, shortfalls, and identity mappings from scheduler
        worker threads concurrently. The former single-writer "no lock by
        contract" law is retired with the parallel driver; `describe()`
        returns fully detached copies as before.

    Lifecycle / Cleanup:
        Owned by the engine while the run is live; ownership passes to the
        caller with the return. Cleanup deletes reporting fields only and never
        tears down the rebuilt runtime.

    Registration:
        MELDER KERNEL - guarded (internal manifest). A detached outcome record the
        `RestoreEngine` fills and hands back; not user-constructed or bound. access=internal.

    Subsystem Context:
        The outcome surface of THE UNFOLD: it carries built-counts-by-kind, the shortfall
        entries (everything the engine could not rebuild and why), and the old->new identity
        translation map. The engine owns it while a run is live; ownership passes to the caller
        with the return.

    System Context:
        Crystallizer layer (position 2). Two restore laws are visible in its shape: shortfalls
        are the HONESTY surface (nothing is silently under-built), and recorded ULIDs appear
        ONLY inside the translation map - they never escape into the rebuilt world
        (never-rehydrate-ULIDs). Its mutators/readers are RLock-serialized because the parallel
        restore driver reports built counts and mappings from scheduler worker threads.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Detached outcome record for one restore run. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_profile_name",
        "_checkpoint_ids",
        "_built_counts",
        "_shortfalls",
        "_identity_map",
        "_binding_changes",
        "_status",
        "_failed_stage",
        "_preflight",
        "_plan_summary",
        "_host_findings",
    ]

    def __init__(self, profile_name: str, checkpoint_ids: List[str]) -> None:
        """
        Initialize an empty report for one restore run.

        Args:
            profile_name:
                Profile the restored chain was sealed from.
            checkpoint_ids:
                The folded chain's checkpoint ULIDs, oldest first.

        Returns:
            None.

        Raises:
            ValueError:
                If `profile_name` is empty or `checkpoint_ids` is empty.
        """
        super().__init__()
        if not profile_name:
            raise ValueError("RestoreReport requires a non-empty profile_name.")
        if not checkpoint_ids:
            raise ValueError(
                "RestoreReport requires at least one checkpoint id."
            )
        # S4: mutators run from scheduler worker threads under the
        # parallel driver; one RLock serializes all report state.
        self._lock: threading.RLock = threading.RLock()
        self._profile_name: str = profile_name
        self._checkpoint_ids: List[str] = list(checkpoint_ids)
        self._built_counts: Dict[str, int] = {}
        self._shortfalls: List[Dict[str, str]] = []
        self._identity_map: Dict[str, str] = {}
        # custody key -> {"recorded": hash, "live": hash} for each binding rebuilt differently (record 4.3.0).
        self._binding_changes: Dict[str, Dict[str, str]] = {}
        self._status: str = "pending"
        self._failed_stage: Optional[str] = None
        # Load-time strategy analysis (owner ruling: strategies run AS
        # we load); attached by the engine after the fold, before replay.
        self._preflight: Dict[str, object] = {}
        # S4 diagnostics: the parallel driver's level plan summary
        # (level count + nodes per level); empty for sequential runs.
        self._plan_summary: Dict[str, object] = {}
        # What the check against the live world found and what was no reason to refuse (GitHub #499).
        self._host_findings: List[Dict[str, str]] = []

    def cleanup(self) -> None:
        """
        Delete owned report fields and mark the report cleaned.

        Contract:
            - Idempotent and terminal; no tombstone fields are retained.
            - Releases value-only reporting state and never tears down or
              cleans a runtime unit described by the report.

        Threading:
            Must not race with engine writes or caller reads.

        Lifecycle / Cleanup:
            After a successful restore, the caller owns this report and decides
            when its detached result is no longer needed.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            del self._profile_name
            del self._checkpoint_ids
            del self._built_counts
            del self._shortfalls
            del self._identity_map
            del self._binding_changes
            del self._status
            del self._failed_stage
            del self._preflight
            del self._plan_summary
            del self._host_findings
        # Lock deleted last (cleanup discipline).
        del self._lock

    def set_preflight(self, preflight_report: Dict[str, object]) -> None:
        """
        Attach the load-time strategy analysis to this report.

        Purpose:
            Owner ruling: analysis strategies run AS the world loads.
            The engine folds the chain, runs the PersistenceAnalyzer
            over the folded bundle, and files the result here so every
            restore report carries its own pre-flight.

        Args:
            preflight_report:
                The analyzer's detached {"findings", "counts",
                "verdict"} report.

        Returns:
            None.

        Raises:
            RuntimeError: If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._preflight = dict(preflight_report)

    def set_plan_summary(self, plan_summary: Dict[str, object]) -> None:
        """
        Attach the parallel driver's level-plan summary (S4 diagnostics).

        Args:
            plan_summary:
                Detached {"level_count", "nodes_per_level"} counts built by
                the plan compiler; never payload bodies.

        Returns:
            None.

        Raises:
            RuntimeError: If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._plan_summary = dict(plan_summary)

    def set_host_findings(self, findings: List[Dict[str, str]]) -> None:
        """
        Keep what the check against the live world found, when the load goes on (GitHub #499).

        Args:
            findings:
                The rows of `LoadCollisions.find`: frames that the load creates, and taken names that it was allowed to
                skip. The report keeps copies.

        Returns:
            None.

        Raises:
            RuntimeError: If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._host_findings = [dict(row) for row in findings]

    def host_findings(self) -> List[Dict[str, str]]:
        """
        Return what the check against the live world found.

        Contract:
            `describe()` leaves these rows out. `LoadAdmission` puts them into the admission view, as
            `admission.host.findings`, where callers have always found them.

        Returns:
            List[Dict[str, str]]: Copies of the rows.

        Raises:
            RuntimeError: If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return [dict(row) for row in self._host_findings]

    def record_built(self, kind: str) -> None:
        """
        Increment the built counter for one unit kind.

        Args:
            kind:
                Unit kind label ("spellbook", "conduit", "spell_active",
                "spell_staged", "link", "contract_detail", "cluster", ...).

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._built_counts[kind] = self._built_counts.get(kind, 0) + 1

    def add_shortfall(self, kind: str, key: str, reason: str) -> None:
        """
        Append one honesty entry for a unit the engine did not rebuild.

        Args:
            kind:
                Recorded kind of the affected unit.
            key:
                Recorded identity key of the affected unit.
            reason:
                Teach-grade reason label plus context.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._shortfalls.append(
                {"kind": kind, "key": key, "reason": reason}
            )

    def map_identity(self, recorded_id: str, live_id: str) -> None:
        """
        Record one recorded identity -> actual live identity translation.

        Structural ULIDs are always translated. A spell_id entry is added
        when a replayed bind returns another spell_id than the recorded one -
        the target's code moved since the record (a class edited on disk,
        another Python version); unchanged spell_ids need no entry. A binding
        the receiving Book's policy rebuilt differently keeps its spell_id and
        is reported by `record_binding_change` instead.

        Args:
            recorded_id:
                Record-local identity from the checkpoint payloads.
            live_id:
                Identity the rebuilt world minted for the same unit.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._identity_map[recorded_id] = live_id

    def record_binding_change(
            self,
            custody_key: str,
            recorded_binding_hash: str,
            live_binding_hash: str,
    ) -> None:
        """
        Record one binding a replayed bind rebuilt differently from its record (record 4.3.0).

        Contract:
            - Keyed by custody key; a later call for the same key replaces the entry.
            - Information only: no shortfall is filed and nothing raises.

        Args:
            custody_key:
                The folded custody key of the replayed spell.
            recorded_binding_hash:
                The binding hash the record carries.
            live_binding_hash:
                The binding hash of the spell the replayed bind registered.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._binding_changes[custody_key] = {
                "recorded": recorded_binding_hash,
                "live": live_binding_hash,
            }

    def translate(self, recorded_id: str) -> Optional[str]:
        """
        Resolve one recorded identity to its fresh live identity.

        Args:
            recorded_id:
                Record-local identity to translate.

        Returns:
            Optional[str]:
                The live identity, or None when the unit was not rebuilt.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return self._identity_map.get(recorded_id)

    def mark_complete(self) -> None:
        """
        Mark the run successful.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._status = "complete"

    def mark_failed(self, stage: str) -> None:
        """
        Mark the run failed at one named replay stage.

        Args:
            stage:
                The stage label that raised.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._status = "failed"
            self._failed_stage = stage

    def describe(self) -> Dict[str, object]:
        """
        Return the report payload as value-shaped containers.

        Contract:
            Recreates checkpoint ids, built counts, shortfall rows, identity
            mappings and binding changes (record 4.3.0; empty when every binding
            replayed as recorded). The preflight dictionary is copied at its outer boundary;
            consumers should treat nested finding rows as immutable report data.

        Returns:
            Dict[str, object]:
                Status, profile, chain ids, built counts, shortfall entries,
                the identity translation map and the binding changes - fully
                detached copies.

        Raises:
            RuntimeError:
                If the report has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            return {
                "status": self._status,
                "failed_stage": self._failed_stage,
                "profile_name": self._profile_name,
                "checkpoint_ids": list(self._checkpoint_ids),
                "built_counts": dict(self._built_counts),
                "shortfalls": [dict(entry) for entry in self._shortfalls],
                "identity_map": dict(self._identity_map),
                "binding_changes": {
                    key: dict(entry) for key, entry in self._binding_changes.items()
                },
                "preflight": dict(self._preflight),
                "plan": dict(self._plan_summary),
            }


class RestoreEngine(Cleanable):
    """
    Single-use driver that unfolds one folded checkpoint chain into the live
    runtime through the PUBLIC verbs (boot lane).

    Purpose:
        The B3 restore engine: fold the profile's checkpoint chain (later
        payloads win per (kind, key); tombstones delete), then replay the
        folded world in canon order - spellbook configs -> conjure -> binds
        by bind_order -> staged members onto their index anchors -> notch to
        recorded selections -> links -> clusters -> contracts -> the one-way
        link policies (a conduit saved with one is conjured as `default` until
        then) - minting fresh identities and REPORTING every shortfall.

    Contract:
        - Consumes DETACHED chain data only (replay_data dicts); never touches
          PersistenceSystem internals or holds its lock (replay re-enters the
          emit path, which must be free to record the rebuilt world).
        - A checkpoint holds the whole world, so its chain has one window and no
          tombstones (0.2.8356, GitHub #512). Longer chains, with tombstones,
          come only from the parts that an older version has saved.
        - Never over something that is there (GitHub #499): once the record is
          folded, `LoadCollisions` compares what this run brings with what is
          alive. When anything is taken, the run is refused before it builds
          anything, and the error names each thing and how to clear it.
        - All-or-nothing: a stage failure takes back everything this run
          built (reverse build order), then raises RuntimeError chaining the
          stage error. That includes the frames that it has created. Nexus and
          MutationResearch belong to the program: they are switched off again
          with what they held before, and never ended (GitHub #517).
        - Re-emission is intended: the rebuilt world re-records itself into
          the ACTIVE profile under fresh identities.
        - Single-use: `restore()` raises on a second call.

    Threading:
        One engine, one thread, one call by contract (boot lane). No internal
        lock; the runtime verbs it drives take their own locks.

    Lifecycle:
        Constructed per restore call. `cleanup()` deletes owned fold state;
        the returned report's ownership passes to the caller; idempotent.

    Registration:
        MELDER KERNEL - guarded (internal manifest). Constructed per restore call
        by the loader; it drives only PUBLIC runtime verbs and is never user-held or bound.
        access=internal.

    Subsystem Context:
        The replay driver of THE UNFOLD: it folds a profile's checkpoint chain (later payloads
        win per (kind, key); tombstones delete) and replays the folded world through ordinary
        PUBLIC verbs in canon order - configs -> conjure -> binds by bind_order -> staged
        members -> notch to recorded selections -> links -> clusters -> contracts LAST. It
        consumes only detached chain data and never holds the record's lock (replay re-enters
        the emit path).

    System Context:
        Crystallizer layer (position 2), the boot lane. It never builds over a live world: what is
        taken there is found before the first stage, and refuses the run. All-or-nothing: any
        stage failure takes back everything this run built (reverse order) and re-raises with the
        stage cause chained. Fresh identities are always minted (never-rehydrate-ULIDs), and
        re-emission is intended - the rebuilt world re-records itself into the active profile as
        it comes up.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Single-use driver that unfolds one folded checkpoint chain into the
        live runtime through the PUBLIC verbs (boot lane). Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_chain",
        "_report",
        "_consumed",
        "_refuse_on_blockers",
        "_skip_existing",
        "_aether_payload",
        "_crystallizer_payload",
        "_nexus_payload",
        "_nexus_state_name",
        "_mutation_research_payload",
        "_mutation_research_state_name",
        "_frames",
        "_postured_frames",
        "_books",
        "_conduits",
        "_conduit_replay_order",
        "_indexes",
        "_contracts",
        "_clusters",
        "_custody_active",
        "_custody_inactive",
        "_spell_translation",
        "_live_spell_ids",
        "_left_out_versions",
        "_unhydratable_custody",
        "_live_books",
        "_live_conduits",
        "_held_policies",
        "_held_blocks",
        "_build_lock",
        "_built_stack",
        "_scheduler",
    ]

    # Policies a load holds back until every link, cluster and loan is back: each forbids one direction of a link
    # that the world may have made under an earlier policy (GitHub #575). block_all, which keeps no link today,
    # would join here if it ever did.
    _HELD_POLICIES: ClassVar[Tuple[str, ...]] = (Policies.inbound_only.value, Policies.outbound_only.value)

    def __init__(
            self,
            profile_name: str,
            checkpoint_ids: List[str],
            chain: List[Dict[str, object]],
            refuse_on_blockers: bool = False,
            skip_existing: bool = False,
            scheduler: Optional[PhaseScheduler] = None,
    ) -> None:
        """
        Initialize one engine over a detached, ordered checkpoint chain.

        Args:
            profile_name:
                Profile the chain was sealed from (report metadata).
            checkpoint_ids:
                Chain checkpoint ULIDs, oldest first (report metadata).
            chain:
                The chain's `replay_data()` payloads in the same order:
                each {"journal": [[sequence, kind, key], ...],
                      "payloads": {kind: {key: payload}}}.
            refuse_on_blockers:
                Admission gate (S4 verdict law): when True, a "blockers"
                preflight verdict over the FOLDED bundle refuses the load
                BEFORE any replay (nothing is built, so no teardown is
                needed). LoadAdmission always passes True; the default
                False preserves the legacy direct-engine behavior for
                existing unit suites.
            skip_existing:
                S1 skip lanes: when True, live-host name collisions skip
                instead of refusing the run - a taken conduit
                name conjures UNNAMED with shortfall
                "conduit_name_taken_built_unnamed", and an existing
                cluster is REUSED (members join it) with shortfall
                "cluster_existed_members_joined". It is for names only:
                anything else that is taken refuses the run with it, too.
                With False, a taken name refuses the run before the replay;
                one that another thread takes during the replay then
                surfaces as a stage failure.
            scheduler:
                Optional BORROWED PhaseScheduler (S4,
                parallel_restore_ulid_identity). None selects the
                sequential driver - today's canon stage chain, untouched.
                Present selects the graph-planned parallel driver: the
                folded world compiles to dependency levels and per-entity
                units fan out on this pool (the loader owns the scheduler
                and its cohort enrollment; the engine never cleans it).

        Returns:
            None.

        Raises:
            ValueError:
                If `chain` is empty or misaligned with `checkpoint_ids`.
        """
        super().__init__()
        if not chain:
            raise ValueError("RestoreEngine requires a non-empty chain.")
        if len(chain) != len(checkpoint_ids):
            raise ValueError(
                "chain and checkpoint_ids must align: got {0} windows for "
                "{1} ids.".format(len(chain), len(checkpoint_ids))
            )
        self._chain: List[Dict[str, object]] = chain
        self._report: RestoreReport = RestoreReport(
            profile_name, checkpoint_ids
        )
        self._consumed: bool = False
        self._refuse_on_blockers: bool = refuse_on_blockers
        self._skip_existing: bool = bool(skip_existing)
        # Folded stores: recorded truth after later-wins + tombstones.
        self._aether_payload: Optional[Dict[str, object]] = None
        self._crystallizer_payload: Optional[Dict[str, object]] = None
        self._nexus_payload: Optional[Dict[str, object]] = None
        # Latest folded nexus lifecycle state name (later-wins); None when
        # the window carries no state flip.
        self._nexus_state_name: Optional[str] = None
        # MR folds for ordered honest reporting (owner scope: too new to
        # restore); the stage reports, never silently.
        self._mutation_research_payload: Optional[Dict[str, object]] = None
        self._mutation_research_state_name: Optional[str] = None
        self._frames: Dict[str, Dict[str, object]] = {}
        # Frames whose live posture the frames stage (or the missing-twin
        # fallback) already applied; books refuse to build on an
        # unpostured frame (fresh boots default to automatic).
        self._postured_frames: Set[str] = set()
        self._books: Dict[str, Dict[str, object]] = {}
        self._conduits: Dict[str, Dict[str, object]] = {}
        self._conduit_replay_order: Dict[str, List[str]] = {}
        self._indexes: Dict[str, Dict[str, object]] = {}
        self._contracts: Dict[str, Dict[str, object]] = {}
        self._clusters: Dict[str, Dict[str, object]] = {}
        self._custody_active: Dict[str, Dict[str, object]] = {}
        self._custody_inactive: Dict[str, Dict[str, object]] = {}
        # Recorded-to-live spell ids per Book: (recorded spellbook id,
        # recorded spell id) -> live id, written by the binds (0.2.8214). One
        # spell id rebuilt in two Books (per-frame ids) may bind to two new
        # ids, so selections, parked members and contract grants translate
        # through their own Book. Writes are per-key disjoint across the
        # parallel driver's Book units (same law as the live-handle maps).
        self._spell_translation: Dict[Tuple[str, str], str] = {}
        # The same translations by recorded id alone, for the reasons inside a loan, which name spells of any
        # Book (GitHub #548). Two Books that rebuild one recorded id write the same value.
        self._live_spell_ids: Dict[str, str] = {}
        # The versions that no file can give back (#621): (recorded book id, recorded spell id) -> the recorded id of
        # the version built instead, or None when another Book holds that one. Written by `_settle_file_versions`
        # before the first Book, and only read after it.
        self._left_out_versions: Dict[Tuple[str, str], Optional[str]] = {}
        # Custody keys whose target that step couldn't import; it has reported why, so their binds don't again.
        self._unhydratable_custody: Set[str] = set()
        # Live handles built during replay (for wiring + rollback).
        # Parallel-driver law (S4): writes are per-key disjoint across
        # units and cross-level reads happen only behind a passed level
        # barrier; under 3.14t the builtin dict's internal lock makes the
        # single-key operations atomic, so no extra lock guards these.
        self._live_books: Dict[str, Any] = {}
        self._live_conduits: Dict[str, Any] = {}
        # Conduits conjured with `default` and the policy each takes once the links are back. Book units append
        # (a list's append is atomic); it is read after the last level.
        self._held_policies: List[Tuple[Conduit, str]] = []
        # Blocks a load applies once every loan is back, as (book, a named version, whether on its index) (#569).
        self._held_blocks: List[Tuple[Spellbook, Spell, bool]] = []
        # Build bookkeeping: append order IS teardown order, so the stack
        # is lock-serialized under the parallel driver. Each entry holds what
        # takes one built thing back. The lock is reentrant, because the
        # fallback posture creates its frame, and notes it here, while it
        # already holds the lock.
        self._build_lock: threading.RLock = threading.RLock()
        self._built_stack: List[Tuple[str, Callable[[], None]]] = []
        # Borrowed execution pool (None = sequential driver).
        self._scheduler: Optional[PhaseScheduler] = scheduler

    def cleanup(self) -> None:
        """
        Delete owned fold/replay state and mark the engine cleaned.

        Contract:
            - Idempotent and terminal; deletes detached fold state and borrowed
              live handles without tearing down a successfully rebuilt world.
            - A never-started engine cleans its owned report. Once `restore()`
              marks the engine consumed, report ownership is treated as
              transferred and cleanup only releases the engine's reference.
            - Runtime rollback belongs to the restore failure path, not generic
              engine cleanup.

        Threading:
            Runs on the engine's single owning thread after restore activity has
            stopped.

        Lifecycle / Cleanup:
            `CrystalLoaderSystem` cleans every engine in `finally`, regardless
            of success, admission refusal, or replay failure.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        if not self._consumed and not self._report.cleaned:
            self._report.cleanup()
        del self._chain
        del self._report
        del self._consumed
        del self._refuse_on_blockers
        del self._skip_existing
        del self._aether_payload
        del self._crystallizer_payload
        del self._nexus_payload
        del self._nexus_state_name
        del self._mutation_research_payload
        del self._mutation_research_state_name
        del self._frames
        del self._postured_frames
        del self._books
        del self._conduits
        del self._conduit_replay_order
        del self._indexes
        del self._contracts
        del self._clusters
        del self._custody_active
        del self._custody_inactive
        del self._spell_translation
        del self._live_spell_ids
        del self._left_out_versions
        del self._unhydratable_custody
        del self._live_books
        del self._live_conduits
        del self._held_policies
        del self._held_blocks
        del self._built_stack
        # Borrowed collaborator: dereferenced, never cleaned here.
        del self._scheduler
        # Lock deleted last of the engine-owned surfaces.
        del self._build_lock

    def _record_built_unit(self, kind: str, unit: Union[Cleanable, SyntheticModule]) -> None:
        """
        Record one built unit for all-or-nothing teardown (lock-ordered).

        Contract:
            When the run fails, the unit is cleaned up, unless something else
            has done that by then. See `_record_way_back` for the order.

        Args:
            kind:
                Unit kind label carried on the teardown stack.
            unit:
                The live built unit. A SyntheticModule isn't a Cleanable, but
                has the same `cleaned` and `cleanup()`.

        Returns:
            None.
        """
        self._record_way_back(kind, functools.partial(self._end_unit, unit))

    def _record_way_back(self, kind: str, take_back: Callable[[], None]) -> None:
        """
        Internal

        Record how one thing that this run has done is taken back, should the run fail (lock-ordered).

        Contract:
            Append order IS the global teardown order (newest first on
            unwind), so the append is serialized under `_build_lock` -
            the parallel driver's units record from worker threads.

        Args:
            kind:
                Unit kind label carried on the teardown stack.
            take_back:
                What takes it back. It is called at most once.

        Returns:
            None.
        """
        with self._build_lock:
            self._built_stack.append((kind, take_back))

    @staticmethod
    def _end_unit(unit: Union[Cleanable, SyntheticModule]) -> None:
        """
        Internal

        Clean up one unit that this run has built, unless that has happened already.

        Args:
            unit:
                The built unit. A Spellbook, for example, has ended with its conduit by then.

        Returns:
            None.
        """
        if not unit.cleaned:
            unit.cleanup()

    def restore(self) -> RestoreReport:
        """
        Fold the chain and replay it into the live runtime.

        Contract:
            - Single-use; a second call raises RuntimeError.
            - The record is checked first, then the live world: when something
              that this run brings is there already, nothing is built.
            - All-or-nothing: on stage failure every built unit is torn down
              in reverse order, then RuntimeError raises chaining the cause.

        Returns:
            RestoreReport:
                The detached outcome record (ownership passes to the caller).

        Raises:
            RuntimeError:
                If the engine was cleaned or already consumed, the record can't
                be rebuilt, something that it brings is there already, or a
                replay stage failed (after teardown; original error chained).
        """
        self.check_cleaned()
        if self._consumed:
            raise RuntimeError(
                "RestoreEngine is single-use; construct a fresh engine for "
                "another restore."
            )
        self._consumed = True
        self._fold_chain()
        # Owner ruling: analysis strategies run AS we load - the folded
        # bundle pre-flights before any replay, and the findings ride
        # the restore report ("preflight"). S4 verdict law: when the
        # admission knob is set (every mediated load), a "blockers"
        # verdict REFUSES the load here - the only seam owning
        # authoritative folded truth - before anything is built.
        preflight_report = self._run_preflight()
        self._report.set_preflight(preflight_report)
        if (
                self._refuse_on_blockers
                and str(preflight_report.get("verdict", "clean")) == "blockers"
        ):
            blocker_rows = [
                finding
                for finding in list(preflight_report.get("findings", []))
                if str(finding.get("severity", "")) == "blocker"
            ]
            self._report.mark_failed("admission")
            raise RuntimeError(
                "admission refused the load: the folded chain pre-flighted "
                "with {0} blocker finding(s) - {1}. Fix the recorded world "
                "(or its environment) and retry; nothing was built. When another "
                "program has saved this world, let each program name a profile of "
                "its own (CrystallizerBootstrap.with_profile, "
                "Crystallizer.create_profile), or give it a MELDER_HOME of its "
                "own.".format(
                    len(blocker_rows),
                    "; ".join(
                        "{0}[{1}:{2}] {3}".format(
                            str(row.get("strategy", "?")),
                            str(row.get("kind", "?")),
                            str(row.get("key", "?")),
                            str(row.get("detail", "")),
                        )
                        for row in blocker_rows
                    ),
                )
            )
        # Child structure is a hard replay contract even for direct-engine
        # callers that disabled the general preflight refusal knob. Expansion
        # happens only after folding, so retired carriers leave no support rows.
        try:
            self._conduits, self._conduit_replay_order = ConduitHierarchy.build(self._conduits, self._books)
        except ValueError as error:
            self._report.mark_failed("conduit_hierarchy")
            raise RuntimeError(f"Conduit hierarchy cannot be restored: {error}; nothing was built.") from error
        self._refuse_collisions()
        if self._scheduler is None:
            return self._restore_sequential()
        return self._restore_parallel()

    def _refuse_collisions(self) -> None:
        """
        Internal

        Refuse the run when something that it brings is there already (owner decision, 2026-12-29, GitHub #499).

        Contract:
            - Runs once the record is folded, which is when the run knows everything that it will bring, and before the
              first stage, so a refused run has changed nothing.
            - A Nexus or MutationResearch that had ended before the save isn't rebuilt, so it isn't brought.
            - What was found and is no reason to refuse goes into the report, for the admission view.

        Returns:
            None.

        Raises:
            RuntimeError: If anything is taken. The error names each thing and how to clear it.
        """
        # Lazy imports mirror the engine's runtime-surface import law.
        from melder.aether.aether import Aether
        from melder.crystallizer.crystal_loader_system.load_collisions import LoadCollisions

        brought = self._folded_world()
        if self._nexus_state_name in ("cleaned", "CLEANED"):
            brought.pop("nexus", None)
        if self._mutation_research_state_name in ("cleaned", "CLEANED"):
            brought.pop("mutation_research", None)
        findings = LoadCollisions.find(Aether(), brought, self._skip_existing)
        blockers = [row for row in findings if row["severity"] == "blocker"]
        if blockers:
            self._report.mark_failed("admission")
            raise RuntimeError(LoadCollisions.refusal(blockers))
        self._report.set_host_findings(findings)

    def _restore_sequential(self) -> RestoreReport:
        """
        The canon sequential driver (parity baseline + rollback lane).

        Contract:
            Byte-identical stage chain to the historical `restore()` body;
            stage methods now loop over the shared per-entity unit methods,
            so both drivers execute the same entity bodies. "file_versions",
            between the frames and the books, leaves out what no file can
            give back (#621). The last stage, "link_policies", sets the held
            one-way policies.

        Returns:
            RestoreReport: The completed report (ownership to the caller).

        Raises:
            RuntimeError: On stage failure, after all-or-nothing teardown.
        """
        stage = "fold"
        try:
            # Canonical configuration order (owner ruling):
            # Aether|AetherUtilitySystem -> Crystallizer -> MR -> Nexus ->
            # AethericFrame -> Spellbook -> Conduit|Ward.
            stage = "aether_configuration"
            self._replay_aether_configuration()
            stage = "crystallizer_policy"
            self._replay_crystallizer_policy()
            stage = "mutation_research"
            self._replay_mutation_research()
            stage = "nexus"
            self._replay_nexus()
            stage = "frames"
            self._replay_frames()
            stage = "file_versions"
            self._settle_file_versions()
            stage = "books_and_binds"
            self._replay_books_and_binds()
            stage = "links"
            self._replay_links()
            stage = "clusters"
            self._replay_clusters()
            stage = "contracts"
            self._replay_contracts()
            stage = "link_policies"
            self._apply_held_policies()
            stage = "held_blocks"
            self._apply_held_blocks()
        except Exception as error:
            self._report.mark_failed(stage)
            self._teardown_built()
            raise RuntimeError(
                "restore failed at stage {0!r}; the partially built world "
                "was torn down (all-or-nothing). See the chained error for "
                "the cause.".format(stage)
            ) from error
        self._report.mark_complete()
        return self._report

    def _build_plan_levels(self) -> List[List[Tuple[str, object]]]:
        """
        Compile the folded world into dependency LEVELS (S4 plan graph).

        Contract:
            - Nodes: nexus root (edgeless today - placement becomes
              graph-derived the moment the record carries nexus-native
              edges), one per frame, one per BOOK (the whole interior
              chain is one node), one per link edge, one per cluster, one
              per contract, and one "file_versions" when two saved versions
              would be rebuilt from one file class (#621).
            - Edges (dependency -> dependent): frame -> its books; every
              frame -> "file_versions" -> every book; both
              endpoint books -> each link edge; member books -> their
              clusters; endpoint books (and the matching link node, when
              one exists) -> each contract.
            - A dependency on an UNRECORDED entity is simply not drawn:
              the unit's own honesty lanes (shortfalls / silent-skip laws)
              handle absence exactly as the sequential driver does.
            - A cycle in recorded edges refuses the load at plan time (the
              caller maps it to mark_failed("plan_graph"); nothing built).

        Returns:
            List[List[Tuple[str, object]]]: Levels of detached
            (kind, key_data) descriptors, dependency order preserved.

        Raises:
            RuntimeError: If the recorded edges form a cycle.
        """
        # Lazy import mirrors the engine's runtime-surface import law.
        from melder.aether.spellbook.spell_compiler.dag.directed_acyclic_work_graph import (
            DirectedAcyclicWorkGraph,
        )

        graph = DirectedAcyclicWorkGraph()
        try:
            if self._nexus_payload is not None:
                graph.add_node("nexus:root", payload=("nexus", None))
            for frame_name in self._frames:
                graph.add_node(
                    "frame:{0}".format(frame_name),
                    payload=("frame", frame_name),
                )
            settles_file_versions = bool(self._duplicated_file_versions())
            if settles_file_versions:
                graph.add_node("file_versions", payload=("file_versions", None))
                for frame_name in self._frames:
                    graph.add_dependency("frame:{0}".format(frame_name), "file_versions")
            book_by_conduit: Dict[str, str] = {}
            for spellbook_id, book_payload in self._books.items():
                book_key = "book:{0}".format(spellbook_id)
                graph.add_node(book_key, payload=("book", spellbook_id))
                frame_name = str(book_payload.get("frame_name", "default"))
                frame_key = "frame:{0}".format(frame_name)
                if frame_name in self._frames:
                    graph.add_dependency(frame_key, book_key)
                if settles_file_versions:
                    graph.add_dependency("file_versions", book_key)
            for conduit_id, conduit_payload in self._conduits.items():
                owner_book = str(conduit_payload.get("spellbook_id", ""))
                if owner_book:
                    book_by_conduit[conduit_id] = owner_book
            link_keys: Dict[Tuple[str, str], str] = {}
            for conduit_id, conduit_payload in self._conduits.items():
                for target_id in list(
                        conduit_payload.get("link_targets", [])
                ):
                    edge = (conduit_id, str(target_id))
                    link_key = "link:{0}->{1}".format(*edge)
                    graph.add_node(link_key, payload=("link", edge))
                    link_keys[edge] = link_key
                    for endpoint in edge:
                        owner_book = book_by_conduit.get(endpoint)
                        if owner_book is not None:
                            graph.add_dependency(
                                "book:{0}".format(owner_book),
                                link_key,
                            )
            for cluster_id, cluster_payload in self._clusters.items():
                cluster_key = "cluster:{0}".format(cluster_id)
                graph.add_node(
                    cluster_key, payload=("cluster", cluster_id)
                )
                for member_id in list(
                        cluster_payload.get("member_conduit_ids", [])
                ):
                    owner_book = book_by_conduit.get(str(member_id))
                    if owner_book is not None:
                        graph.add_dependency(
                            "book:{0}".format(owner_book),
                            cluster_key,
                        )
                # A cluster lends over its members' saved links, so they're replayed first (#584, #599).
                members = set(map(str, cluster_payload.get("member_conduit_ids", [])))
                for edge, link_key in link_keys.items():
                    if edge[0] in members and edge[1] in members:
                        graph.add_dependency(link_key, cluster_key)
            for contract_id, contract_payload in self._contracts.items():
                contract_key = "contract:{0}".format(contract_id)
                graph.add_node(
                    contract_key, payload=("contract", contract_id)
                )
                edge = (
                    str(contract_payload.get("conduit_a_id")),
                    str(contract_payload.get("conduit_b_id")),
                )
                link_key = link_keys.get(edge)
                if link_key is not None:
                    # Details re-grant only after the edge exists.
                    graph.add_dependency(link_key, contract_key)
                for endpoint in edge:
                    owner_book = book_by_conduit.get(endpoint)
                    if owner_book is not None:
                        graph.add_dependency(
                            "book:{0}".format(owner_book),
                            contract_key,
                        )
            return [
                [node.payload for node in level]
                for level in graph.topological_levels()
            ]
        finally:
            graph.cleanup()

    def _restore_parallel(self) -> RestoreReport:
        """
        The graph-planned parallel driver (S4).

        Contract:
            - Sequential inline HEAD (aether configuration, crystallizer
              policy, mutation research: process-global single-unit
              roots), then the plan graph flattens the folded world into
              levels executed as one scheduler run - one phase per level,
              per-entity units within, heavy (book) units enqueued first.
            - Failure law identical to the sequential driver: any unit or
              barrier failure marks the failed level, tears down every
              built unit in reverse global build order, and raises with
              the cause chained (scheduler fail-fast cancels the rest of
              the run).
            - After the last level, the held one-way link policies are set
              inline ("link_policies"), as the sequential driver does.
            - The report additionally carries the level-plan summary
              ("plan" key) for diagnostics.

        Returns:
            RestoreReport: The completed report (ownership to the caller).

        Raises:
            RuntimeError: On head-stage, plan, level or link-policy failure,
                after all-or-nothing teardown.
        """
        stage = "aether_configuration"
        try:
            self._replay_aether_configuration()
            stage = "crystallizer_policy"
            self._replay_crystallizer_policy()
            stage = "mutation_research"
            self._replay_mutation_research()
            stage = "plan_graph"
            levels = self._build_plan_levels()
            self._report.set_plan_summary(
                {
                    "level_count": len(levels),
                    "nodes_per_level": [
                        len(level) for level in levels
                    ],
                }
            )
            recorded_edge_contracts = (
                self._recorded_edge_contract_lookup()
            )
            for index, level in enumerate(levels):
                self._scheduler.register_phase(
                    "level_{0}".format(index),
                    self._level_factory(level, recorded_edge_contracts),
                )
            stage = "levels"
            try:
                self._scheduler.run_all_phases()
            except (PhaseExecutionError, PhaseTimeoutError) as level_error:
                # Owned visible contract: BOTH these types carry
                # phase_name (the failing level label). No probing.
                stage = str(level_error.phase_name)
                raise
            stage = "link_policies"
            self._apply_held_policies()
            stage = "held_blocks"
            self._apply_held_blocks()
        except Exception as error:
            self._report.mark_failed(stage)
            self._teardown_built()
            raise RuntimeError(
                "restore failed at stage {0!r}; the partially built world "
                "was torn down (all-or-nothing). See the chained error for "
                "the cause.".format(stage)
            ) from error
        self._report.mark_complete()
        return self._report

    def _level_factory(
            self,
            level: List[Tuple[str, object]],
            recorded_edge_contracts: Dict[Tuple[str, str], str],
    ):
        """
        Build one level's UnitOfWork factory for the scheduler.

        Contract:
            - One unit per node descriptor; units call the SAME per-entity
              methods the sequential driver loops over.
            - Heavy-first enqueue: book units lead the level (makespan
              heuristic; barriers unchanged).
            - Factories run inside `run_all_phases`, so units bind to the
              CURRENT run's cancellation scope via create_unit_of_work.

        Args:
            level:
                Detached (kind, key_data) descriptors for one level.
            recorded_edge_contracts:
                The shared folded link-identity lookup.

        Returns:
            Callable[[], List[Any]]: The phase factory.
        """
        ordered = sorted(
            level, key=lambda descriptor: 0 if descriptor[0] == "book" else 1
        )

        def build_units() -> List[Any]:
            units: List[Any] = []
            for kind, key_data in ordered:
                if kind == "nexus":
                    func = self._replay_nexus
                    label = "nexus:root"
                elif kind == "frame":
                    frame_name = str(key_data)
                    func = (
                        lambda name=frame_name:
                        self._replay_one_frame(name, self._frames[name])
                    )
                    label = "frame:{0}".format(frame_name)
                elif kind == "file_versions":
                    func = self._settle_file_versions
                    label = "file_versions"
                elif kind == "book":
                    spellbook_id = str(key_data)
                    func = (
                        lambda book_id=spellbook_id:
                        self._replay_one_book(
                            book_id, self._books[book_id]
                        )
                    )
                    label = "book:{0}".format(spellbook_id)
                elif kind == "link":
                    initiator_id, target_id = key_data
                    func = (
                        lambda a=str(initiator_id), b=str(target_id):
                        self._replay_one_link(
                            a, b, recorded_edge_contracts
                        )
                    )
                    label = "link:{0}->{1}".format(
                        initiator_id, target_id
                    )
                elif kind == "cluster":
                    cluster_id = str(key_data)
                    func = (
                        lambda cid=cluster_id:
                        self._replay_one_cluster(
                            cid, self._clusters[cid]
                        )
                    )
                    label = "cluster:{0}".format(cluster_id)
                elif kind == "contract":
                    contract_id = str(key_data)
                    func = (
                        lambda ctid=contract_id:
                        self._replay_one_contract(
                            ctid, self._contracts[ctid]
                        )
                    )
                    label = "contract:{0}".format(contract_id)
                else:
                    raise RuntimeError(
                        "Unknown plan-graph node kind {0!r}; the plan "
                        "compiler and the unit factory must stay in "
                        "lockstep.".format(kind)
                    )
                units.append(
                    self._scheduler.create_unit_of_work(
                        func, label=label
                    )
                )
            return units

        return build_units

    def _run_preflight(self) -> Dict[str, object]:
        """
        Run the analysis strategies over the FOLDED bundle (load-time).

        Contract:
            - The bundle is the folded recorded truth (chain-wide), so
              completeness findings are meaningful - unlike a single
              delta window.
            - Read-only: strategies never touch the folded stores or the
              live runtime.

        Returns:
            Dict[str, object]:
                The analyzer's {"findings", "counts", "verdict"} report.
        """
        # Lazy import mirrors the engine's runtime-surface import law.
        from melder.crystallizer.crystal_analysis.preflight.persistence_analyzer import (
            PersistenceAnalyzer,
        )

        analyzer = PersistenceAnalyzer()
        try:
            return analyzer.analyze(self._folded_world())
        finally:
            analyzer.cleanup()

    def _folded_world(self) -> Dict[str, Dict[str, Dict[str, object]]]:
        """
        Internal

        Return the folded record in one map, for the checks that run before the replay.

        Contract:
            - The maps are new, the payloads in them are the engine's own. Callers only read them.
            - The kinds of single things, such as "nexus", are only in it when the record has them, with the key "root".

        Returns:
            Dict[str, Dict[str, Dict[str, object]]]: kind -> recorded key -> payload.
        """
        bundle: Dict[str, Dict[str, Dict[str, object]]] = {
            "frame": dict(self._frames),
            "spellbook": dict(self._books),
            "conduit": dict(self._conduits),
            "spell_index": dict(self._indexes),
            "contract": dict(self._contracts),
            "cluster": dict(self._clusters),
            "spell_crystal": {
                **dict(self._custody_active),
                **dict(self._custody_inactive),
            },
        }
        if self._aether_payload is not None:
            bundle["aether"] = {"root": dict(self._aether_payload)}
        if self._crystallizer_payload is not None:
            bundle["crystallizer"] = {
                "root": dict(self._crystallizer_payload)
            }
        if self._nexus_payload is not None:
            bundle["nexus"] = {"root": dict(self._nexus_payload)}
        if self._mutation_research_payload is not None:
            bundle["mutation_research"] = {
                "root": dict(self._mutation_research_payload)
            }
        return bundle

    def _fold_chain(self) -> None:
        """
        Fold every chain window into the recorded-truth stores.

        Contract:
            - Windows apply oldest-first; entries apply in journal order.
            - Twin kinds replace per (kind, key) - later wins.
            - Tombstones delete their targets, applying the same match rules
              the live evictions used (spellbook parent-edge subtree sweep,
              frame-name sweep).
            - `spell_activity` moves custody between the active/inactive
              stores per the captured current-truth payload.

        Returns:
            None.
        """
        for window in self._chain:
            payloads = window["payloads"]
            journal = window["journal"]
            # Same-window record-then-remove is normal churn (BUG-163): an
            # identity emitted and then removed before this seal leaves its
            # emission entry with no captured payload (the twin was gone at
            # capture), followed by the removal tombstone that fully explains
            # it. Pre-scan the window's removals (same key) so a superseded
            # emission folds without a false
            # "journal_entry_without_captured_payload" shortfall; journal order
            # is ascending, so the last write per key is its latest removal.
            removal_sequence_by_key: Dict[str, int] = {}
            for other in journal:
                if str(other[1]).endswith("_removed"):
                    removal_sequence_by_key[str(other[2])] = int(other[0])
            for entry in journal:
                kind = str(entry[1])
                key = str(entry[2])
                payload = payloads.get(kind, {}).get(key)
                if payload is None:
                    superseding_removal = removal_sequence_by_key.get(key)
                    if (
                            superseding_removal is not None
                            and superseding_removal > int(entry[0])
                    ):
                        # A later same-window tombstone removes this key, so
                        # the missing payload is expected churn, not a gap.
                        continue
                    # Honesty guard (triage #2 lesson): a journaled entry with
                    # no captured payload AND no explaining removal is a
                    # capture anomaly, not a normal shape - the SpellbookCrystal
                    # emission gap hid behind a silent skip here and restores
                    # reported "complete" over empty worlds. Report it, keep folding.
                    self._report.add_shortfall(
                        kind, key, "journal_entry_without_captured_payload"
                    )
                    continue
                self._fold_entry(kind, key, dict(payload))

    def _fold_entry(
            self,
            kind: str,
            key: str,
            payload: Dict[str, object],
    ) -> None:
        """
        Apply one journaled entry to the folded stores.

        Args:
            kind:
                Journal kind label.
            key:
                Identity key within the kind.
            payload:
                The captured payload for the entry's window.

        Returns:
            None.
        """
        if kind == "aether":
            self._aether_payload = payload
        elif kind == "nexus":
            self._nexus_payload = payload
        elif kind == "nexus_state":
            # Later-wins lifecycle truth: the journal key carries the
            # flipped state name; the payload confirms twin presence.
            self._nexus_state_name = key
        elif kind == "mutation_research":
            self._mutation_research_payload = payload
        elif kind == "mutation_research_state":
            self._mutation_research_state_name = key
        elif kind == "crystallizer":
            # The recorder's own policy twin: boot-time truth, never
            # replayed mid-restore (the live crystallizer driving this
            # restore already runs its own policy).
            self._crystallizer_payload = payload
        elif kind == "frame":
            self._frames[key] = payload
        elif kind == "spellbook":
            self._books[key] = payload
        elif kind == "conduit":
            self._conduits[key] = payload
        elif kind == "conduit_removed":
            # Support ancestry belongs to its named carrier, so removing this
            # final payload also retires that carrier's unnamed support values.
            self._conduits.pop(key, None)
        elif kind == "spell_index":
            self._indexes[key] = payload
        elif kind == "contract":
            self._contracts[key] = payload
        elif kind == "cluster":
            self._clusters[key] = payload
        elif kind == "spell_crystal":
            # The capture annotates WHICH location held custody at seal
            # time (staged members never flip, so spell_activity alone
            # cannot tell them apart). Pre-annotation payloads (old cached
            # checkpoints) default active, matching their era's behavior.
            location = str(payload.get("custody_location", "active"))
            self._custody_active.pop(key, None)
            self._custody_inactive.pop(key, None)
            if location == "inactive":
                self._custody_inactive[key] = payload
            else:
                self._custody_active[key] = payload
        elif kind == "spell_activity":
            self._fold_spell_activity(key, payload)
        elif kind == "spell_removed":
            self._custody_active.pop(key, None)
            self._custody_inactive.pop(key, None)
        elif kind == "spellbook_removed":
            self._fold_spellbook_removed(key)
        elif kind == "frame_removed":
            self._fold_frame_removed(key)
        elif kind == "spell_index_removed":
            self._indexes.pop(key, None)
        elif kind == "contract_removed":
            self._contracts.pop(key, None)
        elif kind == "cluster_removed":
            self._clusters.pop(key, None)
        elif kind in ("nexus_state", "mutation_research_state"):
            # State switches are reported, not replayed, in this cut.
            self._report.add_shortfall(
                kind, key, "recorded_state_switch_not_replayed_first_cut"
            )

    def _fold_spell_activity(
            self,
            spell_id: str,
            payload: Dict[str, object],
    ) -> None:
        """
        Move one spell's folded custody between locations.

        Args:
            spell_id:
                The flipped spell's SHA identity.
            payload:
                Captured current-truth ({"active": bool, ...}).

        Returns:
            None.
        """
        active = bool(payload.get("active"))
        source = (
            self._custody_inactive if active else self._custody_active
        )
        target = (
            self._custody_active if active else self._custody_inactive
        )
        crystal_payload = source.pop(spell_id, None)
        if crystal_payload is None and spell_id not in target:
            return
        if crystal_payload is not None:
            target[spell_id] = crystal_payload

    def _fold_spellbook_removed(self, spellbook_id: str) -> None:
        """
        Sweep one dead book's folded subtree (parent-edge match).

        Args:
            spellbook_id:
                The removed book's identity.

        Returns:
            None.
        """
        self._books.pop(spellbook_id, None)
        for store in (self._custody_active, self._custody_inactive):
            for spell_id in [
                key
                for key, payload in store.items()
                if payload.get("spellbook_id") == spellbook_id
            ]:
                store.pop(spell_id, None)
        for index_id in [
            key
            for key, payload in self._indexes.items()
            if payload.get("spellbook_id") == spellbook_id
        ]:
            self._indexes.pop(index_id, None)
        dead_conduits = [
            key
            for key, payload in self._conduits.items()
            if payload.get("spellbook_id") == spellbook_id
        ]
        for conduit_id in dead_conduits:
            self._conduits.pop(conduit_id, None)
            for contract_id in [
                key
                for key, payload in self._contracts.items()
                if conduit_id in (
                    payload.get("conduit_a_id"),
                    payload.get("conduit_b_id"),
                )
            ]:
                self._contracts.pop(contract_id, None)

    def _fold_frame_removed(self, frame_name: str) -> None:
        """
        Sweep one dead frame's folded subtree.

        Args:
            frame_name:
                The removed frame's canonical name.

        Returns:
            None.
        """
        self._frames.pop(frame_name, None)
        for spellbook_id in [
            key
            for key, payload in self._books.items()
            if payload.get("frame_name") == frame_name
        ]:
            self._fold_spellbook_removed(spellbook_id)
        for cluster_id in [
            key
            for key, payload in self._clusters.items()
            if payload.get("frame_name") == frame_name
        ]:
            self._clusters.pop(cluster_id, None)

    def _replay_aether_configuration(self) -> None:
        """
        Stage 1: apply the recorded root configuration when possible.

        Contract:
            - A live, already-configured Aether is respected: the recorded
              payload is reported as skipped, never force-applied.
            - The recorded spell-id regime (record major 4) is installed while
              the live regime can still change - no configuration installed
              and no frame born - so the frames stage 5 births seal it.
            - When the live regime is already fixed (a configured Aether, or a
              live frame) and differs from the recorded one, a shortfall names
              both; an unconfigured Aether with frames then installs the
              recorded logger policy under the LIVE regime, so the sealed-regime
              guard never fires from a restore.
            - Refusal (0.2.8214): when the live regime is fixed process-wide
              and the record, kept under per-frame ids, binds one spell id in
              two frames, the stage raises before anything is built (the
              second frame's bind could only collide).
            - A payload without the regime (an older record) rebuilds the
              default regime and reports the key missing.
            - Property failures degrade to shortfall entries (the root config
              is advisory for the world structure that follows).
            - When a later stage fails, the settings installed here stay. An
              Aether that has settings can't go back to having none. The
              program's own replace them, because no frame is left by then.

        Returns:
            None.
        """
        if self._aether_payload is None:
            return
        from melder.aether.aether import Aether

        aether = Aether()
        payload = dict(
            self._aether_payload.get("configuration_payload", {})
        )
        if not payload:
            return
        recorded_regime = payload.get("process_wide_unique_spell_ids")
        if aether.configured or aether.list_frame_names():
            # The live regime is fixed: a configured root is respected, and a
            # frame has sealed it. Report a recorded regime that cannot be
            # installed, and rebuild (if at all) under the live one.
            live_regime = aether.process_wide_unique_spell_ids
            if recorded_regime is not None and bool(recorded_regime) != live_regime:
                if live_regime and self._record_binds_one_spell_in_two_frames():
                    raise RuntimeError(
                        "This record binds one spell id in two frames, which only per-frame spell ids "
                        "allow, and the live world already runs process-wide ids (a configured Aether or "
                        "a live frame fixed them). Restore it where the Aether is not configured and holds "
                        "no frame, or configure process_wide_unique_spell_ids=False before the first frame "
                        "is born. Nothing was built."
                    )
                self._report_recorded_regime_not_in_force(
                    bool(recorded_regime), live_regime
                )
                payload["process_wide_unique_spell_ids"] = live_regime
        if aether.configured:
            self._report.add_shortfall(
                "aether", "root",
                "live_aether_already_configured_recorded_payload_skipped",
            )
            return
        # RELOAD lane (owner ruling: sealed worlds rebuild from recorded
        # truth through dedicated reload verbs): the root configuration
        # rebuilds and seals from the recorded payload in one motion;
        # every deviation rides back for shortfall reporting. Its
        # callable-bearing entries (resolver/default logger) can never
        # round-trip through a record and are reported as such.
        from melder.aether.aether_configuration import AetherConfiguration

        configuration, reload_report = (
            AetherConfiguration.from_recorded_payload(payload)
        )
        for missing_key in reload_report["missing"]:
            self._report.add_shortfall(
                "aether", missing_key,
                "root_config_key_missing_defaulted_with_report",
            )
        for callable_key in reload_report["code_participation"]:
            self._report.add_shortfall(
                "aether", callable_key,
                "root_config_entry_requires_code_participation",
            )
        # Aether.activate requires an ACTIVATED configuration (activation
        # is the configuration's own act and its emission moment - the
        # rebuilt root re-records here); the reload verb only sealed it.
        configuration.activate()
        aether.activate(configuration)
        self._report.record_built("aether_configuration")

    def _report_recorded_regime_not_in_force(
            self,
            recorded_regime: bool,
            live_regime: bool,
    ) -> None:
        """
        Internal

        File the shortfall for a recorded spell-id regime the live world cannot take.

        Contract:
            - One shortfall on ("aether", "process_wide_unique_spell_ids"), whose reason names both regimes:
              `recorded_per_frame_ids_restored_under_process_wide_ids` or
              `recorded_process_wide_ids_restored_under_per_frame_ids`.
            - Called only when the live regime is fixed and differs from the recorded one.

        Args:
            recorded_regime:
                The recorded `process_wide_unique_spell_ids`.
            live_regime:
                The regime in force in the live world.

        Returns:
            None.
        """
        reason = (
            "recorded_per_frame_ids_restored_under_process_wide_ids"
            if live_regime and not recorded_regime
            else "recorded_process_wide_ids_restored_under_per_frame_ids"
        )
        self._report.add_shortfall(
            "aether", "process_wide_unique_spell_ids", reason
        )

    def _record_binds_one_spell_in_two_frames(self) -> bool:
        """
        Internal

        Say whether the folded custody binds one spell id in more than one frame.

        Contract:
            - Reads the folded custody only (both locations).
            - An entry's frame is its payload "frame_name", else its Book's
              recorded frame, else "default"; its spell id is the payload "id",
              else the key's spell id.
            - Only a record kept under per-frame ids can answer True: a
              process-wide record holds each spell id once.

        Returns:
            bool: True when some spell id has custody in two or more frames.
        """
        frames_by_spell: Dict[str, Set[str]] = {}
        for store in (self._custody_active, self._custody_inactive):
            for custody_key, payload in store.items():
                frames_by_spell.setdefault(
                    self._recorded_spell_id(custody_key, payload), set()
                ).add(self._custody_frame(payload))
        return any(len(frames) > 1 for frames in frames_by_spell.values())

    def _custody_frame(self, payload: Dict[str, object]) -> str:
        """
        Internal

        Return the frame one folded custody entry belongs to.

        Args:
            payload:
                The folded custody payload.

        Returns:
            str: The payload "frame_name", else its Book's recorded frame, else
            "default" (payloads before 0.2.8214 carry no frame).
        """
        frame_name = payload.get("frame_name")
        if frame_name is None:
            book = self._books.get(str(payload.get("spellbook_id")), {})
            frame_name = book.get("frame_name", "default")
        return str(frame_name)

    @staticmethod
    def _recorded_spell_id(custody_key: str, payload: Dict[str, object]) -> str:
        """
        Internal

        Return the recorded spell id of one folded custody entry.

        Contract:
            The payload's "id" answers; a payload without it (a hand-made
            window) falls back to the key's spell id, which is the key itself
            under process-wide ids (0.2.8214).

        Args:
            custody_key:
                The entry's record key.
            payload:
                The folded custody payload.

        Returns:
            str: The recorded spell id.
        """
        return str(payload.get("id", SpellCrystal.spell_id_of_custody_key(custody_key)))

    def _replay_crystallizer_policy(self) -> None:
        """
        Stage 2: report the recorder's own recorded policy (boot-time
        truth).

        Contract:
            - The live crystallizer driving this restore already runs its
              policy; a mid-restore swap is never legal. The folded twin
              is reported so boot code knows to reload it via
              CrystallizerConfiguration.load_recorded_dictionary BEFORE
              activation on the next boot.

        Returns:
            None.
        """
        if self._crystallizer_payload is not None:
            self._report.add_shortfall(
                "crystallizer", "root",
                "crystallizer_policy_recorded_reload_is_boot_time_act",
            )

    def _replay_mutation_research(self) -> None:
        """
        Stage 3: rebuild the recorded MR root (config + composition).

        Contract (mirrors the Nexus build stage; owner directive
        2026-07-11 "we gotta be able to reload the MR" - the first-cut
        report-only shortfalls are RETIRED):
            - No recorded MR twin: NO-OP (a world without research stays
              without it).
            - Folded lifecycle "CLEANED"/legacy "cleaned": later-wins; honest
              shortfall, no rebuild (the world sealed AFTER its MR died).
            - The configuration rebuilds through the RELOAD lane
              (MutationResearchConfiguration.load_recorded_dictionary;
              per-key rejected/backfilled shortfalls; the verb seals via
              activate, which is what root activation requires).
            - The root comes from the HOSTED accessor
              (Aether()._get_mutation_research(); never
              free-constructed) and activates with
              hydrate_from_record=False: the engine owns FOLDED truth
              and the fresh active profile is empty mid-replay - the
              root's own hydration lane is for normal boots only.
            - load_recorded_composition rebuilds the registry wholesale
              and re-emits into the fresh profile (re-recording
              covenant, Nexus precedent).
            - Pre-Phase-B payloads (no composition key) rebuild the
              config only + shortfall "composition_not_recorded_pre_phase_b".
            - Folded "disabled" later-wins replays
              activate-then-deactivate (both acts are recorded history).
            - The live root is off when this stage begins: a run that brings
              one while it is active was refused before the first stage
              (GitHub #499). Its settings and its research sets are replaced.
              When the run fails, they come back
              (`_switch_mutation_research_off`).

        Returns:
            None.
        """
        if self._mutation_research_payload is None:
            return
        if self._mutation_research_state_name in ("cleaned", "CLEANED"):
            self._report.add_shortfall(
                "mutation_research", "root",
                "mutation_research_recorded_but_cleaned_before_seal_"
                "not_rebuilt",
            )
            return
        from melder.aether.aether import Aether
        from melder.mutation_research.mutation_configuration import (
            MutationResearchConfiguration,
        )

        configuration = MutationResearchConfiguration()
        reload_outcome = configuration.load_recorded_dictionary(
            dict(
                self._mutation_research_payload.get(
                    "configuration_payload", {}
                )
            )
        )
        for rejected_entry in reload_outcome["rejected"]:
            self._report.add_shortfall(
                "mutation_research", "root",
                "config_property_not_replayable: {0}".format(
                    rejected_entry
                ),
            )
        for backfilled_key in reload_outcome["backfilled"]:
            self._report.add_shortfall(
                "mutation_research", "root",
                "config_property_backfilled_schema_default: {0}".format(
                    backfilled_key
                ),
            )
        root = Aether()._get_mutation_research()
        # An active root was refused before the first stage. Should another
        # thread have switched it on since then, `configure` raises, and this
        # run leaves it alone. Only from here on is there something to take back.
        earlier_configuration = root.configuration
        # With the whole journal of each set. The record itself keeps only the
        # newest entries, so its form of them would lose the others.
        earlier_research: Dict[str, object] = {
            name: root.research_set(name).describe_composition(recent_transitions=None)
            for name in root.list_research_set_names()
        }
        root.configure(configuration)
        self._record_way_back("mutation_research", functools.partial(
            self._switch_mutation_research_off, root, earlier_configuration, earlier_research,
        ))
        root.activate(hydrate_from_record=False)
        composition_payload = dict(
            self._mutation_research_payload.get("composition_payload", {})
        )
        if composition_payload:
            root.load_recorded_composition(composition_payload)
        else:
            self._report.add_shortfall(
                "mutation_research", "root",
                "composition_not_recorded_pre_phase_b",
            )
        if self._mutation_research_state_name == "disabled":
            # Recorded history: the world sealed with a deactivated MR -
            # activate-then-deactivate replays both truthful acts.
            root.deactivate()
        self._report.record_built("mutation_research")

    @staticmethod
    def _switch_mutation_research_off(
            root: MutationResearch,
            earlier_configuration: Optional[MutationResearchConfiguration],
            earlier_research: Dict[str, object],
    ) -> None:
        """
        Internal

        Take stage 3 back when the run fails: MutationResearch is off again, and holds what it held before.

        Contract:
            - It is never ended. It belongs to the program, and without it no Spellbook could be built any more (GitHub
              #517).
            - Its research comes back while it is on, because only then does the record follow. Otherwise the next
              checkpoint, or the next time somebody switches it on, would bring back what the failed run had put in.

        Args:
            root:
                The live MutationResearch.
            earlier_configuration:
                The settings that it had before the run, or None when it had none. Then it keeps those of the run, and
                the program's own replace them when it switches MutationResearch on.
            earlier_research:
                Its research sets from before the run: name -> `ResearchSet.describe_composition()`.

        Returns:
            None.
        """
        root.activate(hydrate_from_record=False)
        root.load_recorded_composition(earlier_research)
        root.deactivate()
        if earlier_configuration is not None:
            root.configure(earlier_configuration)

    def _replay_nexus(self) -> None:
        """
        Stage 4: rebuild the recorded Nexus root (config + lifecycle).

        Contract:
            - No recorded nexus twin: NO-OP (a world without Nexus stays
              without one).
            - The configuration rebuilds through the RELOAD lane
              (NexusConfiguration.load_recorded_dictionary; per-key
              rejected/backfilled shortfalls, and
              "nexus_token_must_be_supplied_again: <name>" for a token that
              the record says was set, #625) and enables through the
              public verb - Nexus.enable emits the twin for pre-frozen
              reloaded configurations, so the rebuilt root re-records.
            - The folded lifecycle state is later-wins truth: a final
              "disabled" replays enable-then-disable (both acts are the
              recorded history); a final "CLEANED" or legacy "cleaned" skips the rebuild with
              an honest report (the world sealed AFTER its Nexus died).
            - The live Nexus is off when this stage begins: a run that brings
              one while it is active was refused before the first stage
              (GitHub #499). Its settings are replaced. When the run fails,
              they come back (`_switch_nexus_off`).

        Returns:
            None.
        """
        if self._nexus_payload is None:
            return
        if self._nexus_state_name in ("cleaned", "CLEANED"):
            self._report.add_shortfall(
                "nexus", "root",
                "nexus_recorded_but_cleaned_before_seal_not_rebuilt",
            )
            return
        from melder.nexus.configuration.nexus_configuration import (
            NexusConfiguration,
        )
        from melder.nexus.nexus import Nexus

        configuration = NexusConfiguration()
        reload_outcome = configuration.load_recorded_dictionary(
            dict(self._nexus_payload.get("configuration_payload", {}))
        )
        for rejected_entry in reload_outcome["rejected"]:
            self._report.add_shortfall(
                "nexus", "root",
                "config_property_not_replayable: {0}".format(
                    rejected_entry
                ),
            )
        for backfilled_key in reload_outcome["backfilled"]:
            self._report.add_shortfall(
                "nexus", "root",
                "config_property_backfilled_schema_default: {0}".format(
                    backfilled_key
                ),
            )
        for token_name in reload_outcome["unrecorded"]:
            # The record says a token was set and holds no value (#625): the program supplies it again.
            self._report.add_shortfall(
                "nexus", "root", "nexus_token_must_be_supplied_again: {0}".format(token_name),
            )
        nexus = Nexus()
        # An active Nexus was refused before the first stage. Should another
        # thread have switched it on since then, `configure` raises, and this
        # run leaves it alone. Only from here on is there something to take back.
        earlier_configuration = nexus.configuration if nexus.configured else None
        nexus.configure(configuration)
        self._record_way_back(
            "nexus", functools.partial(self._switch_nexus_off, nexus, earlier_configuration),
        )
        nexus.activate()
        if self._nexus_state_name == "disabled":
            # Recorded history: the world sealed with a disabled Nexus -
            # enable-then-disable replays both truthful acts.
            nexus.deactivate()
        self._report.record_built("nexus")

    @staticmethod
    def _switch_nexus_off(nexus: Nexus, earlier_configuration: Optional[NexusConfiguration]) -> None:
        """
        Internal

        Take stage 4 back when the run fails: Nexus is off again, with the settings that it had before.

        Contract:
            - It is never ended. It belongs to the program, and without it no Spellbook could be built any more (GitHub
              #517).

        Args:
            nexus:
                The live Nexus.
            earlier_configuration:
                The settings that it had before the run, or None when it had none. Then it keeps those of the run, and
                the program's own replace them when it switches Nexus on.

        Returns:
            None.
        """
        nexus.deactivate()
        if earlier_configuration is not None:
            nexus.configure(earlier_configuration)

    def _replay_frames(self) -> None:
        """
        Stage 5: posture recorded frames BEFORE any book construction.

        Contract:
            - Frames are the posture owners in the runtime: conjure's
              check_system_state reads the FRAME configuration, so every
              recorded frame twin must land before its books build (a
              fresh-boot frame holds the automatic default posture and
              refuses the recorded lane's dynamic conjures).
            - Frame names are stable identities; no translation needed.

        Returns:
            None.
        """
        for frame_name, payload in self._frames.items():
            self._replay_one_frame(frame_name, payload)

    def _replay_one_frame(
            self,
            frame_name: str,
            payload: Dict[str, object],
    ) -> None:
        """
        Posture ONE recorded frame (per-entity unit; both drivers).

        Contract:
            - RELOAD lane: the sealed twin payload is the posture truth;
              the verb reports every key that fell back to a schema
              default so nothing substitutes silently.
            - S4 unit law: frames are independent of one another, so the
              parallel driver runs one unit per frame in the frames level.

        Args:
            frame_name:
                Canonical frame name (stable identity; no translation).
            payload:
                The folded frame twin payload.

        Returns:
            None.
        """
        from melder.aether.aetheric_frame.aetheric_frame_configuration import (
            AethericFrameConfiguration,
        )

        posture, backfilled_keys = (
            AethericFrameConfiguration.from_recorded_posture(
                dict(payload)
            )
        )
        for backfilled_key in backfilled_keys:
            self._report.add_shortfall(
                "frame", frame_name,
                "posture_key_backfilled_schema_default: {0}".format(
                    backfilled_key
                ),
            )
        self._posture_frame(frame_name, posture)
        self._report.record_built("frame")

    def _ensure_frame_postured(
            self,
            frame_name: str,
            book_payload: Dict[str, object],
    ) -> None:
        """
        Guarantee a book's frame carries a dynamic posture before building.

        Contract:
            - NO-OP when the frames stage already postured the frame.
            - Missing frame twin (windows sealed before the frame emission
              landed): the record's hard gate only ever seals dynamic
              worlds, so the frame postures dynamic with ai_native/rift
              hints pulled from the book's recorded configuration payload,
              and the tolerance is reported as a shortfall.

        Args:
            frame_name:
                The book's recorded frame edge.
            book_payload:
                The folded book twin payload (posture hint source).

        Returns:
            None.
        """
        # S4: the check-then-posture pair is serialized under the build
        # lock - two parallel book units sharing one UNRECORDED frame must
        # not double-author its fallback posture. Recorded frames never
        # race here: their frame nodes posture in an earlier level.
        with self._build_lock:
            if frame_name in self._postured_frames:
                return
            from melder.aether.aetheric_frame.aetheric_frame_configuration import (
                AethericFrameConfiguration,
            )
            from melder.aether.spellbook.configuration.system_state import (
                SystemState,
            )

            configuration_payload = dict(
                book_payload.get("configuration_payload", {})
            )
            # AUTHORING lane on purpose (not the reload verb): there is no
            # recorded posture to reload, so a fresh dynamic posture is built
            # from the book's recorded hints and the single shortfall below
            # carries the whole tolerance - per-key backfill noise would drown
            # the real signal.
            fallback_posture = AethericFrameConfiguration(
                origin_spellbook_id=None,
                system_state=SystemState.dynamic,
                ai_native_enabled=bool(
                    configuration_payload.get("ai_native_enabled", False)
                ),
                rift_enabled=bool(
                    configuration_payload.get("rift_enabled", False)
                ),
            )
            self._posture_frame(frame_name, fallback_posture)
            self._report.add_shortfall(
                "frame", frame_name,
                "frame_twin_missing_postured_dynamic_from_book_hints",
            )

    def _posture_frame(
            self,
            frame_name: str,
            posture: AethericFrameConfiguration,
    ) -> None:
        """
        Bind one built posture object onto the live frame (then freeze).

        Contract:
            - Binds through AethericFrame.bind_frame_configuration: the
              frame copies the values into its own default unfrozen posture
              and freezes WITH origin identity, so the frame twin re-emits
              (the rebuilt world re-records its frames).
            - Idempotent against an already-frozen MATCHING posture; a
              frozen conflicting posture keeps the canonical frame truth
              (the frame logs the conflict), and since 0.2.8340 the run
              reports it: the shortfall
              `live_frame_posture_kept_recorded_posture_skipped` for the frame
              (patch plane_load_claims_2026_12_17), as the Aether stage
              reports a configured root whose recorded payload it skipped.
            - The frame is fetched or born through `_frame_to_build_in`: on the
              loading thread nested under the load's plane session (0.2.8341), on
              an enrolled restore worker covered by its claim - never waiting on it.
              It is always a new one when the record brings the frame itself. Only
              a saved conduit goes into a live frame, so the shortfall above is
              about one of these (GitHub #499).
            - Posture construction belongs to the callers: the frames
              stage RELOADS recorded twins via
              AethericFrameConfiguration.from_recorded_posture; the
              missing-twin fallback AUTHORS a fresh dynamic posture.

        Args:
            frame_name:
                Canonical frame name (twin anchor + live frame key).
            posture:
                The built, unfrozen AethericFrameConfiguration to bind; its
                type is a TYPE_CHECKING import, the runtime import stays lazy.

        Returns:
            None.
        """
        frame = self._frame_to_build_in(frame_name)
        # Checked BEFORE the bind, which cleans the attempted posture when it
        # conflicts: a live frame of this name frozen under another posture
        # keeps it, and the record's posture is reported as not applied.
        live = frame.frame_configuration
        if live is not None and live.frozen and not live.matches_posture(posture):
            self._report.add_shortfall(
                "frame", frame_name,
                "live_frame_posture_kept_recorded_posture_skipped",
            )
        frame.bind_frame_configuration(posture)
        self._postured_frames.add(frame_name)

    def _frame_to_build_in(self, frame_name: str) -> AethericFrame:
        """
        Internal

        Return the live frame of this name, or create it.

        Contract:
            A frame that this run creates ends with it when the run fails. One that was there before is never ended.

        Args:
            frame_name:
                Canonical frame name.

        Returns:
            AethericFrame: The live frame.
        """
        from melder.aether.aether import Aether

        aether = Aether()
        frame = aether.find_frame(frame_name)
        if frame is None:
            # Deliberate private seam: Aether creates frames for its own parts only.
            frame = aether._ensure_frame(frame_name)
            self._record_built_unit("frame", frame)
        return frame

    def _replay_books_and_binds(self) -> None:
        """
        Stage 6 span (Spellbook -> Conduit|Ward): books, active binds,
        conjure, staged members, selections.

        Contract:
            - Per recorded book: build the SpellbookConfiguration from the
              recorded payload (lossy values -> shortfalls) and FINALIZE it
              BEFORE any bind - the conjure configuration-discipline guard
              refuses recorded-lane worlds whose binds ran against a mutable
              configuration.
            - The natural lane replays: actives bind PRE-conjure (bind
              self-admits its window), the recorded root conduit conjures,
              staged members bind_inactive onto their live anchors POST-
              conjure, then divergent selections notch.
            - A spell_id is the target's code, so the receiving policy never moves
              it; it moves only when the code moved since the record (a class
              edited on disk, another Python version), and a moved id maps to the
              actual bind result in the report before member, selection and
              contract references replay. A binding the receiving policy rebuilds
              differently (another disposal order) keeps its spell_id and is
              reported as a binding change (record 4.3.0).

        Returns:
            None.
        """
        for spellbook_id, book_payload in self._books.items():
            self._replay_one_book(spellbook_id, book_payload)

    def _replay_one_book(
            self,
            spellbook_id: str,
            book_payload: Dict[str, object],
    ) -> None:
        """
        Rebuild ONE book's interior chain (per-entity unit; both drivers).

        Contract:
            The interior sequence is STRICTLY ordered and identical across
            drivers: frame-posture guarantee -> configuration reload +
            freeze -> active binds in recorded bind_order -> conjure the
            recorded root conduit -> staged binds onto live anchors ->
            selection enforcement, then parent-ordered lesser reconstruction.
            Books are independent of one another;
            the parallel driver runs one unit per book, and this method IS
            the sequential loop body verbatim.

        Args:
            spellbook_id:
                Recorded book identity.
            book_payload:
                The folded book twin payload.

        Returns:
            None.
        """
        from melder.aether.spellbook.configuration.spellbook_configuration import (
            SpellbookConfiguration,
        )
        from melder.aether.spellbook.spellbook import Spellbook

        frame_name = str(book_payload.get("frame_name", "default"))
        self._ensure_frame_postured(frame_name, book_payload)
        configuration = SpellbookConfiguration(aether_frame=frame_name)
        # RELOAD lane, never the defaults lane: recorded values are the
        # configuration truth; the verb applies them first, backfills
        # only required keys the window does not carry, and reports
        # every deviation back so nothing defaults silently.
        reload_outcome = configuration.load_recorded_dictionary(
            dict(book_payload.get("configuration_payload", {}))
        )
        for rejected_entry in reload_outcome["rejected"]:
            self._report.add_shortfall(
                "spellbook", spellbook_id,
                "config_property_not_replayable: {0}".format(
                    rejected_entry
                ),
            )
        for backfilled_key in reload_outcome["backfilled"]:
            self._report.add_shortfall(
                "spellbook", spellbook_id,
                "config_property_backfilled_schema_default: "
                "{0}".format(backfilled_key),
            )
        for hook_name in list(book_payload.get("hook_names", [])):
            self._report.add_shortfall(
                "spellbook", spellbook_id,
                "hook_requires_code_participation: {0}".format(
                    hook_name
                ),
            )
        # Frozen BEFORE binds: the reload verb loads and freezes in
        # one motion, so recorded worlds are never born
        # config-incoherent (the conjure guard enforces exactly this)
        # and no separate finalize call exists in the reload lane.
        spellbook = Spellbook(
            aetheric_frame=frame_name, configuration=configuration
        )
        self._record_built_unit("spellbook", spellbook)
        self._live_books[spellbook_id] = spellbook
        self._report.record_built("spellbook")
        self._report.map_identity(spellbook_id, spellbook._id)
        bind_order = self._book_bind_order(spellbook_id)
        for custody_key in bind_order:
            if custody_key in self._custody_active:
                self._bind_one_active(
                    spellbook_id, spellbook, custody_key,
                    self._custody_active[custody_key],
                )
        conduit = self._conjure_for_book(spellbook_id, spellbook)
        for custody_key in bind_order:
            if custody_key in self._custody_inactive:
                self._bind_one_staged(
                    spellbook_id, spellbook, conduit, custody_key,
                    self._custody_inactive[custody_key],
                )
        self._enforce_selections(spellbook_id, spellbook, conduit)
        self._replay_lesser_conduits(spellbook_id)

    def _conjure_for_book(
            self,
            spellbook_id: str,
            spellbook: Spellbook,
    ) -> Optional[Conduit]:
        """
        Conjure one recorded root conduit for a rebuilt book.

        Contract:
            Select the normal row explicitly; a lesser can never become the
            Book's root because it appears first in a captured mapping.
            A conduit saved as `inbound_only` or `outbound_only` is conjured as
            `default` and held for `_apply_held_policies`: its links were made
            under whatever policy it had then (GitHub #575).

        Args:
            spellbook_id:
                Recorded book identity (conduit lookup edge).
            spellbook:
                The live rebuilt Spellbook.

        Returns:
            Optional[Conduit]:
                The live conduit, or None when the record holds no conduit
                twin for the book (pre-conjure world).
        """
        recorded = [
            (conduit_id, payload)
            for conduit_id, payload in self._conduits.items()
            if payload.get("spellbook_id") == spellbook_id
            and ConduitHierarchy.role(payload) == "normal"
        ]
        if not recorded:
            return None
        if len(recorded) != 1:
            raise ValueError(f"Spellbook {spellbook_id!r} requires exactly one recorded normal root.")
        conduit_id, payload = recorded[0]
        recorded_name = payload.get("conduit_name")
        if (
            self._skip_existing
            and recorded_name is not None
            and spellbook._aetheric_frame.conduit_cloud.has_conduit_name(
                str(recorded_name)
            )
        ):
            # S1 skip lane: the live world already owns this conduit name;
            # build UNNAMED so the replay completes, and report the dropped
            # identity honestly (names are never replay resolution keys -
            # links and contracts resolve through the identity map, so the
            # name drop is safe).
            recorded_name = None
            self._report.add_shortfall(
                "conduit", conduit_id, "conduit_name_taken_built_unnamed"
            )
        recorded_policy = str(payload.get("policy_name", "default"))
        held = recorded_policy in self._HELD_POLICIES
        conduit = spellbook.conjure(
            policy=Policies.default.value if held else recorded_policy,
            dynamic=bool(payload.get("dynamic", True)),
            name=recorded_name,
        )
        if held:
            self._held_policies.append((conduit, recorded_policy))
        self._record_built_unit("conduit", conduit)
        self._live_conduits[conduit_id] = conduit
        self._report.record_built("conduit")
        self._report.map_identity(conduit_id, conduit._id)
        return conduit

    @staticmethod
    def _takes_no_contract(conduit: "Conduit") -> bool:
        """
        Whether a rebuilt conduit is `block_all` with nothing whitelisted, so that no link of it is replayed (#422,
        #569).

        Args:
            conduit: The rebuilt conduit, its Book's rules applied.

        Returns:
            bool: True when a replayed link would be refused.
        """
        return conduit.policy is Policies.block_all and not conduit._conduit_ward._lends_something_whitelisted()

    def _take_recorded_rules(
            self, spellbook: "Spellbook", spell: "Spell", crystal: Dict[str, object],
            index_payload: Dict[str, object],
    ) -> None:
        """
        Give a replayed version the rules it was saved with (#569): a whitelist now, a block once the loans are back.

        Contract:
            - A whitelist goes on at once, so that a `block_all` lender links again and lends it.
            - A block waits (`_apply_held_blocks`): the loans replay first, and the block then holds them back, as it
              did when the world was saved.

        Args:
            spellbook: The rebuilt Book that owns the version.
            spell: The replayed version.
            crystal: Its custody payload.
            index_payload: Its recorded index's payload.

        Returns:
            None.
        """
        for recorded, whole_index in (
                (crystal.get("lending_rule"), False), (index_payload.get("lending_rule"), True),
        ):
            if recorded == LendingRule.whitelisted.value:
                target = spell.spell_index if whole_index else spell
                target._lending_rule = LendingRule.whitelisted
                spellbook._record_lending_rules([spell], whole_index=whole_index)
            elif recorded == LendingRule.blocked.value:
                self._held_blocks.append((spellbook, spell, whole_index))

    def _apply_held_blocks(self) -> None:
        """
        Block what the saved world had blocked, now that every link, cluster and loan is back (#569).

        Contract:
            - The last step of both load drivers: each loan of a blocked version is held back, so that taking the
              block off gives it back.
            - A recording world records each rule again.

        Returns:
            None.

        Threading:
            On the loading thread, after every level has run.
        """
        for spellbook, spell, whole_index in self._held_blocks:
            index = spell.spell_index
            target = index if whole_index else spell
            target._lending_rule = LendingRule.blocked
            spellbook._record_lending_rules([spell], whole_index=whole_index)
            conduit = spellbook._conduit
            if conduit is None:
                continue
            reached = [spell] if not whole_index else [
                member for member in map(spellbook._get_owned_spell, index.spells_in_index()) if member is not None
            ]
            conduit._conduit_ward._apply_lending(reached)

    def _apply_held_policies(self) -> None:
        """
        Give each conduit the one-way policy it was saved with, once every link, cluster and loan is back.

        Contract:
            - The last step of both load drivers, after the clusters and the contracts (borrow all among them), so
              that nothing replayed meets the policy that now forbids its direction (GitHub #575).
            - Goes through `set_new_policy`, so a recording world records what the conduit now has.

        Returns:
            None.

        Raises:
            RuntimeError: As `set_new_policy` raises; the load then tears down what it built.

        Threading:
            On the loading thread, after every level has run.
        """
        for conduit, policy in self._held_policies:
            conduit.set_new_policy(policy)

    def _replay_lesser_conduits(self, spellbook_id: str) -> None:
        """Reconstruct one Book's lesser tree after its root, bindings and selections.

        Contract:
            Both drivers enter through the shared per-Book unit. The validated
            order places parents first and coalesces supporting unnamed ancestors.
            Every scope gets a fresh id, empty Creations and the parent's shared
            Book through public create_lesser_conduit. Build tracking precedes
            further child work so any failure can unwind the complete subtree.
            Lesser policy is default by runtime contract and validated before replay.
        Args:
            spellbook_id: Recorded owner whose root is already live.
        Returns:
            None.
        Raises:
            ValueError: A name collides and skip_existing is disabled.
            RuntimeError: Public scope creation fails.
        """
        for conduit_id in self._conduit_replay_order.get(spellbook_id, []):
            payload = self._conduits[conduit_id]
            if ConduitHierarchy.role(payload) == "normal":
                continue
            configuration = ConduitHierarchy.configuration(payload)
            parent: Conduit = self._live_conduits[str(configuration["parent_conduit_id"])]
            name = cast(Optional[str], payload.get("conduit_name"))
            if self._skip_existing and name is not None and parent.get_conduit_cloud().has_conduit_name(name):
                self._report.add_shortfall("conduit", conduit_id, "lesser_name_taken_built_unnamed")
                name = None
            child = parent.create_lesser_conduit(name=name)
            self._record_built_unit("conduit", child)
            self._live_conduits[conduit_id] = child
            self._report.record_built("conduit")
            self._report.map_identity(conduit_id, child.id)

    def _book_bind_order(self, spellbook_id: str) -> List[str]:
        """
        Return one book's recorded bind order as its custody keys.

        Contract:
            The Book's bind_order names spell ids; each maps to this Book's own
            custody key (0.2.8214: under per-frame ids the key is
            "<spell_id>@<frame>", and another Book may hold the same spell id).

        Args:
            spellbook_id:
                Recorded book identity.

        Returns:
            List[str]:
                Custody keys in recorded bind order that still hold folded
                custody under this book; custody without a bind_order slot
                appends afterwards (deterministic, sorted).
        """
        payload = self._books.get(spellbook_id, {})
        ordered = [str(entry) for entry in list(payload.get("bind_order", []))]
        keys_by_spell: Dict[str, List[str]] = {}
        for store in (self._custody_active, self._custody_inactive):
            for custody_key, crystal in store.items():
                if crystal.get("spellbook_id") == spellbook_id:
                    keys_by_spell.setdefault(
                        self._recorded_spell_id(custody_key, crystal), []
                    ).append(custody_key)
        sequence: List[str] = []
        for spell_id in ordered:
            for custody_key in sorted(keys_by_spell.get(spell_id, [])):
                if custody_key not in sequence:
                    sequence.append(custody_key)
        owned = {
            custody_key
            for custody_keys in keys_by_spell.values()
            for custody_key in custody_keys
        }
        sequence.extend(sorted(owned.difference(sequence)))
        return sequence

    def _bind_one_active(
            self,
            spellbook_id: str,
            spellbook: Any,
            custody_key: str,
            crystal: Dict[str, object],
    ) -> None:
        """
        Replay one ACTIVE bind from its custody payload.

        Contract:
            Forward ordered disposal names through normal book composition.
            Record a changed spell_id (the code moved since the record) before
            resolving dependent staged members, and report a binding the receiving
            Book rebuilt differently (record 4.3.0).
            Preserve recorded capability; only legacy absence defaults to True.
            Replay a managed spell's recorded options (record 4.2.0), so it
            rebinds with its own options and spell id.
            The spell id comes from the payload, the custody key names
            shortfalls, and identities map per Book (0.2.8214).

        Args:
            spellbook_id:
                Recorded Book identity (translation and index owner edge).
            spellbook:
                The live rebuilt Spellbook.
            custody_key:
                The folded custody key (the spell id, or "<spell_id>@<frame>");
                the replayed spell_id follows the target's code, the receiving
                policy its binding.
            crystal:
                The folded custody payload.

        Returns:
            None.
        """
        spell_id = self._recorded_spell_id(custody_key, crystal)
        target = self._hydrate_target(custody_key, crystal)
        if target is None:
            return
        new_spell_id = spellbook.bind(
            spell=target,
            existence=str(crystal.get("existence_name", "unique")),
            permissions=str(crystal.get("permissions_name", "create")),
            spellframe=self._hydrate_spellframe(custody_key, crystal),
            binding_name=crystal.get("binding_name"),
            disposal_method_names=list(
                crystal.get("disposal_method_names", [])
            ) or None,
            profile=str(crystal.get("profile_family", "general")),
            resolvable=crystal.get("resolvable", True),
            **SpellCrystal.managed_bind_options(crystal),
        )
        self._report.record_built("spell_active")
        self._map_spell_identity(spellbook_id, spell_id, new_spell_id)
        live_spell = spellbook.find_spell_by_spell_id(new_spell_id)
        self._record_binding_change(custody_key, crystal, live_spell)
        recorded_index_id = self._index_id_for_member(spellbook_id, spell_id)
        if recorded_index_id is not None and live_spell is not None:
            self._report.map_identity(
                recorded_index_id, live_spell.spell_index.id
            )
            # Before conjure wires the consumers: what the index had served, a removed version's class among it.
            live_spell.spell_index._remember_recorded_classes(
                self._indexes.get(recorded_index_id, {}).get("served_classes", [])
            )
        if live_spell is not None:
            self._take_recorded_rules(
                spellbook, live_spell, crystal, self._indexes.get(recorded_index_id, {}),
            )

    def _bind_one_staged(
            self,
            spellbook_id: str,
            spellbook: Any,
            conduit: Optional[Any],
            custody_key: str,
            crystal: Dict[str, object],
    ) -> None:
        """
        Replay one STAGED member onto its live index anchor.

        Contract:
            Retain the ordered recorded names, map a changed spell_id before the
            selection stage resolves this exact parked member, and report a
            binding the receiving Book rebuilt differently (record 4.3.0).
            Preserve the parked version's own resolution capability and, for a
            managed version, its own recorded options (record 4.2.0).
            The anchor index is found within this Book, the custody key names
            shortfalls, and identities map per Book (0.2.8214).

        Args:
            spellbook_id:
                Recorded Book identity (translation and index owner edge).
            spellbook:
                The live rebuilt Spellbook.
            conduit:
                The live conduit hosting `bind_inactive`.
            custody_key:
                The folded custody key (the spell id, or "<spell_id>@<frame>");
                the replayed spell_id follows the target's code, the receiving
                policy its binding.
            crystal:
                The folded custody payload.

        Returns:
            None.
        """
        spell_id = self._recorded_spell_id(custody_key, crystal)
        if conduit is None:
            self._report.add_shortfall(
                "spell_crystal", custody_key,
                "staged_member_requires_conduit_none_recorded",
            )
            return
        recorded_index_id = self._index_id_for_member(spellbook_id, spell_id)
        anchor = self._live_index_for(spellbook, recorded_index_id)
        if anchor is None:
            self._report.add_shortfall(
                "spell_crystal", custody_key,
                "staged_member_anchor_index_not_rebuilt: {0}".format(
                    recorded_index_id
                ),
            )
            return
        target = self._hydrate_target(custody_key, crystal)
        if target is None:
            return
        new_spell_id = conduit.bind_inactive(
            spell=target,
            spell_index=anchor,
            existence=str(crystal.get("existence_name", "unique")),
            permissions=str(crystal.get("permissions_name", "create")),
            spellframe=self._hydrate_spellframe(custody_key, crystal),
            binding_name=crystal.get("binding_name"),
            disposal_method_names=list(crystal.get("disposal_method_names", [])) or None,
            profile=str(crystal.get("profile_family", "general")),
            resolvable=crystal.get("resolvable", True),
            **SpellCrystal.managed_bind_options(crystal),
        )
        self._map_spell_identity(spellbook_id, spell_id, new_spell_id)
        # The exact lookup (0.2.8253) answers the parked version itself.
        parked_spell = spellbook.find_spell_by_spell_id(new_spell_id)
        self._record_binding_change(custody_key, crystal, parked_spell)
        self._report.record_built("spell_staged")
        if parked_spell is not None:
            index_id = self._index_id_for_member(spellbook_id, spell_id)
            self._take_recorded_rules(
                spellbook, parked_spell, crystal, {} if index_id is None else self._indexes.get(index_id, {}),
            )

    def _enforce_selections(
            self,
            spellbook_id: str,
            spellbook: Any,
            conduit: Optional[Any],
    ) -> None:
        """
        Notch rebuilt indexes whose live selection diverges from record.

        Contract:
            Translate changed bind identities and resolve the exact owned member,
            including parked members, rather than the index's active projection.
            Translation is this Book's own (0.2.8214).

        Args:
            spellbook_id:
                Recorded book identity (index owner edge).
            spellbook:
                The live rebuilt Spellbook.
            conduit:
                The live conduit hosting `notch_spell`.

        Returns:
            None.
        """
        for index_id, payload in self._indexes.items():
            if payload.get("spellbook_id") != spellbook_id:
                continue
            selected = payload.get("selected_spell_id")
            if selected is None:
                continue
            # Unchanged content IDs need no translation entry.
            live_selected_id = self._translate_spell(spellbook_id, str(selected))
            anchor = self._live_index_for(spellbook, index_id)
            if anchor is None or anchor.selected_spell_id == live_selected_id:
                continue
            if conduit is None:
                self._report.add_shortfall(
                    "spell_index", index_id,
                    "selection_requires_conduit_none_recorded",
                )
                continue
            live_spell = spellbook._get_owned_spell(live_selected_id)
            if live_spell is None:
                self._report.add_shortfall(
                    "spell_index", index_id,
                    "recorded_selection_not_rebuilt: {0}".format(selected),
                )
                continue
            conduit.notch_spell(spell_index=anchor, spell=live_spell)
            self._report.record_built("selection_notch")

    def _map_spell_identity(
            self,
            spellbook_id: str,
            spell_id: str,
            new_spell_id: str,
    ) -> None:
        """
        Internal

        Record one Book's recorded-to-live spell identity.

        Contract:
            - A changed id goes to the report's identity map (as before) and to
              the per-Book translation; an unchanged id needs neither. A spell_id
              changes only with the target's code, never with the receiving
              policy (EPIC-2026-10-18-spell_identity_is_the_code).
            - Per Book (0.2.8214): one spell id rebuilt in two Books may bind
              to two new ids, and each Book's references must follow its own.

        Args:
            spellbook_id:
                Recorded Book the bind replayed for.
            spell_id:
                Recorded spell id.
            new_spell_id:
                Id the live bind returned.

        Returns:
            None.
        """
        if new_spell_id == spell_id:
            return
        self._report.map_identity(spell_id, new_spell_id)
        self._spell_translation[(spellbook_id, spell_id)] = new_spell_id
        self._live_spell_ids[spell_id] = new_spell_id

    def _record_binding_change(
            self,
            custody_key: str,
            crystal: Dict[str, object],
            live_spell: Optional[Spell],
    ) -> None:
        """
        Internal

        Report one binding a replayed bind rebuilt differently from its record (record 4.3.0).

        Contract:
            - Compares the recorded `binding_hash` with the rebuilt spell's; a
              difference goes to `RestoreReport.record_binding_change`, never a
              shortfall or a raise - the receiving Book's policy is the rule.
            - A record older than 4.3.0 carries no binding hash and is not
              compared; a spell the bind did not leave findable is not compared.

        Args:
            custody_key:
                The folded custody key the bind replayed.
            crystal:
                The folded custody payload.
            live_spell:
                The Spell the replayed bind registered (active or parked), or None.

        Returns:
            None.
        """
        recorded = crystal.get("binding_hash")
        if not isinstance(recorded, str) or live_spell is None:
            return
        live = live_spell.binding_hash
        if live != recorded:
            self._report.record_binding_change(custody_key, recorded, live)

    def _translate_spell(self, spellbook_id: str, spell_id: str) -> str:
        """
        Internal

        Return the live id of one recorded spell id within one Book.

        Args:
            spellbook_id:
                Recorded Book whose rebuilt world is meant.
            spell_id:
                Recorded spell id.

        Returns:
            str: The live id; the recorded id when the bind kept it.
        """
        return self._spell_translation.get((spellbook_id, spell_id), spell_id)

    def _custody_of(self, custody_key: str) -> Dict[str, object]:
        """
        Internal

        Return the folded custody payload under one key, active or parked.

        Args:
            custody_key:
                The entry's record key.

        Returns:
            Dict[str, object]: The folded custody payload.

        Raises:
            KeyError: When neither store holds the key.
        """
        if custody_key in self._custody_active:
            return self._custody_active[custody_key]
        return self._custody_inactive[custody_key]

    def _duplicated_file_versions(self) -> List[List[str]]:
        """
        Internal

        Group the saved versions that one class of one file would give back more than once (#621).

        Contract:
            - A group holds the custody keys with one `SpellCrystal.file_target` in one scope of the spell ids in
              force: the process, or a frame under per-frame spell ids. Only groups of two or more are returned.
            - Only custody of a recorded Book counts, since no other is bound.
            - Actives come first, so a selected version leads its group.
            - Reads the folded custody and the Aether's regime; imports and changes nothing.

        Returns:
            List[List[str]]: The groups of custody keys.
        """
        from melder.aether.aether import Aether

        per_frame = not Aether().process_wide_unique_spell_ids
        groups: Dict[Tuple[str, str, str], List[str]] = {}
        for store in (self._custody_active, self._custody_inactive):
            for custody_key, crystal in store.items():
                target = SpellCrystal.file_target(crystal)
                if target is not None and crystal.get("spellbook_id") in self._books:
                    scope = self._custody_frame(crystal) if per_frame else ""
                    groups.setdefault((scope, *target), []).append(custody_key)
        return [custody_keys for custody_keys in groups.values() if len(custody_keys) > 1]

    def _settle_file_versions(self) -> None:
        """
        Internal

        Leave out, before any Book binds, the saved versions that a file can't give back (#621).

        Contract:
            - A file holds one version of a name, so one version of each group of `_duplicated_file_versions` is
              built: the one whose saved spell id is the id of what the file holds now, else the selected one.
            - Every other one is taken out of the folded custody, named in the report, and what named it goes to the
              one built (`_leave_version_out`).
            - A group whose first target can't be imported is left as it is. The report has said why for that version,
              and the others report as their own binds run.

        Threading:
            Runs on one thread, after the frames and before the first Book: the sequential driver's own stage, or a
            node of the parallel plan.

        Returns:
            None.
        """
        from melder.aether.aether import Aether
        from melder.aether.spellbook.bind.bind import Bind

        for custody_keys in self._duplicated_file_versions():
            first = custody_keys[0]
            target = self._hydrate_target(first, self._custody_of(first))
            if target is None:
                self._unhydratable_custody.add(first)
                continue
            live_id = Bind.spell_id_inspector(target, Aether()._installed_packages)
            kept_key = next(
                (key for key in custody_keys if self._recorded_spell_id(key, self._custody_of(key)) == live_id), first,
            )
            for custody_key in custody_keys:
                if custody_key != kept_key:
                    self._leave_version_out(custody_key, kept_key, live_id)

    def _leave_version_out(self, custody_key: str, kept_key: str, live_id: str) -> None:
        """
        Internal

        Take one version out of the load and point what named it at the version built from the file (#621).

        Contract:
            - Reported on the version: `version_left_out_file_holds_one: <module>.<qualname>`.
            - In its Book, its recorded id translates to `live_id`, so selections, loan reasons and cluster shares
              follow the version built. Its loans are handled by `_loans_of_built_versions`.
            - When it was its index's selection and the version built is parked on that index, that one moves to the
              actives and binds as the selected version, reported on the index:
              `selected_version_left_out_file_version_selected: <recorded id>`.

        Args:
            custody_key:
                The version to leave out.
            kept_key:
                The version of the same file class that is built.
            live_id:
                The spell id of what the file holds now.

        Returns:
            None.
        """
        was_selected = custody_key in self._custody_active
        crystal = (self._custody_active if was_selected else self._custody_inactive).pop(custody_key)
        kept = self._custody_of(kept_key)
        book_id = str(crystal.get("spellbook_id"))
        spell_id = self._recorded_spell_id(custody_key, crystal)
        kept_id = self._recorded_spell_id(kept_key, kept)
        same_book = book_id == str(kept.get("spellbook_id"))
        self._left_out_versions[(book_id, spell_id)] = kept_id if same_book else None
        self._spell_translation[(book_id, spell_id)] = live_id
        self._live_spell_ids[spell_id] = live_id
        self._report.add_shortfall(
            "spell_crystal", custody_key,
            "version_left_out_file_holds_one: {0}.{1}".format(
                crystal.get("root_module_name"), crystal.get("root_target_qualname"),
            ),
        )
        index_id = self._index_id_for_member(book_id, spell_id)
        if (
                was_selected and same_book and kept_key in self._custody_inactive
                and self._index_id_for_member(book_id, kept_id) == index_id
        ):
            self._custody_active[kept_key] = self._custody_inactive.pop(kept_key)
            self._report.add_shortfall(
                "spell_index", str(index_id), "selected_version_left_out_file_version_selected: {0}".format(spell_id),
            )

    def _index_id_for_member(self, spellbook_id: str, spell_id: str) -> Optional[str]:
        """
        Find the recorded index of one Book that holds one member SHA.

        Contract:
            Searches only the indexes the Book owns (0.2.8214: under per-frame
            ids another Book may hold an index with the same member id).

        Args:
            spellbook_id:
                Recorded Book identity (index owner edge).
            spell_id:
                Member spell SHA.

        Returns:
            Optional[str]:
                The recorded index ULID, or None when unrecorded.
        """
        for index_id, payload in self._indexes.items():
            if payload.get("spellbook_id") != spellbook_id:
                continue
            if spell_id in list(payload.get("member_spell_ids", [])):
                return index_id
            if payload.get("selected_spell_id") == spell_id:
                return index_id
        return None

    def _live_index_for(
            self,
            spellbook: Any,
            recorded_index_id: Optional[str],
    ) -> Optional[Any]:
        """
        Resolve one recorded index to its live rebuilt SpellIndex.

        Contract:
            Member lookup follows changed Spell IDs within the index's own Book
            (0.2.8214).
            Unchanged content IDs resolve directly; index identity is always translated.

        Args:
            spellbook:
                The live rebuilt Spellbook.
            recorded_index_id:
                Recorded index ULID (translated via the identity map).

        Returns:
            Optional[Any]:
                The live SpellIndex, or None when not rebuilt.
        """
        if recorded_index_id is None:
            return None
        live_index_id = self._report.translate(recorded_index_id)
        if live_index_id is None:
            return None
        recorded = self._indexes.get(recorded_index_id, {})
        book_id = str(recorded.get("spellbook_id"))
        selected = recorded.get("selected_spell_id")
        candidates = list(recorded.get("member_spell_ids", []))
        if selected is not None:
            candidates.insert(0, selected)
        for member_id in candidates:
            live_member_id = self._translate_spell(book_id, str(member_id))
            live_spell = spellbook.find_spell_by_spell_id(live_member_id)
            if live_spell is not None:
                if live_spell.spell_index.id == live_index_id:
                    return live_spell.spell_index
        return None

    def _replay_links(self) -> None:
        """
        Stage 7: re-establish links from each initiator's outbound edges.

        Contract:
            - Every edge replays through the PUBLIC link verb, except one that
              a sharing cluster made (`made_by_cluster`, #584), which replays
              through the cluster's own linking; either way the live ward
              mints a fresh Contract (fresh ULID) for each re-established
              edge, exactly like a user-initiated link.
            - Link identity mapping (S1, parallel_restore_ulid_identity
              lane): the folded contract twins already carry each recorded
              link's identity - `contract_id` with `conduit_a_id`
              (initiating side, ward-creation order) and `conduit_b_id`
              (target side) - so every rebuilt edge maps its recorded
              contract ULID to the fresh contract ULID the live ward
              minted. Recorded ids never enter the live world
              (never-rehydrate-ULIDs); they live only in the identity map.
            - The fresh contract id is read from the initiator ward's
              initiated index, the engine's existing identity seam pattern
              (the same posture as the `map_identity(..., conduit._id)`
              reads elsewhere in this engine).
            - Legacy tolerance: an edge with no folded contract twin
              (chains sealed before contract crystals existed, or an edge
              whose contract twin was evicted) still rebuilds; it simply
              gains no mapping entry. Nothing is under-built, so no
              shortfall is filed for the missing mapping.
            - A missing live target keeps today's honest behavior: the
              `link_target_not_rebuilt` shortfall is filed and the edge is
              skipped.

        Returns:
            None.
        """
        recorded_edge_contracts = self._recorded_edge_contract_lookup()
        for conduit_id, payload in self._conduits.items():
            for target_recorded_id in list(payload.get("link_targets", [])):
                self._replay_one_link(
                    conduit_id,
                    str(target_recorded_id),
                    recorded_edge_contracts,
                )

    def _recorded_edge_contract_lookup(self) -> Dict[Tuple[str, str], str]:
        """
        Build the folded link-identity lookup (shared by both drivers).

        Contract:
            (initiator_recorded_id, target_recorded_id) -> recorded
            contract ULID. `conduit_a` is the initiating side by
            ward-creation order (ward_a = initiator; see the
            crystallizer's contract twin emission, which records
            contract._ward_a._id as conduit_a_id).

        Returns:
            Dict[Tuple[str, str], str]: Detached edge -> contract map.
        """
        recorded_edge_contracts: Dict[Tuple[str, str], str] = {}
        for recorded_contract_id, contract_payload in self._contracts.items():
            recorded_edge_contracts[
                (
                    str(contract_payload.get("conduit_a_id")),
                    str(contract_payload.get("conduit_b_id")),
                )
            ] = recorded_contract_id
        return recorded_edge_contracts

    def _replay_one_link(
            self,
            conduit_id: str,
            target_recorded_id: str,
            recorded_edge_contracts: Dict[Tuple[str, str], str],
    ) -> None:
        """
        Re-establish ONE outbound link edge (per-entity unit; both drivers).

        Contract:
            - Missing initiator: silent skip (its book unit already
              reported the build failure surface); missing target files
              the honest `link_target_not_rebuilt` shortfall.
            - A link that a sharing cluster made (#584) is made again by
              `ConduitWard._link_for_cluster`, also for a `block_all` member,
              and keeps the cluster's name, so that a leave ends it.
            - S1 identity law: the recorded contract ULID (when the folded
              contract twin exists for this edge) maps onto the fresh
              contract the live ward minted; legacy edges rebuild without
              a mapping entry and without shortfall noise.

        Args:
            conduit_id:
                Recorded initiator conduit identity.
            target_recorded_id:
                Recorded target conduit identity.
            recorded_edge_contracts:
                The folded edge -> contract lookup
                (`_recorded_edge_contract_lookup`).

        Returns:
            None.
        """
        initiator = self._live_conduits.get(conduit_id)
        if initiator is None:
            return
        target = self._live_conduits.get(target_recorded_id)
        if target is None:
            self._report.add_shortfall(
                "conduit", conduit_id,
                "link_target_not_rebuilt: {0}".format(
                    target_recorded_id
                ),
            )
            return
        recorded = self._contracts.get(recorded_edge_contracts.get((conduit_id, target_recorded_id), ""), {})
        cluster_name = recorded.get("made_by_cluster")
        if cluster_name is not None:
            # A sharing cluster made it, so it's linked again whatever a member's policy says (#584).
            with initiator.transaction("link", conduits=[initiator, target]):
                if not initiator._conduit_ward._link_for_cluster(target, str(cluster_name)):
                    self._report.add_shortfall(
                        "conduit", conduit_id,
                        "cluster_link_left_out: {0}".format(target_recorded_id),
                    )
                    return
        # A `block_all` conduit takes part in no contract (#422) unless it whitelists something (#569). A load is
        # all-or-nothing, so a link that an older version let through is left out and named, rather than failing it.
        elif self._takes_no_contract(initiator) or self._takes_no_contract(target):
            self._report.add_shortfall(
                "conduit", conduit_id,
                "link_left_out_block_all: {0}".format(target_recorded_id),
            )
            return
        else:
            initiator.link(target)
        self._report.record_built("link")
        # S1 identity surface: translate the recorded contract ULID
        # onto the fresh contract this link just minted, so links
        # are locatable through the identity map like every other
        # identity-bearing unit (and addressable as graph nodes by
        # the parallel-restore planner).
        recorded_contract_id = recorded_edge_contracts.get(
            (conduit_id, target_recorded_id)
        )
        if recorded_contract_id is not None:
            fresh_contract_id = (
                initiator._conduit_ward._initiated_index.get(
                    target._id
                )
            )
            if fresh_contract_id is not None:
                self._report.map_identity(
                    recorded_contract_id, str(fresh_contract_id)
                )

    def _replay_clusters(self) -> None:
        """
        Stage 8: regroup recorded clusters (members; leader reported).

        Contract:
            - First cut restores cluster existence + membership through the
              frame ConduitCloud; recorded leaders and explicit share
              entries are REPORTED (auto-share on join covers the shareable
              spells; leader election is a runtime act).

        Returns:
            None.
        """
        for cluster_id, payload in self._clusters.items():
            self._replay_one_cluster(cluster_id, payload)

    def _replay_one_cluster(
            self,
            cluster_id: str,
            payload: Dict[str, object],
    ) -> None:
        """
        Regroup ONE recorded cluster (per-entity unit; both drivers).

        Contract:
            Identical semantics to the historical stage loop body:
            existence + membership restore through the frame ConduitCloud,
            recorded leaders and explicit share entries REPORTED, and the
            S1 skip lane reuses an existing same-name cluster honestly.
            A cluster that shares everything (#584) is made so again, takes a
            `block_all` member, and joins its members over the links already
            replayed, making none; what it can't share is reported as
            `not_shared`.
            Clusters are independent of one another; the parallel driver
            runs one unit per cluster behind its member books' barriers, and a
            sharing cluster's behind its members' links.

        Args:
            cluster_id:
                Recorded cluster identity.
            payload:
                The folded cluster twin payload.

        Returns:
            None.
        """
        cluster_name = payload.get("cluster_name")
        frame_name = str(payload.get("frame_name", "default"))
        if cluster_name is None:
            self._report.add_shortfall(
                "cluster", cluster_id, "recorded_cluster_has_no_name"
            )
            return
        frame = self._frame_to_build_in(frame_name)
        # NOTE (public_cloud_seams 2026-07-12): the documented
        # private seam here retired - the frame now exposes a public
        # conduit_cloud accessor and the cloud a has_cluster_name
        # probe.
        cloud = frame.conduit_cloud
        if (
            self._skip_existing
            and cloud.has_cluster_name(str(cluster_name))
        ):
            # S1 skip lane: the live world already owns this cluster;
            # REUSE it - recorded members join the existing cluster
            # below, and the reuse is reported honestly (not counted
            # as built).
            self._report.add_shortfall(
                "cluster", cluster_id, "cluster_existed_members_joined"
            )
        else:
            cloud.create_cluster(
                str(cluster_name), share_everything=bool(payload.get("share_everything", False)),
                share_by=str(payload.get("share_by", "indexes")),
            )
            self._report.record_built("cluster")
        share_everything = cloud.get_cluster(str(cluster_name)).share_everything
        # What members shared by hand is recorded before they join, so that each join lends it (#599).
        self._replay_hand_shares(cluster_id, cloud.get_cluster(str(cluster_name)), payload)
        for member_recorded_id in list(
                payload.get("member_conduit_ids", [])
        ):
            member = self._live_conduits.get(str(member_recorded_id))
            if member is None:
                self._report.add_shortfall(
                    "cluster", cluster_id,
                    "member_not_rebuilt: {0}".format(
                        member_recorded_id
                    ),
                )
                continue
            if member.policy is Policies.block_all and not share_everything:
                # A `block_all` conduit joins no default cluster (#422); an older version could record one as a member.
                self._report.add_shortfall(
                    "cluster", cluster_id,
                    "member_left_out_block_all: {0}".format(member_recorded_id),
                )
                continue
            # A sharing cluster borrows all again over the saved links and makes no other (#584).
            for line in cloud._add_conduit_to_cluster(member, str(cluster_name), link_members=False):
                self._report.add_shortfall("cluster", cluster_id, "not_shared: {0}".format(line))
            self._report.record_built("cluster_member")
        if payload.get("leader_conduit_id") is not None:
            self._report.add_shortfall(
                "cluster", cluster_id,
                "leader_election_is_runtime_act_not_replayed",
            )
        # A save from before 6.5 doesn't say which shares were made by hand, so only what the cluster shares by
        # itself is sure to come back: one honest signal per cluster.
        entries = cast(List[Dict[str, object]], payload.get("shared_spells", []))
        unsure = [entry for entry in entries if "spell_ids" not in entry]
        if unsure:
            self._report.add_shortfall(
                "cluster", cluster_id,
                "shared_entries_recorded_auto_share_governs: "
                "{0}".format(len(unsure)),
            )

    def _replay_hand_shares(self, cluster_id: str, cluster: Any, payload: Dict[str, object]) -> None:
        """
        Record again on a rebuilt cluster what its members had shared by hand (#599).

        Contract:
            - The owner, its index and the spell ids are translated to the rebuilt ones. An entry whose owner or index
              wasn't rebuilt is named in the report.
            - Records only; each member's join lends it.

        Args:
            cluster_id: The recorded cluster identity, for the report.
            cluster: The rebuilt cluster.
            payload: The folded cluster twin payload.

        Returns:
            None.
        """
        for entry in cast(List[Dict[str, object]], payload.get("shared_spells", [])):
            spell_ids = cast(List[str], entry.get("spell_ids", []))
            if not spell_ids:
                continue
            recorded_owner = str(entry.get("owner_conduit_id"))
            owner = self._live_conduits.get(recorded_owner)
            index = None if owner is None else self._live_index_for(owner._spellbook, str(entry.get("index_id")))
            if owner is None or index is None:
                self._report.add_shortfall(
                    "cluster", cluster_id, "shared_by_hand_not_rebuilt: {0}".format(entry.get("index_id")),
                )
                continue
            book_id = str(self._conduits.get(recorded_owner, {}).get("spellbook_id"))
            cluster.add_shared_spell(owner.id, index)
            for spell_id in spell_ids:
                cluster.add_hand_share(owner.id, self._translate_spell(book_id, str(spell_id)), index)

    def _replay_contracts(self) -> None:
        """
        Stage 9 (LAST): re-grant recorded contract details.

        Contract:
            - A contract of a `block_all` conduit, and a loan asked as `block`, are left out and named in the
              report (0.2.8371, GitHub #422).
            - Detail spell_ids follow the recorded-to-live translation when a
              replayed bind returned another spell_id (its code moved since the
              record), within the granting conduit's Book (0.2.8214); unchanged
              spell_ids remain direct. Conduit endpoints
              translate through the existing identity map.
            - Ward record truth: a plain detail lives in the map of the
              side that OWNS the spell ("initiated" via the link-time
              bulk grant, "received" via the borrow verb, which files
              under the owner per the ward eligibility check). Either way
              the PEER is the borrower, and the live re-grant verb is
              borrower-called naming the owner - so EVERY detail replays
              as peer._add_spell_to_contract(conduit=owning_side), Melder's own
              call, which the frame's contract switch doesn't refuse, inside a
              borrower-opened link-transaction window.
            - A loan is asked for once with each reason it was recorded with, its ids translated
              (`_live_reason`, GitHub #548): a pull by hand, a dependency of a pulled root, and a cluster's mark.
              So a leave, the end of a cluster or the taking back of a root takes it back as before the save.
              Until #548 every loan loaded as one made by hand.
            - Replayed details re-record as "received" regardless of the
              original label; the relationship is identical, the label
              drift is a documented first-cut tolerance.
            - Index subscriptions are REPORTED in this cut (their heads
              re-form when index links re-grant through the live notch
              fan-out; explicit index re-subscription lands with the
              chain-integrity lane).

        Returns:
            None.
        """
        for contract_id, payload in self._contracts.items():
            self._replay_one_contract(contract_id, payload)

    def _live_reason(self, reason: str) -> Optional[str]:
        """
        Internal

        Rewrite one recorded reason of a loan with this load's ids.

        Contract:
            - A reason is the spell_id that asked (a pull by hand asks for itself, a dependency's loan for the root
              it was pulled with), or a cluster's mark, `cluster:<name>:<owner conduit id>:<spell id>`.
            - A spell id is translated when a replayed bind returned another one; a mark's conduit id to the id of
              the rebuilt conduit.

        Args:
            reason: The reason as the record holds it.

        Returns:
            Optional[str]: The reason with live ids, or None for a mark whose conduit wasn't rebuilt.
        """
        if reason.startswith("cluster:"):
            # The name may hold a colon; the two ids at the end don't.
            prefix, owner_id, spell_id = reason.rsplit(":", 2)
            owner = self._live_conduits.get(owner_id)
            if owner is None:
                return None
            return f"{prefix}:{owner.id}:{self._live_spell_ids.get(spell_id, spell_id)}"
        return self._live_spell_ids.get(reason, reason)

    def _replay_one_contract(
            self,
            contract_id: str,
            payload: Dict[str, object],
    ) -> None:
        """
        Re-grant ONE recorded contract's details (per-entity unit; both
        drivers).

        Contract:
            Identical semantics to the historical stage loop body: detail
            re-grants run borrower-called inside link-transaction windows;
            changed Spell IDs translate to the actual rebuilt bind identities;
            endpoint absence files the honest shortfall; index
            subscriptions are reported (first cut). A loan that the loaded
            lender no longer lends, such as a blocked version recorded on a
            link (D90), is left out and named. Borrow all (#565) is switched on
            again after the loans: a loan that only borrow all had made is not
            asked for on its own, and the lender's spells are lent again as it
            lends them now. Contracts are
            independent of one another; the parallel driver runs one unit
            per contract behind its endpoints' (and link's) barriers.
            A contract with a loan whose two sides aren't linked gets its
            link first (`_link_for_saved_loans`), and a contract saved as
            made by a pull is marked so again (GitHub #579).

        Args:
            contract_id:
                Recorded contract identity.
            payload:
                The folded contract twin payload.

        Returns:
            None.
        """
        side_a = self._live_conduits.get(
            str(payload.get("conduit_a_id"))
        )
        side_b = self._live_conduits.get(
            str(payload.get("conduit_b_id"))
        )
        if side_a is None or side_b is None:
            self._report.add_shortfall(
                "contract", contract_id,
                "endpoint_not_rebuilt",
            )
            return
        if self._takes_no_contract(side_a) or self._takes_no_contract(side_b):
            # The link of a `block_all` conduit was left out, so there is nothing to lend over (#422).
            self._report.add_shortfall("contract", contract_id, "contract_left_out_block_all")
            return
        relinked = self._link_for_saved_loans(side_a, side_b, payload)
        for granter, granter_key, details_key in (
                (side_a, "conduit_a_id", "details_a"),
                (side_b, "conduit_b_id", "details_b"),
        ):
            # Detail spell ids translate within the granting side's Book
            # (0.2.8214: one spell id may be rebuilt in several Books).
            granter_book_id = str(
                self._conduits.get(str(payload.get(granter_key)), {}).get("spellbook_id")
            )
            hand_index_ids = self._hand_index_ids(payload, details_key)
            cluster_index_ids = self._cluster_index_ids(payload, details_key)
            for detail in self._loans_of_built_versions(
                    contract_id, granter_book_id, list(payload.get(details_key, [])),
            ):
                # The map holder OWNS the spell (both detail labels);
                # the peer borrowed it. The live verb is borrower-
                # called naming the owner (the ward eligibility check
                # demands the `conduit` argument own the spell).
                borrower = side_b if granter is side_a else side_a
                recorded_spell_id = str(detail.get("spell_id"))
                live_spell_id = self._translate_spell(granter_book_id, recorded_spell_id)
                permissions = str(detail.get("permissions", "create")).lower()
                if permissions == Permissions.block.value:
                    # Nobody can ask for `block` (#422); an older version could, so the loan is left out.
                    self._report.add_shortfall(
                        "contract", contract_id,
                        "loan_asked_as_block_left_out: {0}".format(live_spell_id),
                    )
                    continue
                # Every reason that the loan was recorded with is asked for again, so that it's taken back as
                # before the save (#548). A loan without a recorded reason is asked for as one made by hand, and so
                # is a version of a SpellIndex borrowed by hand. Borrow all's own loans come back when it is
                # switched on again (#565).
                sources = [str(reason) for reason in cast(List[object], detail.get("sources", []))]
                recorded_reasons = [reason for reason in sources if not BorrowAllWay.is_mark(reason)]
                if not sources and str(detail.get("index_id")) in cluster_index_ids:
                    # A version that only a cluster's share brought over its index; its join lends it again (#599).
                    continue
                if not recorded_reasons and (not sources or str(detail.get("index_id")) in hand_index_ids):
                    recorded_reasons = [recorded_spell_id]
                reasons = [reason for reason in map(self._live_reason, recorded_reasons) if reason is not None]
                if not reasons:
                    continue
                lent = granter._spellbook._get_owned_spell(live_spell_id)
                if lent is not None and granter._conduit_ward._permission_for_version(
                        lent, Permissions(permissions),
                ) is None:
                    self._report.add_shortfall(
                        "contract", contract_id,
                        "loan_blocked_left_out: {0}".format(live_spell_id),
                    )
                    continue
                with borrower.transaction(
                        "link", conduits=[borrower, granter]
                ):
                    for reason in reasons:
                        # Melder's own call: `disable_contract_mutation` refuses the program's, not a load (#482).
                        borrower._add_spell_to_contract(
                            spell_id=live_spell_id,
                            conduit=granter,
                            permissions=permissions,
                            root_spell_id=reason,
                        )
                self._report.record_built("contract_detail")
        for granter, borrower, borrow_key in ((side_a, side_b, "borrow_all_a"), (side_b, side_a, "borrow_all_b")):
            for switched in list(payload.get(borrow_key, [])):
                self._switch_borrow_all_on(contract_id, granter, borrower, switched)
        for details_key, subscriptions_key in (("details_a", "index_details_a"), ("details_b", "index_details_b")):
            for subscription in list(
                    payload.get(subscriptions_key, [])
            ):
                sources = [str(reason) for reason in subscription.get("sources", [])]
                if sources and all(BorrowAllWay.is_mark(reason) or reason.startswith("cluster:") for reason in sources):
                    # A cluster's join and borrow all make theirs again.
                    continue
                self._report.add_shortfall(
                    "contract", contract_id,
                    "index_subscription_reported_not_replayed: "
                    "{0}".format(subscription.get("index_id")),
                )
        # A save without the key is an older one, where only a link this load had to make is a pull's for certain.
        if bool(payload.get("made_by_a_pull", relinked)):
            side_a._conduit_ward._mark_made_by_a_pull(side_b)

    def _loans_of_built_versions(
            self,
            contract_id: str,
            book_id: str,
            details: List[Dict[str, object]],
    ) -> List[Dict[str, object]]:
        """
        Internal

        Return one side's loans with each loan of a left-out version made of the version built instead (#621).

        Contract:
            - A loan of a version that wasn't left out is returned as it is.
            - A left-out version's loan is returned as a loan of the version built, with its own permissions and
              reasons, unless the side already lends that version, whose own loan then stands for both.
            - A loan whose version built is another Book's is dropped and named:
              `loan_of_left_out_version: <recorded id>`.

        Args:
            contract_id:
                Recorded contract identity, for the report.
            book_id:
                Recorded Book that owns the lent versions.
            details:
                The side's recorded loans.

        Returns:
            List[Dict[str, object]]: The loans to ask for.
        """
        lent = {
            str(detail.get("spell_id")) for detail in details
            if (book_id, str(detail.get("spell_id"))) not in self._left_out_versions
        }
        loans: List[Dict[str, object]] = []
        for detail in details:
            spell_id = str(detail.get("spell_id"))
            if (book_id, spell_id) not in self._left_out_versions:
                loans.append(detail)
                continue
            kept_id = self._left_out_versions[(book_id, spell_id)]
            if kept_id is None:
                self._report.add_shortfall("contract", contract_id, "loan_of_left_out_version: {0}".format(spell_id))
            elif kept_id not in lent:
                lent.add(kept_id)
                loans.append({**detail, "spell_id": kept_id})
        return loans

    def _link_for_saved_loans(self, side_a: Conduit, side_b: Conduit, payload: Dict[str, object]) -> bool:
        """
        Link two conduits that have a saved loan and no saved link (GitHub #579).

        Contract:
            - The links step has made every saved link by now, so a loan without one is from a world an older version
              saved: a pull started the link and recorded nothing, and a later borrow recorded the loan.
            - `side_a`, which the contract names as the side that linked, links again.
            - Does nothing for a contract with no loan and no borrow all, and for two conduits that are linked.

        Args:
            side_a: The conduit that started the saved contract's link.
            side_b: The other side.
            payload: The folded contract twin payload.

        Returns:
            bool: True when the link was made here.

        Raises:
            RuntimeError: As `Conduit.link` raises; the load then tears down what it built.
        """
        if not any(payload.get(key) for key in ("details_a", "details_b", "borrow_all_a", "borrow_all_b")):
            return False
        if side_b in side_a.get_links():
            return False
        side_a.link(side_b)
        self._report.record_built("link")
        return True

    @staticmethod
    def _hand_index_ids(payload: Dict[str, object], details_key: str) -> Set[str]:
        """
        The recorded ids of one side's SpellIndexes that were borrowed by hand, borrow all aside.

        Args:
            payload: The folded contract twin payload.
            details_key: "details_a" or "details_b"; its subscriptions are read.

        Returns:
            Set[str]: The recorded index ids.
        """
        subscriptions = payload.get("index_{0}".format(details_key), [])
        return {
            str(subscription.get("index_id")) for subscription in list(subscriptions)
            if not subscription.get("sources")
            or any(not BorrowAllWay.is_mark(str(reason)) and not str(reason).startswith("cluster:")
                   for reason in subscription.get("sources", []))
        }

    @staticmethod
    def _cluster_index_ids(payload: Dict[str, object], details_key: str) -> Set[str]:
        """
        The recorded ids of one side's SpellIndexes that only clusters and borrow all followed (#599).

        Args:
            payload: The folded contract twin payload.
            details_key: "details_a" or "details_b"; its subscriptions are read.

        Returns:
            Set[str]: The recorded index ids.
        """
        subscriptions = payload.get("index_{0}".format(details_key), [])
        return {
            str(subscription.get("index_id")) for subscription in list(subscriptions)
            if subscription.get("sources")
            and any(str(reason).startswith("cluster:") for reason in subscription.get("sources", []))
            and all(BorrowAllWay.is_mark(str(reason)) or str(reason).startswith("cluster:")
                    for reason in subscription.get("sources", []))
        }

    def _switch_borrow_all_on(
            self,
            contract_id: str,
            granter: Conduit,
            borrower: Conduit,
            switched: Dict[str, object],
    ) -> None:
        """
        Switch one recorded way of borrow all on again, lender to borrower (#565).

        Args:
            contract_id: The recorded contract, for the report.
            granter: The rebuilt lender.
            borrower: The rebuilt borrower.
            switched: The recorded row: `way` and `permissions`.

        Returns:
            None. A way that can't be switched on is left out and named.
        """
        try:
            with borrower.transaction("link", conduits=[borrower, granter]):
                # Melder's own call, as for a loan: a frame that disables contract mutation still loads (#482).
                borrower._conduit_ward._borrow_all(
                    BorrowAllWay(str(switched.get("way"))),
                    conduit=granter,
                    permissions=str(switched.get("permissions")),
                )
        except RuntimeError as error:
            self._report.add_shortfall("contract", contract_id, "borrow_all_left_out: {0}".format(error))
            return
        self._report.record_built("borrow_all")

    def _hydrate_target(
            self,
            custody_key: str,
            crystal: Dict[str, object],
    ) -> Optional[Any]:
        """
        Rebuild one bind target from its recorded module coordinates.

        Contract:
            - Only "hydratable" custody (class/function roots) imports;
              replay_required and synthetic roots become shortfalls.
            - Import/attr failures become shortfalls, never partial binds.
            - A key that `_settle_file_versions` couldn't import answers
              None without a second shortfall (#621).

        Args:
            custody_key:
                The folded custody key (shortfall key); its spell id anchors
                the module-world rebuild lanes (0.2.8214).
            crystal:
                The folded custody payload.

        Returns:
            Optional[Any]:
                The live class/function target, or None (shortfall filed).
        """
        if custody_key in self._unhydratable_custody:
            return None
        spell_id = self._recorded_spell_id(custody_key, crystal)
        if str(crystal.get("rebindability")) != "hydratable":
            self._report.add_shortfall(
                "spell_crystal", custody_key,
                "replay_required_target_kind: {0}".format(
                    crystal.get("root_target_kind")
                ),
            )
            return None
        if str(crystal.get("root_module_kind")) == "synthetic_module":
            # Loader chain M3: rebuild the recorded synthetic module world
            # first, then hydrate through the normal import lane below.
            if not self._rebuild_synthetic_world(spell_id, crystal):
                return None
        module_name = str(crystal.get("root_module_name"))
        qualname = str(crystal.get("root_target_qualname"))
        try:
            return self._import_qualified_target(module_name, qualname)
        except Exception as error:
            # S2 physical custody: an ABSENT user source tree is the one
            # failure retained text may heal. Rebuild only retained
            # modules whose backing file is GONE (the live file always
            # wins), then retry the normal import lane exactly once.
            if self._rebuild_user_world(spell_id, crystal):
                try:
                    return self._import_qualified_target(
                        module_name, qualname
                    )
                except Exception as retry_error:
                    error = retry_error
            self._report.add_shortfall(
                "spell_crystal", custody_key,
                "hydration_failed ({0}.{1}): {2}".format(
                    module_name, qualname, error
                ),
            )
            return None

    def _hydrate_spellframe(
            self,
            custody_key: str,
            crystal: Dict[str, object],
    ) -> Optional[Any]:
        """
        Rebuild one bind's spellframe as the kind it was recorded with.

        Contract:
            - Recorded kind "contract" (record 4.1.0): import the Protocol by its
              recorded coordinates (`spellframe_module`, `spellframe_qualname`)
              through the normal import lane and return the class, so the rebound
              spell is a contract member again and Protocol-typed consumers resolve
              as they did in the recorded world. A failed import files a shortfall
              (`spellframe_contract_hydration_failed`) and returns the recorded
              NAME, which binds the spell as a category: it still exists and is
              addressable by name, and the report says what was lost.
            - Any other kind, and a record older than 4.1.0 (no kind), returns the
              recorded name (or None for a bare binding) exactly as before.

        Args:
            custody_key:
                The folded custody key (shortfall anchor).
            crystal:
                The folded custody payload.

        Returns:
            Optional[Any]: A Protocol class, a string label, or None.
        """
        name = crystal.get("spellframe_name")
        if str(crystal.get("spellframe_kind")) != "contract":
            return name
        module_name = str(crystal.get("spellframe_module"))
        qualname = str(crystal.get("spellframe_qualname"))
        try:
            return self._import_qualified_target(module_name, qualname)
        except Exception as error:
            # Best-effort by contract: the frame degrades to its name and the
            # ledger carries the cause; the spell itself is still rebuilt.
            self._report.add_shortfall(
                "spell_crystal", custody_key,
                "spellframe_contract_hydration_failed ({0}.{1}): {2}; "
                "bound as the category {3!r}".format(
                    module_name, qualname, error, name
                ),
            )
            return name

    @staticmethod
    def _import_qualified_target(module_name: str, qualname: str) -> Any:
        """
        Import one module and walk the recorded qualname to the target.

        Args:
            module_name:
                Canonical module to import (normal import lane).
            qualname:
                Dotted attribute path from the module to the bind target.

        Returns:
            Any: The live class/function target.

        Raises:
            Exception: Any import or attribute-walk failure (the caller
                owns shortfall reporting and the retained-source retry).
        """
        module = importlib.import_module(module_name)
        target: Any = module
        for part in qualname.split("."):
            target = getattr(target, part)
        return target

    def _rebuild_synthetic_world(
            self,
            spell_id: str,
            crystal: Dict[str, object],
    ) -> bool:
        """
        Rebuild one custody crystal's recorded synthetic modules (M3).

        Purpose:
            Synthetic modules have no files - their recorded source IS the
            truth. This lane reconstructs each recorded module through the
            SyntheticModule lifecycle (construct -> register in the import
            registry -> publish to sys.modules -> execute source) so the
            normal importlib hydration lane can then resolve the bind
            target exactly like a file-backed module.

        Contract:
            - Parents build before children (module-name dot depth order).
            - Modules already present in sys.modules are SKIPPED
              (idempotent across custody crystals sharing dependencies).
            - A text runs only when it matches its recorded SHA256; another
              one files "kept_source_not_run_hash_mismatch: <module>" and
              ends this world, as a failed build does.
            - Every module this run builds rides _built_stack for the
              all-or-nothing teardown (SyntheticModule.cleanup unpublishes
              and unregisters).
            - Pre-M3 payloads (no synthetic_module_sources key) keep the
              historic honest shortfall.

        Args:
            spell_id:
                Custody identity (shortfall anchor).
            crystal:
                The folded custody payload.

        Returns:
            bool: True when the module world is ready for import.
        """
        from melder.crystallizer.synthetic_module import SyntheticModule

        sources = dict(crystal.get("synthetic_module_sources", {}))
        if not sources:
            self._report.add_shortfall(
                "spell_crystal", spell_id,
                "synthetic_root_recorded_without_sources_pre_m3",
            )
            return False
        for module_name in sorted(
                sources.keys(), key=lambda name: (name.count("."), name)
        ):
            if module_name in sys.modules:
                continue
            payload = dict(sources[module_name])
            if not SyntheticModule.source_matches(
                    str(payload.get("source_text", "")), str(payload.get("source_sha256", "")),
            ):
                self._report.add_shortfall(
                    "spell_crystal", spell_id, "kept_source_not_run_hash_mismatch: {0}".format(module_name),
                )
                return False
            try:
                parent_name = payload.get("parent_name")
                module = SyntheticModule(
                    module_name=module_name,
                    spell_crystal_id=str(
                        payload.get("spell_crystal_id", spell_id)
                    ),
                    source_text=str(payload.get("source_text", "")),
                    source_sha256=str(payload.get("source_sha256", "")),
                    binding_signature=str(
                        payload.get("binding_signature", "")
                    ),
                    parent_name=(
                        str(parent_name) if parent_name else None
                    ),
                    is_package=bool(payload.get("is_package", False)),
                )
                module.register_in_import_registry()
                module.publish_to_sys_modules()
                module.execute_source()
            except Exception as error:
                self._report.add_shortfall(
                    "spell_crystal", spell_id,
                    "synthetic_module_rebuild_failed ({0}): {1}".format(
                        module_name, error
                    ),
                )
                return False
            self._record_built_unit("synthetic_module", module)
            self._report.record_built("synthetic_module")
        return True

    def _rebuild_user_world(
            self,
            spell_id: str,
            crystal: Dict[str, object],
    ) -> bool:
        """
        Make ABSENT user modules importable from retained source text (S2).

        Purpose:
            Opt-in physical custody's restore half: when a fresh pod
            lacks the user source tree, the retained
            `user_module_sources` payloads are registered as
            SyntheticModules behind Melder's import finder, after which the
            ordinary import lane resolves the bind target like any other
            module. A kept module runs when something imports it (GitHub
            #539).

        Contract:
            - THE LIVE FILE ALWAYS WINS: a retained module whose recorded
              backing path still exists on disk is NEVER rebuilt from
              text (drift is the preflight's warning, not this lane's
              override). Modules already in sys.modules are skipped.
            - Every registered module rides _built_stack for
              all-or-nothing teardown; every kept one files the honest
              shortfall "user_module_kept_ready_from_retained_source".
            - Returns True only when at least one module was registered
              (the caller retries the import lane exactly once).
            - Payloads without retention (pre-S2 or retention-off) return
              False untouched - byte-identical legacy behavior.

        Args:
            spell_id:
                Custody identity (shortfall anchor).
            crystal:
                The folded custody payload.

        Returns:
            bool: True when a retry of the import lane is warranted.
        """
        # NOTE (spell_index_graft 2026-07-12): the mechanics moved to the
        # shared user_world_rebuild lane so the GraftRunner rebuilds
        # identically against live hosts; the engine keeps its
        # all-or-nothing built-stack + report semantics via callbacks.
        from melder.crystallizer.crystal_loader_system.user_world_rebuild import (
            rebuild_absent_user_modules,
        )

        def _on_built(module: Any) -> None:
            self._record_built_unit("synthetic_module", module)
            self._report.record_built("synthetic_module")

        def _on_shortfall(reason: str) -> None:
            self._report.add_shortfall("spell_crystal", spell_id, reason)

        return rebuild_absent_user_modules(
            spell_id, crystal, _on_built, _on_shortfall
        )

    def _teardown_built(self) -> None:
        """
        Take back what this run has built, newest first.

        Contract:
            - Ends what the run has built, its frames included, and switches Nexus and MutationResearch off again
              (GitHub #517). What was there before the run is never ended.
            - The settings that stage 1 gave to an Aether without any stay (`_replay_aether_configuration`).
            - Best-effort per unit (teardown must reach the bottom of the
              stack even when one cleanup raises); the run's failure is the
              caller-visible error, not teardown noise.

        Returns:
            None.
        """
        while self._built_stack:
            _kind, take_back = self._built_stack.pop()
            try:
                take_back()
            except Exception:
                # Best-effort by contract: the original stage error is the
                # signal; teardown noise must not mask it.
                continue
        self._live_books.clear()
        self._live_conduits.clear()
        self._held_policies.clear()
