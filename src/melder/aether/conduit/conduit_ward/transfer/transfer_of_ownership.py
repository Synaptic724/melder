import threading
from functools import partial
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Collection,
    Dict,
    List,
    Optional,
    Set,
    Tuple,
    cast,
    ClassVar,
)



# Melder imports
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.existence.existence import Existence
from melder.utilities.helpers.ulid_factory import new_ulid
from melder.utilities.synchronization.safeguard import SafeGuard
from melder.aether.conduit.conduit_ward.contract.detail_reason import DetailReason
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import SpellStateChangeReason
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import IncidentSeverity
if TYPE_CHECKING:
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.conduit.conduit_cluster import ConduitCluster
    from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
    from melder.aether.conduit.conduit_ward.contract.contract import Contract
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_control_manager import ChangeControlManager
    from melder.aether.aether import Aether
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import SpellSystemState
    from melder.utilities.logger.safe_logger import SafeLogger


class TransferOfOwnership(Cleanable):
    """
    Control-plane helper that migrates a spell's SpellIndex between conduit owners.

    This class is the implementation behind dynamic spell ownership transfer.
    It keeps the high-risk parts of the move in one place so the runtime can
    treat transfer as an explicit control-plane operation rather than an ad hoc
    series of spellbook edits.

    The transfer lifecycle has two phases:

    - `preflight()` performs a read-only inventory of the SpellIndex, its
      borrowers, its dependent spell ids, and any creation/existence state that
      will be affected.
    - `execute()` performs the actual migration by temporarily disabling the
      SpellIndex, flipping the canonical registry/spellbook ownership under lock,
      reconciling contracts/clusters, and then leaving the impacted state
      gated/dirty so later validation phases can rebuild a truthful runtime
      view.

    Accepted spellspace boundary:
    - Transfer moves canonical SpellIndex ownership plus conduit-owned runtime
      state only.
    - Live spellspace-local request objects are intentionally excluded.
    - If the SpellIndex of a spellspace-scoped spell is transferred while an old source
      `SpellSpace` still exists, that old request object may become stale and
      must be cleaned as request-local state; ownership transfer does not try
      to preserve or rehome it.

    The object also owns rollback bookkeeping, change-intent registration, and
    incident reporting so transfer failures do not silently strand the runtime
    in a half-moved state. Since 0.2.8332 that holds for its rollback too: an
    undo step that fails is reported - on the error the transfer re-raises, in
    one ERROR line and in the transfer's incident - instead of being dropped
    (C11 of GitHub #209). Since 0.2.8355 (GitHub #475) the undo gives things back
    in the order in which they depend on each other: the spell to its old owner,
    then each borrower's link and share as they were, then the cluster shares.

    Thread-safety:
        The registry/spellbook ownership flip is protected by `SafeGuard`.
        Broader cleanup and post-flip repair flows rely on the locks and
        invariants provided by the subsystems they call into.

    Threading:
        The canonical flip runs under `SafeGuard` so no resolver can observe a
        half-moved registry. Everything outside that window delegates to the
        locks of the subsystems it calls; this class adds no second lock order
        of its own, which is what keeps it free of deadlock risk against
        `ConduitWard` and the change-control plane.

    Lifecycle / Cleanup:
        Single-use and Cleanable: one instance drives one transfer. It owns
        rollback bookkeeping for the duration, so it must not be reused across
        transfers - a second run would inherit the first run's undo state.
        Whoever makes one cleans it up before its own call returns, also when the
        transfer failed (0.2.8355, GitHub #490): the ward for the real transfer,
        `_transfer_owned_dependencies` for each dependency's, and the Conduit for
        its read-only look ahead. The cleanup empties the preflight summary, so a
        caller that hands the plan on copies it first.

    Registration:
        MELDER KERNEL - guarded. Constructed by `Conduit.transfer_spell_ownership(...)`;
        never user-instantiated and never bindable.

    Subsystem Context:
        The heaviest control-plane operation in the conduit package and the
        only one that rewrites OWNERSHIP rather than relationships.
        `ConduitWard` grants and revokes access to a spell or SpellIndex someone else owns;
        this class changes who the owner IS. That is why it reconciles wards,
        clusters, and creations rather than living inside any one of them.

    System Context:
        The two-phase shape is the whole safety argument. `preflight()` is
        strictly read-only, so the full blast radius - borrowers, dependent
        spell ids, affected creations - is known BEFORE anything mutates. Only
        then does `execute()` disable the SpellIndex, flip ownership under guard,
        and leave the impacted state gated/dirty so later validation phases
        rebuild a truthful view rather than trusting a mid-move snapshot.
        Leaving state DIRTY on purpose is the counterintuitive part: the
        transfer deliberately does not repair the resolution graph itself,
        because it cannot know which consumers are mid-resolution. It marks and
        defers, and meld-time lazy revalidation does the rebuild under the
        per-spell lock.
        The spellspace exclusion documented above follows the same honesty
        rule as `ConduitMeld`'s refusal: a live request-local object CANNOT be
        rehomed correctly, so the contract says plainly that it goes stale and
        must be cleaned as request state, rather than pretending to move it.
        Transfer is dynamic-mode only - like linking, severing, and upgrade, it
        rewires the graph after conjure, which an automatic-mode world forbids.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Control-plane helper that migrates a spell's SpellIndex between conduit
        owners. Melder kernel machinery: read it to understand the runtime, do not drive it
        directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_source_spellbook",
        "_target_spellbook",
        "_aether",
        "_frame_name",
        "_preflight_summary",
        "source_conduit",
        "target_conduit",
        "spell",
        "move_creations",
        "include_dependencies",
        "force_unshare",
        "invalidate_after_transfer",
        "mark_dependencies_dirty",
        "_change_control_manager",
        "_incident_manager",
        "_rollback_actions",
        "_op_id",
        "_logger",
    ]

    def __init__(
        self,
        *,
        source_conduit: Conduit,
        target_conduit: Conduit,
        spell: Spell,
        move_creations: bool = False,
        include_dependencies: bool = False,
        force_unshare: bool = True,
        invalidate_after_transfer: bool = True,
        mark_dependencies_dirty: bool = False,
    ):
        """
        Initialize one ownership-transfer operation.

        The constructor captures both the source/target endpoints and the
        policy choices that define how aggressive the move should be. Those
        options decide whether existing instances are carried to the target or
        left out of the transfer (taken out of the source store, not disposed),
        whether owned dependencies move with the root spell, whether existing
        shares are force-unshared or repointed, and whether impacted indexes
        should remain gated after the move so validation reruns before normal
        resolution resumes.

        Args:
            source_conduit: Conduit that currently owns the spell's SpellIndex.
            target_conduit: Conduit that should become the new owner.
            spell: Spell object, spell id, or `SpellIndex` identifying the
                SpellIndex to move.
            move_creations: When true, move the index members' instances from the
                source conduit's store into the target's (`_move_creations`);
                when false, take the active member's instances out of the
                source store without moving or disposing them
                (`_teardown_creations`). The public verbs default to True
                (0.2.8239) and always pass the value; this constructor keeps
                False as its own default for direct construction.
            include_dependencies: When true, transfer the owned dependencies' indexes
                with the root instead of requiring the target side to resolve
                them independently.
            force_unshare: When true, remove outward shares/borrowers instead of
                trying to repoint them at the new owner.
            invalidate_after_transfer: When true, leave the moved SpellIndex and
                impacted conduits gated/dirty so the runtime revalidates phases
                before reuse.
            mark_dependencies_dirty: If dependencies are not moved, mark their
                indexes dirty so stale downstream state is not reused.

        Ownership:
            Borrows the source conduit's SafeLogger (`_logger`), as the conduit's
            ward does, for the failure path's ERROR line (0.2.8332, C11 of GitHub
            #209); it never cleans it.

        Returns:
            None.
        """
        super().__init__()
        self.source_conduit: Conduit = source_conduit
        self.target_conduit: Conduit = target_conduit
        self.spell: Spell = spell
        self.move_creations: bool = move_creations
        self.include_dependencies: bool = include_dependencies
        self.force_unshare: bool = force_unshare
        self.invalidate_after_transfer: bool = invalidate_after_transfer
        self.mark_dependencies_dirty: bool = mark_dependencies_dirty

        self._lock: threading.RLock = threading.RLock()
        self._source_spellbook: Spellbook = self.source_conduit._spellbook
        self._target_spellbook: Spellbook = self.target_conduit._spellbook
        self._aether: Aether = self._source_spellbook._aether
        self._frame_name: str = self.source_conduit._aetheric_frame_name
        self._preflight_summary: Dict[str, Any] = {}
        change_control_manager = self._aether._get_change_control_manager(
            self._frame_name
        )
        if change_control_manager is None:
            raise RuntimeError(
                "Aether did not provide a ChangeControlManager for ownership transfer."
            )
        self._change_control_manager: ChangeControlManager = change_control_manager
        self._incident_manager: IncidentManager = self._aether._get_incident_manager(self._frame_name)
        self._rollback_actions: List[Callable[[], object]] = []
        self._op_id: str = new_ulid()
        self._logger: SafeLogger = self.source_conduit._logger


    def cleanup(self) -> None:
        """
        Release transfer-owned runtime references and permanently retire this helper.

        Contract:
            - Idempotent: repeated calls are safe after `_cleaned` flips.
            - Clears mutable rollback/preflight containers under the transfer
              lock first, then drops high-level references afterward.
            - Does not cleanup source/target conduits or managers because this
              helper only borrows them.

        Returns:
            None.
        """
        if self.is_cleaned:
            return

        with self._lock:
            if self.is_cleaned:
                return
            self._cleaned = True
            self._cleanup_components()

        self._cleanup_core()

    def _cleanup_components(self) -> None:
        """
        Clear mutable transfer bookkeeping under the helper lock.
        """
        if self._preflight_summary is not None:
            self._preflight_summary.clear()
        if self._rollback_actions is not None:
            self._rollback_actions.clear()

    def _cleanup_core(self) -> None:
        """
        Drop high-level borrowed references after cleanup bookkeeping completes.
        """
        del self.source_conduit
        del self.target_conduit
        del self.spell
        del self.move_creations
        del self.include_dependencies
        del self.force_unshare
        del self.invalidate_after_transfer
        del self.mark_dependencies_dirty
        del self._aether
        del self._frame_name
        del self._source_spellbook
        del self._target_spellbook
        del self._preflight_summary
        del self._change_control_manager
        del self._incident_manager
        del self._rollback_actions
        del self._op_id
        del self._lock
        # Borrowed from the source conduit, never cleaned here; the reference goes last.
        del self._logger


    # ------------------------------------------------------------------
    # Preflight
    # ------------------------------------------------------------------
    def preflight(self) -> Dict[str, Any]:
        """
        Build a read-only transfer plan for the requested SpellIndex.

        Preflight does not mutate ownership. Its job is to prove the basic
        invariants first, then capture the runtime surface that `execute()`
        will have to reconcile: borrowers, dependencies, creations, and the
        rollback snapshot needed to unwind a partially completed move.

        Returns:
            Dict[str, Any]: Structured summary containing the resolved spell
            identity, source/target conduit ids, borrower descriptors,
            dependency spell ids, creation/existence details, transfer options,
            operation id, and the rollback snapshot captured from the current
            runtime state.
        Raises:
            RuntimeError: If dynamic-mode or ownership invariants fail, if the
                transfer keeps the loans and the new owner couldn't lend to a
                borrower (`refuse_unreachable_borrowers`), or if the transfer was
                requested without dependency migration even though the target
                side cannot resolve the current dependencies.
        """
        self.check_cleaned()
        self._assert_dynamic_mode()
        spell_obj = self._resolve_spell()
        self._assert_ownership(spell_obj)
        self._preflight_summary = self._build_preflight_summary(spell_obj)
        self.refuse_unreachable_borrowers(spell_obj)
        self._record_change_intent(self._preflight_summary)
        if not self.include_dependencies and not self._deps_resolvable_on_target(self._preflight_summary["dependencies"]):
            raise RuntimeError("Dependencies are not resolvable on target; set include_dependencies=True or fix target.")
        return self._preflight_summary

    def refuse_taken_places(self, spell_obj: Spell) -> None:
        """
        Raise when an arriving object would need a place that is taken at the target.

        Purpose:
            A transfer never replaces an object (D71, GitHub #458). So it looks before the transaction starts, while
            nothing has changed yet, and says what to do about it.

        Contract:
            - Looks at every version of the spell, active and parked, because all of them move. With
              `include_dependencies`, also at each dependency that comes along.
            - A place is taken when both stores have an object under the same key. That can happen with a
              `unique_per_conduit`, and with a `unique` whose parked version was left behind by an earlier transfer
              with `move_creations=False`.
            - Looks at nothing when the objects don't move: without `move_creations`, and for a
              `unique_per_conduit_lineage`. The objects of a cluster and of a SpellSpace are in no conduit's store.
            - Reads only. A build that is still running can take a place later, so the store looks again as the
              objects arrive (`Creations.restore_spell_creations`).

        Args:
            spell_obj: The active spell of the index that is about to move.

        Raises:
            RuntimeError: When a place is taken. Names the version, and the ways out.

        Returns:
            None.
        """
        self.check_cleaned()
        if not self.move_creations:
            return
        arriving = self.source_conduit._creations
        present = self.target_conduit._creations
        for spell in self._moving_spells(spell_obj):
            if spell.existence is Existence.unique_per_conduit_lineage:
                continue
            for member_id in spell.spell_index.spells_in_index():
                if arriving.taken_places(member_id) & present.taken_places(member_id):
                    raise RuntimeError(self._describe_taken_place(spell, member_id))

    def refuse_while_objects_are_out(self, spell_obj: Spell) -> None:
        """
        Raise when a managed spell would leave its pool behind while one of its objects is out.

        Purpose:
            Without `move_creations`, the new owner starts with an empty pool, and the old one stays behind. An object
            that is still out could then get into a pool that hasn't built it, and that one would lend out more than
            its limit. So everything has to be back first (D74, GitHub #519). The transfer is refused before its
            transaction starts, while nothing has changed yet.

        Contract:
            - Looks at the pool of every version of the spell, active and parked, and counts what is out of all of
              them together. With `include_dependencies`, also at each dependency that comes along.
            - Looks at nothing with `move_creations`: then the pool moves too, and what is out goes back into it.
            - Goes by two numbers of each pool: how many objects are alive, and how many are idle. So an object that
              was lost counts as out for good. And an object that a pool took in without having built it hides one that
              is out of that pool.
            - Reads only. A meld that is still running can take an object afterwards.

        Args:
            spell_obj: The active spell of the index that is about to move.

        Raises:
            RuntimeError: When an object is out. Names the spell, how many are out, and both ways on.

        Returns:
            None.
        """
        self.check_cleaned()
        if self.move_creations:
            return
        creations = self.source_conduit._creations
        for spell in self._moving_spells(spell_obj):
            out = 0
            for member_id in spell.spell_index.spells_in_index():
                pool = creations.get_managed_quantity(member_id)
                if pool is not None:
                    out += max(0, pool.count - pool.idle_count)
            if out:
                raise RuntimeError(
                    f"Cannot transfer ownership of managed spell '{spell.spell_name}' without its objects "
                    f"(move_creations=False) while any of them is out. Still out: {out}. Nothing has changed. Either "
                    f"give them back, by leaving their `with` block or with ReleaseManagedSpell().release(obj), and "
                    f"transfer again; or transfer with move_creations=True. Then the pool moves too, and they can go "
                    f"back into it later."
                )

    def refuse_unreachable_borrowers(self, spell_obj: Spell) -> None:
        """
        Refuse, before anything moves, a borrower of the moved spell that the new owner couldn't lend to (#552).

        Contract:
            - Only when the loans are kept (`force_unshare=False`); the default ends them, and asks nothing.
            - Looks at every version of the index and at an index loan; with `include_dependencies`, at the borrowers of
              the dependencies that move along, too.
            - A borrower needs a new loan when it pulled one itself, or when its cluster would lend to it from the new
              owner. A missing link is made as the old one was, so its policies are asked here.
            - Names every borrower that can't be reached, and why. Nothing has changed.

        Args:
            spell_obj: The spell the transfer would move.

        Raises:
            RuntimeError: When at least one borrower can't be reached.
        """
        self.check_cleaned()
        if self.force_unshare:
            return
        refused = self._unreachable_borrowers(spell_obj)
        if self.include_dependencies:
            for dependency_id in self._enumerate_dependencies(spell_obj):
                dependency = self._owned_dependency_spell(dependency_id)
                if dependency is not None:
                    refused.extend(self._unreachable_borrowers(dependency))
        if refused:
            raise RuntimeError(
                f"Cannot transfer spell {spell_obj.spell_name!r} keeping its loans: {self.target_conduit.name!r} can't "
                f"lend to {', '.join(refused)}. Nothing was changed. Change those policies, or transfer with "
                "force_unshare=True, which ends the loans."
            )

    def _unreachable_borrowers(self, spell_obj: Spell) -> List[str]:
        """
        Name the borrowers of one index that the new owner couldn't lend to, with why.

        Args:
            spell_obj: The active spell of the index.

        Returns:
            List[str]: One entry per borrower: its name and the reason. Empty when all can be reached.
        """
        source_ward = self.source_conduit._conduit_ward
        index = spell_obj.spell_index
        versions = tuple(index.spells_in_index())
        cluster_receivers = self._cluster_members_that_get_it(index)
        found: List[str] = []
        for contract in list(source_ward._contracts.values()):
            if not (any(contract._shares_unless_cleaned(version) for version in versions)
                    or contract._lends_index_unless_cleaned(source_ward, index.id)):
                continue
            try:
                borrower = contract._get_peer(source_ward)._conduit
                if borrower._cleaned or borrower._id == self.target_conduit._id:
                    continue
                if not self._needs_a_new_loan(contract, source_ward, index, borrower._id in cluster_receivers):
                    continue
            except AttributeError:
                # The borrower's root is ending, and takes its loan with it.
                continue
            why = self._why_unreachable(borrower, borrower._id in source_ward._initiated_index)
            if why is not None:
                found.append(f"{borrower.name!r} ({why})")
        return found

    def _cluster_members_that_get_it(self, index: SpellIndex) -> Set[str]:
        """
        Name the members that a cluster would lend the moved index to from the new owner.

        Args:
            index: The index.

        Returns:
            Set[str]: The members of the old owner's clusters that lend the index, listed or as a cluster spell over
            their switches, and have the new owner as a member.
        """
        cloud = self._get_source_conduit_cloud()
        source = self.source_conduit
        active = source._spellbook.spells.get(index)
        cluster_spell = active is not None and source._conduit_ward._is_cluster_spell(active)
        members: Set[str] = set()
        for name in cloud.get_clusters_for_conduit(source._id):
            cluster = cloud.get_cluster(name)
            lends = index in cluster.get_shared_spells().get(source._id, set()) or (
                cluster_spell and not cluster.share_everything
            )
            if lends and self.target_conduit._id in cluster.get_members():
                members.update(cluster.get_members())
        return members

    @staticmethod
    def _needs_a_new_loan(
            contract: Contract, source_ward: ConduitWard, index: SpellIndex, gets_it_from_cluster: bool,
    ) -> bool:
        """
        Tell whether a borrower would be lent to by the new owner.

        Args:
            contract: The borrower's contract with the old owner.
            source_ward: The old owner's ward, under which the contract keeps what it lends.
            index: The moved index.
            gets_it_from_cluster: Whether a cluster would lend to this borrower from the new owner.

        Returns:
            bool: True for an index link or a version that the borrower asked for itself, and for a cluster's loan
            that the cluster would make again.
        """
        index_detail = contract._get_index_detail_map(source_ward).get(index.id)
        if index_detail is not None and (gets_it_from_cluster or any(
                not reason.startswith("cluster:") for reason in index_detail.sources
        )):
            return True
        details = contract._get_detail_map(source_ward)
        for version in index.spells_in_index():
            detail = details.get(version)
            if detail is None or (not detail.sources and index_detail is not None):
                # Nothing, or a version that the index link brought, which is judged above.
                continue
            if gets_it_from_cluster or not detail.sources or any(
                    not root.startswith("cluster:") for root in detail.sources
            ):
                return True
        return False

    def _why_unreachable(self, borrower: Conduit, linked_by_owner: bool) -> Optional[str]:
        """
        Say why the new owner couldn't lend to a borrower, asking only what a new link would ask.

        Args:
            borrower: The borrowing conduit.
            linked_by_owner: Whether the old owner made the link, so that the new owner would make the new one.

        Returns:
            Optional[str]: The reason, or None when it can be lent to.
        """
        target = self.target_conduit
        target_ward = target._conduit_ward
        if target_ward._policy == Policies.block_all:
            return f"{target.name!r} is block_all"
        if target_ward._find_contract(borrower) is not None:
            return None
        starter, taker = (target, borrower) if linked_by_owner else (borrower, target)
        if starter._conduit_ward._policy == Policies.inbound_only:
            return f"{starter.name!r} is inbound_only and starts no link"
        if taker._conduit_ward._policy == Policies.outbound_only:
            return f"{taker.name!r} is outbound_only and takes no link"
        return None

    def _owned_dependency_spell(self, dependency_id: str) -> Optional[Spell]:
        """
        Resolve a dependency to the spell that a transfer of it would move.

        Contract:
            - A dependency spell_id names the version the root was compiled against; its index is moved whole, so the
              answer is the spell the index has active in the source Book. The version is resolved through
              `get_spell_by_spell_id` (active or parked), then its index.

        Args:
            dependency_id: A dependency spell_id from preflight.

        Returns:
            Optional[Spell]: The active spell, or None when the source doesn't own the dependency or its index has no
            active spell.

        Raises:
            Exception: Whatever the lookups raise; `_transfer_owned_dependencies` passes over it.
        """
        member = self.source_conduit.get_spell_by_spell_id(dependency_id, self._frame_name)
        index = member._spell_index_unless_cleaned() if member is not None else None
        if index is None:
            return None
        book = self._source_spellbook
        with book._lock:
            spell = book._spells.get(index)
        if spell is None or spell._owner_conduit_id != self.source_conduit._id:
            return None
        return spell

    def _moving_spells(self, spell_obj: Spell) -> List[Spell]:
        """
        Return the spells that a transfer moves: the spell itself, and its dependencies that come along.

        Contract:
            - A direct dependency comes along with `include_dependencies`, when the source conduit owns it. The others
              stay where they are.
            - Every version of a spell moves with it, so a caller that asks about objects goes through its index.
            - Reads only.

        Args:
            spell_obj: The active spell of the index that is about to move.

        Returns:
            List[Spell]: The spell first, then the dependencies.
        """
        moving = [spell_obj]
        if self.include_dependencies:
            for dep_id in self._enumerate_dependencies(spell_obj):
                dep_spell = self.source_conduit.get_spell_by_spell_id(dep_id, self._frame_name)
                if dep_spell is not None and dep_spell._owner_conduit_id == self.source_conduit._id:
                    moving.append(dep_spell)
        return moving

    def _describe_taken_place(self, spell: Spell, member_id: str) -> str:
        """
        Say which place is taken, and how the caller gets on.

        Contract:
            Names only purges that work: the source owns every version and always reaches its own object. The target
            reaches its own only while it borrows that version, and never for a `unique`, which only the owner purges.

        Args:
            spell: The spell that can't move.
            member_id: The version whose place is taken.

        Returns:
            str: The error's text.
        """
        source_ward = self.source_conduit._conduit_ward
        contract = self.target_conduit._conduit_ward._find_contract_by_id(self.source_conduit._id)
        borrows = contract is not None and contract._check_if_exists(source_ward, member_id)
        purge = f"purge(spell_id='{member_id}')"
        ways = f"call {purge} on conduit '{self.source_conduit._id}', which closes the arriving one, and transfer again"
        if borrows and spell.existence is not Existence.unique:
            ways += (
                f"; or call {purge} on conduit '{self.target_conduit._id}', which closes its own, and transfer again"
            )
        return (
            f"Cannot transfer ownership of spell '{spell.spell_name}': conduit '{self.target_conduit._id}' has an "
            f"object of version '{member_id}' already, and the arriving one needs the same place "
            f"({spell.existence.name}). A transfer never replaces an object, and nothing has changed. Either {ways}; "
            f"or transfer with move_creations=False. Then the target keeps its own, and nobody closes the one of the "
            f"old owner any more, unless it's purged there first."
        )

    def _build_preflight_summary(self, spell_obj: Any) -> Dict[str, Any]:
        """
        Build the pure preflight summary for one transfer candidate.

        Purpose:
            Produce the structured transfer plan payload without mutating any
            external control-plane state. This is the planning-only helper used
            both by `preflight()` and by transaction strategies that need the
            same participant/dependency/creation inventory before admission.

        Contract:
            - Does not record pending-change intent.
            - Does not emit incidents.
            - Does not mutate spellbooks, conduits, contracts, clusters, or
              registry state.
            - Returns the same structural shape later persisted into
              `self._preflight_summary` by `preflight()`.

        Args:
            spell_obj:
                Resolved live spell object owned by the source conduit.

        Returns:
            Dict[str, Any]:
                Structured pure preflight summary for the candidate transfer.
        """
        self.check_cleaned()
        return {
            "spell_id": spell_obj.spell_id,
            "spell_index": spell_obj.spell_index,
            "source": self.source_conduit._id,
            "target": self.target_conduit._id,
            "borrowers": self._enumerate_borrowers(
                spell_obj.spell_id, tuple(spell_obj.spell_index.spells_in_index()), spell_obj.spell_index.id,
            ),
            "dependencies": self._enumerate_dependencies(spell_obj),
            "creations": self._enumerate_creations(spell_obj),
            "op_id": self._op_id,
            "cluster_members_without_it": [],
            "options": {
                "move_creations": self.move_creations,
                "include_dependencies": self.include_dependencies,
                "force_unshare": self.force_unshare,
                "invalidate_after_transfer": self.invalidate_after_transfer,
                "mark_dependencies_dirty": self.mark_dependencies_dirty,
            },
            "snapshot": self._snapshot_current_state(spell_obj),
        }

    # ------------------------------------------------------------------
    # Execute
    # ------------------------------------------------------------------
    def execute(self) -> None:
        """
        Perform the ownership migration described by the current preflight.

        The method intentionally separates the minimal ownership flip from the
        larger cleanup/repair surface:

        1. disable the SpellIndex so callers cannot resolve it mid-transfer
        2. end the target's own loan of the spell, which it is going to own
        3. flip the canonical registry and spellbook ownership under lock
        4. reconcile conduit-owned creations and contracts/clusters: with
           `force_unshare` every loan of the spell ends, an index loan's and a
           parked version's too (#557); without it every loan moves to the new
           owner. In both modes what a cluster lent is taken back and lent
           again from the new owner, when that one is a member (#552, #559)
        5. look up which conduits the transfer concerns, while everything can
           still be taken back
        6. move the dependencies along, or mark them dirty. Each one moves with a
           transfer of its own, which the rollback can't take back, so only
           plain marks may follow. Until 0.2.8369 step 5 was part of step 7, and when
           it failed, the spell went back and its dependencies stayed with the
           target (GitHub #546)
        7. leave the SpellIndex gated/dirty or simply re-enable it according to
           the constructor options. The marks come last, because a meld at the
           target that came before a dependency was refused, and they undo that

        Scope note:
            Step 4 does not move spellspace-local request objects. Those remain
            owned by any already-live source `SpellSpace` surfaces and are
            intentionally outside ownership-transfer continuity.

        If any step fails, rollback handlers attempt to restore a coherent
        runtime view, the SpellIndex is lifted back to a safe gated state, and the
        incident/change-control systems are notified.

        When the rollback is incomplete - an undo step raised, or the target Book
        still owns one of the index's versions afterwards - the failure says so
        (C11 of GitHub #209, 0.2.8332; until then an undo failure was dropped):
        the error re-raised carries one note naming the failed undo steps, the
        versions left in the target Book and, for a parked one, the repair; one
        ERROR line says the same through the source conduit's logger; and the
        transfer's incident lists them, at critical severity when a version was
        left behind. A rollback that undoes everything adds none of this.

        Raises:
            Exception: Re-raises the underlying transfer failure after rollback
                and incident recording have been attempted - always the original
                error object, with a note when its rollback was incomplete.

        Returns:
            None.
        """
        self.check_cleaned()
        summary = self._preflight_summary or self.preflight()
        spell_obj = self._resolve_spell()

        try:
            # Hard block resolution during transfer
            self._mark_lineage_disabled(spell_obj.spell_index)

            # The target's own loan of the spell ends before the flip, in both modes: it is going to own the spell
            # (#552). The link it may take with it is noted first, for a cluster that lends back to the old owner.
            with SafeGuard(self.source_conduit._lock, self.target_conduit._lock):
                old_owner_link = self._link_from_old_owner()
                self._unshare_target_conduit_contract(spell_obj)

            # Minimal critical section: flip registry + spellbooks
            with SafeGuard(self.source_conduit._lock, self.target_conduit._lock):
                self._flip_registry_and_spellbooks(spell_obj)
                self._migrate_inactive_members(spell_obj)

            # Creations. unique_per_conduit_lineage instances are resolver-relative:
            # one per lineage root, stored in the RESOLVING conduit's creations
            # (`caller_creations._root_creations`), never the binding owner's. They
            # are not the owner's to move, so ownership transfer flips only the
            # canonical binding and leaves every per-root instance where it was
            # resolved (the source keeps its instance; the target builds its own on
            # first resolve). The move/teardown helpers assume owner-bound storage,
            # so they are skipped for lineage regardless of `move_creations`.
            if spell_obj.existence is Existence.unique_per_conduit_lineage:
                pass
            elif self.move_creations:
                self._move_creations(spell_obj)
            else:
                self._teardown_creations(spell_obj)

            # Contracts/clusters: what a cluster lent is taken back first, so that the loans left to end or move are
            # the borrowers' own, and it's lent from the new owner after, in both modes (#559, #599).
            cluster_shares = self._take_back_cluster_shares(spell_obj)
            if self.force_unshare:
                self._end_index_loans(summary["borrowers"], spell_obj)
                for version in spell_obj.spell_index.spells_in_index():
                    self._unshare_everywhere(
                        summary["borrowers"],
                        self._version_spell(spell_obj, version),
                    )
            else:
                self._repoint_borrowers(summary["borrowers"], spell_obj)
            self._lend_cluster_shares(spell_obj, summary, cluster_shares, old_owner_link)

            # Who is concerned is looked up before the dependencies move. The look goes over every root of the frame,
            # and can fail. Once the dependencies have moved, nothing can be taken back any more (GitHub #546).
            concerned: Set[str] = (
                self._find_concerned_conduits(spell_obj=spell_obj, summary=summary)
                if self.invalidate_after_transfer else set()
            )

            # Dependencies
            if self.include_dependencies:
                self._transfer_owned_dependencies(summary["dependencies"])
            elif self.mark_dependencies_dirty:
                self._dirty_dependencies(summary["dependencies"])

            # After successful transfer, move the SpellIndex back to gated/dirty so validation can clear it.
            if self.invalidate_after_transfer:
                self._gate_transfer_impacts(spell_obj=spell_obj, conduit_ids=concerned)
                # The arrival, for the target Book: who waits there, and what takes the class, is judged anew
                # (GitHub #210, #531).
                self._target_spellbook._mark_for_change(arrived=[spell_obj])
            else:
                self._lift_disable(spell_obj.spell_index, gated=True)
            # The departure, for the source Book, with its lock free: what took the class is judged anew (#531).
            self._source_spellbook._mark_for_change(departed=[spell_obj])
        except Exception as exc:
            # On failure, lift the hard-disable but leave it gated for safety. Every undo step runs, and what the
            # rollback could not undo is kept and reported, never dropped (C11 of GitHub #209, 0.2.8332).
            rollback_failures = self._rollback()
            self._lift_disable(spell_obj.spell_index, gated=True)
            try:
                left_in_target = self._versions_left_in_target(spell_obj.spell_index)
            except Exception as check_error:  # best-effort report: the original error must stay the one raised
                left_in_target = []
                rollback_failures.append(
                    f"TransferOfOwnership._versions_left_in_target: {type(check_error).__name__}: {check_error}"
                )
            if rollback_failures or left_in_target:
                self._report_incomplete_rollback(exc, summary, rollback_failures, left_in_target)
            self._record_incident(summary, exc, rollback_failures, left_in_target)
            raise
        else:
            self._clear_change_intent(spell_obj.spell_index)
            # Record re-anchor: ownership transfer moved the index and its
            # members to the target spellbook, so every custody crystal's
            # spellbook parent edge is stale. Re-emit the membership twin
            # under the new owner plus fresh custody for every member
            # (replace-on-emit displaces the stale source-book crystals).
            target_spellbook = self.target_conduit._spellbook
            crystallizer = target_spellbook._crystallizer
            if crystallizer.activated:
                crystallizer.emit(
                    crystallizer.create_spell_index_crystal(
                        spell_obj.spell_index, target_spellbook._id
                    )
                )
                for member_id in set(spell_obj.spell_index._spells_in_index):
                    member = target_spellbook._spells_by_id.get(member_id)
                    member_is_active = member is not None
                    if member is None:
                        member = target_spellbook._inactive_spells.get(
                            member_id
                        )
                    if member is None:
                        continue
                    crystallizer.emit_spell_crystal(
                        crystallizer.create_spell_crystal(
                            member, spellbook_id=target_spellbook._id
                        ),
                        active=member_is_active,
                    )
                # Borrower repoint bypasses the public contract verbs
                # (_repoint_borrowers drives ward._link /
                # ward._add_spell_to_contract directly), so re-record every
                # contract the TARGET now participates in - one snapshot
                # covers both wards' views; severed old-side contracts were
                # already evicted by the _remove_contract seam.
                target_ward = self.target_conduit._conduit_ward
                for record_contract in list(target_ward._contracts.values()):
                    target_ward._emit_contract_record(record_contract)
                # SOURCE-side survivors: peers that still borrow OTHER
                # spells from the source keep their contract with the
                # transferred spell's detail removed (again via ward
                # internals) - re-record every surviving source contract so
                # no stale detail lingers; fully-emptied contracts were
                # already evicted at the _remove_contract seam.
                source_ward = self.source_conduit._conduit_ward
                for record_contract in list(source_ward._contracts.values()):
                    source_ward._emit_contract_record(record_contract)
                # Both ends' outbound topology may have changed (repointed
                # links on the target; severed links on the source).
                self.target_conduit._emit_conduit_twin()
                self.source_conduit._emit_conduit_twin()
            # Borrowers of all of the new owner take what moved, as a late bind lends (#565).
            self.target_conduit._conduit_ward._lend_moved_to_borrowers_of_all(
                spell_obj.spell_index, summary["dependencies"],
            )
        finally:
            self._rollback_actions.clear()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _assert_dynamic_mode(self) -> None:
        """
        Enforce the runtime precondition for ownership transfer.

        Ownership transfer is only supported in the dynamic environment because
        the move depends on runtime contract teardown/repointing and SpellIndex
        invalidation flows that do not exist in the static model.

        Raises:
            RuntimeError: If either endpoint conduit is not running in dynamic
                mode.
        """
        self.check_cleaned()
        if not self.source_conduit.__dynamic_environment__ or not self.target_conduit.__dynamic_environment__:
            raise RuntimeError("Transfer requires dynamic mode on both source and target.")

    def _resolve_spell(self) -> Any:
        """
        Normalize the caller-provided spell handle into the live spell object.

        Transfer entrypoints allow several spell identifiers for convenience,
        but the transfer machinery itself operates on the concrete spell object
        so it can inspect ownership, dependencies, creations, and SpellIndex
        state.

        Contract:
            - A Spell object is used as given; a `SpellIndex` resolves to the spell
              it has active in the source Book.
            - A spell_id names one member and the transfer moves its whole index,
              so it resolves in two explicit steps: the spell that owns the
              spell_id (`get_spell_by_spell_id`, active or parked), then the spell
              its index has active in the source Book - the SpellIndex branch's
              read. For a spell the source owns that is the spell the spell_id
              lookup itself returned until 0.2.8253.

        Returns:
            The resolved spell object owned by the source conduit's spellbook.
        Raises:
            RuntimeError: If the provided spell reference cannot be resolved
                into a live spell object - for a spell_id, when the source Book
                has no active spell in the index of the spell that owns it.
        """
        self.check_cleaned()
        # spell may be object, id, or SpellIndex
        if hasattr(self.spell, "spell_id"):
            return self.spell
        if isinstance(self.spell, SpellIndex):
            idx = self.spell
            book = self._source_spellbook
            with book._lock:
                return book._spells.get(idx)
        if isinstance(self.spell, str):
            # The spell_id lookup answers the member itself, a parked one included; the transfer moves
            # the whole index, so ask the source Book for the spell that index has active, as the
            # SpellIndex branch above does.
            member = self.source_conduit.get_spell_by_spell_id(self.spell, self._frame_name)
            member_index = (
                member._spell_index_unless_cleaned() if member is not None else None
            )
            if member_index is not None:
                book = self._source_spellbook
                with book._lock:
                    spell_obj = book._spells.get(member_index)
                if spell_obj is not None:
                    return spell_obj
            raise RuntimeError(
                f"Unable to resolve spell for transfer: the source conduit's Spellbook has no active "
                f"spell in the index of spell_id '{self.spell}'."
            )
        raise RuntimeError("Unable to resolve spell for transfer.")

    def _assert_ownership(self, spell_obj: Any) -> None:
        """
        Validate that the source conduit owns the spell.

        Raises:
            RuntimeError: if the source does not own the spell.
        """
        self.check_cleaned()
        if spell_obj._owner_conduit_id != self.source_conduit._id:
            raise RuntimeError("Source conduit does not own the spell.")

    def _enumerate_borrowers(
            self, spell_id: str, versions: Optional[Tuple[str, ...]] = None, index_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Enumerate downstream runtime surfaces currently borrowing this spell or its SpellIndex.

        Borrowers can come from direct ward contracts or conduit-cluster share
        tables. `execute()` uses this inventory to decide whether those surfaces
        should be force-unshared or repointed after the ownership flip. A
        contract counts when it lends any version of the index, a parked one
        too, or the whole index, whose members it lends (#552, #557; until then
        only the active version was looked for), also while none of them is
        lent (#607).

        Threading:
            Takes no ward lock. Roots can link to the source and end on other
            threads meanwhile, so it walks a copy of the contracts that is taken in
            one step, and passes over a contract that has ended since. Until 0.2.8369
            it walked the live dictionary, and the transfer could raise
            "dictionary changed size during iteration" (GitHub #545).

        Args:
            spell_id: The active version of the index.
            versions: Every version the index holds; None for the active one alone.
            index_id: The index, so that a link to it with no version lent counts too; None to look at versions alone.

        Returns:
            List[Dict[str, Any]]: Borrower descriptors tagged by borrowing
            mechanism (`contract` or `cluster`) plus the ids needed for later
            reconciliation.
        """
        self.check_cleaned()
        versions = versions or (spell_id,)
        borrowers: List[Dict[str, Any]] = []
        ward = self.source_conduit._conduit_ward
        # Contracts
        seen_contracts = set()
        for contract_id, contract in list(ward._contracts.items()):
            if contract_id in seen_contracts or not (
                    any(contract._shares_unless_cleaned(version) for version in versions)
                    or (index_id is not None and contract._lends_index_unless_cleaned(ward, index_id))
            ):
                continue
            try:
                borrower_conduit_id = contract._get_peer(ward)._conduit._id
            except AttributeError:
                # The borrower's root is ending, and its ward has let go of it already.
                borrower_conduit_id = None
            borrowers.append(
                {
                    "type": "contract",
                    "contract_id": contract._id,
                    "borrower_conduit_id": borrower_conduit_id,
                }
            )
            seen_contracts.add(contract_id)
        # Clusters: scan cluster registries
        conduit_cloud = self._get_source_conduit_cloud()
        cluster_names = conduit_cloud.get_clusters_for_conduit(
            self.source_conduit._id
        )
        for cname in cluster_names:
            cluster = conduit_cloud.get_cluster(cname)
            for owner_id, indices in cluster.get_shared_spells().items():
                for idx in indices:
                    if idx.has_spell(spell_id) or idx.selected_spell_id == spell_id:
                        borrowers.append(
                            {
                                "type": "cluster",
                                "cluster": cname,
                                "cluster_id": cluster.id,
                                "owner_id": owner_id,
                                "member_conduit_ids": tuple(sorted(cluster.get_members())),
                            }
                        )
                        break
        return borrowers

    def _enumerate_dependencies(self, spell_obj: Any) -> List[str]:
        """
        List dependency spell_ids for the spell.

        Returns:
            List of dependency spell_ids.
        """
        self.check_cleaned()
        return list(spell_obj.dependencies)

    def _enumerate_creations(self, spell_obj: Any) -> Dict[str, Any]:
        """
        Capture the creation/existence surface currently attached to the spell.

        The current implementation only records the existence handle because
        that is the minimum state needed by the present transfer flow. The
        return shape is already dictionary-based so fuller creation inspection
        can be added later without changing the preflight contract shape.

        Returns:
            Dict[str, Any]: Creation/existence snapshot for preflight and
            rollback planning.
        """
        self.check_cleaned()
        return {"existence": spell_obj.existence}

    def _get_source_conduit_cloud(self) -> ConduitCloud:
        """
        Return the source conduit's frame-local cloud service.

        Returns:
            ConduitCloud: The source conduit's cloud service.

        Raises:
            RuntimeError: If the source conduit does not expose a valid cloud.
        """
        conduit_cloud: ConduitCloud = self._aether.get_conduit_cloud(
            self.source_conduit._aetheric_frame_name
        )
        if conduit_cloud is None:
            raise RuntimeError("Source conduit did not return a valid ConduitCloud.")
        return conduit_cloud

    def _deps_resolvable_on_target(self, deps: List[str]) -> bool:
        """
        Check whether the target conduit can already resolve the dependency set.

        This is the safety gate for transfers that do not move owned
        dependencies. If the target side cannot already resolve the dependency
        ids, the moved SpellIndex would arrive in a knowingly broken state.

        Contract:
            - Each dependency spell_id resolves in two explicit steps: the spell
              that owns it (`get_spell_by_spell_id`, active or parked), then the
              spell its index has active in that spell's Book. A dependency whose
              index has no active spell does not resolve - the answer the
              spell_id lookup itself gave until 0.2.8253.
            - Any error while resolving counts as unresolvable.

        Args:
            deps: Dependency spell ids discovered during preflight.

        Returns:
            bool: `True` when every dependency id resolves on the target side,
            otherwise `False`.
        """
        self.check_cleaned()
        if not deps:
            return True
        for dep_id in deps:
            try:
                member = self.target_conduit.get_spell_by_spell_id(dep_id, self._frame_name)
                member_index = (
                    member._spell_index_unless_cleaned() if member is not None else None
                )
                if member_index is None:
                    return False
                book = member._spellbook
                with book._lock:
                    spell = book._spells.get(member_index)
                if spell is None:
                    return False
            except Exception:
                return False
        return True

    def _mark_lineage_dirty(self, spell: Any) -> None:
        """
        Record a structural-change gate for one SpellIndex in `SpellSystemStates`.

        This is the lighter-weight post-transfer invalidation path. Instead of
        hard-disabling the SpellIndex, it marks the SpellIndex as structurally changed
        so later spell-crafter phases rerun before callers trust the SpellIndex
        again.

        Args:
            spell_index: SpellIndex whose spell-system state should be marked dirty.
        """
        self.check_cleaned()
        spellbook = spell._spellbook
        if spellbook is None:
            raise RuntimeError(
                "Cannot mark a spell dirty without an attached owner Spellbook."
            )
        spell_states = spellbook._spell_system_states
        if spell_states is None:
            raise RuntimeError("Owner Spellbook has no SpellSystemStates.")
        spell_states.mark_structural_change(
            spell_index=spell.spell_index,
            reason=SpellStateChangeReason.structure_changed,
        )

    def _find_concerned_conduits(
            self,
            *,
            spell_obj: Any,
            summary: Dict[str, Any],
    ) -> Set[str]:
        """
        Look up every conduit that may see something of this transfer, for the marks at its end.

        Purpose:
            A step of its own, so that it can run before the dependencies move. It goes over every root of the frame.
            When it fails, everything can still be taken back (0.2.8369, GitHub #546).

        Contract:
            - Marks what is built on the moved spell for a new check, as `_gate_transfer_impacts` does once more at the
              end, and changes nothing else.

        Args:
            spell_obj: The spell, which the target owns by now.
            summary: The preflight summary, for the members of clusters.

        Raises:
            RuntimeError: When the spell has no SpellSystemStates.

        Returns:
            Set[str]: The ids of those conduits.
        """
        self.check_cleaned()
        spell_states = spell_obj._spell_system_states
        if spell_states is None:
            raise RuntimeError("Transferred spell is missing SpellSystemStates.")
        return self._collect_impacted_conduit_ids(
            impacted_lineages=spell_states.compute_impact_closure([spell_obj.spell_index.id]),
            summary=summary,
        )

    def _gate_transfer_impacts(
            self,
            *,
            spell_obj: Any,
            conduit_ids: Set[str],
    ) -> None:
        """
        Dirty the moved SpellIndex and every conduit that may now see changed
        transfer fallout.

        The moved SpellIndex itself is structurally changed by the ownership flip,
        but the runtime impact is wider than that one spell. Borrowers,
        peers, cluster members, and any conduit currently holding an impacted
        SpellIndex may all need to rerun later spell-crafter phases before their
        local view is trustworthy again.

        Contract:
            - Only sets marks, because the dependencies may have moved by now, and then
              nothing can be taken back any more (GitHub #546).
            - Leaves out a root that has ended since it was looked up.

        Args:
            spell_obj: The spell, which the target owns by now.
            conduit_ids: Who is concerned (`_find_concerned_conduits`).
        """
        self.check_cleaned()
        spell_index = spell_obj.spell_index
        spell_states = spell_obj._spell_system_states
        if spell_states is None:
            raise RuntimeError("Transferred spell is missing SpellSystemStates.")

        spell_states.mark_structural_change(
            spell_index=spell_index,
            reason=SpellStateChangeReason.structure_changed,
        )

        spell_states.compute_impact_closure([spell_index.id])

        # A root that has ended since the look-up took its state along. A mark would make a new one, which nobody ends.
        for conduit_id in conduit_ids.intersection(self._aether.list_root_conduit_ids(self._frame_name)):
            spell_states.mark_conduit_dirty(
                conduit_id=conduit_id,
                change_reason=SpellStateChangeReason.structure_changed,
            )

    def _collect_impacted_conduit_ids(
            self,
            *,
            impacted_lineages: Set[str],
            summary: Dict[str, Any],
    ) -> Set[str]:
        """
        Collect every conduit whose local resolution view may be invalidated by
        the transfer.

        The set intentionally combines several sources of truth:

        - the source and target owners
        - currently contracted peers
        - cluster members surfaced by the borrower inventory
        - any conduit whose owned or contracted spellbook already contains one
          of the impacted indexes

        That broader closure is what lets the transfer leave the runtime in a
        safe gated state instead of assuming only the two owners were touched.
        """
        self.check_cleaned()
        conduit_ids: Set[str] = set()
        if self.source_conduit._id:
            conduit_ids.add(self.source_conduit._id)
        if self.target_conduit._id:
            conduit_ids.add(self.target_conduit._id)

        for conduit in (self.source_conduit, self.target_conduit):
            peers = conduit._conduit_ward._get_contracted_conduits()
            if peers:
                for _peer_id, peer in peers:
                    if peer is not None and peer._id:
                        conduit_ids.add(peer._id)

        borrowers = summary.get("borrowers", []) if summary else []
        for borrower in borrowers:
            if borrower.get("type") != "cluster":
                continue
            cluster_name = borrower.get("cluster")
            if not cluster_name:
                continue
            cluster = self._get_source_conduit_cloud().get_cluster(cluster_name)
            cluster_members = list(cluster.get_members())
            if cluster_members:
                conduit_ids.update([cid for cid in cluster_members if cid])

        # Roots only, by design: a lesser scope owns nothing but the lifecycle of what it creates, so the
        # impacted-index sweep never needs the lesser lineage (owner ruling, 2026-09-27).
        for conduit_id in self._aether.list_root_conduit_ids(self._frame_name):
            if not conduit_id:
                continue
            try:
                conduit = self._aether.get_root_conduit_by_id(
                    conduit_id,
                    self._frame_name,
                )
            except Exception:
                continue
            if conduit is None or not conduit._id:
                continue
            if self._conduit_has_impacted_lineage(conduit, impacted_lineages):
                conduit_ids.add(conduit._id)

        return conduit_ids

    def _conduit_has_impacted_lineage(
            self,
            conduit: Any,
            impacted_lineages: Set[str],
    ) -> bool:
        """
        Check whether a conduit currently holds any SpellIndex in the impacted
        closure.

        Both owned and contracted spell maps are considered because transfer
        fallout is not limited to direct ownership; a borrower can also carry a
        stale view that needs revalidation.

        Contract:
            - A root that has ended on another thread holds nothing: False. Until
              0.2.8369 it made the whole transfer fail at its last step
              (GitHub #545).
        """
        self.check_cleaned()
        if conduit is None or not impacted_lineages:
            return False
        try:
            spellbook = conduit._spellbook
            owned = spellbook._spells or {}
            contracted = spellbook._contracted_spells or {}
        except AttributeError:
            # The root has ended since its id was listed, and its Book went with it.
            return False
        # One-call snapshots: these maps belong to another Book, read without its lock.
        for spell_index in list(owned):
            if spell_index is not None and spell_index.id in impacted_lineages:
                return True
        for spell_map in list(contracted.values()):
            for spell_index in list(spell_map):
                if spell_index is not None and spell_index.id in impacted_lineages:
                    return True
        return False

    def _mark_lineage_disabled(self, spell_index: SpellIndex) -> None:
        """
        Hard-disable the SpellIndex while the ownership flip is actively in flight.

        This is stronger than the later dirty/gated state used after a
        successful move. During the critical transfer window the SpellIndex should
        not resolve at all, because ownership, contract state, and creation
        bookkeeping may be temporarily inconsistent. The previous validity state
        is captured as a rollback action before the disable is applied.

        Args:
            spell_index: SpellIndex being moved between conduit owners.
        """
        self.check_cleaned()
        spell_states = self._source_spellbook._spell_system_states
        state = spell_states.get_by_index_id(spell_index.id)
        if state is None:
            spell_states.register_index(spell_index)
            state = spell_states.get_by_index_id(spell_index.id)
        if state is None:
            raise RuntimeError("Failed to register lineage for transfer disable.")

        # Record rollback to previous validity
        prev_validity = state.validity
        prev_reason = state.change_reason
        self._register_rollback(
            partial(
                self._restore_disabled_validity,
                state,
                prev_validity,
                prev_reason,
            )
        )
        state.set_validity(
            SpellValidity.disabled,
            change_reason=SpellStateChangeReason.transfer_in_progress,
            flags_to_add=[SpellState.transfer_in_progress],
        )

    @staticmethod
    def _restore_disabled_validity(
        state: SpellSystemState,
        validity: SpellValidity,
        change_reason: Optional[SpellStateChangeReason],
    ) -> None:
        """
        Internal

        Undo step of `_mark_lineage_disabled`: give the lineage state back the validity it had before the disable.

        Contract:
            - A state the transfer's flip unregistered is cleaned (`SpellSystemStates.unregister_index` cleans the state
              it removes) and replaced by the one the flip, or its rollback, registered; nothing is restored on it, and
              `execute`'s `_lift_disable(gated=True)` sets the current state right after the rollback. Until 0.2.8332
              the step called `set_validity` on the cleaned state, which raised AttributeError on every failed transfer
              that passed the flip, and the rollback dropped it unseen (C11 of GitHub #209; the end state was gated
              either way).
            - A live state gets the captured validity and change reason back, as before.

        Args:
            state: The lineage state `_mark_lineage_disabled` disabled.
            validity: Its validity before the disable.
            change_reason: Its change reason before the disable, or None when it had none; `set_validity` then leaves
                the reason as it is, as the undo step always did.

        Returns:
            None.
        """
        if state.cleaned:
            return
        state.set_validity(validity, change_reason=change_reason)

    def _register_rollback(self, fn: Optional[Callable[[], object]]) -> None:
        """
        Register one failure-recovery action for the current transfer.

        Rollback handlers are accumulated as the transfer crosses irreversible
        boundaries. They are later executed in reverse order so the recovery
        path unwinds ownership, contract, and state transitions from newest to
        oldest, matching the order in which the transfer mutated the runtime.

        Args:
            fn: Callable to execute during rollback. `None` is ignored so call
                sites can register handlers conditionally without branching.
        """
        self.check_cleaned()
        if fn is not None:
            self._rollback_actions.append(fn)

    def _register_share_restore(self, fn: Callable[[], object]) -> None:
        """
        Register the undo of one share that the transfer takes from a borrower.

        Purpose:
            A share can only be given back once the spell has its old owner again: the ward refuses to share a spell
            that the lender doesn't own. So these steps run after every other registered step, whenever they were
            registered.
            Until 0.2.8355 they ran in plain reverse order, before the ownership was undone, and failed each time
            (GitHub #475).

        Contract:
            - Runs after all steps of `_register_rollback`, also after those registered later than this one.
            - Shares don't depend on each other; their order among themselves is not part of the contract.

        Args:
            fn: The step that gives the share back.

        Returns:
            None.
        """
        self.check_cleaned()
        # `_rollback` pops from the end, so the front of the list is what runs last.
        self._rollback_actions.insert(0, fn)

    def _rollback(self) -> List[str]:
        """
        Execute the accumulated rollback stack after transfer failure, and report what it could not undo.

        Recovery is intentionally best-effort. Each handler is allowed to fail
        independently so one broken undo step does not prevent later handlers
        from repairing other parts of the runtime. After the explicit rollback
        stack is drained, the method also attempts to rebuild cluster-sharing
        state from the preflight snapshot because cluster exposure lives partly
        outside the spellbook/registry flip itself.

        Contract:
            - Every handler runs, whatever the handlers before it raised: newest first, and those that give a borrower
              its share back after all others (`_register_share_restore`).
            - A handler that raises is reported, not dropped (C11 of GitHub #209, 0.2.8332; until then each failure was
              skipped without a trace): its step and error become one line of the returned list. A failed cluster
              restore is reported the same way.
            - The undo helpers that do part of their work and fail on the rest raise after doing the rest, naming what
              they could not restore, so the line says what is left.

        Returns:
            List[str]: One "<step>: <ErrorType>: <message>" line per handler that raised, in the order they ran
                (`_describe_rollback_step` names the step); empty when the rollback completed.
        """
        self.check_cleaned()
        failures: List[str] = []
        while self._rollback_actions:
            fn = self._rollback_actions.pop()
            try:
                fn()
            except Exception as error:  # best-effort undo: report this step, run the rest
                failures.append(f"{self._describe_rollback_step(fn)}: {type(error).__name__}: {error}")
        cluster_snapshot = self._preflight_summary.get("snapshot", {}).get("cluster_shares")
        if cluster_snapshot:
            try:
                self._restore_cluster_shares(cluster_snapshot, self._resolve_spell())
            except Exception as error:  # best-effort undo: reported like any other step
                failures.append(f"TransferOfOwnership._restore_cluster_shares: {type(error).__name__}: {error}")
        return failures

    @staticmethod
    def _describe_rollback_step(fn: Callable[[], object]) -> str:
        """
        Internal

        Name one undo step for a rollback report (C11 of GitHub #209, 0.2.8332).

        Args:
            fn: A registered rollback handler - a `functools.partial`, a lambda or a plain callable.

        Returns:
            str: The qualified name of the function the handler calls: a partial's wrapped function (for example
                "TransferOfOwnership._rollback_inactive_members"), a lambda's own, which names the method that
                registered it ("...<locals>.<lambda>"), or the callable's.
        """
        target = fn.func if isinstance(fn, partial) else fn
        return target.__qualname__

    def _rollback_spellbook_move(self, spell_obj: Any, src_book: Any, tgt_book: Any) -> None:
        """
        Restore the spellbook-side ownership flip back to the source conduit.

        This rollback step repairs the local spell registries after a failed
        transfer that already crossed the critical ownership-flip boundary. It
        moves the spell record back into the source spellbook, removes the
        partially moved target-side entries, restores the index's ownership pointers
        on the spell and `SpellIndex`, and re-registers the spell with the
        source-side risk/validation surfaces.

        The intent is not only to put the spell back in the right dictionary.
        It is to restore one coherent owner view so later validation,
        risk-management, and resolution logic all agree on which conduit owns
        the SpellIndex after the failed move.

        Args:
            spell_obj: Live spell object whose ownership flip is being undone.
            src_book: Original owner spellbook that should regain the SpellIndex.
            tgt_book: Partially updated target spellbook that must release the
                SpellIndex.

        Raises:
            Exception: Whatever a step raises; `_rollback` reports it as this
                step's failure (0.2.8332, C11 of GitHub #209).
        """
        self.check_cleaned()
        spell_id = spell_obj.spell_index.selected_spell_id
        with SafeGuard(tgt_book._lock, src_book._lock):
            # The spell_id's registry entry and owned id go back to the source (0.2.8327, GitHub #361); the entry
            # moves only while the target holds it, so a rollback of a flip that failed before its move changes none.
            if tgt_book._spell_id_registry.owner_of(spell_id) is tgt_book:
                tgt_book._spell_id_registry.move(spell_id, tgt_book, src_book)
                tgt_book._spell_ids.discard(spell_id)
                src_book._spell_ids.add(spell_id)
            # `_spell_indexes_by_id` mirrors each Book's `_spells` keys (a meld by spell_index_id reads it).
            tgt_book._spells.pop(spell_obj.spell_index, None)
            tgt_book._spell_indexes_by_id.pop(spell_obj.spell_index.id, None)
            tgt_book._lookup_spells.pop(spell_obj._key, None)
            if tgt_book._spells_by_id is not None:
                tgt_book._spells_by_id.pop(spell_id, None)
            if tgt_book._spell_id_pool is not None:
                tgt_book._spell_id_pool.pop(spell_id, None)
            src_book._spells[spell_obj.spell_index] = spell_obj
            src_book._spell_indexes_by_id[spell_obj.spell_index.id] = spell_obj.spell_index
            src_book._lookup_spells[spell_obj._key] = spell_obj.spell_index
            if src_book._spells_by_id is not None:
                existing = src_book._spells_by_id.get(spell_id)
                if existing is None or existing is spell_obj:
                    src_book._spells_by_id[spell_id] = spell_obj
            if src_book._spell_id_pool is not None:
                existing_pool = src_book._spell_id_pool.get(spell_id)
                if existing_pool is None or existing_pool is spell_obj:
                    src_book._spell_id_pool[spell_id] = spell_obj
            spell_obj._spellbook = src_book
            spell_obj._spell_system_states = src_book._spell_system_states
            spell_obj._cleanup_creation_context()
            spell_obj._compiler_artifact.cleanup_phase_artifacts()
            spell_obj._compiler_artifact.clear_phase5_artifacts()
            spell_obj.requires_spellspace_request = False
            tgt_book._unregister_spell_with_risk_manager(self.target_conduit._id, spell_obj)
            src_book._register_spell_with_risk_manager(self.source_conduit._id, spell_obj)
        # Ownership lives on the spell (its _spellbook / _owner_conduit_id, set
        # above); the SpellIndex no longer records an owner. A failure here
        # propagates to `_rollback`, which reports it (0.2.8332, C11 of GitHub
        # #209; until then it was swallowed).
        spell_obj._owner_conduit_id = self.source_conduit._id
        # Compilation is always full/eager (AOT/JIT knob removed). Post-transfer
        # recompilation is guaranteed by resolution_complete=False plus the
        # cleared phase artifacts, not by a deferred-resolution flag.
        spell_obj.resolution_required = False
        spell_obj.resolution_complete = False
        src_states = src_book._spell_system_states
        tgt_states = tgt_book._spell_system_states
        if src_states is None:
            raise RuntimeError("Source Spellbook has no SpellSystemStates.")
        if tgt_states is not None and tgt_states is not src_states:
            tgt_states.unregister_index(spell_obj.spell_index)
        # Named here, or the registry keeps the target's Book as the owner: Books of one frame share one registry, so
        # nothing was unregistered above. Until 0.2.8355 it did, and the failed transfer's incident went to the target's
        # Book, where nothing was owed, and closed at once (GitHub #475).
        src_states.register_index(
            spell_obj.spell_index,
            owner_spellbook_id=src_book._id,
            resolvable=spell_obj.resolvable,
        )

    @staticmethod
    def _describe_share(
        contract: Contract, owner_ward: ConduitWard, borrower: Conduit, spell_id: str,
    ) -> Dict[str, Any]:
        """
        Read what a borrower has of one spell, before the transfer takes it away.

        Contract:
            - Reads only. The answer holds values, not the contract's own Detail, which its removal cleans.
            - Must be read before the removal: with its last share a contract goes, and with it the record of which side
              had made the link.

        Args:
            contract: The contract between owner and borrower.
            owner_ward: The owner's ward, under which the contract keeps what it lends.
            borrower: The borrowing conduit.
            spell_id: The spell_id that is shared.

        Returns:
            Dict[str, Any]: `permissions` and `reason` of the share, `root_spell_ids` (the roots it was pulled for), and
            `linked_by_owner` (True when the owner had made the link, False when the borrower had).
        """
        detail = contract._get_detail_map(owner_ward)[spell_id]
        return {
            "permissions": detail.permissions,
            "reason": detail.reason,
            "root_spell_ids": tuple(sorted(detail.sources)) or (spell_id,),
            "linked_by_owner": borrower._id in owner_ward._initiated_index,
            # Who held the link, for one that has to be made again (#598).
            "marks": (contract._made_by_a_pull, contract._made_by_cluster),
        }

    @staticmethod
    def _give_share_back(borrower_ward: ConduitWard, owner: Conduit, share: Dict[str, Any], spell_obj: Spell) -> None:
        """
        Give a borrower the share back that the transfer had taken, and the link when that went with it.

        Purpose:
            The undo of an unshare (GitHub #475). Removing a contract's last share removes the contract, so the link may
            have to be made again before anything can be shared over it.

        Contract:
            - Links only when no contract is left, and from the side that had made the link before, so that the policies
              of both wards are asked the same question again.
            - Shares with the permission and the reason the borrower had, once for each root it was pulled for.
            - Changes nothing when the borrower still has the same share.

        Args:
            borrower_ward: The borrower's ward, which pulls the spell.
            owner: The conduit that owns the spell again.
            share: What `_describe_share` read.
            spell_obj: The spell.

        Raises:
            RuntimeError: When a ward refuses the link or the share, for example because its policy has changed
                meanwhile. `_rollback` reports it.

        Returns:
            None.
        """
        if borrower_ward._find_contract_by_id(owner._id) is None:
            if share["linked_by_owner"]:
                owner._conduit_ward._link_recorded(borrower_ward._conduit)
            else:
                borrower_ward._link_recorded(owner)
            borrower_ward._mark_new_link(owner, *share["marks"])
        for root_spell_id in share["root_spell_ids"]:
            borrower_ward._add_spell_to_contract(
                spell=spell_obj,
                conduit=owner,
                conduit_id=owner._id,
                permissions=share["permissions"],
                reason=share["reason"],
                root_spell_id=root_spell_id,
                link_dependencies=False,
                moving=True,
            )

    def _unshare_target_conduit_contract(self, spell_obj: Any) -> None:
        """
        Remove the target's own borrowed contract entries before the ownership flip.

        This is the pre-flip safety step for the case where the target conduit
        already sees the spell through a contract with the source. If that
        borrowed entry is left in place during the flip, later contract cleanup
        can accidentally remove the newly owned spell-id mapping from the
        target's spellbook after ownership has already changed. It runs in both
        modes: the target is going to own the spell, so it keeps no loan of it
        (#552; until then only with `force_unshare`).

        The helper therefore removes the borrowed contract view first, the whole
        index loan and every version of it, and registers a rollback action that
        gives each back as it was, with its link, if the transfer aborts
        (`_give_share_back`; until 0.2.8355 the link stayed gone and the share
        was refused, GitHub #475). A ward that refuses fails the transfer, which
        then gives back what was taken.

        Args:
            spell_obj: Spell whose borrowed target-side contract entries are
                removed.

        Raises:
            RuntimeError: When a ward refuses to remove an entry.
        """
        self.check_cleaned()
        target_ward = self.target_conduit._conduit_ward
        contract = target_ward._find_contract_by_id(self.source_conduit._id)
        if contract is None:
            return
        source_ward = self.source_conduit._conduit_ward
        index = spell_obj.spell_index
        index_detail = contract._get_index_detail_map(source_ward).get(index.id)
        if index_detail is not None:
            self._end_index_loan(
                target_ward, self.target_conduit, index, index_detail.permissions, index_detail.reason,
                self.target_conduit._id in source_ward._initiated_index,
            )
        with contract._lock:
            versions = [
                version for version in index.spells_in_index() if contract._check_if_exists(source_ward, version)
            ]
        # Read every share before any goes: with its last share the contract goes too.
        shares = [
            (version, self._describe_share(contract, source_ward, self.target_conduit, version))
            for version in versions
        ]
        for version, share in shares:
            spell = self._version_spell(spell_obj, version)
            target_ward._remove_spell_from_contract(
                spell_id=version,
                conduit=self.source_conduit,
                conduit_id=self.source_conduit._id,
                aetheric_frame=self._frame_name,
            )
            self._register_share_restore(
                partial(self._give_share_back, target_ward, self.source_conduit, share, spell)
            )

    def _rollback_move_creation(self, spell_obj: Any, obj: Any) -> None:
        """
        Move one already-transferred creation back to the source conduit.

        This handler is used when a single creation instance has already been
        rehomed on the target before the overall transfer fails. It restores
        the previous ownership of that runtime object so the failed transfer
        does not strand live creation state on the wrong conduit.

        Args:
            spell_obj: Spell whose creation ownership is being restored.
            obj: Creation instance that must be reattached to the source.
        """
        self.check_cleaned()
        try:
            self.target_conduit._creations.extract_spell_creations(
                spell_obj.spell_id
            )
            self.source_conduit._creations.restore_spell_creations(
                spell_obj.spell_id,
                [obj],
            )
        except Exception:
            pass

    def _rollback_creations_move(self, spell_id: str, extracted: List[Dict[str, Any]]) -> None:
        """
        Restore a bulk-extracted creation payload back to the source conduit.

        Some transfer paths move creation state in batches rather than one
        object at a time. This rollback step first takes out of the target what
        had come from the source, then restores the original extracted payload to
        the source so ownership and disposal state line up with the pre-transfer
        world again.

        Contract:
            - The target keeps every object that it had itself (GitHub #458; until
              0.2.8357 everything of that spell_id was taken out of it, and nobody
              ended its own objects any more).
            - A failed drain of the target store does not stop the restore to the
              source; after the restore, a RuntimeError names the spell_id, chained
              from the drain's error, and `_rollback` reports it (0.2.8332, C11 of
              GitHub #209; until then both failures were swallowed).
            - A failed restore to the source propagates as raised.

        Args:
            spell_id: Spell identifier whose creation payload is being restored.
            extracted: Bulk creation snapshot previously extracted from the
                source conduit.

        Raises:
            RuntimeError: When the moved entries could not be taken out of the
                target store (the source's entries were restored beside them).
            Exception: Whatever the restore to the source raises.
        """
        self.check_cleaned()
        drain_error: Optional[Exception] = None
        try:
            # Remove from target
            self.target_conduit._creations.take_out_arrived(spell_id, extracted)
        except Exception as error:  # best-effort undo: still restore the source below, then report this
            drain_error = error
        # Restore to source
        self.source_conduit._creations.restore_spell_creations(spell_id, extracted)
        if drain_error is not None:
            raise RuntimeError(
                f"Could not take spell_id {spell_id}'s moved entries out of the target store; the source's entries "
                "were restored beside them."
            ) from drain_error

    def _snapshot_current_state(self, spell_obj: Any) -> Dict[str, Any]:
        """
        Capture the minimal transfer-recovery snapshot for this SpellIndex.

        The snapshot intentionally stays small. It records only the pieces of
        state needed to detect partial progress and rebuild cluster exposure
        safely if rollback is required: target registry presence, target
        spellbook presence, and cluster-share state.

        Returns:
            Dict[str, Any]: Minimal rollback/idempotence snapshot for the
            current transfer target.
        """
        self.check_cleaned()
        snapshot = {
            "in_target_registry": self._spell_in_registry(self.target_conduit, spell_obj.spell_index),
            "in_target_spellbook": self._spell_in_spellbook(self.target_conduit, spell_obj),
            "cluster_shares": self._snapshot_cluster_shares(spell_obj),
        }
        return snapshot

    def _spell_in_registry(self, conduit: Any, spell_index: SpellIndex) -> bool:
        """
        Check whether Aether already records this SpellIndex under the conduit.

        This is used for rollback/idempotence bookkeeping rather than ordinary
        resolution. The transfer logic needs to know whether a target-side
        registry insert actually happened so it can distinguish "nothing was
        changed" from "partial progress must be undone."

        Args:
            conduit: Conduit whose frame-level Aether registry is being checked.
            spell_index: SpellIndex key to look for in that registry.
        Returns:
            bool: `True` when the SpellIndex is already registered for the conduit.
        """
        self.check_cleaned()
        try:
            if conduit is None or not conduit._id:
                return False
            frame_name = conduit._aetheric_frame_name or self._frame_name
            frame = self._aether._get_existing_frame(frame_name)
            spell_registry = frame._spell_registry
            conduit_registry = spell_registry.get(conduit._id)
            if conduit_registry is None:
                return False
            return spell_index in conduit_registry
        except Exception:
            return False

    def _spell_in_spellbook(self, conduit: Any, spell_obj: Any) -> bool:
        """
        Check whether the conduit spellbook already owns the spell object.

        Together with `_spell_in_registry`, this lets the transfer distinguish
        spellbook-side progress from registry-side progress when deciding how
        much rollback work is still required.

        Args:
            conduit: Conduit whose spellbook ownership map is being checked.
            spell_obj: Spell object whose local ownership presence is being
                tested.
        Returns:
            bool: `True` when the spellbook currently contains the SpellIndex.
        """
        self.check_cleaned()
        try:
            spellbook = conduit._spellbook
            with spellbook._lock:
                return spell_obj.spell_index in spellbook._spells
        except Exception:
            return False

    def _restore_contract_entry_with_fallback(
        self,
        *,
        primary_ward: Any,
        fallback_ward: Any,
        primary_peer: Any,
        fallback_peer: Any,
        spell_obj: Any,
        share: Dict[str, Any],
    ) -> None:
        """
        Restore a removed contract entry, with a test-double fallback path.

        In real runtime use the primary ward should always handle the restore:
        the link again when it went with the share, then the share with the
        permission and the reason that it had (`_give_share_back`, 0.2.8355,
        GitHub #475; until then only a share with the spell's own permission was
        tried, over a link that was gone).
        The fallback path exists so rollback can still exercise simplified test
        doubles that do not expose the full ward API shape. This keeps the
        production recovery path authoritative while avoiding brittle test-only
        branching at call sites.

        A share needs both roots. When one of them is ending, or has ended, this
        step does nothing, because nobody is left to give the share to. Until
        0.2.8369 that counted as an undo step that had failed, and the incident
        of the transfer stayed open for good (GitHub #545).

        Recovery remains best-effort: if neither ward can restore the detail,
        this step raises and `_rollback` reports it and goes on, so other
        ownership/state repair handlers still run (0.2.8332, C11 of GitHub #209;
        until then the step gave up without a word).

        Args:
            primary_ward: Real ward expected to own contract restoration.
            fallback_ward: Secondary ward used only when the primary does not
                expose the needed restore method.
            primary_peer: Peer conduit for the real restoration path.
            fallback_peer: Peer conduit paired with the fallback ward.
            spell_obj: Spell whose contract visibility is being restored.
            share: What the borrower had, as `_describe_share` read it.

        Raises:
            RuntimeError: When the primary ward has no restore method and there
                is no fallback ward or peer, chained from the AttributeError.
            Exception: Whatever the primary ward raises other than
                AttributeError (the fallback is then not tried), or whatever the
                fallback ward raises.
        """
        self.check_cleaned()
        if any(peer is not None and peer._cleaned for peer in (primary_peer, fallback_peer)):
            return
        try:
            self._give_share_back(primary_ward, primary_peer, share, spell_obj)
            return
        except AttributeError as missing_restore:
            # A primary ward without the restore method (a simplified test double) falls back.
            if fallback_ward is None or fallback_peer is None:
                raise RuntimeError(
                    f"Could not restore the contract entry of spell_id {spell_obj.spell_id}: the primary ward has no "
                    "restore method and there is no fallback ward."
                ) from missing_restore
        fallback_ward._add_spell_to_contract(
            spell=spell_obj,
            conduit=fallback_peer,
            conduit_id=fallback_peer._id,
            permissions=share["permissions"],
            reason=share["reason"],
            root_spell_id=spell_obj.spell_id,
            link_dependencies=False,
            moving=True,
        )

    def _snapshot_cluster_shares(self, spell_obj: Any) -> List[Dict[str, Any]]:
        """
        Capture cluster-share membership that depends on source ownership.

        Cluster sharing is orthogonal to the direct spellbook/registry flip, so
        rollback needs a small side snapshot to know whether the source-owned
        SpellIndex was exposed through any conduit clusters before transfer began.

        Returns:
            List[Dict[str, Any]]: Cluster-share descriptors sufficient to
            restore source-owned sharing if rollback is required.
        """
        self.check_cleaned()
        shares: List[Dict[str, Any]] = []
        try:
            conduit_cloud = self._get_source_conduit_cloud()
            cluster_names = conduit_cloud.get_clusters_for_conduit(
                self.source_conduit._id
            )
            for cname in cluster_names:
                cluster = conduit_cloud.get_cluster(cname)
                for owner_id, indices in cluster.get_shared_spells().items():
                    if owner_id != self.source_conduit._id:
                        continue
                    for idx in list(indices):
                        if idx == spell_obj.spell_index:
                            shares.append({"cluster": cname, "owner_id": owner_id})
        except Exception:
            pass
        return shares

    def _restore_cluster_shares(self, snapshot: List[Dict[str, Any]], spell_obj: Any) -> None:
        """
        Rebuild cluster-share exposure from the preflight snapshot.

        This is the cluster-side companion to spellbook/registry rollback.
        When transfer failure happens after cluster unsharing, the snapshot lets
        rollback re-add only the shares that truly existed before the move
        instead of re-sharing blindly.

        Contract:
            - An entry without a cluster name or an owner id is skipped: it names
              nothing to restore.
            - Every other entry is restored on its own; one that cannot be - its
              cluster gone meanwhile, or the share refused - does not stop the
              rest, and afterwards a RuntimeError names every cluster whose share
              was not restored, chained from the first error, which `_rollback`
              reports (0.2.8332, C11 of GitHub #209; until then a missing cluster
              was skipped and any other failure swallowed).

        Args:
            snapshot: Cluster-share descriptors captured before transfer.
            spell_obj: Spell whose source-owned cluster exposure is being
                restored.

        Raises:
            RuntimeError: When one or more shares could not be restored.
            Exception: Whatever resolving the source conduit's cloud raises.
        """
        self.check_cleaned()
        conduit_cloud = self._get_source_conduit_cloud()
        not_restored: List[str] = []
        first_error: Optional[Exception] = None
        for entry in snapshot or []:
            cluster_name = entry.get("cluster")
            owner_id = entry.get("owner_id")
            if not cluster_name or not owner_id:
                continue
            cname = str(cluster_name)
            try:
                cluster = conduit_cloud.get_cluster(cname)
                shared_spells = cluster.get_shared_spells()
                if spell_obj.spell_index not in shared_spells.get(owner_id, set()):
                    cluster.add_shared_spell(owner_id, spell_obj.spell_index)
            except Exception as error:  # best-effort undo: restore the other shares, report this one below
                not_restored.append(cname)
                if first_error is None:
                    first_error = error
        if not_restored:
            raise RuntimeError(
                f"Could not restore the cluster share of the transferred SpellIndex in {len(not_restored)} "
                f"cluster(s): {not_restored}"
            ) from first_error

    def _lift_disable(self, spell_index: SpellIndex, gated: bool) -> None:
        """
        Exit the hard-disabled in-flight state after transfer success or
        failure.

        The method does not "return to normal" blindly. It converts the SpellIndex
        from the temporary transfer-in-progress state into either:

        - `gated`, when the runtime should force later validation before the
          SpellIndex is trusted again, or
        - `unknown`, when the caller wants the disable removed without
          immediately asserting the stronger gated posture

        In both cases the explicit `transfer_in_progress` flag is removed so the
        SpellIndex no longer looks mid-flight to downstream readers.

        Args:
            spell_index: SpellIndex leaving the hard-disabled transfer state.
            gated: Whether the SpellIndex should remain blocked behind validation
                (`True`) or return to the weaker unknown state (`False`).
        """
        self.check_cleaned()
        spell_states = self._source_spellbook._spell_system_states
        try:
            state = spell_states.get_by_index_id(spell_index.id)
            if state is None:
                return
            if gated:
                state.set_validity(
                    SpellValidity.gated,
                    change_reason=SpellStateChangeReason.structure_changed,
                    flags_to_add=[SpellState.structure_changed],
                    flags_to_remove=[SpellState.transfer_in_progress],
                )
            else:
                state.set_validity(
                    SpellValidity.unknown,
                    change_reason=SpellStateChangeReason.explicit_mark,
                    transitively_dirty=False,
                    flags_to_remove=[SpellState.transfer_in_progress],
                )
        except Exception:
            pass

    def _flip_registry_and_spellbooks(self, spell_obj: Any) -> None:
        """
        Perform the critical ownership flip across Aether and both spellbooks.

        This is the transfer's main irreversible boundary. Before this step the
        source conduit is still the canonical owner everywhere. After this step,
        registry state, spellbook state, spell ownership pointers, and
        spell-system/risk registrations all need to agree that the target owns
        the SpellIndex.

        The helper therefore stages rollback handlers around both layers of the
        move:

        - frame-level Aether registry membership for the `SpellIndex`
        - spellbook-local ownership maps and SpellIndex/risk registrations,
          the active member's spell-id registry entry and owned id among them
          (moved to the target before the source gives the id up, 0.2.8327,
          GitHub #361)

        If any sub-step fails, the caller treats the whole ownership flip as
        failed and runs the accumulated rollback stack to rebuild one coherent
        owner view.

        Args:
            spell_obj: Spell whose canonical owner is moving from source to
                target.
        Raises:
            RuntimeError: If either the frame-level registry move or the
                spellbook/risk-state move cannot be completed coherently.
        """
        self.check_cleaned()
        # Aether registry: move SpellIndex ownership (idempotent)
        try:
            if self._spell_in_registry(self.source_conduit, spell_obj.spell_index):
                self._aether._remove_single_spell_index(
                    self.source_conduit._id,
                    spell_obj.spell_index,
                    self._frame_name,
                )
                self._register_rollback(
                    lambda: self._aether._register_single_spell_index(
                        self.source_conduit._id,
                        spell_obj.spell_index,
                        self._frame_name,
                    )
                )
            if not self._spell_in_registry(self.target_conduit, spell_obj.spell_index):
                self._aether._register_single_spell_index(
                    self.target_conduit._id,
                    spell_obj.spell_index,
                    self._frame_name,
                )
                self._register_rollback(
                    lambda: self._aether._remove_single_spell_index(
                        self.target_conduit._id,
                        spell_obj.spell_index,
                        self._frame_name,
                    )
                )
        except Exception as e:
            raise RuntimeError(f"Failed to flip registry: {e}")

        # Move spell between spellbooks (idempotent)
        try:
            src_book = self._source_spellbook
            tgt_book = self._target_spellbook
            spell_id = spell_obj.spell_index.selected_spell_id
            src_states = src_book._spell_system_states
            tgt_states = tgt_book._spell_system_states
            if src_states is None or tgt_states is None:
                raise RuntimeError("Spellbook missing SpellSystemStates during transfer.")
            with SafeGuard(src_book._lock, tgt_book._lock):
                src_had = spell_obj.spell_index in src_book._spells
                tgt_had = spell_obj.spell_index in tgt_book._spells
                # `_spell_indexes_by_id` mirrors each Book's `_spells` keys (a meld by spell_index_id reads it).
                if src_had:
                    # The spell_id's registry entry moves to the target first (0.2.8327, GitHub #361): it stays
                    # registered the whole time, so no third Book can claim it between the two owners, and the
                    # source's `_unregister_owned_spell_id` below finds another holder and releases nothing. A move
                    # the source does not hold raises here, before anything else changed. The id joins the target's
                    # owned-id set with it (until 0.2.8327 the target's set never received the active member's id).
                    src_book._spell_id_registry.move(spell_id, src_book, tgt_book)
                    tgt_book._spell_ids.add(spell_id)
                    src_book._spells.pop(spell_obj.spell_index, None)
                    src_book._spell_indexes_by_id.pop(spell_obj.spell_index.id, None)
                    src_book._lookup_spells.pop(spell_obj._key, None)
                    src_book._unregister_owned_spell_id(spell_id, spell_obj)
                    src_states.unregister_index(spell_obj.spell_index)
                    self._register_rollback(
                        lambda: self._rollback_spellbook_move(spell_obj, src_book, tgt_book)
                    )
                if not tgt_had:
                    tgt_book._spells[spell_obj.spell_index] = spell_obj
                    tgt_book._spell_indexes_by_id[spell_obj.spell_index.id] = spell_obj.spell_index
                    tgt_book._lookup_spells[spell_obj._key] = spell_obj.spell_index
                if tgt_book._spells_by_id is not None:
                    existing = tgt_book._spells_by_id.get(spell_id)
                    if existing is not None and existing is not spell_obj:
                        raise RuntimeError(
                            f"Owned spell_id collision on target (spell_id={spell_id})"
                        )
                    tgt_book._spells_by_id[spell_id] = spell_obj
                if tgt_book._spell_id_pool is not None:
                    existing_pool = tgt_book._spell_id_pool.get(spell_id)
                    if existing_pool is not None and existing_pool is not spell_obj:
                        raise RuntimeError(
                            f"spell_id_pool collision on target (spell_id={spell_id})"
                        )
                    tgt_book._spell_id_pool[spell_id] = spell_obj
                if spell_obj._spellbook is not tgt_book:
                    spell_obj._spellbook = tgt_book
                    spell_obj._spell_system_states = tgt_book._spell_system_states
                    spell_obj._cleanup_creation_context()
                    spell_obj._compiler_artifact.cleanup_phase_artifacts()
                    spell_obj._compiler_artifact.clear_phase5_artifacts()
                    spell_obj.requires_spellspace_request = False
                tgt_states.register_index(
                    spell_index=spell_obj.spell_index,
                    owner_spellbook_id=tgt_book._id,
                    resolvable=spell_obj.resolvable,
                )
                src_book._unregister_spell_with_risk_manager(self.source_conduit._id, spell_obj)
                tgt_book._register_spell_with_risk_manager(self.target_conduit._id, spell_obj)
            # SpellIndex no longer records an owner; the spell's _spellbook
            # (set above) and _owner_conduit_id (set here) are the record.
            spell_obj._owner_conduit_id = self.target_conduit._id
            # The full owner stamp (store, factory, caching posture; a managed
            # version's pool in the target store), with its rollback: a failed
            # transfer stamps the member back onto the source and discards a
            # pool this stamp composed (2026-10-15).
            self._restamp(spell_obj)
            # Same contract as the source-side rollback path: eager compilation
            # everywhere, recompile driven by resolution_complete=False.
            spell_obj.resolution_required = False
            spell_obj.resolution_complete = False
            tgt_book._publish_spell_record_to_nexus(spell_obj)
        except Exception as e:
            raise RuntimeError(f"Failed to flip spellbooks: {e}")

    def _move_creations(self, spell_obj: Any) -> None:
        """
        Rehome existing creation state onto the target conduit.

        This branch preserves runtime object continuity across ownership
        transfer, and it is the public verbs' default (`move_creations=True`,
        0.2.8239). Instead of leaving the existing instances behind and having
        the new owner build its own, it extracts the index members' creation payload
        from the source and restores that payload into the target conduit's
        `Creations` store, so a `unique` stays one object. A holder's row
        carries the holder alone: the `many` objects it was built with stay
        recorded in the store that built them (the owner's decision,
        2026-10-24; from 0.2.8238 to 0.2.8265 the row carried them). The restore
        replaces nothing: the target's own `many` objects stay beside the
        arriving ones (GitHub #458). This applies only to
        conduit-owned creation state; spellspace-local request objects are
        intentionally excluded because their lifetime is owned by the source
        spellspace request surface, not by conduit ownership transfer. A
        rollback handler is registered before a payload is handed over, so it
        can be put back when that step or a later one fails.

        Args:
            spell_obj: Spell whose existing creations should follow the new
                owner.

        Raises:
            RuntimeError: When a place at the target is taken after all: a meld
                on another thread has finished since `refuse_taken_places`
                looked. The transfer then fails and is taken back, and both sides
                keep their own object.
            Exception: Whatever a store raises. Until 0.2.8357 it was passed
                over, and the transfer counted as done without the objects.
        """
        self.check_cleaned()
        creations = self.source_conduit._creations
        tgt_creations = self.target_conduit._creations
        # Migrate creations for every member of the SpellIndex (active + inactive),
        # per-member: a member with no extractable creations is
        # skipped. The whole index changes owners, so all members' creations follow.
        for member_id in spell_obj.spell_index.spells_in_index():
            extracted = creations.extract_spell_creations(member_id)
            if not extracted:
                continue
            self._register_rollback(
                partial(
                    self._rollback_creations_move,
                    member_id,
                    extracted,
                )
            )
            tgt_creations.restore_spell_creations(member_id, extracted)

    def _teardown_creations(self, spell_obj: Any) -> None:
        """
        Take the active member's instances out of the source store without
        moving them.

        This is the `move_creations=False` posture, which a caller chooses
        explicitly: ownership moves, the existing instances do not (the public
        verbs default to moving them, 0.2.8239). The extracted payload is kept
        only for this transfer's rollback, so a failed transfer restores the
        pre-transfer runtime state; on success it is dropped, so the instances
        are neither moved nor disposed and Melder stops tracking them. The
        target builds its own on its next meld - for a `unique`, a second
        instance beside any that the application or other objects still hold.
        Parked members' instances stay in the source store.

        Args:
            spell_obj: Spell whose active member's instances leave the source
                store.
        """
        self.check_cleaned()
        try:
            creations = self.source_conduit._creations
            extracted = creations.extract_spell_creations(spell_obj.spell_id)
            if not extracted:
                return
            self._register_rollback(
                partial(
                    creations.restore_spell_creations,
                    spell_obj.spell_id,
                    extracted,
                )
            )
        except Exception:
            pass

    def _migrate_inactive_members(self, spell_obj: Any) -> None:
        """
        Carry the SpellIndex's INACTIVE members to the target spellbook.

        Transfer of ownership moves a whole SpellIndex. `_flip_registry_and_spellbooks`
        moves only the active/selected member through the active maps; this helper
        carries every other member that is parked in the source spellbook's
        `_inactive_spells` so the whole index ends up owned by the target. Each parked
        member is moved `src._inactive_spells -> tgt._inactive_spells` (plus the
        `_spell_ids` existence set and its spell-id registry entry, which moves
        without ever being unregistered - 0.2.8327, GitHub #361) and has its
        `_spellbook` / `_spell_system_states` / `_owner_conduit_id` repointed to
        the target. The active map, `_spell_id_pool`, and risk manager are
        intentionally untouched -- inactive members stay off resolution. A single
        rollback handler, registered before the moves, reverses the members moved
        on failure.

        Then, outside the Book locks, every moved member that carries an owner
        stamp (its `_owner_creations` is set) is stamped onto the target through
        `_restamp`, exactly as the flip stamps the active member (2026-10-15): it
        names the target root's store, so a notch on the target builds or leases
        from the target's store, and a managed version gets its pool there (a
        moving transfer then replaces that pool with the moved one). Each stamp
        registers its own stamp-back and, for a pool it composed, its discard. A
        member never stamped keeps no store and is moved as before: since 0.2.8248
        conjure stamps the versions staged before it too, so that is only a member
        whose stamp raised at conjure (logged); before it, every version staged
        with `bind_inactive` before conjure.

        Args:
            spell_obj: The active spell whose index is changing owners.
        """
        self.check_cleaned()
        src_book = self._source_spellbook
        tgt_book = self._target_spellbook
        tgt_states = tgt_book._spell_system_states
        spell_index = spell_obj.spell_index
        selected_id = spell_index.selected_spell_id
        target_conduit_id = self.target_conduit._id
        moved: List[Any] = []
        # Registered before the loop, over the list the loop fills: a member whose registry move raises stops the
        # loop, and the rollback still carries back exactly the members moved before it (an empty list is a no-op).
        self._register_rollback(
            partial(self._rollback_inactive_members, moved, src_book, tgt_book)
        )
        with SafeGuard(src_book._lock, tgt_book._lock):
            for member_id in spell_index.spells_in_index():
                if member_id == selected_id:
                    continue
                inactive_spell = src_book._inactive_spells.get(member_id)
                if inactive_spell is None:
                    continue
                # The member's spell_id moves in the registry with it, never left unregistered between the two
                # owners (0.2.8327, GitHub #361); a move the source does not hold raises before this member moves.
                src_book._spell_id_registry.move(member_id, src_book, tgt_book)
                src_book._inactive_spells.pop(member_id, None)
                src_book._spell_ids.discard(member_id)
                tgt_book._inactive_spells[member_id] = inactive_spell
                tgt_book._spell_ids.add(member_id)
                inactive_spell._spellbook = tgt_book
                inactive_spell._spell_system_states = tgt_states
                inactive_spell._owner_conduit_id = target_conduit_id
                moved.append((inactive_spell, member_id))
        # Outside the Book locks, under the conduit locks `execute` holds - where
        # the flip stamps the active member. A member never stamped (since 0.2.8248
        # only one whose stamp raised at conjure; before it, a version staged with
        # bind_inactive before conjure) carries no store and is moved as before;
        # every other member gets the target's stamp (2026-10-15).
        for inactive_spell, _member_id in moved:
            if inactive_spell._owner_creations is not None:
                self._restamp(inactive_spell)

    def _rollback_inactive_members(
            self,
            moved: List[Any],
            src_book: Any,
            tgt_book: Any,
    ) -> None:
        """
        Reverse a batch of inactive-member moves performed by
        `_migrate_inactive_members` when a later transfer step fails.

        Contract:
            - Each member goes back on its own, under its own SafeGuard of both
              Book locks (the forward move's order): its spell-id registry entry
              while the target holds it, the two Books' parked maps and owned
              ids, and its `_spellbook`, `_spell_system_states` and
              `_owner_conduit_id`.
            - A member that cannot be moved back stays where it is and the others
              still go back; afterwards a RuntimeError names every member left in
              the target Book, chained from the first failure, and `_rollback`
              reports it (0.2.8332, C11 of GitHub #209). Until 0.2.8332 one
              `except Exception: pass` around the whole loop stopped at the first
              member that failed and said nothing.

        Args:
            moved: List of (inactive_spell, member_id) pairs that were moved.
            src_book: The original (source) spellbook to move them back into.
            tgt_book: The target spellbook to remove them from.

        Raises:
            RuntimeError: When one or more members could not be moved back.
            Exception: Whatever reading the source Book's lineage registry or the
                source conduit's id raises, before any member moves back.
        """
        src_states = src_book._spell_system_states
        source_conduit_id = self.source_conduit._id
        left_behind: List[str] = []
        first_error: Optional[Exception] = None
        for inactive_spell, member_id in moved:
            try:
                with SafeGuard(src_book._lock, tgt_book._lock):
                    # The registry entry goes back with the member while the target holds it (GitHub #361).
                    if tgt_book._spell_id_registry.owner_of(member_id) is tgt_book:
                        tgt_book._spell_id_registry.move(member_id, tgt_book, src_book)
                    tgt_book._inactive_spells.pop(member_id, None)
                    tgt_book._spell_ids.discard(member_id)
                    src_book._inactive_spells[member_id] = inactive_spell
                    src_book._spell_ids.add(member_id)
                    inactive_spell._spellbook = src_book
                    inactive_spell._spell_system_states = src_states
                    inactive_spell._owner_conduit_id = source_conduit_id
            except Exception as error:  # best-effort undo: this member stays, the others still go back
                left_behind.append(member_id)
                if first_error is None:
                    first_error = error
        if left_behind:
            raise RuntimeError(
                f"Could not move {len(left_behind)} parked version(s) back to the source Book; they stay in the "
                f"target Book: {left_behind}"
            ) from first_error

    def _stamp_owner(self, spell: Any, conduit: Any, spellbook: Any) -> None:
        """
        Stamp `conduit` as `spell`'s owner, the way conjure and bind stamp.

        Purpose:
            One owner stamp for every transfer step that moves a member's owner:
            the root's id, name and creations store, its dynamic flag and the
            frame's CreationGateController, and the caching posture of the Book
            that owns the member (`SpellbookCreationSystem.define_conduit_into_spells`
            and the post-conjure bind paths write the same values).

        Contract:
            - Delegates to `Spell._add_owned_conduit`, which clears the spell's
              CreationContext, rebuilds its CreationContextFactory and, for an
              `Existence.managed_spell_quantity` version, ensures its pool in the
              stamped store (composed when the store holds none).
            - Registers nothing: `_restamp` owns the rollback bookkeeping, and a
              rollback calls this to stamp a member back.

        Args:
            spell: The member to stamp.
            conduit: The root conduit that owns the member after the stamp.
            spellbook: That root's Book (its caching posture is stamped).

        Returns:
            None.

        Raises:
            Exception: Whatever `_add_owned_conduit` raises (a cleaned store, no
                live `ReleaseManagedSpell` for a managed version).

        Threading:
            Takes the spell's lock, then the store's leaf lock, then the
            registry's leaf lock (inside `_add_owned_conduit`). The forward stamps
            run under both conduit locks and outside the Book locks, as the flip's
            stamp always has; rollbacks run with no conduit lock.
        """
        self.check_cleaned()
        spell._add_owned_conduit(
            conduit._id,
            conduit._name,
            conduit._creations,
            dynamic_environment=conduit.__dynamic_environment__,
            creation_gate_controller=conduit._creation_gate_controller,
            caching_enabled=spellbook._resolve_system_caching_enabled(),
        )

    def _restamp(self, spell: Any) -> None:
        """
        Stamp a member onto the target root, registering the rollback that undoes it.

        Purpose:
            Make the owner stamp follow the SpellIndex both ways (2026-10-15): the
            flip stamps the active member through this, and
            `_migrate_inactive_members` every parked member that carries a stamp,
            so after a transfer each names the target's store, and after a failed
            one the store it named before.

        Contract:
            - Before stamping, registers `_stamp_owner(spell, source, source Book)`,
              so a stamp that raises midway is still stamped back.
            - Stamps the member onto the target (`_stamp_owner`).
            - For an `Existence.managed_spell_quantity` member whose version had no
              pool in the target store before the stamp, registers - even when the
              stamp raised - `_discard_composed_pool` for the pool the stamp
              composed there. A pool the target store already held is never
              registered for discard, so a rollback never touches it.
            - Rollback runs newest first, so for one member the discard runs
              before the stamp-back, and both run after the row rollbacks, which
              are registered later.

        Args:
            spell: The member whose owner moves to the target root.

        Returns:
            None.

        Raises:
            Exception: Whatever the stamp raises, after the rollback bookkeeping
                above; the caller's transfer then rolls back.
        """
        self.check_cleaned()
        target_creations = self.target_conduit._creations
        managed = spell.existence is Existence.managed_spell_quantity
        held_pool = managed and target_creations.get_managed_quantity(spell.spell_id) is not None
        self._register_rollback(
            partial(self._stamp_owner, spell, self.source_conduit, self._source_spellbook)
        )
        try:
            self._stamp_owner(spell, self.target_conduit, self._target_spellbook)
        finally:
            if managed and not held_pool:
                composed = target_creations.get_managed_quantity(spell.spell_id)
                if composed is not None:
                    self._register_rollback(
                        partial(self._discard_composed_pool, target_creations, spell.spell_id, composed)
                    )

    def _discard_composed_pool(self, creations: Any, spell_id: str, pool: Any) -> None:
        """
        Rollback step: take back the pool a stamp of this transfer composed, and clean it.

        Contract:
            - `creations.discard_managed_quantity(spell_id, pool)` removes the pool
              only while it is still that store's pool under the id, and
              unregisters it. When the store no longer holds it - a moving
              transfer replaced it with the moved pool, which the row rollback
              already took back to the source - nothing happens.
            - A removed pool is cleaned. It is empty: the SpellIndex is disabled for
              the whole transfer, so nothing was ever leased from it, and the
              cleanup disposes nothing ("a transfer disposes nothing").

        Args:
            creations: The target store the stamp composed the pool in.
            spell_id: The managed version id.
            pool: The pool the stamp composed.

        Returns:
            None.
        """
        self.check_cleaned()
        if creations.discard_managed_quantity(spell_id, pool):
            pool.cleanup()

    def _unshare_everywhere(self, borrowers: List[Dict[str, Any]], spell_obj: Any) -> None:
        """
        Remove downstream borrower visibility instead of migrating it.

        This is the conservative borrower strategy used when `force_unshare`
        is enabled. After the moved SpellIndex changes owners, peers that used to
        borrow it from the source should stop resolving it entirely until they
        explicitly relink or are re-exposed by some later operation. It ends one
        version's loans; `execute` calls it for the active version and for each
        parked one (#557; until then only for the active one, and a parked
        version's borrower kept it), after the loans of the whole index have
        ended (`_end_index_loans`).

        The helper therefore walks every borrower contract that currently
        exposes the spell, removes the detail, and records rollback handlers
        that can rebuild the prior contract surface if the transfer fails: what
        the borrower has is read before it is taken (`_describe_share`), and given
        back after the ownership is undone (`_register_share_restore`).
        What a cluster lent has been taken back before, and is lent from the new
        owner afterwards (`_take_back_cluster_shares`, `_lend_cluster_shares`;
        #559).

        Best-effort for each borrower: one whose share can't be read or removed -
        a root that is ending meanwhile - doesn't stop the transfer or the others.

        Threading:
            Takes no ward lock, so it walks a copy of the contracts that is taken
            in one step, and tries each contract on its own. Until 0.2.8369 it
            walked the live dictionary. A linked root that ended meanwhile broke
            that walk off, and a borrower could keep its share with the old owner
            (GitHub #545).

        Args:
            borrowers: Borrower descriptors collected during preflight.
            spell_obj: Spell whose downstream borrowed visibility is being
                removed.
        """
        self.check_cleaned()
        for b in borrowers:
            if b["type"] == "contract":
                for contract in list(self.source_conduit._conduit_ward._contracts.values()):
                    try:
                        # Contracts are symmetric; removing spells from both sides by spell_id
                        for ward in (contract._ward_a, contract._ward_b):
                            if contract._check_if_exists(ward, spell_obj.spell_id):
                                owner_ward = ward
                                borrower_ward = contract._ward_b if owner_ward is contract._ward_a else contract._ward_a
                                borrower_conduit = None
                                owner_conduit = None
                                try:
                                    borrower_conduit = contract._get_peer(owner_ward)._conduit
                                except AttributeError:
                                    borrower_conduit = None
                                try:
                                    owner_conduit = contract._get_peer(borrower_ward)._conduit
                                except AttributeError:
                                    owner_conduit = None
                                if borrower_conduit is None:
                                    # The borrower's root is ending: it has nothing to lose, and nothing to get back.
                                    continue
                                share = self._describe_share(
                                    contract, owner_ward, borrower_conduit, spell_obj.spell_id,
                                )
                                owner_is_stub = False
                                try:
                                    owner_ward._conduit
                                except AttributeError:
                                    owner_is_stub = True
                                if owner_is_stub and borrower_conduit is not None:
                                    try:
                                        owner_ward._remove_spell_from_contract(
                                            spell_id=spell_obj.spell_id,
                                            conduit=borrower_conduit,
                                            conduit_id=borrower_conduit._id,
                                        )
                                    except Exception:
                                        pass
                                if owner_is_stub:
                                    primary_ward = owner_ward
                                    fallback_ward = borrower_ward
                                    primary_peer: Optional[Conduit] = borrower_conduit
                                    fallback_peer = owner_conduit
                                else:
                                    primary_ward = borrower_ward
                                    fallback_ward = owner_ward
                                    primary_peer = owner_conduit
                                    fallback_peer = borrower_conduit
                                self._register_share_restore(
                                    partial(
                                        self._restore_contract_entry_with_fallback,
                                        primary_ward=primary_ward,
                                        fallback_ward=fallback_ward,
                                        primary_peer=primary_peer,
                                        fallback_peer=fallback_peer,
                                        spell_obj=spell_obj,
                                        share=share,
                                    )
                                )
                                if owner_conduit is not None:
                                    try:
                                        borrower_ward._remove_spell_from_contract(
                                            spell_id=spell_obj.spell_id,
                                            conduit=owner_conduit,
                                            conduit_id=owner_conduit._id,
                                        )
                                    except AttributeError:
                                        if borrower_conduit is not None:
                                            try:
                                                owner_ward._remove_spell_from_contract(
                                                    spell_id=spell_obj.spell_id,
                                                    conduit=borrower_conduit,
                                                    conduit_id=borrower_conduit._id,
                                                )
                                            except Exception:
                                                pass
                                    except Exception:
                                        continue
                    except Exception:  # best-effort, as the docstring says: this contract alone is passed over
                        continue
            elif b["type"] == "cluster":
                # What a cluster lent has been taken back before (`_take_back_cluster_shares`), and is lent from the
                # new owner after (#559); the contract walk above ends the loans made by hand.
                continue

    def _borrowing_contracts(
            self, borrowers: List[Dict[str, Any]],
    ) -> List[Tuple[Contract, ConduitWard, Conduit]]:
        """
        Resolve the contract borrowers of a preflight to what a move or an end works on.

        Contract:
            - A borrower whose root is ending, or whose contract has ended since the preflight, is passed over: it has
              nothing to lose and nothing to get back.
            - The target itself is left out; its own loan ended before the flip (`_unshare_target_conduit_contract`).

        Args:
            borrowers: Borrower descriptors collected during preflight.

        Returns:
            List[Tuple[Contract, ConduitWard, Conduit]]: Each borrower's contract with the old owner, its ward and its
            conduit.
        """
        source_ward = self.source_conduit._conduit_ward
        found: List[Tuple[Contract, ConduitWard, Conduit]] = []
        for borrower in borrowers:
            if borrower["type"] != "contract":
                continue
            contract = source_ward._contracts.get(borrower["contract_id"])
            if contract is None:
                continue
            try:
                conduit = contract._get_peer(source_ward)._conduit
            except AttributeError:
                continue
            if conduit._cleaned or conduit._id == self.target_conduit._id:
                continue
            found.append((contract, conduit._conduit_ward, conduit))
        return found

    def _repoint_borrowers(self, borrowers: List[Dict[str, Any]], spell_obj: Spell) -> None:
        """
        Move every borrower's loan of the spell, or of its index, to the new owner.

        This is the continuity-preserving alternative to `_unshare_everywhere` (`force_unshare=False`). Each loan is
        taken off the old owner and lent from the new one over a link in the same direction, with the same permission
        and reason; a parked version is held as exactly that version (#552). What a cluster lent is left to
        `_take_back_cluster_shares` and `_lend_cluster_shares`. Objects that a borrower has built stay where they are.

        Contract:
            - A loan that can't be moved fails the transfer, which gives every loan back. Preflight has refused the
              borrowers that the policies keep the new owner from (`refuse_unreachable_borrowers`).
            - A borrower whose root ends while its loan moves is passed over.
            - Until #552 the new owner was asked to borrow from each borrower, the ward refused, and the refusal was
              passed over, so every borrower kept its loan from the old owner.

        Args:
            borrowers: Borrower descriptors collected during preflight.
            spell_obj: The moved spell.

        Raises:
            RuntimeError: When a ward refuses to take a loan off the old owner or to lend it from the new one.
        """
        self.check_cleaned()
        for contract, borrower_ward, borrower in self._borrowing_contracts(borrowers):
            try:
                self._move_loans(contract, borrower_ward, borrower, spell_obj)
            except (AttributeError, KeyError, RuntimeError):
                if not borrower._cleaned:
                    raise

    def _move_loans(
            self, contract: Contract, borrower_ward: ConduitWard, borrower: Conduit, spell_obj: Spell,
    ) -> None:
        """
        Move one borrower's loan of the index, and of each version of it, to the new owner.

        Contract:
            - The index loan moves first; what stays in the contract after it is what the borrower holds by version.
            - Every share is read before any is taken off: a link that nobody holds goes with its last share (#598).
            - Only the roots that the borrower pulled itself move here; a cluster's roots stay for the cluster step.

        Args:
            contract: The borrower's contract with the old owner.
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit.
            spell_obj: The moved spell.

        Raises:
            RuntimeError: When a ward refuses a step.
        """
        source_ward = self.source_conduit._conduit_ward
        target = self.target_conduit
        index = spell_obj.spell_index
        linked_by_owner = borrower._id in source_ward._initiated_index
        # Read before anything goes: a link that ends takes its marks with it (#598).
        marks = (contract._made_by_a_pull, contract._made_by_cluster)
        index_detail = contract._get_index_detail_map(source_ward).get(index.id)
        if index_detail is not None:
            permissions, reason = index_detail.permissions, index_detail.reason
            # A link borrow all made keeps the versions it had; at the new owner it is an ordinary link (#565).
            lent_by_all = BorrowAllWay.indexes.mark in index_detail.sources
            # What else asked for a version of the index, read before the link and its loans go (#612).
            beside = self._reasons_beside_the_index(contract, source_ward, borrower, index)
            self._end_index_loan(borrower_ward, borrower, index, permissions, reason, linked_by_owner)
            self._register_new_link_cut(borrower_ward, borrower)
            self._lend_reasons_beside_the_index(borrower_ward, borrower, spell_obj, beside)
            self._give_index_back(
                borrower_ward, borrower, target, index, permissions, reason, linked_by_owner,
                marks=marks, lower_allowed=lent_by_all,
            )
            self._register_rollback(
                partial(
                    self._take_back_unless_ended, borrower,
                    partial(
                        borrower_ward._remove_index_from_contract,
                        index_id=index.id, conduit=target, conduit_id=target._id, aetheric_frame=self._frame_name,
                        keep_other_reasons=False,
                    ),
                )
            )
        if contract._cleaned:
            # The index loan was all that was on the old link, and nobody holds it, so it ended with it (#598).
            return
        shares = [
            (version, self._describe_share(contract, source_ward, borrower, version))
            for version in index.spells_in_index()
            if contract._check_if_exists(source_ward, version)
        ]
        for version, share in shares:
            own_roots = tuple(root for root in share["root_spell_ids"] if not root.startswith("cluster:"))
            if own_roots:
                self._move_share(borrower_ward, borrower, self._version_spell(spell_obj, version), share, own_roots)

    def _move_share(
            self,
            borrower_ward: ConduitWard,
            borrower: Conduit,
            spell: Spell,
            share: Dict[str, Any],
            own_roots: Tuple[str, ...],
    ) -> None:
        """
        Take one version off the old owner and lend it from the new one, for the roots the borrower pulled.

        Args:
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit.
            spell: The Spell of the version that is lent.
            share: What `_describe_share` read before anything was taken.
            own_roots: The share's roots that are not a cluster's.

        Raises:
            RuntimeError: When a ward refuses to remove or to add the share.
        """
        source, target = self.source_conduit, self.target_conduit
        version = spell.spell_id
        moved = dict(share, root_spell_ids=own_roots)
        removed_roots: Tuple[Optional[str], ...] = own_roots
        if len(own_roots) == len(share["root_spell_ids"]):
            removed_roots = (None,)
        for root_spell_id in removed_roots:
            borrower_ward._remove_spell_from_contract(
                spell_id=version, conduit=source, conduit_id=source._id, root_spell_id=root_spell_id,
                aetheric_frame=self._frame_name,
            )
        self._register_share_restore(
            partial(self._restore_moved_share, borrower_ward, borrower, source, moved, spell)
        )
        # Borrow all's marks stay with the old owner: at the new one the loan is an ordinary one (#565).
        kept = tuple(root for root in own_roots if not BorrowAllWay.is_mark(root)) or (version,)
        self._register_new_link_cut(borrower_ward, borrower)
        self._give_share_back(borrower_ward, target, dict(share, root_spell_ids=kept), spell)
        self._register_rollback(
            partial(
                self._take_back_unless_ended, borrower,
                partial(
                    borrower_ward._remove_spell_from_contract,
                    spell_id=version, conduit=target, conduit_id=target._id, aetheric_frame=self._frame_name,
                ),
            )
        )

    def _reasons_beside_the_index(
            self, contract: Contract, source_ward: ConduitWard, borrower: Conduit, index: SpellIndex,
    ) -> List[Tuple[str, Dict[str, Any]]]:
        """
        Read what else than the index link asks for each version of the index that a borrower has (GitHub #612).

        Contract:
            - A borrow by hand or a dependency counts. Borrow all's marks and a cluster's roots go their own way.
            - Read before anything is taken: the loans go with the index link.

        Args:
            contract: The borrower's contract with the old owner.
            source_ward: The old owner's ward.
            borrower: The borrowing conduit.
            index: The moved index.

        Returns:
            List[Tuple[str, Dict[str, Any]]]: Each version that has such a reason, with its share as `_describe_share`
            reads it, its `root_spell_ids` cut to those reasons.
        """
        _, members = self._index_loan_reasons(contract, source_ward, index)
        beside: List[Tuple[str, Dict[str, Any]]] = []
        for version, reasons in members.items():
            own = tuple(sorted(
                root for root in reasons if not BorrowAllWay.is_mark(root) and not root.startswith("cluster:")
            ))
            if own:
                share = self._describe_share(contract, source_ward, borrower, version)
                beside.append((version, dict(share, root_spell_ids=own)))
        return beside

    def _lend_reasons_beside_the_index(
            self, borrower_ward: ConduitWard, borrower: Conduit, spell_obj: Spell,
            beside: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        """
        Lend the versions that had a reason of their own from the new owner, before the index link moves (#612).

        Contract:
            - By spell_id and once for each reason, so that a version the moved link doesn't hand over is lent too.
              The link that comes after finds these loans and adds nothing to them.
            - Each loan's undo is registered as it's made, so that a failed transfer takes it back.

        Args:
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit.
            spell_obj: The moved spell.
            beside: What `_reasons_beside_the_index` read.

        Raises:
            RuntimeError: When a ward refuses the link or a loan.
        """
        target = self.target_conduit
        for version, share in beside:
            spell = self._version_spell(spell_obj, version)
            for root in share["root_spell_ids"]:
                self._give_share_back(borrower_ward, target, dict(share, root_spell_ids=(root,)), spell)
                contract = borrower_ward._find_contract_by_id(target._id)
                self._register_rollback(partial(
                    self._take_back_unless_ended, borrower,
                    partial(borrower_ward._remove_root_from_contracts, root_spell_id=root, conduit=target,
                            aetheric_frame=self._frame_name, only_shares={(contract._id, version)}),
                ))

    def _register_new_link_cut(self, borrower_ward: ConduitWard, borrower: Conduit) -> None:
        """
        Register the undo of a link to the new owner that the move is about to make (GitHub #598).

        Contract:
            - Nothing is registered when the borrower is linked to the new owner already.
            - Registered before anything is put on the link, so that it runs after all of that has gone again. It
              removes the link only when nothing is on it, also one that would be kept on its own.

        Args:
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit.

        Returns:
            None.
        """
        target = self.target_conduit
        if borrower_ward._find_contract(target) is None:
            self._register_rollback(
                partial(self._take_back_unless_ended, borrower, partial(borrower_ward._cut_empty_link, target))
            )

    def _restore_moved_share(
            self, borrower_ward: ConduitWard, borrower: Conduit, owner: Conduit, share: Dict[str, Any], spell: Spell,
    ) -> None:
        """
        Give a moved share back to the old owner during the rollback, unless the borrower's root has ended.

        Args:
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit; an ended one is owed nothing.
            owner: The old owner, which owns the spell again by now.
            share: The share as it was.
            spell: The spell that was lent.

        Raises:
            RuntimeError: When a ward refuses; `_rollback` reports it.
        """
        if not borrower._cleaned:
            self._give_share_back(borrower_ward, owner, share, spell)

    @staticmethod
    def _take_back_unless_ended(borrower: Conduit, step: Callable[[], object]) -> None:
        """
        Take back, in the rollback, what the new owner lent a borrower, unless the borrower's root has ended.

        An ended root has nothing left to take back, and its ward refuses every call.

        Args:
            borrower: The borrowing conduit.
            step: The ward call that takes the loan off the new owner.

        Raises:
            RuntimeError: When the ward refuses; `_rollback` reports it.
        """
        if not borrower._cleaned:
            step()

    def _end_index_loans(self, borrowers: List[Dict[str, Any]], spell_obj: Spell) -> None:
        """
        End every borrower's loan of the whole index, for the default `force_unshare=True` (#557).

        Contract:
            - `_unshare_everywhere` can't take a version that an index loan governs off on its own, so the index loan
              ends first. Until #557 it was passed over, and the borrower kept the index from the old owner.

        Args:
            borrowers: Borrower descriptors collected during preflight.
            spell_obj: The moved spell.

        Raises:
            RuntimeError: When a ward refuses to remove an index loan.
        """
        self.check_cleaned()
        source_ward = self.source_conduit._conduit_ward
        index = spell_obj.spell_index
        for contract, borrower_ward, borrower in self._borrowing_contracts(borrowers):
            detail = contract._get_index_detail_map(source_ward).get(index.id)
            if detail is not None:
                self._end_index_loan(
                    borrower_ward, borrower, index, detail.permissions, detail.reason,
                    borrower._id in source_ward._initiated_index,
                )

    def _end_index_loan(
            self,
            borrower_ward: ConduitWard,
            borrower: Conduit,
            index: SpellIndex,
            permissions: Permissions,
            reason: DetailReason,
            linked_by_owner: bool,
    ) -> None:
        """
        Take one borrower's loan of the whole index off the old owner, and note how to give it back.

        Args:
            borrower_ward: The borrower's ward.
            borrower: The borrowing conduit.
            index: The moved index.
            permissions: The loan's permission.
            reason: The loan's reason.
            linked_by_owner: Whether the owner had made the link.

        Raises:
            RuntimeError: When the ward refuses.
        """
        source = self.source_conduit
        contract = borrower_ward._find_contract_by_id(source._id)
        sources, member_sources = self._index_loan_reasons(contract, source._conduit_ward, index)
        marks = (False, None) if contract is None else (contract._made_by_a_pull, contract._made_by_cluster)
        borrower_ward._remove_index_from_contract(
            index_id=index.id, conduit=source, conduit_id=source._id, aetheric_frame=self._frame_name,
            keep_other_reasons=False,
        )
        self._register_share_restore(
            partial(
                self._give_index_back, borrower_ward, borrower, source, index, permissions, reason, linked_by_owner,
                marks=marks, sources=sources, member_sources=member_sources,
            )
        )

    def _give_index_back(
            self,
            borrower_ward: ConduitWard,
            borrower: Conduit,
            owner: Conduit,
            index: SpellIndex,
            permissions: Permissions,
            reason: DetailReason,
            linked_by_owner: bool,
            *,
            marks: Tuple[bool, Optional[str]],
            lower_allowed: bool = False,
            sources: Optional[Set[str]] = None,
            member_sources: Optional[Dict[str, Set[str]]] = None,
    ) -> None:
        """
        Lend a borrower the whole index from an owner, linking first as the link had been made.

        Used to move an index loan to the new owner, and to give it back in the rollback. A borrower whose root has
        ended is owed nothing. The active version isn't checked, since the link existed: a version that may not go
        (D90) leaves the borrower nothing active until an allowed one is (D86).

        Args:
            borrower_ward: The borrower's ward, which pulls the index.
            borrower: The borrowing conduit.
            owner: Who owns the index now.
            index: The index.
            permissions: The loan's permission.
            reason: The loan's reason.
            linked_by_owner: Whether the owner had made the link.
            lower_allowed: Lend versions below `permissions` with their own, as borrow all had (#565).
            sources: The reasons of the link as it was, for a rollback; None for an ordinary loan.
            member_sources: The reasons of its versions as they were, for a rollback.

        Raises:
            RuntimeError: When a ward refuses the link or the loan.
        """
        if borrower._cleaned:
            return
        if borrower_ward._find_contract_by_id(owner._id) is None:
            if linked_by_owner:
                owner._conduit_ward._link_recorded(borrower)
            else:
                borrower_ward._link_recorded(owner)
            borrower_ward._mark_new_link(owner, *marks)
        borrower_ward._add_index_to_contract(
            index=index, conduit=owner, conduit_id=owner._id, permissions=permissions, reason=reason,
            aetheric_frame=self._frame_name, moving=True,
            lower_allowed=lower_allowed or any(BorrowAllWay.is_mark(source) for source in sources or ()),
            sources=sources,
        )
        if member_sources:
            contract = borrower_ward._find_contract_by_id(owner._id)
            with contract._lock:
                lent = contract._get_detail_map(owner._conduit_ward)
                for version, reasons in member_sources.items():
                    if version in lent:
                        for source in reasons:
                            lent[version].add_source(source)

    @staticmethod
    def _index_loan_reasons(
            contract: Optional[Contract],
            owner_ward: ConduitWard,
            index: SpellIndex,
    ) -> Tuple[Set[str], Dict[str, Set[str]]]:
        """
        The reasons of an index loan and of its versions, as a rollback puts them back (borrow all's marks, #565).

        Args:
            contract: The borrower's contract with the owner, or None when it is gone.
            owner_ward: The owner's ward.
            index: The lent index.

        Returns:
            Tuple[Set[str], Dict[str, Set[str]]]: The link's reasons, and each version's that has some.
        """
        if contract is None:
            return set(), {}
        with contract._lock:
            index_detail = contract._get_index_detail_map(owner_ward).get(index.id)
            lent = contract._get_detail_map(owner_ward)
            sources = set(index_detail.sources) if index_detail is not None else set()
            members = {
                version: set(lent[version].sources)
                for version in index.spells_in_index() if version in lent and lent[version].sources
            }
        return sources, members

    def _version_spell(self, spell_obj: Spell, version: str) -> Spell:
        """
        Return the Spell of one version of the moved index, wherever the move has it now.

        Args:
            spell_obj: The moved spell, the index's active version.
            version: The spell_id asked for.

        Returns:
            Spell: `spell_obj` for the active version, else the parked Spell that owns the spell_id.

        Raises:
            RuntimeError: When neither Book has it.
        """
        if version == spell_obj.spell_id:
            return spell_obj
        for book in (self._target_spellbook, self._source_spellbook):
            spell = book._inactive_spells.get(version)
            if spell is None and book._spells_by_id is not None:
                spell = book._spells_by_id.get(version)
            if spell is not None:
                return spell
        raise RuntimeError(f"Neither Book of this transfer has the version {version}.")

    def _link_from_old_owner(self) -> Optional[bool]:
        """
        Tell whether the old and the new owner are linked, and who had made the link, before any loan ends.

        A cluster lends the moved spell back to the old owner over that link, and the transfer may cut it when the
        target's own loan was the last thing on it.

        Returns:
            Optional[bool]: True when the new owner made the link, False when the old one did, None when there is none.
        """
        if self.source_conduit._conduit_ward._find_contract(self.target_conduit) is None:
            return None
        return self.source_conduit._id in self.target_conduit._conduit_ward._initiated_index

    def _take_back_cluster_shares(
            self, spell_obj: Spell,
    ) -> List[Tuple[ConduitCluster, Dict[str, Tuple[Conduit, bool, Set[str]]], List[str], bool]]:
        """
        Take back what every cluster of the old owner lent of the index, and take the old owner off its list.

        Contract:
            - Runs first in both modes, so that what is left to end or move is what the borrowers asked for themselves
              (#552, #559, #599). Only the cluster's reasons go.
            - A cluster counts when it lists the index, shares everything, or lends it as a cluster spell over its
              switches, which lists no spell bound after the join. A listed index's shares by hand are taken off the old
              owner too.
            - `_lend_cluster_shares` lends each again from the new owner afterward. Lending earlier would be undone by
              the default's ending, which takes every loan that the old owner's contracts carry of the spell.

        Args:
            spell_obj: The moved spell.

        Returns:
            List[Tuple[ConduitCluster, Dict[str, Tuple[Conduit, bool, Set[str]]], List[str], bool]]: Each cluster that lent the
            index, with what `_take_back_cluster_loans` returned for it, the spell ids the old owner had shared by hand,
            and whether the cluster listed the index.

        Raises:
            RuntimeError: When a cluster's loan can't be taken back.
        """
        self.check_cleaned()
        source_id = self.source_conduit._id
        index = spell_obj.spell_index
        cloud = self._get_source_conduit_cloud()
        taken: List[Tuple[ConduitCluster, Dict[str, Tuple[Conduit, bool, Set[str]]], List[str], bool]] = []
        for name in cloud.get_clusters_for_conduit(source_id):
            cluster = cloud.get_cluster(name)
            listed = index in cluster.get_shared_spells().get(source_id, set())
            cluster_spell = self.source_conduit._conduit_ward._is_cluster_spell(spell_obj)
            if not (listed or cluster.share_everything or cluster_spell):
                continue
            hand: List[str] = []
            if listed:
                hand = cluster.remove_hand_shares(source_id, index)
                for spell_id in hand:
                    self._register_share_restore(partial(cluster.add_hand_share, source_id, spell_id, index))
            held = self._take_back_cluster_loans(cluster, spell_obj)
            if listed:
                cluster.remove_shared_spell(source_id, index)
            taken.append((cluster, held, hand, listed))
        return taken

    def _lend_cluster_shares(
            self,
            spell_obj: Spell,
            summary: Dict[str, Any],
            taken: List[Tuple[ConduitCluster, Dict[str, Tuple[Conduit, bool, Set[str]]], List[str], bool]],
            old_owner_link: Optional[bool],
    ) -> None:
        """
        Have each cluster that lent the index lend it from the new owner, when that is a member (#552, #559, #599).

        Contract:
            - In both modes: a cluster's loan follows the spell, whatever happens to the loans made by hand.
            - When the new owner is a member, the cluster lists it, and its shares by hand move to it; it lends at once,
              through the wards, under this transfer's claim: the members that held the spell, and the old owner, are
              linked with the new owner in the direction of their old link; any other member is lent to over the link it
              has.
            - `summary["cluster_members_without_it"]` gets every member that doesn't have it from the new owner
              afterwards: those that lose it when the new owner is no member, those that the cluster couldn't lend to
              when it is one.

        Args:
            spell_obj: The moved spell.
            summary: The transfer's plan, which the report is made from.
            taken: What `_take_back_cluster_shares` returned.
            old_owner_link: What `_link_from_old_owner` found.
        """
        self.check_cleaned()
        target_id = self.target_conduit._id
        index = spell_obj.spell_index
        without: Set[str] = set()
        for cluster, held, hand, listed in taken:
            if target_id in cluster.get_members():
                if listed:
                    cluster.add_shared_spell(target_id, index)
                    self._register_rollback(partial(cluster.remove_shared_spell, target_id, index))
                for spell_id in hand:
                    cluster.add_hand_share(target_id, spell_id, index)
                if hand:
                    self._register_rollback(partial(cluster.remove_hand_shares, target_id, index))
                without.update(self._lend_from_new_owner(cluster, spell_obj, held, old_owner_link, hand))
                continue
            without.update(
                member_id for member_id, (member, _linked, _had) in held.items()
                if not self._holds_from_target(member, spell_obj)
            )
        summary["cluster_members_without_it"].extend(sorted(without))

    def _take_back_cluster_loans(
            self, cluster: ConduitCluster, spell_obj: Spell,
    ) -> Dict[str, Tuple[Conduit, bool, Set[str]]]:
        """
        Take back from every member what the cluster lent of the moved index from the old owner.

        Contract:
            - Only the cluster's own reasons are taken: the shares by hand, with the dependencies that came with them,
              and what the cluster's switch lent of the index, with the parts it brought. A loan that a member pulled
              itself stays for `_repoint_borrowers`. No link is cut.
            - The rollback lends each back from the old owner under the same reasons.

        Args:
            cluster: A cluster that lends the index from the old owner.
            spell_obj: The moved spell.

        Returns:
            Dict[str, Tuple[Conduit, bool, Set[str]]]: For each member that held it: the member, whether the old owner
            had made its link, and the versions it held, held back ones too.

        Raises:
            RuntimeError: When a ward can't take a loan back.
        """
        source = self.source_conduit
        source_ward = source._conduit_ward
        index = spell_obj.spell_index
        versions = tuple(index.spells_in_index())
        mark = cluster._mark(source._id)
        switched_mark = BorrowAllWay.cluster_mark(cluster.name, source._id)
        by_index = cluster.share_by is BorrowAllWay.indexes
        held: Dict[str, Tuple[Conduit, bool, Set[str]]] = {}
        for member_id in sorted(cluster.get_members()):
            if member_id == source._id:
                continue
            member = cluster._resolve_conduit_by_id(member_id)
            if member is None or member._cleaned:
                continue
            ward = member._conduit_ward
            contract = ward._find_contract(source)
            if contract is None:
                continue
            roots: Dict[str, Optional[str]] = {}
            switched = False
            with contract._lock:
                details = contract._get_detail_map(source_ward)
                reasons = [(version, details[version].sources) for version in versions if version in details]
                index_detail = contract._get_index_detail_map(source_ward).get(index.id)
                if index_detail is not None:
                    reasons.append((None, index_detail.sources))
                for version, sources in reasons:
                    for reason in sources:
                        if reason == switched_mark:
                            switched = True
                        elif reason.startswith(mark) and not BorrowAllWay.is_mark(reason):
                            if roots.get(reason) is None:
                                roots[reason] = version
            if not roots and not switched:
                continue
            linked_by_owner = member_id in source_ward._initiated_index
            links = set(ward._contracts)
            gone = set(roots)
            had = {version for version, _ in reasons if version is not None}
            if switched:
                ward._give_back_switched_index(source, cluster.name, index)
                self._register_share_restore(partial(
                    self._lend_switched_again, member, source, cluster, index, moving=had,
                ))
                # The parts that the switch brought carry the share of each version, and come back with it.
                gone |= {cluster._cluster_root_id(source._id, version) for version in versions}
            for root in sorted(gone):
                result = ward._remove_root_from_contracts(
                    root_spell_id=root, links_before=links, aetheric_frame=self._frame_name,
                )
                if result["failed"]:
                    raise RuntimeError(
                        f"Could not take back the cluster '{cluster.name}' loan of {spell_obj.spell_name!r} from "
                        f"{member.name!r}: {result['failed']}"
                    )
            for root, version in sorted(roots.items()):
                self._register_share_restore(
                    partial(
                        self._lend_cluster_root, member, source,
                        spell_obj if version is None else self._version_spell(spell_obj, version), root,
                        linked_by_owner,
                        cluster.auto_link_dependencies,
                        cluster_name=cluster.name,
                        by_index=by_index,
                        held=had,
                    )
                )
            held[member_id] = (member, linked_by_owner, had)
        return held

    def _lend_switched_again(
            self, member: Conduit, owner: Conduit, cluster: ConduitCluster, index: SpellIndex, *,
            moving: Collection[str] = (),
    ) -> None:
        """
        Lend a member one index under a cluster's switch from an owner, as the switch does (#599).

        Used to move the cluster's loans to the new owner and to give them back in the rollback. A member whose root has
        ended is passed over.

        Args:
            member: The borrowing member.
            owner: The lending conduit.
            cluster: The cluster.
            index: The index.
            moving: Versions the member held before the move, so that a blocked one comes held back (#569).

        Raises:
            RuntimeError: When a ward refuses a loan.
        """
        if member._cleaned:
            return
        narrow = not cluster.share_everything
        refused = member._conduit_ward._lend_switched_index(
            owner, cluster.name, index, cluster.share_by, cluster_spells_only=narrow,
            bring_parts=narrow and cluster.auto_link_dependencies, moving=moving,
        )
        if refused:
            raise RuntimeError("; ".join(refused))

    def _undo_new_switch(
            self, member: Conduit, cluster_name: str, index: SpellIndex, roots: Tuple[str, ...], new_link: bool,
    ) -> None:
        """
        Take back what a cluster's switch lent a member from the new owner, during a failed transfer (#599).

        Args:
            member: The member.
            cluster_name: The cluster.
            index: The moved index.
            roots: The shares' reasons, one for each version.
            new_link: Whether the link to the new owner was made for this loan.

        Raises:
            RuntimeError: When a ward refuses.
        """
        ward = member._conduit_ward
        target = self.target_conduit
        ward._give_back_switched_index(target, cluster_name, index)
        if new_link:
            ward._drop_cluster_switch(target, cluster_name)
        links = set(ward._contracts)
        for root in roots:
            ward._remove_root_from_contracts(root_spell_id=root, links_before=links, aetheric_frame=self._frame_name)
        if new_link:
            ward._cut_empty_link(target)

    def _lend_from_new_owner(
            self,
            cluster: ConduitCluster,
            spell_obj: Spell,
            held: Dict[str, Tuple[Conduit, bool, Set[str]]],
            old_owner_link: Optional[bool],
            hand: List[str],
    ) -> Set[str]:
        """
        Lend the moved spell from its new owner to every other member of a cluster, as the cluster does (#599).

        Contract:
            - A member that held it, or the old owner, is linked with the new owner first when it isn't, in the
              direction of its old link. Any other member is lent to over the link it has; without one it gets nothing,
              as at a join.
            - The shares by hand are lent one by one, the cluster's switch lends what it shares by itself.
            - A member that can't be lent to is named, as a cluster passes over a member it can't share with.

        Args:
            cluster: The cluster that now shares the index from the new owner.
            spell_obj: The moved spell.
            held: What `_take_back_cluster_loans` returned.
            old_owner_link: What `_link_from_old_owner` found.
            hand: The spell ids shared by hand, now of the new owner.

        Returns:
            Set[str]: The members that don't have the spell from the new owner.
        """
        target = self.target_conduit
        index = spell_obj.spell_index
        by_index = cluster.share_by is BorrowAllWay.indexes
        roots = tuple(cluster._cluster_root_id(target._id, spell_id) for spell_id in hand)
        part_roots = tuple(cluster._cluster_root_id(target._id, version) for version in index.spells_in_index())
        without: Set[str] = set()
        for member_id in sorted(cluster.get_members()):
            if member_id == target._id:
                continue
            member = cluster._resolve_conduit_by_id(member_id)
            if member is None or member._cleaned:
                continue
            ward = member._conduit_ward
            linked_by_owner = False
            if member_id in held:
                linked_by_owner = held[member_id][1]
            elif member_id == self.source_conduit._id and old_owner_link is not None:
                linked_by_owner = old_owner_link
            elif ward._find_contract(target) is None:
                without.add(member_id)
                continue
            links = set(ward._contracts)
            new_link = ward._find_contract(target) is None
            try:
                if new_link:
                    if linked_by_owner:
                        target._conduit_ward._link_recorded(member)
                    else:
                        ward._link_recorded(target)
                    ward._mark_new_link(target, False, cluster.name)
                had = held[member_id][2] if member_id in held else set()
                for spell_id, root in zip(hand, roots):
                    self._lend_cluster_root(
                        member, target, self._version_spell(spell_obj, spell_id), root, linked_by_owner,
                        cluster.auto_link_dependencies, cluster_name=cluster.name, moving=member_id in held,
                        by_index=by_index, held=had,
                    )
                self._lend_switched_again(member, target, cluster, index, moving=had)
            except RuntimeError as error:
                self._logger.warning(
                    f"Cluster '{cluster.name}' could not lend {spell_obj.spell_name!r} to {member.name!r} from its "
                    f"new owner: {error}",
                    "_lend_from_new_owner",
                )
                self._undo_new_switch(member, cluster.name, index, roots + part_roots, new_link)
                without.add(member_id)
                continue
            self._register_rollback(
                partial(
                    self._take_back_unless_ended, member,
                    partial(self._undo_new_switch, member, cluster.name, index, roots + part_roots,
                            links != set(ward._contracts) and new_link),
                )
            )
        return without

    def _lend_cluster_root(
            self,
            member: Conduit,
            owner: Conduit,
            spell: Spell,
            root_spell_id: str,
            linked_by_owner: bool,
            link_dependencies: bool,
            *,
            cluster_name: str,
            moving: bool = False,
            by_index: bool = False,
            held: Collection[str] = (),
    ) -> None:
        """
        Lend one share by hand to a cluster member, as the cluster does, linking first when needed.

        A member whose root has ended is passed over. A link made here is the cluster's, so that it goes when no
        cluster needs it (GitHub #598).

        Args:
            member: The borrowing member.
            owner: The lending conduit.
            spell: The spell.
            root_spell_id: The cluster's root for this share.
            linked_by_owner: Which side makes a missing link: the owner when True, the member when False.
            link_dependencies: Whether the spell's dependencies come along, as the cluster is set.
            cluster_name: The cluster that lends.
            moving: Whether the member held this loan from the old owner, so that a block holds it back (#569).
            by_index: Whether the cluster shares by SpellIndex, and the index is followed too (#599).
            held: Versions the member held before a move, so that a blocked one comes held back over the index.

        Raises:
            RuntimeError: When a ward refuses the link or the loan.
        """
        if member._cleaned:
            return
        ward = member._conduit_ward
        if ward._find_contract(owner) is None:
            if linked_by_owner:
                owner._conduit_ward._link_recorded(member)
            else:
                ward._link_recorded(owner)
            ward._mark_new_link(owner, False, cluster_name)
        ward._add_spell_to_contract(
            spell=spell,
            conduit=owner,
            conduit_id=owner._id,
            permissions=Permissions.for_lending(spell.permissions),
            aetheric_frame=self._frame_name,
            reason=DetailReason.root,
            root_spell_id=root_spell_id,
            link_dependencies=link_dependencies,
            moving=moving,
        )
        if by_index:
            ward._lend_shared_index(owner, spell.spell_index, root_spell_id, moving=held)

    def _holds_from_target(self, member: Conduit, spell_obj: Spell) -> bool:
        """
        Tell whether a conduit holds the moved spell's active version from the new owner.

        Args:
            member: The conduit.
            spell_obj: The moved spell.

        Returns:
            bool: True when a contract with the new owner lends it.
        """
        contract = member._conduit_ward._find_contract(self.target_conduit)
        return contract is not None and contract._check_if_exists(
            self.target_conduit._conduit_ward, spell_obj.spell_id,
        )

    def _transfer_owned_dependencies(self, deps: List[str]) -> None:
        """
        Transfer the source-owned dependencies' indexes alongside the root spell's SpellIndex.

        This is the ownership-preserving dependency strategy. Each dependency is
        transferred with a nested `TransferOfOwnership`, but the recursion is
        deliberately shallow for this pass: nested transfers do not continue
        pulling their own dependencies unless a higher-level caller explicitly
        requests that behavior.

        Contract:
            - A dependency spell_id names the version the root was compiled
              against; the sub-transfer moves that version's whole index, handed
              the spell the index has active in the source Book, resolved by
              `_owned_dependency_spell`. The spell_id lookup answers the version
              itself since 0.2.8253, so a parked Spell object is never handed to
              a sub-transfer.
            - A dependency the source does not own, or whose index has no active
              spell, is skipped; so is one whose sub-transfer fails.
            - Each sub-transfer is cleaned up here, also when it failed
              (0.2.8355, GitHub #490).

        Args:
            deps: Dependency spell ids discovered during preflight.
        """
        self.check_cleaned()
        for dep_id in deps:
            try:
                dep_spell = self._owned_dependency_spell(dep_id)
                if dep_spell is None:
                    continue
                sub_transfer = TransferOfOwnership(
                    source_conduit=self.source_conduit,
                    target_conduit=self.target_conduit,
                    spell=dep_spell,
                    move_creations=self.move_creations,
                    include_dependencies=False,  # avoid deep recursion unless explicitly requested
                    force_unshare=self.force_unshare,
                    invalidate_after_transfer=self.invalidate_after_transfer,
                    mark_dependencies_dirty=self.mark_dependencies_dirty,
                )
                try:
                    sub_transfer.execute()
                finally:
                    sub_transfer.cleanup()
                # Mark the dependency's SpellIndex dirty if requested
                if self.invalidate_after_transfer:
                    if isinstance(dep_spell.spell_index, SpellIndex):
                        self._mark_lineage_dirty(dep_spell)
            except Exception:
                continue

    def _dirty_dependencies(self, deps: List[str]) -> None:
        """
        Leave dependencies in place but force their indexes back through
        validation.

        This is the lightweight dependency strategy used when the transfer
        should not migrate dependency ownership. Rather than moving those
        indexes, it marks them dirty so downstream runtime state is not
        trusted blindly after the root transfer changes ownership/topology.

        Args:
            deps: Dependency spell ids whose indexes should be marked dirty.
        """
        self.check_cleaned()
        for dep_id in deps:
            try:
                dep_spell = self.source_conduit.get_spell_by_spell_id(dep_id, self._frame_name)
                if dep_spell is None:
                    continue
                if isinstance(dep_spell.spell_index, SpellIndex):
                    self._mark_lineage_dirty(dep_spell)
            except Exception:
                continue

    # ------------------------------------------------------------------
    # Change-control / incidents
    # ------------------------------------------------------------------
    def _record_change_intent(self, summary: Dict[str, Any]) -> None:
        """
        Publish a pending-change record before the transfer mutates ownership.

        This is the change-control breadcrumb for the operation. It tells the
        surrounding governance layer that a SpellIndex is about to undergo an
        ownership rewrite and records enough metadata for later diagnostics or
        manual inspection if the transfer fails mid-flight.

        The write is intentionally idempotent for a given `op_id`, and it is
        best-effort so observability failures do not block the runtime from
        attempting the actual ownership move.

        Args:
            summary: Preflight payload that describes the SpellIndex, endpoints,
                borrowers, dependencies, creations, and transfer options.
        """
        self.check_cleaned()
        try:
            existing = self._change_control_manager.get_pending_change(summary["spell_index"].id)
            if existing and existing.get("op_id") == summary["op_id"]:
                return
            self._change_control_manager.register_pending_change(
                spell_index=summary["spell_index"],
                reason="ownership_transfer",
                metadata={
                    "spell_id": summary["spell_id"],
                    "source_conduit_id": summary["source"],
                    "target_conduit_id": summary["target"],
                    "borrowers": summary["borrowers"],
                    "dependencies": summary["dependencies"],
                    "creations": summary["creations"],
                    "op_id": summary["op_id"],
                    "options": summary["options"],
                },
            )
        except Exception:
            # Best-effort; failures here should not block the transfer.
            pass

    def _clear_change_intent(self, spell_index: SpellIndex) -> None:
        """
        Remove the pending-change record after a successful transfer.

        Once ownership has been moved and the operation reaches its success
        path, the transfer should no longer appear as an in-flight control-plane
        rewrite. Clearing the pending-change entry is the bookkeeping step that
        closes that loop.

        Args:
            spell_index: SpellIndex whose pending transfer record should be
                cleared.
        """
        self.check_cleaned()
        try:
            self._change_control_manager.clear_pending_change(spell_index.id)
        except Exception:
            pass

    def _versions_left_in_target(self, spell_index: SpellIndex) -> List[Dict[str, str]]:
        """
        Internal

        Name the versions of the transferred SpellIndex the target Book still owns after a failed transfer's rollback.

        Purpose:
            A complete rollback leaves the target Book owning none of the index's versions - one Book owns each
            spell_id, so before the transfer it owned none of them. Whatever it still owns, the rollback left behind
            (0.2.8332, C11 of GitHub #209).

        Args:
            spell_index: The SpellIndex the transfer tried to move.

        Returns:
            List[Dict[str, str]]: {"spell_id": <id>, "state": "parked" | "active"} for each version the target Book
                owns, by spell_id; empty after a complete rollback.

        Raises:
            Exception: Whatever reading the target Book raises - one torn down meanwhile; `execute` reports it as one
                more undo failure.

        Threading:
            Takes the target Book's lock alone, which the rollback no longer holds.
        """
        target_book = self._target_spellbook
        left: List[Dict[str, str]] = []
        with target_book._lock:
            for member_id in sorted(spell_index.spells_in_index()):
                if member_id not in target_book._spell_ids:
                    continue
                state = "parked" if member_id in target_book._inactive_spells else "active"
                left.append({"spell_id": member_id, "state": state})
        return left

    @staticmethod
    def _parked_repair(left_in_target: List[Dict[str, str]], target_conduit_id: str) -> str:
        """
        Internal

        The repair for the parked versions a failed transfer's rollback left in the target Book (0.2.8332, C11 of
        GitHub #209).

        Contract:
            - Names each parked version left behind and the repair the C11 probe verified: retire it through the target
              conduit's `cleanup_spell`, by the spell_id the report lists (`cleanup_spell(spell_id=...)`, since the
              owner's go of 2026-12-13). Until then the target Book's teardown cleans the SpellIndex the source still
              uses, because the target holds only a parked version of it.
            - An active version left behind gets no repair here: none has been verified for it.

        Args:
            left_in_target: `_versions_left_in_target`'s report.
            target_conduit_id: The target conduit's id.

        Returns:
            str: The repair, or "" when no parked version was left behind.
        """
        parked = [entry["spell_id"] for entry in left_in_target if entry["state"] == "parked"]
        if not parked:
            return ""
        return (
            f"Repair: retire each parked version left in the target Book through the target conduit "
            f"{target_conduit_id} - Conduit.cleanup_spell(spell_id=<its spell_id>) - for {parked}; until then the "
            "target Book's teardown cleans the SpellIndex the source still uses."
        )

    def _report_incomplete_rollback(
        self,
        error: Exception,
        summary: Dict[str, Any],
        rollback_failures: List[str],
        left_in_target: List[Dict[str, str]],
    ) -> None:
        """
        Internal

        Say that a failed transfer's rollback was incomplete: one note on the error `execute` re-raises and one ERROR
        line (0.2.8332, C11 of GitHub #209).

        Contract:
            - The note goes on the same exception object, so the caller catches the type it always did and sees the
              note under its traceback. It names the undo steps that failed, the versions left in the target Book
              and, for a parked one, the repair (`_parked_repair`).
            - The ERROR line carries the same text through the source conduit's SafeLogger. It is best-effort: a
              logger torn down with its conduit must not replace the transfer's error, so a failure to log is added
              to the error as a second note ("The ERROR line could not be logged: ...") rather than dropped.

        Args:
            error: The transfer's original error.
            summary: The transfer's preflight summary (spell_id, source, target).
            rollback_failures: The undo steps that raised, one line each.
            left_in_target: The versions the target Book still owns.

        Returns:
            None.
        """
        left = ", ".join(f"{entry['spell_id']} ({entry['state']})" for entry in left_in_target) or "none"
        failed_steps = "; ".join(rollback_failures) or "none"
        message = (
            f"Ownership transfer of the SpellIndex of spell_id {summary['spell_id']} from conduit {summary['source']} "
            f"to {summary['target']} failed and its rollback was incomplete. Versions left in the target Book: {left}. "
            f"Undo steps that failed: {failed_steps}."
        )
        repair = self._parked_repair(left_in_target, summary["target"])
        if repair:
            message += " " + repair
        error.add_note(message)
        try:
            self._logger.error(message, "execute", exc_info=False)
        except Exception as log_error:  # best-effort logging: the transfer's original error must stay the one raised
            error.add_note(f"The ERROR line could not be logged: {type(log_error).__name__}: {log_error}")

    def _record_incident(
        self,
        summary: Dict[str, Any],
        exc: Exception,
        rollback_failures: Optional[List[str]] = None,
        left_in_target: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        """
        Emit incident records for transfer failure or missing revalidation
        support.

        Incident emission is deliberately secondary to runtime recovery. The
        transfer first tries to restore a coherent SpellIndex state; this helper
        then records what failed so operators or future automation can inspect
        the partial move with the same preflight metadata that informed the
        transfer itself.

        Contract:
            - The `ownership_transfer_failed` incident's details carry, beside the
              preflight metadata, `rollback_failures` (the undo steps that raised,
              one line each) and `left_in_target` ({"spell_id", "state"} per version
              the target Book still owns), both empty when the rollback completed
              (0.2.8332, C11 of GitHub #209).
            - When a version was left behind the incident is critical, its summary
              ends with "(rollback incomplete: ...)" and `details["repair"]` names
              the repair for the parked ones. Undo failures with nothing left behind
              keep severity error with the same summary ending. A completed rollback
              records severity error and the error's text, as before.
            - Since 0.2.8335 (patch incidents_and_change_records_2026_12_15,
              lifecycle P6) both incidents - the failure and the revalidation
              reminder - keep their kinds, severities, summaries and details, and
              carry: the Book that owns the lineage after the rollback, as
              `SpellSystemStates.owner_spellbook_id` reports it (the source
              conduit's Book when the registry has none); the lineage; the
              source and target conduits; the TRANSFER_OWNERSHIP request id as
              their change id (`execute` runs inside that transaction; None when
              the transfer is driven outside one); and the error's type name
              and text as their root cause. Then the post-open check: when the
              lineage has no open reason left in that Book, the IncidentManager
              is told it settled, so every open incident keeps an open reason.
            - Best-effort, as before: a failing incident manager does not replace
              the transfer's error. Since 0.2.8332 its failure to record the
              `ownership_transfer_failed` incident is added to that error as a note
              ("The ownership_transfer_failed incident could not be recorded: ...")
              rather than dropped; since 0.2.8335 so is the reminder's, a failure to
              read the Book or change (nothing is then recorded), and a failure of
              the post-open check - each one note, none raised.
            - An incomplete rollback - an undo step failed, or a version was left
              behind - records its failure incident with `repair_owed` (0.2.8355,
              GitHub #475): a check that passes gives nobody back what is missing,
              so only the spell leaving its Book closes it. After a complete one
              the incident closes with the next check that passes.

        Args:
            summary: Preflight/transfer summary payload describing the affected
                SpellIndex and participants.
            exc: Exception that triggered the failure path.
            rollback_failures: `_rollback`'s report; None means none.
            left_in_target: `_versions_left_in_target`'s report; None means none.
        """
        self.check_cleaned()
        failures = list(rollback_failures or [])
        left = list(left_in_target or [])
        lineage_id = summary["spell_index"].id
        try:
            spellbook_id, change_id = self._incident_pin(lineage_id)
        except Exception as pin_error:  # best-effort: the transfer's original error must stay the one raised
            exc.add_note(
                "The transfer's incidents could not be recorded: their Book and change could not be read: "
                f"{type(pin_error).__name__}: {pin_error}"
            )
            return
        conduit_ids = (summary["source"], summary["target"])
        root_cause_code = type(exc).__name__
        root_cause_details = str(exc)
        try:
            details: Dict[str, Any] = {
                "source_conduit_id": summary["source"],
                "target_conduit_id": summary["target"],
                "borrowers": summary["borrowers"],
                "dependencies": summary["dependencies"],
                "creations": summary["creations"],
                "op_id": summary.get("op_id"),
                "options": summary.get("options", {}),
                "rollback_failures": failures,
                "left_in_target": left,
            }
            repair = self._parked_repair(left, summary["target"])
            if repair:
                details["repair"] = repair
            incident_summary = str(exc)
            if failures or left:
                incident_summary += (
                    f" (rollback incomplete: {len(failures)} undo step(s) failed, {len(left)} version(s) left in the "
                    "target Book)"
                )
            self._incident_manager.create_incident(
                kind="ownership_transfer_failed",
                severity=IncidentSeverity.critical if left else IncidentSeverity.error,
                summary=incident_summary,
                spellbook_id=spellbook_id,
                spell_index_id=lineage_id,
                root_cause_code=root_cause_code,
                root_cause_details=root_cause_details,
                root_ids=[summary["spell_id"]],
                details=details,
                conduit_ids=conduit_ids,
                change_id=change_id,
                repair_owed=bool(failures or left),
            )
        except Exception as incident_error:  # best-effort: the transfer's original error must stay the one raised
            exc.add_note(
                "The ownership_transfer_failed incident could not be recorded: "
                f"{type(incident_error).__name__}: {incident_error}"
            )

        self._record_revalidation_reminder(
            summary,
            exc,
            spellbook_id=spellbook_id,
            root_cause_code=root_cause_code,
            root_cause_details=root_cause_details,
            change_id=change_id,
        )

        # The post-open check (lifecycle P, step 3): a lineage already settled in its Book resolves what was opened.
        try:
            self._settle_if_no_open_reason(spellbook_id, lineage_id)
        except Exception as check_error:  # best-effort: the transfer's original error must stay the one raised
            exc.add_note(
                "The transfer's incidents could not be checked against the lineage's open reasons: "
                f"{type(check_error).__name__}: {check_error}"
            )

    def _record_revalidation_reminder(
        self,
        summary: Dict[str, Any],
        exc: Exception,
        *,
        spellbook_id: str,
        root_cause_code: str,
        root_cause_details: str,
        change_id: Optional[str],
    ) -> None:
        """
        Internal

        Record the `ownership_transfer_needs_revalidation` reminder of a failed transfer, when no conduit has a
        revalidator wired (the second of `_record_incident`'s two incidents).

        Contract:
            - Records nothing while any conduit has a revalidator registered.
            - The reminder keeps its kind, severity, summary and details, and carries the same Book, lineage,
              conduits, change id and root cause as the failure incident (0.2.8335, lifecycle P6).
            - Best-effort: a failure to record it is added to the transfer's error as a note ("The
              ownership_transfer_needs_revalidation incident could not be recorded: ..."), never raised. Until
              0.2.8335 it was swallowed.

        Args:
            summary: The transfer's preflight summary (spell_id, spell_index, source, target, op_id).
            exc: The transfer's original error, which takes the note.
            spellbook_id: The Book the incidents are pinned to (`_incident_pin`).
            root_cause_code: The error's type name.
            root_cause_details: The error's text.
            change_id: The TRANSFER_OWNERSHIP request id, or None (`_incident_pin`).

        Returns:
            None.
        """
        # If no revalidator is wired for any conduit, emit a reminder incident.
        try:
            if not self._change_control_manager.has_registered_revalidators():
                self._incident_manager.create_incident(
                    kind="ownership_transfer_needs_revalidation",
                    severity=IncidentSeverity.warning,
                    summary="Ownership transfer completed but no revalidator is registered.",
                    spellbook_id=spellbook_id,
                    spell_index_id=summary["spell_index"].id,
                    root_cause_code=root_cause_code,
                    root_cause_details=root_cause_details,
                    root_ids=[summary["spell_id"]],
                    details={
                        "source_conduit_id": summary["source"],
                        "target_conduit_id": summary["target"],
                        "op_id": summary.get("op_id"),
                    },
                    conduit_ids=(summary["source"], summary["target"]),
                    change_id=change_id,
                )
        except Exception as incident_error:  # best-effort: the transfer's original error must stay the one raised
            # Until 0.2.8335 this failure was swallowed; it is now a note, as the failure incident's is.
            exc.add_note(
                "The ownership_transfer_needs_revalidation incident could not be recorded: "
                f"{type(incident_error).__name__}: {incident_error}"
            )

    def _incident_pin(self, lineage_id: str) -> Tuple[str, Optional[str]]:
        """
        Internal

        Name the Book a failed transfer's incidents are pinned to, and the change that surfaced them (lifecycle P6).

        Contract:
            - The Book: the lineage's owner as `SpellSystemStates.owner_spellbook_id` reports it after the rollback;
              the source conduit's Book when the registry has none.
            - The change: the active root request on this thread - the TRANSFER_OWNERSHIP transaction
              `Conduit.transfer_spell_ownership` runs `execute` inside - or None when the transfer is driven outside
              a transaction.
            - Reads only.

        Args:
            lineage_id: The transferred SpellIndex's id.

        Returns:
            Tuple[str, Optional[str]]: The Book id and the change id.

        Raises:
            Exception: Whatever reading the registry or the mediator raises (one torn down meanwhile);
                `_record_incident` turns it into a note.
        """
        owner_spellbook_id = self._source_spellbook._spell_system_states.owner_spellbook_id(lineage_id)
        spellbook_id = owner_spellbook_id if owner_spellbook_id is not None else self._source_spellbook._id
        request = self._change_control_manager.transaction_mediator().get_active_request()
        return spellbook_id, (request.request_id if request is not None else None)

    def _settle_if_no_open_reason(self, spellbook_id: str, lineage_id: str) -> None:
        """
        Internal

        The post-open check of the transfer's incidents (lifecycle P, step 3).

        Purpose:
            Keep Invariant 2 - every open incident has an open reason in its Book: when the lineage has no open reason
            left in the Book, the IncidentManager is told it settled there, so a settlement the RiskManager announced
            before the open is applied now. The IncidentManager leaves an incident that owes a repair open all the same.

        Contract:
            - Asks `RiskManager.lineage_has_open_reason(spellbook_id, lineage_id)`; when False, calls the
              IncidentManager's `on_lineage_settled(spellbook_id, lineage_id, LINEAGE_SETTLED_VALIDATED)`, the
              RiskManager's own outcome.
            - Reads the RiskManager through the frame's DevOpsManager, as the Spellbook does.

        Args:
            spellbook_id: The Book the incidents are pinned to.
            lineage_id: The transferred SpellIndex's id.

        Returns:
            None.

        Raises:
            Exception: Whatever the RiskManager or the IncidentManager raises; `_record_incident` turns it into a note.
        """
        risk_manager = self._aether._get_devops_manager(self._frame_name).risk_manager
        if not risk_manager.lineage_has_open_reason(spellbook_id, lineage_id):
            self._incident_manager.on_lineage_settled(
                spellbook_id, lineage_id, risk_manager.LINEAGE_SETTLED_VALIDATED,
            )
