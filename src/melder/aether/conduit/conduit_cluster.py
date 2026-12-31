import threading
from contextlib import contextmanager, nullcontext
from functools import partial
from typing import TYPE_CHECKING, Callable, ContextManager, Dict, Iterable, Iterator, Set, Optional, List, ClassVar

from melder.aether.spellbook.existence.existence import Existence
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystals.cluster_crystal import (
    ClusterCrystal,
)
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder
from melder.aether.conduit.creations.creations import Creations
from melder.utilities.synchronization.creation_gate import CreationGate
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.contract.detail_reason import DetailReason
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
if TYPE_CHECKING:
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.bind.spell_index import SpellIndex

class ConduitCluster(Cleanable):
    """
    A membership group of conduits with TWO INDEPENDENT LAYERS:
    leaderless spell-sharing (the core, always on) and an OPTIONAL elected-leader
    team store (only ever needed for `unique_per_conduit_cluster` spells).

    Read this before reasoning about cluster behaviour. The two layers are easy
    to conflate, and most of the cluster works with NO leader at all.

    ==================================================================
    LAYER 1 - Spell sharing (the core; always on; needs NO leader)
    ==================================================================
    The cluster's primary job. Members automatically contract ("share") their
    shareable root spell indexes to one another, so every member can
    resolve every other member's shared roots. This layer is fully functional
    with no elected leader; a cluster can exist and share spells forever without
    one.

        - Membership is `members: Set[str]` (conduit ids).
        - `handle_join(conduit)`: add the conduit to `members`, refresh its
          shareable roots, then share its roots TO every existing peer and each
          peer's roots TO it (both directions).
        - `handle_leave(conduit)`: remove the conduit from `members`, take back
          what the cluster has lent in both directions, and drop its
          `shared_spells` entry. A link between the leaver and another member is
          severed once nothing is on it and nobody holds it (GitHub #598).
        - `release_member(conduit)`: the ordered exit every leave takes -
          `handle_leave` first (it unelects first when the leaver leads), then
          `remove_member` (the DevOps membership edge and the record). The
          cloud's explicit leave and a root's teardown both run it (0.2.8236).
        - `drop_member(conduit)`: the same exit without transactions, for a
          root torn down while its frame is torn down (no transaction can
          start then) or whose transactional exit failed in its teardown.
        - `cleanup()`: every member gives back everything that the cluster has
          lent it, in one change (`_take_back_shares`, 0.2.8370, GitHub #527).
          The links made with `link()` stay; one that nobody holds is severed.
        - A join and a leave are one change each, over every member. A refresh
          (`refresh_member_shares`) shares pair by pair, each in a `cluster_link`
          change of its own.
        - Whatever the cluster lends, also a dependency, stands in the borrower's
          contracts under a root id of the cluster (`_cluster_root_id`). What goes
          back is found by that mark, so it doesn't matter which version is active
          by now, or which conduit has lent it.
        - `shared_spells` maps owner conduit id -> the shareable root
          `SpellIndex`es that owner contributes.
        - `auto_link_dependencies`: when True each shared root drags its
          dependency closure into the contract; when False only the root shares.
        - `share_by` is how it shares: by SpellIndex, the default, or by spell id
          (GitHub #599). It holds for the cluster's life and is saved.
        - What the cluster shares by itself, its members' cluster spells, goes
          over a switch on each link, as borrow all does, limited to cluster
          spells (`ConduitWard._share_cluster_spells`). So later versions, later
          binds, blocks and transfers in reach the members, in either setting.
        - A spell that a member shares by hand (`add_and_share_spell`) goes, by
          index, over an index link that follows it, and by spell id stays on the
          version shared, which `_hand_shares` keeps for latecomers.

    A share that is on its way while a conduit leaves, or while the cluster ends,
    looks inside its own change whether both are still members, and lends nothing
    when they aren't.

    ==================================================================
    A CLUSTER THAT SHARES EVERYTHING (`share_everything=True`, #584)
    ==================================================================
    Its members get every spell that each other member owns, and later ones,
    without anybody linking them: a join links the newcomer with each member,
    in a direction that both link policies allow, and switches borrow all on
    both ways, by the cluster's `share_by`, as its own switch. So late binds, notches,
    transfers and blocks reach members as borrow all does, what a member
    borrows by hand stays its own, and `stop_borrowing_all` doesn't end the
    cluster's. A join that can't give something still adds the member, and
    says what it couldn't give. A leave, and the cluster's end, take back
    what it brought, have what was built with that checked again (stored objects
    stay, #604), and end the links the
    cluster made once nothing is left on them. Sharing or stripping one spell
    is refused: block it instead. Root sharing (layer 1) is not used.

    ==================================================================
    LAYER 2 - The cluster's team store, served through an elected leader
              (OPTIONAL; only for `unique_per_conduit_cluster` spells)
    ==================================================================
    A separate overlay. A `unique_per_conduit_cluster` spell must resolve into
    ONE shared creation store across the whole cluster: the cluster's own team
    store (`_team_store`, a `Creations` the cluster owns; owner and scope id =
    the cluster id). Since 0.2.8237 the store belongs to the cluster, not to the
    elected leader conduit: a leader change, a leader's leave and a leader's
    teardown keep its instances, the next election serves the same instances,
    and the cluster's cleanup (deletion, frame teardown) disposes them, once.
    Until 0.2.8236 the store was the elected leader conduit's own `Creations`,
    so a leader change stranded the instance (disposed later with that conduit,
    under the holders still using it) and the next election built a second one.

        - The LIVE team-store facade is PER MEMBER ROOT CONDUIT. Each root
          conduit owns a `_cluster_creations: ClusterCreations`, and the conduits
          in its lineage share that one facade. The meld front door resolves a
          `unique_per_conduit_cluster` instance through
          `conduit._cluster_creations.resolved_store()`.
        - `elect_leader(leader_conduit_id)` (transactional): opens an
          `ELECT_CONDUIT_CLUSTER_LEADER` transaction, then `bind_elected_leader`
          walks `members` and binds every member root's facade to the team
          store with the elected leader's id (the facade's purge authority),
          recording `master_conduit_id`. Election is inert -> active, so no
          lineage drain is required.
        - `unelect_leader()` (transactional): opens an
          `UNELECT_CONDUIT_CLUSTER_LEADER` transaction whose strategy drains
          every member root lineage to zero (so no meld is mid-create against the
          team store), `unbind_elected_leader` unbinds every member facade and
          clears `master_conduit_id`, then the lineages reopen on every exit path
          (fail-closed). The team store and its instances stay with the cluster.
        - `bind_elected_leader` REFUSES re-election: it raises if
          `master_conduit_id` is already set. Unelect back to inert before
          electing a different leader.
        - While inert (no leader), `_cluster_creations.resolved_store()`
          HARD-ERRORS, so a `unique_per_conduit_cluster` meld with no leader
          fails at the meld door instead of resolving into nothing.
        - Concurrency safety for bind/unbind comes from the elect/unelect
          transaction quiesce (the strategy seals the member conduits, and for
          unelect drains their lineages), NOT from a lock on the facade.

    ==================================================================
    Invariants
    ==================================================================
        - `master_conduit_id` is the single source of truth for "is a leader
          elected": set by `bind_elected_leader`, cleared by
          `unbind_elected_leader`, `None` when inert.
        - One cluster with a leader per conduit: a conduit owns a single
          `_cluster_creations` facade, so it can only ever front ONE cluster's
          team store. A conduit can be in several clusters, at most one of them
          with a leader: the cloud refuses a join or an election that would
          give it two (GitHub #598). Only that cluster's leave, step-down or
          drop shuts the facade.
        - A torn-down root is never a member: a normal root's teardown leaves
          its cluster first (`Conduit._leave_cluster_for_teardown`), so
          `members` and `master_conduit_id` only ever hold live roots and every
          member walk (elect, unelect, join, delete) finds each member
          (0.2.8236; before, the dead id stayed and those walks failed on it).
        - The team store lives exactly as long as the cluster: built with it,
          never disposed by an election, an unelection or a member's exit, and
          disposed by `cleanup()` (0.2.8237).
        - A cluster that has ended has no member bound to its store, and its
          cloud doesn't list it: `cleanup()` does both before it ends the store
          (0.2.8367, GitHub #494). `ConduitCloud.delete_cluster` goes through it.
        - Nothing that a cluster has lent outlives a membership: not after a leave,
          and not after the cluster's end (0.2.8370, GitHub #527). What two conduits
          have lent each other by themselves stays, and so does the link that it goes
          over. In a world that was loaded from a checkpoint, what a cluster had lent
          before counts as lent by hand (GitHub #548).
        - A link that the cluster made itself, to reach a dependency, ends with what
          was lent over it, unless another cluster has both ends. A link made with
          `link()` stays until `sever_link()` (GitHub #598).

    Threading:
        One internal `_lock` (RLock) guards membership and shared-root state.
        Team-store bind/unbind safety comes from the elect/unelect transaction
        quiesce, not from this lock.

    Lifecycle:
        Becomes unusable after `cleanup()` completes; cleanup unelects the leader,
        takes back what the cluster has lent, leaves the cloud's register, clears
        membership and shared-root state,
        disposes the team store's instances (raising their disposal failures
        after it finished) and drops references.

    Attributes:
        members:
            Set of conduit ids currently in the cluster.
        shared_spells:
            Mapping from owner conduit id to the shareable root `SpellIndex`
            values contributed by that owner.
        auto_link_dependencies:
            When True, a dependency closure is auto-contracted with each shared
            root. When False, only the root spell is linked.
        master_conduit_id:
            Elected leader conduit id, or None when no leader is elected (inert).

    Registration:
        MELDER KERNEL - guarded. Clusters are created and joined through
        conduit/frame verbs, not constructed by users.

    Subsystem Context:
        The third inter-conduit relationship, alongside links and contracts.
        `ConduitWard` handles pairwise relationships; a cluster is the N-way
        one, and it is built ON TOP of ward contracting rather than beside it -
        each share is an ordinary `cluster_link` transaction producing ordinary
        contracts. Its storage sibling `ClusterCreations` extends `Cleanable`
        directly rather than `Creations`, because cluster scope is not a
        conduit scope.

    System Context:
        The two-layer split documented above is the thing to internalize,
        because conflating the layers produces wrong conclusions about
        clusters. Layer 1 - spell sharing - is the actual purpose and needs NO
        leader; a cluster can share roots forever with `master_conduit_id` as
        None. Layer 2 exists ONLY to give `unique_per_conduit_cluster` spells a
        single owning store, which is a question that simply does not arise
        unless such a spell exists.
        Sharing uses a cluster-scoped `root_spell_id` of the form
        `cluster:{name}:{owner_id}:{spell_id}` precisely so cluster teardown
        removes only cluster-created contracts and cannot disturb links a
        member formed independently. Permissions default to the spell's own
        `permissions` with a `create` fallback, because a cluster whose members
        could only READ each other's roots would be inert.
        Leadership is a runtime election and
        is never replayed from a record - the crystallizer's
        `cluster_membership` preflight row reports a recorded leader as INFO
        rather than restoring it, for exactly this reason.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. A membership group of conduits with TWO INDEPENDENT LAYERS: leaderless
        spell-sharing (the core, always on) and an OPTIONAL elected-leader team store (only ever
        needed for `unique_per_conduit_cluster` spells). Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_name",
        "_registry",
        "_leave_register",
        "_claim_leader",
        "_elections_under_way",
        "_ending",
        "_aetheric_frame_name",
        "members",
        "shared_spells",
        "auto_link_dependencies",
        "_cleaned",
        "_id",
        "_devops_identity",
        "_devops_information_registry",
        "master_conduit_id",
        "_team_store",
        "_state_changed",
        "_changing_threads",
        "share_everything",
        "share_by",
        "_hand_shares",
    ]

    def __init__(
            self,
            name: str,
            registry: Dict[str, Conduit],
            aetheric_frame_name: str,
            devops_information_registry: DevopsInformationRegistry,
            auto_link_dependencies: bool = True,
            leave_register: Optional[Callable[[ConduitCluster], bool]] = None,
            share_everything: bool = False,
            claim_leader: Optional[Callable[[ConduitCluster], ContextManager[None]]] = None,
            share_by: BorrowAllWay = BorrowAllWay.indexes,
    ) -> None:
        """
        Initialize a cluster container.

        Args:
            name: Cluster name.
            registry: Borrowed frame-local conduit registry keyed by conduit id.
            aetheric_frame_name: Owning frame name for contract operations.
            devops_information_registry:
                Frame-owned dev-ops registry used for cluster identity and
                membership tracking.
            auto_link_dependencies: If True, sharing pulls dependency closure.
            leave_register:
                What takes this cluster off the cloud that lists it, borrowed from
                that cloud. It returns False when that cloud has ended. None for a
                cluster that no cloud lists.
            share_everything:
                Whether the members have everything that each other member owns (#584).
            share_by:
                How the cluster shares, by SpellIndex or by spell id (#599).

        Contract:
            - Builds the cluster's team store (owner and scope id = the cluster
              id), which holds the cluster's `unique_per_conduit_cluster`
              instances until `cleanup()`.
            - Owns a list of the threads that are changing the cluster right now,
              and a condition on its lock that a deletion waits on (GitHub #549).

        Returns:
            None.
        """
        super().__init__()
        self._lock: threading.RLock = threading.RLock()
        # Who is changing the cluster right now, and what a deletion, or a root that ends meanwhile, waits on.
        self._changing_threads: List[int] = []
        self._state_changed: threading.Condition = threading.Condition(self._lock)
        self._id: str = IDBuilder.create_id()
        self._name: str = name
        self._registry: Dict[str, Conduit] = registry
        self._leave_register: Optional[Callable[[ConduitCluster], bool]] = leave_register
        # Borrowed from the cloud: held around an election, so no conduit gets two clusters with leaders (#598). The
        # count of elections under way is written under the cloud's lock.
        self._claim_leader: Optional[Callable[[ConduitCluster], ContextManager[None]]] = claim_leader
        self._elections_under_way: int = 0
        # Whether a thread is ending this cluster right now (0.2.8367, GitHub #494). It's set under the lock.
        self._ending: bool = False
        self._aetheric_frame_name: str = aetheric_frame_name
        self._devops_information_registry: DevopsInformationRegistry = (
            devops_information_registry
        )
        self.members: Set[str] = set()
        self.shared_spells: Dict[str, Set[SpellIndex]] = {}
        self.auto_link_dependencies: bool = auto_link_dependencies
        self.share_everything: bool = share_everything
        self.share_by: BorrowAllWay = share_by
        # What members shared by hand: per owner, the shared spell ids and their indexes (#599).
        self._hand_shares: Dict[str, Dict[str, SpellIndex]] = {}
        self._devops_identity: DevopsIdentity = DevopsIdentity(
            owner_kind="conduit_cluster",
            owner_id=self._id,
            aetheric_frame_name=self._aetheric_frame_name,
            metadata={
                "cluster_name": self._name,
                "auto_link_dependencies": self.auto_link_dependencies,
                "share_by": self.share_by.value,
            },
            available_transactions=(
                "cluster_link",
                "cluster_join",
                "cluster_leave",
                "elect_conduit_cluster_leader",
                "unelect_conduit_cluster_leader",
            ),
        )
        self._devops_identity.attach_registry(
            self._devops_information_registry,
            object_ref=self,
        )
        self.master_conduit_id: Optional[str] = None
        # The cluster's team store (0.2.8237): `unique_per_conduit_cluster`
        # instances live here for the cluster's whole life; an election only
        # binds the member facades to it.
        self._team_store: Creations = Creations(
            owner_conduit_id=self._id,
            id=self._id,
        )
        # Record: an empty created cluster IS configured state (its name
        # exists in the frame cloud); emit the birth snapshot so restore
        # rebuilds empty clusters too (config-less-unit-at-init precedent).
        with self._lock:
            self._emit_cluster_record()

    def cleanup(self) -> None:
        """
        End the cluster: let its members go, leave the cloud, dispose the team store.

        Contract:
            - Safe to call multiple times. Of two threads that end it at once, one
              does the work. The other returns at once, and leaves it to that one.
            - Closes the cluster to new changes, then waits for the changes under way,
              and only then takes anything (GitHub #549). It holds no change-control
              claim while it waits, so no change under way waits for it. A change that
              comes later is refused ("is ending"). Until then the deletion could end
              the cluster's identity under a change, which failed with an internal
              error and could keep its claims.
            - Refused from inside a change of this cluster, and from inside a meld while
              another thread is changing it, because it would wait for itself.
            - Unelects the leader first, which drains every member's lineage and
              unbinds their facades, then leaves the cloud's register, so its name
              is free again. `ConduitCloud.delete_cluster` goes through here
              (0.2.8367, GitHub #494). Until then a direct cleanup left every
              member bound to a store that had ended, and the cloud went on
              listing the cluster.
            - An unelection that is refused or fails changes nothing: the cluster
              goes on, listed as before. Until 0.2.8367 `delete_cluster` had taken
              it off the cloud by then, and nobody could delete it any more.
            - Then takes back everything that it has lent (`_take_back_shares`), in one
              change over all members (0.2.8370, GitHub #527). Until then, the members
              kept it, and went on melding what its shared spells need. When that
              change is refused, the cluster goes on without a leader, listed as
              before, and can be ended again.
            - Then ends its own state (`_end_owned_state`).

        Raises:
            RuntimeError: If it's asked from inside a change of this cluster, or from
                inside a meld while the cluster is being changed; if the leader can't
                be unelected, such as from inside a meld of a member (GitHub #473), or
                if another change holds a member for too long.
            ExceptionGroup: One or more team-store instances failed a disposal
                method ("Conduit cluster cleaned with disposal failures."). The
                cluster has ended by then.

        Threading:
            Calls out with no cluster lock held: the unelection drains melds, taking
            back holds every member, and leaving the register takes the cloud's lock.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned or self._ending:
                return
            if threading.get_ident() in self._changing_threads:
                raise RuntimeError(
                    f"Cannot delete the cluster '{self._name}' from inside a change of it: the deletion would wait "
                    "for that change. Delete it after the change has returned."
                )
            if self._changing_threads and CreationGate.entered_by_calling_thread():
                raise RuntimeError(
                    f"Cannot delete the cluster '{self._name}' from inside a meld while another change of it is under "
                    "way: the deletion would wait for that change, which may wait for this meld. Delete it after the "
                    "meld has returned."
                )
            self._ending = True
            while not self._cleaned and self._changing_threads:
                self._state_changed.wait()
            if self._cleaned:
                return
            elected = self.master_conduit_id is not None
        let_go = False
        try:
            if elected:
                self._unelect_leader()
            self._take_back_shares()
            let_go = True
        finally:
            if not let_go:
                with self._lock:
                    self._ending = False
                    self._state_changed.notify_all()
        if self._leave_register is not None and not self._leave_register(self):
            # The cloud has ended meanwhile, and ends its clusters itself.
            return
        self._end_owned_state()

    @contextmanager
    def _change(self, what: str) -> Iterator[None]:
        """
        Internal

        Count one change of this cluster in for its whole span, and refuse it once the cluster is being deleted.

        Contract:
            - A change that is counted in finishes before a deletion takes anything (`cleanup` waits for it).
            - Once a deletion has started, a change is refused with nothing changed (GitHub #549).
            - Changes of one cluster run beside each other here; the change-control claims order them.

        Args:
            what: What the caller is doing, for the error ("join the cluster", ...).

        Returns:
            Iterator[None]: The span of the change.

        Raises:
            RuntimeError: When the cluster is being deleted, or has ended.

        Threading:
            Takes the cluster lock only to count in and out; the change itself runs without it.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            if self._ending:
                raise RuntimeError(
                    f"Cannot {what}: the cluster '{self._name}' is ending. Create another one with "
                    "ConduitCloud.create_cluster()."
                )
            # Kept in locals: the cloud's own end can end the cluster while the change runs.
            changing, changed = self._changing_threads, self._state_changed
            changing.append(threading.get_ident())
        try:
            yield
        finally:
            with changed:
                changing.remove(threading.get_ident())
                changed.notify_all()

    def _release_ending_root(self, conduit: Conduit, waiting: float) -> None:
        """
        Internal

        Take a member root that is being torn down out of the cluster, or wait for a deletion that does it.

        Contract:
            - While another thread deletes the cluster, waits for that, at most `waiting` seconds. The deletion
              takes back what the root holds, so nothing is left to do, and the root's end logs no error
              (GitHub #549).
            - Otherwise the root leaves as any member does (`release_member`).

        Args:
            conduit: The root that is being torn down.
            waiting: The longest wait for a deletion, in seconds.

        Returns:
            None.

        Raises:
            RuntimeError: When the leave is refused, such as when the deletion took longer than `waiting`.
        """
        if self._cleaned:
            return
        with self._lock:
            if not self._cleaned and self._ending:
                self._state_changed.wait_for(lambda: self._cleaned or not self._ending, waiting)
            if self._cleaned:
                return
        self.release_member(conduit)

    def _take_back_shares(self) -> None:
        """
        Internal

        Let every member give back everything that this cluster has lent it, and let all of them go, as one change.

        Purpose:
            The end of a cluster does for all members at once what a leave does for one
            (0.2.8370, GitHub #527). The links made with `link()` stay, so that the same
            conduits can make another cluster at once.

        Contract:
            - Holds every member in one CLUSTER_LEAVE transaction, as a leave does.
            - Each member gives back whatever carries this cluster's mark, over all its
              links (`ConduitWard._give_back_shares`).
            - A sharing cluster also has what each member built with what goes back checked
              again, and lets go of those classes' objects in its own store (#584, #604).
            - Each link between two members that nobody holds any more is severed: nothing
              on it, not made with `link()`, and no other cluster with both ends
              (`ConduitWard._end_cluster_link`, GitHub #598).
            - Afterward, nobody is a member, neither here nor in the DevOps index. So a
              share that has waited for this change lends nothing (`share_to_borrower`).
            - A member that has ended meanwhile has left by itself, and is passed over.
              Without a member that is still there, nothing is lent, and nothing happens.

        Returns:
            None.

        Raises:
            RuntimeError: When the change isn't admitted, because another one holds a
                member for too long. Then nothing has changed.
        """
        with self._lock:
            member_ids = tuple(sorted(self.members))
        any_member = next((member for member in map(self._registry.get, member_ids) if member is not None), None)
        if any_member is None:
            return

        mediator = any_member._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._devops_identity,
            transaction_type=ChangeTransactionType.CLUSTER_LEAVE,
            metadata={
                "origin_surface": "conduit_cluster.cleanup",
                "cluster_id": self._id,
                "conduit_ids": member_ids,
            },
        )
        succeeded = False
        try:
            # Looked up again: until this change was admitted, a member may have left, or ended.
            with self._lock:
                member_ids = tuple(sorted(self.members))
            members = [member for member in map(self._registry.get, member_ids) if member is not None]
            for member in members:
                gone = member._conduit_ward._give_back_shares(self._mark())
                if self.share_everything:
                    member._conduit_ward._drop_built_with(gone)
            for position, member in enumerate(members):
                for peer in members[position + 1:]:
                    member._conduit_ward._end_cluster_link(peer, self._name)
            with self._lock:
                self.shared_spells.clear()
                self._hand_shares.clear()
                for member_id in tuple(self.members):
                    self.members.discard(member_id)
                    self._devops_identity.unregister_cluster_member(member_id)
            succeeded = True
        finally:
            mediator.end_transaction(
                expected_type=ChangeTransactionType.CLUSTER_LEAVE,
                success=succeeded,
            )

    def _end_owned_state(self) -> None:
        """
        Internal

        Clear the membership state, dispose the team store and release references.

        Contract:
            - Called by `cleanup()`, and by the cloud at its own end, which clears
              its register itself. The members have ended by then, so nothing is
              left to unbind.
            - Safe to call multiple times.
            - Clears member and shared-root registries before dropping owned
              references.
            - Disposes the team store - the cluster's `unique_per_conduit_cluster`
              instances - once, outside the cluster lock, after everything else
              is released (0.2.8237; until then the instances belonged to the
              elected leader conduit and deleting the cluster disposed nothing).
            - Every step runs when a disposal method fails; the failures are
              raised last, as one ExceptionGroup.
            - Leaves the instance permanently cleaned.

        Raises:
            ExceptionGroup: One or more team-store instances failed a disposal
                method ("Conduit cluster cleaned with disposal failures.").

        Threading:
            Membership state is cleared under the cluster lock; user disposal
            methods run after the lock is released. Callers quiesce cluster melds
            first: `cleanup()` unelects (which drains every member lineage)
            and frame teardown has torn every member down.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            # Record eviction: a live cluster deletion takes its twin with
            # it (in Aether full teardown the crystallizer is already
            # cleaned - frames die first - so this skips there).
            if Crystallizer._initialized:
                record_crystallizer = Crystallizer()
                if (
                        not record_crystallizer.cleaned
                        and record_crystallizer.activated
                ):
                    record_crystallizer.emit_cluster_removed(self._id)
                del record_crystallizer
            member_ids = list(self.members)
            # Whoever waits on a change or on this end looks again, and finds the cluster ended.
            self._state_changed.notify_all()
            del self._changing_threads
            del self._state_changed
            self.members.clear()
            for shared_indexes in self.shared_spells.values():
                shared_indexes.clear()
            self.shared_spells.clear()
            self._hand_shares.clear()
            del self._hand_shares
            del self.share_by
            for conduit_id in member_ids:
                self._devops_identity.unregister_cluster_member(conduit_id)
            self._devops_identity.cleanup()
            del self.master_conduit_id
            del self.auto_link_dependencies
            del self.share_everything
            del self._devops_information_registry
            del self._devops_identity
            del self._registry
            del self._leave_register
            del self._claim_leader
            del self._elections_under_way
            del self._ending
            del self._aetheric_frame_name
            del self._name
            team_store = self._team_store
            del self._team_store
        del self._lock
        failures: List[Exception] = []
        try:
            team_store.cleanup()
        except ExceptionGroup as disposal_failures:
            failures.append(disposal_failures)
        if failures:
            raise ExceptionGroup(
                "Conduit cluster cleaned with disposal failures.", failures
            )

    def _emit_cluster_record(self) -> None:
        """
        Internal

        Emit this cluster's membership/leadership snapshot into the record.

        Purpose:
            Clusters have no crystallizer-bearing parent object, so this
            follows the configuration precedent: pull the singleton
            (guarded for the pre-boot case), emit when recording, drop the
            handle. Replace-on-emit keeps exactly one snapshot per cluster.

        Contract:
            - NO-OP before the Aether boots or while the crystallizer is
              not activated.
            - Callers hold `self._lock` (the snapshot reads members/shares/
              leader consistently).

        Returns:
            None.
        """
        if not Crystallizer._initialized:
            return
        crystallizer = Crystallizer()
        if crystallizer.activated:
            crystallizer.emit(
                ClusterCrystal(
                    cluster_id=self._id,
                    cluster_name=self._name,
                    frame_name=self._aetheric_frame_name,
                    member_conduit_ids=sorted(self.members),
                    leader_conduit_id=self.master_conduit_id,
                    share_everything=self.share_everything,
                    share_by=self.share_by.value,
                    shared_spells=[
                        {
                            "owner_conduit_id": owner_id,
                            "index_id": shared_index.id,
                            "spell_ids": sorted(
                                spell_id for spell_id, index in self._hand_shares.get(owner_id, {}).items()
                                if index == shared_index
                            ),
                        }
                        for owner_id, shared_indexes in (
                            self.shared_spells.items()
                        )
                        for shared_index in shared_indexes
                    ],
                )
            )
        del crystallizer

    @property
    def id(self) -> str:
        """
        Unique identifier for the cluster.
        """
        return self._id

    @property
    def name(self) -> str:
        """
        Name of the cluster.
        """
        return self._name

    def _leads(self) -> bool:
        """
        Internal

        Say whether this cluster has a leader or is electing one, for the one-leader rule of a conduit (GitHub #598).

        Returns:
            bool: True while a leader is elected or an election is under way.

        Threading:
            The cloud reads it under its lock, which also guards the count of elections under way.
        """
        return self.master_conduit_id is not None or self._elections_under_way > 0

    def add_member(self, conduit_id: str) -> None:
        """
        Add a conduit id to the cluster membership.

        Contract:
            - Records the id in `members` and in the DevOps membership index, and emits the cluster record.
            - A join calls it inside its own change (`handle_join`), so the member set grows only while the join's
              claims are held (GitHub #591, #611).

        Args:
            conduit_id: Conduit identifier.

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.members.add(conduit_id)
            self._devops_identity.register_cluster_member(conduit_id)
            self._emit_cluster_record()

    def remove_member(self, conduit_id: str) -> None:
        """
        Remove a conduit id and its shared roots.

        Args:
            conduit_id: Conduit identifier.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self.members.discard(conduit_id)
            self.shared_spells.pop(conduit_id, None)
            self._hand_shares.pop(conduit_id, None)
            self._devops_identity.unregister_cluster_member(conduit_id)
            self._emit_cluster_record()

    def add_shared_spell(self, owner_id: str, spell_index: SpellIndex) -> None:
        """
        Record a shareable root SpellIndex for an owner.

        Args:
            owner_id: Conduit id that owns the spell.
            spell_index: Root SpellIndex to share.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            bucket = self.shared_spells.setdefault(owner_id, set())
            bucket.add(spell_index)
            self._emit_cluster_record()

    def remove_shared_spell(self, owner_id: str, spell_index: SpellIndex) -> None:
        """
        Remove a recorded shareable root for an owner.

        Args:
            owner_id: Conduit id that owns the spell.
            spell_index: Root SpellIndex to remove.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            bucket = self.shared_spells.get(owner_id)
            if bucket is None:
                return
            bucket.discard(spell_index)
            if not bucket:
                self.shared_spells.pop(owner_id, None)
            self._emit_cluster_record()

    def add_hand_share(self, owner_id: str, spell_id: str, spell_index: SpellIndex) -> None:
        """
        Record a spell that a member shared by hand, so that latecomers get it (#599).

        Args:
            owner_id: The member that owns it.
            spell_id: The version shared.
            spell_index: Its SpellIndex.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self._hand_shares.setdefault(owner_id, {})[spell_id] = spell_index
            self._emit_cluster_record()

    def remove_hand_shares(self, owner_id: str, spell_index: SpellIndex) -> List[str]:
        """
        Forget what a member shared by hand of one SpellIndex.

        Args:
            owner_id: The member.
            spell_index: The index.

        Returns:
            List[str]: The spell ids that were shared of it.
        """
        self.check_cleaned()
        with self._lock:
            held = self._hand_shares.get(owner_id, {})
            gone = [spell_id for spell_id, index in held.items() if index == spell_index]
            for spell_id in gone:
                del held[spell_id]
            if not held:
                self._hand_shares.pop(owner_id, None)
            self._emit_cluster_record()
            return gone

    def get_hand_shares(self, owner_id: str) -> Dict[str, SpellIndex]:
        """
        Snapshot of what one member shared by hand.

        Args:
            owner_id: The member.

        Returns:
            Dict[str, SpellIndex]: The shared spell ids, each with its index.
        """
        self.check_cleaned()
        with self._lock:
            return dict(self._hand_shares.get(owner_id, {}))

    def get_shared_spells(self) -> Dict[str, Set[SpellIndex]]:
        """
        Snapshot of shared roots.

        Returns:
            Dict mapping owner_id -> set of SpellIndex.
        """
        self.check_cleaned()
        with self._lock:
            return {k: set(v) for k, v in self.shared_spells.items()}

    def get_members(self) -> Set[str]:
        """
        Snapshot of cluster members.

        Returns:
            Set of conduit ids.
        """
        self.check_cleaned()
        with self._lock:
            return set(self.members)

    @staticmethod
    def _assert_normal_conduit(conduit: Conduit) -> None:
        """
        Raise when a cluster operation targets a non-normal conduit.

        Contract:
            - Cluster membership and share flows operate only on normal/root conduits.
            - Lesser, pooled, or cleaned conduits are rejected before cluster state mutates.
        """
        if conduit._conduit_state is not ConduitState.normal:
            raise RuntimeError(
                "ConduitCluster operations require a normal conduit."
            )

    # ------------------------------------------------------------------
    # Share helpers (operate on live conduit objects)
    # ------------------------------------------------------------------
    def handle_join(self, conduit: Conduit, *, link_members: bool = True) -> List[str]:
        """
        Add a member and auto-share all roots between the new member and existing peers.

        Contract:
            - Makes the joining conduit a member inside this `CLUSTER_JOIN` change,
              once its claims are held (GitHub #591, #611). An election, unelection or
              leave that holds its claims is over before the member appears, and a
              join that isn't admitted leaves the cluster as it was.
            - Refuses a conduit that was cleaned up while the change waited, before it
              becomes a member.
            - Refreshes shareable roots for all current members, including the
              new member.
            - Shares roots in both directions between the joiner and each
              existing peer.
            - A sharing cluster instead links the joiner with each peer and has the two
              borrow all of each other (`_share_everything_with`, #584).

        Args:
            conduit: The conduit joining the cluster.
            link_members: Whether a sharing cluster links the joiner; a load passes
                False, since the saved links are there already.

        Returns:
            List[str]: One line for each thing that a sharing cluster couldn't give;
                [] for a default cluster.

        Raises:
            RuntimeError: If the cluster has been cleaned, the conduit is not normal,
                the change isn't admitted, or the conduit has been cleaned up
                meanwhile. The conduit is then not a member.
        """
        self.check_cleaned()
        self._assert_normal_conduit(conduit)
        with self._lock:
            involved_conduit_ids = set(self.members)
        involved_conduit_ids.add(conduit._id)

        mediator = conduit._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._devops_identity,
            transaction_type=ChangeTransactionType.CLUSTER_JOIN,
            metadata={
                "origin_surface": "conduit_cluster.handle_join",
                "cluster_id": self._id,
                "conduit_ids": tuple(sorted(involved_conduit_ids)),
            },
        )
        succeeded = False
        refused: List[str] = []
        try:
            # Cleaned up while this change waited for its claims, the conduit is refused before it becomes a member:
            # its teardown found no membership, so nothing would take it out again.
            conduit.check_cleaned()
            self.add_member(conduit._id)
            with self._lock:
                member_ids = set(self.members)

            if self.share_everything:
                peers = [
                    peer for peer in map(self._resolve_conduit_by_id, sorted(member_ids - {conduit._id}))
                    if peer is not None
                ]
                refused = self._share_everything_with(conduit, peers, link_members=link_members)
                self.bind_member(conduit)
                succeeded = True
                return refused

            # Refresh registry for all members (including the new one).
            for member_id in member_ids:
                member = self._resolve_conduit_by_id(member_id)
                if member is None:
                    continue
                self.refresh_shareable_roots(member)

            # Share both directions between the joiner and existing members. The
            # shares run WITHOUT their own cluster_link transactions: the
            # CLUSTER_JOIN seal already holds every involved conduit, so a nested
            # cluster_link (a different owner) would self-conflict and time out.
            for peer_id in member_ids:
                if peer_id == conduit._id:
                    continue
                peer = self._resolve_conduit_by_id(peer_id)
                if peer is None:
                    continue
                self.share_to_borrower(conduit, peer, open_transaction=False)
                self.share_to_borrower(peer, conduit, open_transaction=False)

            # Activate the joiner's team-store facade if the cluster already has
            # an elected leader (join INTO a live cluster). No-op while inert.
            self.bind_member(conduit)
            succeeded = True
            return refused
        finally:
            mediator.end_transaction(
                expected_type=ChangeTransactionType.CLUSTER_JOIN,
                success=succeeded,
            )

    def _share_everything_with(
            self,
            conduit: Conduit,
            peers: List[Conduit],
            *,
            link_members: bool,
    ) -> List[str]:
        """
        Internal

        Link a joiner of a sharing cluster with each member, and have the two borrow all of each other (#584).

        Args:
            conduit: The joiner.
            peers: The other members.
            link_members: Whether to link pairs that aren't linked; a load passes False.

        Returns:
            List[str]: One line for each thing that couldn't be given.

        Threading:
            Runs inside the join's held window over every member.
        """
        refused: List[str] = []
        ward = conduit._conduit_ward
        for peer in peers:
            if link_members and not ward._link_for_cluster(peer, self._name):
                refused.append(
                    f"'{conduit._name}' and '{peer._name}' can't be linked, since their link policies allow neither "
                    "direction, so neither gets the other's spells"
                )
                continue
            if ward._find_contract(peer) is None:
                continue
            refused += ward._share_all(peer, self._name, self.share_by)
            refused += peer._conduit_ward._share_all(conduit, self._name, self.share_by)
        return refused

    def handle_leave(self, conduit: Conduit) -> None:
        """
        Remove a member, and take back what the cluster has lent between it and the remaining peers.

        Contract:
            - Removes the leaving conduit id from cluster membership first.
            - Every remaining peer gives back what the leaver's spells have brought
              it (`remove_shared_from_borrower`), and the leaver everything that the
              cluster has lent it: every version, and every dependency, whoever has
              lent it. Until 0.2.8369, only the active versions went back
              (GitHub #527).
            - Severs the link between the leaver and a peer only when nothing is left on
              it and nobody holds it: the program didn't make it with `link()`, and no
              other cluster has both of them (GitHub #598). The links of the peers among
              each other stay.
            - Drops the leaver's shared-root registry entry after teardown.
            - Callers take the ordered exit `release_member`, which calls this first
              and `remove_member` (which pops the leaver's share record) after. Until
              0.2.8236 the cloud's leave called `remove_member` first, and the
              leaver's roots stayed contracted to every remaining member, because
              what goes back was looked up in that record then.
            - Leaves the DevOps membership edge to `remove_member`.

        Args:
            conduit: The conduit leaving the cluster.

        Returns:
            None
        """
        self.check_cleaned()
        self._assert_normal_conduit(conduit)

        # If the conduit leaving IS the elected leader, unelect first through the
        # drained UNELECT transaction: the cluster becomes inert until the next
        # election, and its instances stay in the team store, which the cluster
        # owns (0.2.8237), so the next leader serves them. This runs BEFORE the
        # membership transaction so the leader is still a member for the unbind
        # walk and every member lineage is drained before the facades are unbound.
        if (
            self.master_conduit_id is not None
            and conduit._id == self.master_conduit_id
        ):
            self._unelect_leader()

        with self._lock:
            involved_conduit_ids = set(self.members)
        involved_conduit_ids.add(conduit._id)

        mediator = conduit._get_required_transaction_mediator()
        mediator.start_transaction(
            identity=self._devops_identity,
            transaction_type=ChangeTransactionType.CLUSTER_LEAVE,
            metadata={
                "origin_surface": "conduit_cluster.handle_leave",
                "cluster_id": self._id,
                "conduit_ids": tuple(sorted(involved_conduit_ids)),
            },
        )
        succeeded = False
        try:
            with self._lock:
                self.members.discard(conduit._id)
                member_ids = set(self.members)
                leaver_id = conduit._id

            peers: List[Conduit] = []
            for conduit_id in member_ids:
                peer = self._resolve_conduit_by_id(conduit_id)
                if peer is not None:
                    peers.append(peer)

            if self.share_everything:
                self._take_back_from_leaver(conduit, peers)
                self.unbind_member(conduit)
                succeeded = True
                return

            # Tear down shared roots in both directions. The unshares run WITHOUT
            # their own cluster_link transactions: the CLUSTER_LEAVE seal already
            # holds every involved conduit, so a nested cluster_link (a different
            # owner) would self-conflict and time out. The leaver gives back for all
            # peers in one go: a peer may have lent it what the spell of another one
            # needs. Peer by peer, the order would decide which of the links end.
            for peer in peers:
                self.remove_shared_from_borrower(conduit, peer, open_transaction=False)
            conduit._conduit_ward._give_back_shares(self._mark())
            # Each link between the leaver and a member goes when nobody holds it any more (GitHub #598).
            for peer in peers:
                conduit._conduit_ward._end_cluster_link(peer, self._name)

            with self._lock:
                self.shared_spells.pop(leaver_id, None)
                self._hand_shares.pop(leaver_id, None)

            # Drop the leaver's own team-store facade (idempotent). For a
            # non-leader leave this releases its handle to the team store; for a
            # leader-leave the cluster was already unelected above and its walk
            # unbound this facade too. No-op while inert.
            self.unbind_member(conduit)
            succeeded = True
        finally:
            mediator.end_transaction(
                expected_type=ChangeTransactionType.CLUSTER_LEAVE,
                success=succeeded,
            )

    def _take_back_from_leaver(self, conduit: Conduit, peers: List[Conduit]) -> None:
        """
        Internal

        Take back both ways what a sharing cluster lent between a leaver and the other members (#584).

        Contract:
            - Each peer gives back what the leaver's spells brought it, and the leaver everything the cluster lent it.
            - What each built with that is checked again; members keep their stored objects (#604), and the
              cluster's team store lets go of those classes (row 6 of the design).
            - A link the cluster made between the leaver and a peer ends once nothing is left on it; one made by hand
              stays.

        Args:
            conduit: The leaver.
            peers: The members that stay.

        Returns:
            None.

        Threading:
            Runs inside the leave's held window over every member.
        """
        built: Set[str] = set()
        for peer in peers:
            built |= peer._conduit_ward._drop_built_with(
                peer._conduit_ward._give_back_shares(self._mark(conduit._id))
            )
        built |= conduit._conduit_ward._drop_built_with(conduit._conduit_ward._give_back_shares(self._mark()))
        for spell_id in built:
            self._team_store.let_go_of_spell_creations(spell_id)
        for peer in peers:
            conduit._conduit_ward._end_cluster_link(peer, self._name)

    def release_member(self, conduit: Conduit) -> None:
        """
        Run one member's ordered exit: leave first, then drop the membership record.

        Purpose:
            The single exit every leave takes - the cloud's explicit leave
            (`ConduitCloud.remove_conduit_from_cluster`) and a root's teardown
            (`Conduit._leave_cluster_for_teardown`). Until 0.2.8236 the cloud
            removed the membership first (`remove_member` pops the leaver's share
            record) and `handle_leave` then found no record to unshare, so the
            leaver's shared roots stayed contracted to every remaining member.

        Contract:
            - `handle_leave(conduit)` first: when the conduit leads, the cluster
              is unelected (the drained UNELECT transaction); then, inside one
              CLUSTER_LEAVE transaction, the conduit leaves `members`, its shared
              roots are unshared from every peer and every peer's roots from it
              while its share record is still present, the record is popped and
              its facade is unbound.
            - `remove_member(conduit._id)` second: the DevOps membership edge goes
              and the record is emitted (its discard and pop are no-ops by then).
            - Safe for a conduit that is no longer a member: every effect is a
              discard, a pop or an idempotent unbind.

        Args:
            conduit: The normal root conduit leaving the cluster.

        Raises:
            RuntimeError: If the cluster is being deleted (GitHub #549), with
                nothing changed, or has been cleaned; if the conduit is not normal,
                or the frame refuses the transaction (a frame being torn down does;
                root teardown then uses `drop_member`).
            Exception: An error of the unelect or leave transaction propagates
                after that transaction is aborted.

        Threading:
            The membership change runs inside the transactions' held windows, as
            `handle_leave` documents; `remove_member` takes the cluster lock.

        Returns:
            None.
        """
        with self._change("leave the cluster"):
            self.handle_leave(conduit)
            self.remove_member(conduit._id)

    def drop_member(self, conduit: Conduit) -> None:
        """
        Remove one member without transactions, for a root that is being torn down.

        Purpose:
            The exit's effects when no transaction can run: a root torn down while
            its frame is torn down (the frame is marked cleaned first, so the
            mediator refuses), or a root whose transactional exit
            (`release_member`) failed during its teardown.

        Contract:
            - When the conduit leads, `unbind_elected_leader()` unbinds every
              member's facade and clears `master_conduit_id`, so the cluster is
              inert. The walk meets only live members: every member torn down
              earlier left the cluster in its own teardown.
            - `remove_member(conduit._id)` drops the membership, the share record
              and the DevOps edge and emits the record; then the conduit's own
              facade is unbound.
            - Shares are not unshared here: the root's ward cleanup, later in the
              same teardown, severs every contract the root takes part in.
            - Idempotent for a conduit that is no longer a member.

        Args:
            conduit: The departing normal root conduit.

        Raises:
            RuntimeError: If the cluster has been cleaned.

        Threading:
            Opens no transaction and drains no lineage. It is for teardown, when
            no meld runs against the departing root; a live leave takes
            `release_member`.

        Returns:
            None.
        """
        self.check_cleaned()
        if (
            self.master_conduit_id is not None
            and conduit._id == self.master_conduit_id
        ):
            self.unbind_elected_leader()
        self.remove_member(conduit._id)
        conduit._cluster_creations.unbind_from(self._team_store)

    # ------------------------------------------------------------------
    # Cluster leader election (bind / unbind the shared team store)
    # ------------------------------------------------------------------
    def bind_elected_leader(self, leader_conduit_id: str) -> None:
        """
        Bind the cluster's team store into every member root's facade under the elected leader.

        Purpose:
            Activate the cluster team store: every member resolves
            `unique_per_conduit_cluster` instances into the store the cluster
            owns, and the facade records the elected leader as the conduit with
            purge authority over it.

        Contract:
            - Resolves the elected leader, then walks the current member set and
              binds the team store, with the leader's id, into each member root's
              `_cluster_creations` facade. The leader is itself a member, so its
              own facade is bound too.
            - The store is the cluster's (0.2.8237): a later election after an
              unelection binds the same store, so the instances built under an
              earlier leader are served again, never built twice. Until 0.2.8236
              each election bound the elected leader conduit's own store.
            - After this runs, a `unique_per_conduit_cluster` meld on any member
              lineage resolves into the team store instead of hard-erroring.
            - Refuses re-election: raises if a leader is already elected
              (`master_conduit_id` is set), so an active cluster's leader is
              never silently replaced. The cluster must be unelected back to
              inert before a different leader can be elected.
            - Refuses a cluster that is ending (0.2.8367, GitHub #494). An election
              that has waited for the unelection of that end would bind the
              members to a store that is about to go. An election that was counted
              in before the deletion started finishes first (GitHub #549): the
              deletion waits for it, and unelects afterwards.
            - Records the elected leader id in `master_conduit_id`.
            - Binds only: it does not begin, commit, or abort the election
              transaction. The caller runs it as the in-window effect.

        Args:
            leader_conduit_id (str):
                Conduit id of the elected leader. Must resolve to a live, normal
                cluster member root; it holds purge authority over the team
                store while elected.

        Threading:
            Runs inside the election transaction's held window, after the member
            conduits are sealed, so no meld is mid-create against an inert facade
            (election is inert -> active). A join adds its member and a leave takes
            one out only inside their own changes, which wait for this one, so the
            walk needs no snapshot and no extra lock (GitHub #591).

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster has been cleaned or is ending, a leader
                is already elected (re-election without an intervening unelect),
                or the leader conduit cannot be resolved.
        """
        self.check_cleaned()
        if self._ending and threading.get_ident() not in self._changing_threads:
            raise RuntimeError(
                f"Cannot elect a cluster leader: the cluster '{self._name}' is ending. "
                "Create another one with ConduitCloud.create_cluster()."
            )
        if self.master_conduit_id is not None:
            raise RuntimeError(
                "Cannot elect a cluster leader: a leader is already elected "
                f"('{self.master_conduit_id}'). Unelect the current leader first."
            )
        if self._resolve_conduit_by_id(leader_conduit_id) is None:
            raise RuntimeError(
                "Cannot elect a cluster leader: leader conduit could not be resolved."
            )
        claim = nullcontext() if self._claim_leader is None else self._claim_leader(self)
        with claim:
            for member_id in self.members:
                member = self._resolve_conduit_by_id(member_id)
                member._cluster_creations.bind(self._team_store, leader_conduit_id)
            self.master_conduit_id = leader_conduit_id
        with self._lock:
            self._emit_cluster_record()

    def unbind_elected_leader(self) -> None:
        """
        Unbind the team store from every member root's facade (the cluster turns inert).

        Purpose:
            Deactivate the cluster team store and return the cluster to inert, so a
            `unique_per_conduit_cluster` meld hard-errors again until a new leader
            is elected.

        Contract:
            - Walks the current member set and unbinds each member root's
              `_cluster_creations` facade, dropping its reference to the team
              store and the leader's id. The cluster still owns the store and its
              instances (0.2.8237): nothing is disposed here, and the next
              election serves them again.
            - Idempotent per facade: unbinding an inert facade is a no-op.
            - Clears `master_conduit_id`.
            - Unbinds only: it does not begin, commit, or abort the unelection
              transaction. The caller runs it as the in-window effect.

        Threading:
            Runs inside the unelection transaction's held window, after every
            member root lineage has been drained to zero, so no meld is mid-create
            against the team store when the facades release it. A join adds its
            member and a leave takes one out only inside their own changes, which
            wait for this one, so the walk needs no snapshot and no extra lock
            (GitHub #591).

        Returns:
            None.
        """
        self.check_cleaned()
        for member_id in self.members:
            member = self._resolve_conduit_by_id(member_id)
            member._cluster_creations.unbind_from(self._team_store)
        self.master_conduit_id = None
        with self._lock:
            self._emit_cluster_record()

    def bind_member(self, conduit: "Conduit") -> None:
        """
        Bind one joining member's facade to the team store under the current leader.

        Purpose:
            Activate the team store for a single conduit that joins a cluster
            which ALREADY has an elected leader. `bind_elected_leader` covers the
            members present at election; this covers a join INTO a live cluster
            without re-walking the membership or re-electing.

        Contract:
            - No-op when the cluster is inert (`master_conduit_id is None`): the
              joiner's facade stays disabled until a leader is elected, which
              picks it up via `bind_elected_leader`.
            - When a leader is elected, binds the joining conduit's
              `_cluster_creations` to the team store with the current leader's
              id. Does NOT change `master_conduit_id` (the leader is unchanged).

        Args:
            conduit:
                The joining member root conduit whose facade is activated.

        Threading:
            Runs inside the `CLUSTER_JOIN` transaction's held window, whose seal
            holds the joiner and the leader, so the bind never races a meld.

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster has been cleaned.
        """
        self.check_cleaned()
        if self.master_conduit_id is None:
            return
        conduit._cluster_creations.bind(self._team_store, self.master_conduit_id)

    def unbind_member(self, conduit: "Conduit") -> None:
        """
        Unbind one leaving member's facade from the team store.

        Purpose:
            Deactivate the team store for one conduit leaving the cluster, by
            dropping its own facade pointer, without disturbing the leader or the
            other members.

        Contract:
            - Always drops the leaving conduit's `_cluster_creations` reference
              (idempotent: a no-op when its facade is already inert). Never cleans
              the team store. Does NOT change `master_conduit_id`.
            - Drops the leaver's OWN facade only. When the leaving conduit is the
              elected leader, `handle_leave` first dissolves the cluster through
              `unelect_leader` (drained: clears `master_conduit_id` and unbinds
              every member, the leader included, which is still a member then);
              this call is unconditional so a non-leader's facade is dropped too
              and a repeated exit stays a no-op.

        Args:
            conduit:
                The leaving member root conduit whose facade is disabled.

        Threading:
            Runs inside the `CLUSTER_LEAVE` transaction's held window, whose seal
            holds the leaver. No lineage drain is required: `unbind` only drops
            the facade pointer, the team store stays alive (owned by the
            cluster), and any in-flight meld holds its own store reference.

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster has been cleaned.
        """
        self.check_cleaned()
        conduit._cluster_creations.unbind_from(self._team_store)

    def elect_leader(self, leader_conduit_id: str) -> None:
        """
        Elect a cluster leader inside an `ELECT_CONDUIT_CLUSTER_LEADER` transaction.

        Purpose:
            Wrap the leader bind in the change-control transaction that isolates
            it. The DevOps strategy owns the isolation (sealing the member
            conduits); this method owns the in-window effect (`bind_elected_leader`).

        Contract:
            - Opens the elect transaction through the frame mediator using the
              cluster's own dev-ops identity, supplying the member conduit ids as
              the seal footprint. The strategy claims those conduits EXCLUSIVE for
              the held window.
            - Runs `bind_elected_leader` as the in-window effect, then commits.
            - Election is an inert -> active transition, so no member lineage drain
              is required (the cluster door hard-errors while inert, so no meld is
              mid-create against the team store).
            - On any failure the transaction is ended with `success=False`
              (abort) and the original exception propagates; never swallowed.

        Args:
            leader_conduit_id (str):
                Conduit id of the elected leader. Must resolve to a live, normal
                cluster member root; it holds purge authority over the team
                store while elected.

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster is being deleted (GitHub #549), with
                nothing changed, or has been cleaned; if the leader conduit cannot
                be resolved.
            Exception: Any error raised by `bind_elected_leader` is propagated
                after the transaction is aborted.

        Threading:
            The mediator seals the member conduits before the bind runs, so
            membership is stable and the effect executes under exclusive locks.
        """
        with self._change("elect a cluster leader"):
            self.check_cleaned()
            leader = self._resolve_conduit_by_id(leader_conduit_id)
            if leader is None:
                raise RuntimeError(
                    "Cannot elect a cluster leader: leader conduit could not be resolved."
                )
            mediator = leader._get_required_transaction_mediator()
            mediator.start_transaction(
                identity=self._devops_identity,
                transaction_type=ChangeTransactionType.ELECT_CONDUIT_CLUSTER_LEADER,
                metadata={
                    "origin_surface": "conduit_cluster.elect_leader",
                    "cluster_id": self._id,
                    "member_conduit_ids": tuple(sorted(self.members)),
                    "leader_conduit_id": leader_conduit_id,
                },
            )
            succeeded = False
            try:
                self.bind_elected_leader(leader_conduit_id)
                succeeded = True
            finally:
                mediator.end_transaction(
                    expected_type=ChangeTransactionType.ELECT_CONDUIT_CLUSTER_LEADER,
                    success=succeeded,
                )

    def unelect_leader(self) -> None:
        """
        Unelect the cluster leader inside an `UNELECT_CONDUIT_CLUSTER_LEADER`
        transaction.

        Purpose:
            Wrap the leader unbind in the change-control transaction that makes it
            safe. The DevOps strategy owns the isolation and the lineage freeze;
            this method owns the in-window effect (`unbind_elected_leader`).

        Contract:
            - Opens the unelect transaction through the frame mediator using the
              cluster's own dev-ops identity, supplying the member conduit ids as
              the seal footprint and the member root ids as the drain footprint.
            - The strategy claims the member conduits EXCLUSIVE and, in its
              `on_start`, drains every member root lineage to zero through the
              DevOps-owned `ConduitLineageGateOps`, so no meld is mid-create
              against the team store. Its `on_end` reopens every member root
              lineage on every exit path (fail-closed).
            - Runs `unbind_elected_leader` as the in-window effect, then commits.
            - An empty cluster has no bound leader, so this is a no-op and opens no
              transaction (there is also no member through which to reach the
              mediator).
            - On any failure the transaction is ended with `success=False`
              (abort) and the original exception propagates; never swallowed.

        Returns:
            None.

        Raises:
            RuntimeError: If the cluster is being deleted (GitHub #549), with
                nothing changed, or has been cleaned, or a member conduit cannot
                be resolved. Also when it is called from inside a meld of
                a member, by a constructor, a factory or a hook: it would wait
                for that meld, so it's refused at once, with nothing changed
                (0.2.8357, GitHub #473).
            Exception: Any error raised by the lineage drain or
                `unbind_elected_leader` is propagated after the transaction is
                aborted and the lineages are reopened.

        Threading:
            Every member root lineage is drained to zero before the in-window
            unbind, so no meld is mid-create against the team store when the
            facades release it.
        """
        with self._change("unelect the cluster leader"):
            self._unelect_leader()

    def _unelect_leader(self) -> None:
        """
        Internal

        The unelection itself, for a change that is counted in already (a leader's leave) and for the deletion.

        Contract:
            - `unelect_leader` says what it does, refuses and raises; this is its body.

        Returns:
            None.
        """
        self.check_cleaned()
        member_ids = tuple(sorted(self.members))
        if not member_ids:
            self.unbind_elected_leader()
            return
        any_member = self._resolve_conduit_by_id(member_ids[0])
        if any_member is None:
            raise RuntimeError(
                "Cannot unelect a cluster leader: member conduit could not be resolved."
            )
        mediator = any_member._get_required_transaction_mediator()
        gate_ops = any_member._aetheric_frame.dev_ops_manager.conduit_lineage_gate_ops
        # From inside a meld of a member, it would wait for itself (0.2.8357, GitHub #473).
        gate_ops.refuse_calling_thread_inside(member_ids)
        mediator.start_transaction(
            identity=self._devops_identity,
            transaction_type=ChangeTransactionType.UNELECT_CONDUIT_CLUSTER_LEADER,
            metadata={
                "origin_surface": "conduit_cluster.unelect_leader",
                "cluster_id": self._id,
                "member_conduit_ids": member_ids,
                "member_root_conduit_ids": member_ids,
                "conduit_lineage_gate_ops": gate_ops,
            },
        )
        succeeded = False
        try:
            self.unbind_elected_leader()
            succeeded = True
        finally:
            mediator.end_transaction(
                expected_type=ChangeTransactionType.UNELECT_CONDUIT_CLUSTER_LEADER,
                success=succeeded,
            )

    def refresh_shareable_roots(self, owner: Conduit) -> None:
        """
        Ensure shared_spells has all shareable SpellIndexes for the owner.

        Args:
            owner: Conduit whose shareable roots should be recorded.

        Returns:
            None
        """
        self.check_cleaned()
        self._assert_normal_conduit(owner)
        shareables = self._get_shareable_spells(owner)
        owner_id = owner._id
        for spell in shareables:
            self.add_shared_spell(owner_id, spell.spell_index)

    def _list_late_binds(self, owner_id: str, spells: Iterable[Spell]) -> None:
        """
        Internal

        List the cluster spells that a member bound after it joined, as `refresh_shareable_roots` would (GitHub #619).

        The member's links carry such a spell to the others at once, over their switches. This records it, so that
        `get_shared_spells()` and a saved record name it without a refresh.

        Contract:
            - Lists those of the given spells that are unique per cluster, and nothing else: a share that was stopped
              stays stopped.
            - A cluster that shares everything lists no spells, and one that has ended records nothing.

        Args:
            owner_id: The member that bound them.
            spells: The spells it bound.

        Returns:
            None.

        Raises:
            Whatever emitting the cluster's record raises.

        Threading:
            Records under the cluster lock.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned or self.share_everything:
                return
            indexes = {
                spell.spell_index for spell in spells if spell.existence == Existence.unique_per_conduit_cluster
            }
            if not indexes:
                return
            self.shared_spells.setdefault(owner_id, set()).update(indexes)
            self._emit_cluster_record()

    def refresh_member_shares(self, conduit: Conduit) -> None:
        """
        Refresh and (re)share this member's shareable roots with all peers in the cluster.

        Args:
            conduit: Member conduit whose roots should be refreshed.

        Returns:
            None

        Raises:
            RuntimeError: If the cluster is being deleted (GitHub #549), with nothing changed, or has been
                cleaned, or the conduit is not normal.
        """
        with self._change("refresh its shares"):
            self.check_cleaned()
            self._assert_normal_conduit(conduit)
            if self.share_everything:
                # Borrow all lends what a member gets as it gets it, and what a lifted block opens (#584).
                return
            with self._lock:
                member_ids = set(self.members)
            self.refresh_shareable_roots(conduit)
            for peer_id in member_ids:
                if peer_id == conduit._id:
                    continue
                peer = self._resolve_conduit_by_id(peer_id)
                if peer is None:
                    continue
                self.share_to_borrower(conduit, peer)
                self.share_to_borrower(peer, conduit)

    def add_and_share_spell(
            self,
            owner: Conduit,
            spell: Spell,
            link_dependencies: Optional[bool] = None,
    ) -> None:
        """
        Explicitly add a shared root and propagate it to current peers.

        Contract:
            - Records the root in `shared_spells` and the version shared before propagation, so latecomers get it.
            - By index the members follow the spell's versions; by spell id they hold the version shared (#599).
            - Lends to the current members with or without the parts (#610). Parts go by the call's
              `link_dependencies`, else the cluster's setting; a latecomer follows the cluster's setting.
            - Attempts propagation peer by peer and skips peers that fail
              without aborting the whole share pass.

        Args:
            owner: Conduit that owns the spell.
            spell: Spell object to share.
            link_dependencies: Override auto_link_dependencies if provided.

        Returns:
            None.
        """
        self.check_cleaned()
        self._assert_shares_one_spell_at_a_time()
        self._assert_normal_conduit(owner)
        owner_id = owner._id
        self.add_shared_spell(owner_id, spell.spell_index)
        self.add_hand_share(owner_id, spell.spell_id, spell.spell_index)
        # Decide dependency behaviour (explicit override beats cluster default)
        link_deps = self.auto_link_dependencies if link_dependencies is None else bool(link_dependencies)

        with self._lock:
            member_ids = set(self.members)
        for peer_id in member_ids:
            if peer_id == owner_id:
                continue
            peer = self._resolve_conduit_by_id(peer_id)
            if peer is None:
                continue
            try:
                with peer.transaction(ChangeTransactionType.CLUSTER_LINK, conduits=[peer, owner]):
                    self._lend_hand_share(peer, owner, spell.spell_id, spell.spell_index, link_deps)
            except (RuntimeError, ValueError, KeyError):
                continue

    def _lend_hand_share(
            self, borrower: Conduit, owner: Conduit, spell_id: str, spell_index: SpellIndex, link_deps: bool,
    ) -> None:
        """
        Internal

        Lend one member what another shared by hand, the way the cluster shares (#599).

        Contract:
            - By spell id, the version shared, parked or not. By index, the active version with its parts and then the
              index, which goes on following; a version that may not be lent is left to the index.
            - Both carry the share's reason (`_cluster_root_id` of the version shared).

        Args:
            borrower: The member that gets it.
            owner: The member that shared it.
            spell_id: The version shared.
            spell_index: Its index.
            link_deps: Whether its parts come along.

        Raises:
            RuntimeError: When a ward refuses a loan or a part.
        """
        root = self._cluster_root_id(owner._id, spell_id)
        by_id = self.share_by is BorrowAllWay.spell_ids
        spell = (
            owner._spellbook._get_owned_spell(spell_id) if by_id
            else self._resolve_spell_from_index(owner, spell_index)
        )
        if spell is not None and owner._conduit_ward._permission_for_version(
                spell, Permissions.for_lending(spell.permissions), lower_allowed=True,
        ) is not None:
            borrower._add_spell_to_contract(
                spell=spell,
                conduit=owner,
                permissions=Permissions.for_lending(spell.permissions),
                aetheric_frame=self._aetheric_frame_name,
                reason=DetailReason.root,
                root_spell_id=root,
                link_dependencies=link_deps,
            )
        if not by_id:
            borrower._conduit_ward._lend_shared_index(owner, spell_index, root)

    def remove_and_strip_spell(self, owner: "Conduit", spell: "Spell") -> None:
        """
        Explicitly remove a shared root from the cluster and strip it from peers.

        Contract:
            - Removes the root from `shared_spells` and its shares by hand before peer cleanup.
            - Takes back from each peer all the cluster lent of the index (#599): the share's loans, parts and index
              link, and what the cluster's switch lent of it, which lends it no more until a refresh or a join. What a
              peer borrowed itself stays.
            - Leaves no loan behind (#599). Until then each peer was given a plain borrow of the spell instead.

        Args:
            owner: Conduit that owns the spell.
            spell: Spell object to remove.

        Returns:
            None.
        """
        self.check_cleaned()
        self._assert_shares_one_spell_at_a_time()
        self._assert_normal_conduit(owner)
        owner_id = owner._id
        index = spell.spell_index
        self.remove_shared_spell(owner_id, index)
        shared = self.remove_hand_shares(owner_id, index)
        roots = [
            self._cluster_root_id(owner_id, spell_id)
            for spell_id in sorted(set(index.spells_in_index()) | set(shared))
        ]

        with self._lock:
            member_ids = set(self.members)
        for peer_id in member_ids:
            if peer_id == owner_id:
                continue
            peer = self._resolve_conduit_by_id(peer_id)
            if peer is None:
                continue
            try:
                with peer.transaction(ChangeTransactionType.CLUSTER_LINK, conduits=[peer, owner]):
                    peer._conduit_ward._stop_cluster_index(owner, self._name, index, roots)
            except (RuntimeError, ValueError, KeyError):
                continue

    def _assert_shares_one_spell_at_a_time(self) -> None:
        """
        Internal

        Refuse sharing or stripping one spell in a cluster that shares everything (#584).

        Raises:
            RuntimeError: When the cluster shares everything.
        """
        if self.share_everything:
            raise RuntimeError(
                f"Cluster '{self._name}' shares everything its members own, so one spell is neither shared nor "
                "stripped by itself. Block it on the conduit that owns it instead (Conduit.block_spells)."
            )

    def share_to_borrower(
            self,
            owner: Conduit,
            borrower: Conduit,
            *,
            open_transaction: bool = True,
    ) -> None:
        """
        Lend one member what the cluster shares of another.

        Contract:
            - The owner's cluster spells go over the cluster's switch on the link, which also carries their later
              changes (`ConduitWard._share_cluster_spells`, #599); what the owner shared by hand is lent one by one,
              and so is a listed index that is neither (`_shares_lent_one_by_one`).
            - Parts come along when the cluster links dependencies.
            - Looks inside its change whether both are still members, and stops when they aren't: one of them may have
              left, or the cluster may have ended, while the share waited for its change (0.2.8370, GitHub #527).
            - A share that fails doesn't stop the others.

        Args:
            owner: Conduit that owns the roots.
            borrower: Conduit that should receive the contracts.
            open_transaction:
                When True (default) each share runs inside its own `cluster_link` change-control transaction. When
                False the caller already holds the change-control window -- a `CLUSTER_JOIN` transaction sealing every
                involved conduit -- so it runs directly under the held locks instead of opening a nested transaction
                that would self-conflict on those scopes.

        Returns:
            None
        """
        self.check_cleaned()
        self._assert_normal_conduit(owner)
        self._assert_normal_conduit(borrower)
        owner_id = owner._id
        with self._lock:
            link_deps = bool(self.auto_link_dependencies)

        def share(lend: Callable[[], object]) -> bool:
            """Run one share in its window, while both are members; False when one has left."""
            try:
                window = (
                    borrower.transaction(ChangeTransactionType.CLUSTER_LINK, conduits=[borrower, owner])
                    if open_transaction else nullcontext()
                )
                with window:
                    if owner_id not in self.members or borrower._id not in self.members:
                        return False
                    lend()
            except (RuntimeError, ValueError, KeyError):
                return True
            return True

        ward = borrower._conduit_ward
        if not share(partial(ward._share_cluster_spells, owner, self._name, self.share_by, link_deps)):
            return
        for spell_id, spell_index in self._shares_lent_one_by_one(owner).items():
            if not share(partial(self._lend_hand_share, borrower, owner, spell_id, spell_index, link_deps)):
                return

    def _shares_lent_one_by_one(self, owner: Conduit) -> Dict[str, SpellIndex]:
        """
        Internal

        Return what a member shares that the cluster's switch doesn't carry, by the spell id to share.

        Args:
            owner: The member.

        Returns:
            Dict[str, SpellIndex]: The shares by hand, under the spell id each was shared with, and each listed index
            that isn't a cluster spell and has no share by hand (listed with `add_shared_spell`), under the spell id
            active now.
        """
        shares = self.get_hand_shares(owner._id)
        with self._lock:
            listed = set(self.shared_spells.get(owner._id, set())) - set(shares.values())
        for index in listed:
            spell = self._resolve_spell_from_index(owner, index)
            if spell is not None and spell.existence is not Existence.unique_per_conduit_cluster:
                shares[spell.spell_id] = index
        return shares

    def remove_shared_from_borrower(
            self,
            owner: Conduit,
            borrower: Conduit,
            *,
            open_transaction: bool = True,
    ) -> None:
        """
        Let one member give back everything that the shared spells of another one have brought it.

        Contract:
            - Goes by the mark that the cluster has lent it under, and not by what is
              active or shared now. So an older version goes back as well, and so does
              a dependency that a third conduit has lent.
            - What the two have lent each other by themselves stays. A link that this
              empties stays while the program made it with `link()` or a cluster holds
              it, and is severed when nobody does (`ConduitWard._link_ends`,
              GitHub #598).

        Args:
            owner: Conduit that owns the shared spells.
            borrower: Conduit that gives back.
            open_transaction:
                When True (default) it runs inside its own `cluster_link`
                change-control transaction. When False the caller already holds the
                change-control window -- a `CLUSTER_LEAVE` transaction sealing every
                involved conduit -- so it runs directly under the held locks instead
                of opening a nested transaction that would self-conflict on those
                scopes.

        Returns:
            None

        Raises:
            RuntimeError: When the cluster has ended, one of the two isn't a normal
                conduit, or a change of its own isn't admitted.
        """
        self.check_cleaned()
        self._assert_normal_conduit(owner)
        self._assert_normal_conduit(borrower)
        unshare_window = (
            borrower.transaction(
                ChangeTransactionType.CLUSTER_LINK,
                conduits=[borrower, owner],
            )
            if open_transaction
            else nullcontext()
        )
        with unshare_window:
            borrower._conduit_ward._give_back_shares(self._mark(owner._id))

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _get_shareable_spells(self, conduit: Conduit) -> List[Spell]:
        """
        Return shareable spells from a conduit (existence == unique_per_conduit_cluster).

        Args:
            conduit: Conduit whose spellbook to inspect.

        Returns:
            list: Shareable spell objects.
        """
        self.check_cleaned()
        book = conduit._spellbook
        if book is None or book._spells is None:
            return []
        with book._lock:
            return [
                spell for spell in book._spells.values()
                if spell.existence == Existence.unique_per_conduit_cluster
            ]

    def _resolve_spell_from_index(self, conduit: "Conduit", spell_index: "SpellIndex") -> Optional[Spell]:
        """
        Resolve a Spell object from a conduit given its SpellIndex.

        Args:
            conduit: Conduit that owns the SpellIndex.
            spell_index: SpellIndex to resolve.

        Returns:
            Optional[Spell]: The spell if found.
        """
        self.check_cleaned()
        book = conduit._spellbook
        if book is None or book._spells is None:
            return None
        with book._lock:
            return book._spells.get(spell_index)

    def _resolve_conduit_by_id(self, conduit_id: str) -> Optional[Conduit]:
        """
        Resolve one conduit directly from the borrowed frame-local registry.

        Args:
            conduit_id: Conduit identifier to resolve.

        Returns:
            Optional[Conduit]: Matching conduit when present, else None.
        """
        self.check_cleaned()
        return self._registry.get(conduit_id)

    # ------------------------------------------------------------------
    # Configuration / diagnostics
    # ------------------------------------------------------------------
    def set_auto_link_dependencies(self, enabled: bool) -> None:
        """
        Configure whether a dependency closure is auto-contracted when sharing roots.

        Args:
            enabled: True to include deps, False for roots only.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            self.auto_link_dependencies = bool(enabled)

    def _mark(self, owner_id: Optional[str] = None) -> str:
        """
        Internal

        Return what the root ids of this cluster's shares begin with.

        Purpose:
            By it, a leave and the cluster's end find everything that the cluster has
            lent (0.2.8370, GitHub #527).

        Args:
            owner_id: Only the shares of this member's spells. All of them, when left out.

        Returns:
            str: The beginning of every `_cluster_root_id` that is meant.
        """
        return f"cluster:{self._name}:" if owner_id is None else f"cluster:{self._name}:{owner_id}:"

    def _cluster_root_id(self, owner_id: str, spell_id: str) -> str:
        """
        Build a cluster-scoped root spell identifier for contract sources.

        This tag allows the cluster to remove only the contracts it created
        without disrupting pre-existing manual links that may share the same
        spell root.

        Args:
            owner_id: Conduit id that owns the shared spell.
            spell_id: The shared root's spell_id.

        Returns:
            str: Deterministic cluster-scoped root identifier.
        """
        self.check_cleaned()
        return f"{self._mark(owner_id)}{spell_id}"

    def describe(self) -> dict:
        """
        Return a diagnostic snapshot of the cluster.

        Returns:
            dict:
                Snapshot containing cluster name, dependency-link policy,
                member ids, and shared root SpellIndex ids grouped by owner.
        """
        self.check_cleaned()
        with self._lock:
            shared_summary = {
                owner: [idx.id for idx in indices]
                for owner, indices in self.shared_spells.items()
            }
            return {
                "name": self._name,
                "share_everything": self.share_everything,
                "share_by": self.share_by.value,
                "auto_link_dependencies": self.auto_link_dependencies,
                "members": list(self.members),
                "shared_spells": shared_summary,
            }

