import functools
import inspect
import threading
from annotationlib import Format
from contextlib import contextmanager
from types import TracebackType
from typing import (
    TYPE_CHECKING,
    List,
    Any,
    Callable,
    Collection,
    Tuple,
    Dict,
    Iterable,
    Iterator,
    Set,
    Type,
    Optional,
    ClassVar,
    Union,
    TypeVar,
    ParamSpec,
    Concatenate,
)
# Melder Imports
from melder.utilities.synchronization.safeguard import SafeGuard
from melder.aether.conduit.conduit_ward.contract.contract_types.contract_types import ContractTypes
from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.conduit.conduit_ward.permissions.lending_rule import LendingRule
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.utilities.helpers.general_helpers import EnumHelpers
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.conduit.conduit_ward.contract.cluster_switch import ClusterSwitch
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.conduit.conduit_ward.contract.contract import Detail, IndexDetail, Contract
from melder.aether.conduit.conduit_ward.contract.detail_reason import DetailReason
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership

if TYPE_CHECKING:
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
    from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
    from melder.utilities.logger.safe_logger import SafeLogger
    from melder.aether.spellbook.spellbook import Spellbook

def _is_conduit_surface(value: Any) -> bool:
    """
    Return whether one object exposes the runtime conduit surface.
    """
    return (
        value is not None
        and hasattr(value, "_id")
        and hasattr(value, "_conduit_ward")
    )


LendingArguments = ParamSpec("LendingArguments")
LendingResult = TypeVar("LendingResult")


def _reading_lenders(
        method: Callable[Concatenate["ConduitWard", LendingArguments], LendingResult],
) -> Callable[Concatenate["ConduitWard", LendingArguments], LendingResult]:
    """
    Run a method of `ConduitWard` that lends versions as a read of its lenders' spells, which a `cleanup_spell` waits
    for (GitHub #627).

    Purpose:
        A loan is written on the link and then the borrower is given its copy, and `cleanup_spell` takes no transaction,
        so the mediator orders nothing against the two. The frame's running checks do: a cleanup lets them end before it
        takes the version's loans back, and before it takes the version apart.

    Contract:
        - The call counts as a check of the whole Book for as long as it runs (`RunningChecks.registered`).
        - A version that a cleanup has marked is lent no more (`ConduitWard._leaves`). A cleanup that marks one later
          waits for this call, so its take-back finds every loan the call made.
        - Calls nest, and a cleanup on the calling thread doesn't wait for them.

    Args:
        method: The lending method.

    Returns:
        Callable: The method with the same arguments and result, registered for as long as it runs.

    Raises:
        RuntimeError: From the call, when the ward or its frame is cleaned.
    """

    @functools.wraps(method)
    def reading(
            ward: "ConduitWard", *args: LendingArguments.args, **kwargs: LendingArguments.kwargs,
    ) -> LendingResult:
        """Register the call with the frame's running checks, then run it."""
        ward.check_cleaned()
        with ward._conduit._spellbook._aetheric_frame._running_checks.registered(whole_book=True):
            return method(ward, *args, **kwargs)

    return reading


# TODO: Ensure that links properly connect to the spell and its dependencies not just the spell itself.
# TODO: If a specific policy is set such as blacklist or whitelist, ensure that the spellbook the entire spellbook is managed properly.
# TODO: Please ensure that locking dynamics properly ensure state management between contracts and to use SafeGuard where we need to in order to ensure we grab all the locks to properly manage state

#region ConduitWard

class ConduitWard(Cleanable):
    """
    Control-plane for a single Conduit: contracts, index, and policy.

    ConduitWard is the **relationship manager** for its owning Conduit. It never
    builds spells itself; instead it coordinates how this conduit relates to
    others and to its own children.

    What it owns
    ------------
    - Contract graph: symmetric links to peer conduits, each represented by a
      `Contract` with per-ward `Detail` maps (spell index + permission).
    - Lineage tree: parent pointer and the set of **lesser conduits** spawned
      by this conduit (pure ownership; no contract semantics here).
    - Root pointer: the **normal conduit** at the top of this lineage tree.
    - Policy state: the active `Policies` enum guiding dynamic/whitelist/block
      behaviors and eligibility to form contracts.

    Core indices (all ward-local)
    -----------------------------
    - `_initiated_index`: outbound links (target_conduit_id -> contract_id).
    - `_received_index`: inbound links (source_conduit_id -> contract_id).
    - `_contracts`: contract_id -> Contract object (symmetric, shared).
    - `_lesser_conduits`: child conduit_id -> Conduit (lineage only).

    Lifecycle
    ---------
    - Link: `_link` / `_create_new_contract` build symmetric contracts and wire
      Spellbook contract buckets on both sides.
    - Sever: `_remove_contract` (via `_sever_link` or bulk `_sever_all_linked_conduits`)
      tears down Spellbook contracted maps and cleans the Contract.
    - Give back: `_give_back_shares` returns what a cluster has lent this conduit.
    - Who holds a link (GitHub #598): the program from `link()` until `sever_link()`; each
      cluster while both ends are its members; a pull that had to make it while something
      of it is on it. Whatever takes something off a link severs it only when nothing is
      on it and nobody holds it (`_link_ends`). `sever_link()` and a root's end sever it
      whoever holds it.
    - Lesser management: `_link_lesser_conduit` attaches children; cleanup tears
      them down best-effort.
    - Cleanup: idempotent, best-effort; severs peer links, cleans lesser tree,
      clears indices, nulls references.

    What a borrower keeps when a loan ends
    --------------------------------------
    The owner's rule (2026-12-31, GitHub #588): what a borrower built and keeps in its own creations stays usable.
    A loan ends by a give-back by hand, by borrow all or a borrowed SpellIndex ending, by a released root spell, by a
    severed link, by leaving or deleting a cluster, or by the lender ending or cleaning up the spell. After any of them:

    - The lent spell itself is gone: a meld of it raises `KeyError`, and nothing new is built from it. A `many`, or a
      first object of a class that takes it, raises `UnresolvedInputError`.
    - The borrower's stored objects that took it are still handed out (`unique`, `unique_per_conduit`,
      `unique_per_conduit_lineage` and `unique_per_spell_space` ones), also to new objects that take them. An object in
      a cluster's shared store is served while the conduit is in that cluster, and a child scope keeps what it has
      stored.
    - The end of a loan closes nothing of the borrower's: whoever stores an object closes it at its own end. A kept
      object can still hold one closed since, such as the lender's once it ends, or a deleted cluster's shared one.

    It holds for every way a loan ends, also for a class that takes the lent spell through a `SpellContract` and
    for what a cluster that shares everything lent (GitHub #604). A new loan has a `SpellContract` consumer built
    again.

    Threading
    ---------
    - Uses an internal RLock for ward-level critical sections.
    - Contract creation uses sorted lock ordering between wards to avoid deadlock.
    - `_remove_contract` assumes the caller serialized access (e.g., via `_sever_link`).

    Ownership boundaries
    --------------------
    - Spellbook state is updated only through ward helpers (e.g., `_create_link_contract`,
      the two-phase `_detach_link_contract` / `_reattach_link_contract` /
      `_destroy_detached_link_contract` sever seams) so contract teardown stays
      consistent with spell maps and a failed sever leaves no asymmetric state.
    - Aether/frames are not touched directly; ward concerns are strictly conduit-scope.

    Registration:
        MELDER KERNEL - guarded. One ward is constructed per conduit inside
        `Conduit.__init__`; it is reached through conduit verbs
        (`link`, `sever_link`, `transfer_spell_ownership`), never directly.

    Subsystem Context:
        The relationship half of a conduit, opposite `ConduitMeld` (resolution)
        and `ConduitCreations` (storage). It owns the four ward vocabularies in
        practice: `Policies` decides whether a link may form at all,
        `Permissions` bounds what each granted spell or SpellIndex allows, and
        `ContractTypes` / `DetailReason` annotate the `Detail` rows it writes
        into each `Contract`. `TransferOfOwnership` sits above it for the one
        operation wards cannot express - changing who OWNS a SpellIndex rather
        than who may borrow it.

    System Context:
        Two design choices here carry most of the correctness weight.
        First, SYMMETRY WITHOUT SHARED STATE: a contract is one relationship but
        two views, so each ward keeps its own `Detail` map and the dual indices
        (`_initiated_index` / `_received_index`) let either side answer "who do I
        grant to" and "who grants to me" without consulting its peer. That is
        also why contract creation uses SORTED LOCK ORDERING between the two
        wards - two conduits linking each other simultaneously would otherwise
        deadlock, and sorting by identity gives both threads the same order.
        Second, TWO-PHASE SEVER: teardown runs
        `_detach_link_contract` -> `_destroy_detached_link_contract` with a
        `_reattach_link_contract` undo, precisely so a failure mid-sever cannot
        leave one ward believing the contract is gone while its peer still
        holds it. Asymmetric contract state is the worst failure mode available
        to this class, and the phase split exists to make it unreachable.
        Everything the ward does is dynamic-mode gated at the conduit surface;
        in automatic mode the graph is fixed at conjure and no contract forms.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Control-plane for a single Conduit: contracts, index, and policy.
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_conduit",
        "_conduit_cloud",
        "_logger",
        "_dynamic",
        "_conduit_type",
        "_id",
        "_display_name",
        "_log_groups",
        "_log_sysgroups",
        "_policy_set",
        "_initiated_index",
        "_received_index",
        "_contracts",
        "_parent_conduit",
        "_root_conduit",
        "_lesser_conduits",
        "_policy",
        "_lending_lock",
        "_devops_identity",
    ]
    def __init__(
            self,
            conduit: Conduit,
            dynamic: bool,
            conduit_type: ConduitState,
            policy: Policies,
            aetheric_frame: AethericFrame,
    ):
        """
        Initialize the ward for one conduit.

        Contract:
            - Binds the ward permanently to one owning conduit id/display.
            - Seeds contract indices, lineage pointers, and policy state for
              that conduit.
            - Only normal conduits own a registered ward-level dev-ops
              identity. Lesser wards do not build that identity until they are
              converted to normal.
            - Resolves the initial policy through `_set_initial_policy(...)`
              so the ward starts from one validated policy value.
            - Does not create any peer contracts or lineage links by itself;
              those are established later through explicit ward operations.

        Args:
            conduit:
                Owning conduit whose links, lineage, and policy this ward
                manages.
            dynamic:
                Whether dynamic link/contract behavior is enabled for this
                conduit.
            conduit_type:
                Current conduit lifecycle state (`normal` or `lesser`).
            policy:
                Initial ward policy to apply.
            aetheric_frame:
                Live frame object used to derive the same-frame cloud lookup
                surface for this ward.

        Returns:
            None.
        """
        super().__init__()
        self._lock: threading.RLock  = threading.RLock()

        ## Conduit Ward properties
        self._conduit: Conduit = conduit
        self._conduit_cloud: ConduitCloud = aetheric_frame._conduit_cloud
        self._logger: SafeLogger = conduit._logger
        self._dynamic: bool = dynamic
        self._conduit_type: ConduitState = conduit_type
        self._id = conduit._id
        self._display_name: str = self.__class__.__name__
        self._log_groups = ["spell_management", "spells"]
        self._log_sysgroups = ["conduit"]

        self._policy_set: bool = False
        # Contracts between conduits
        self._initiated_index: Dict[str, str] = {}  # [Target ConduitID] -> [ContractID]
        self._received_index: Dict[str, str] = {}  # [Source ConduitID] -> [ContractID]

        self._contracts: Dict[str, Contract] = {} # [ContractID] -> Contract

        # Lineage Links
        self._parent_conduit: Optional[Conduit] = None
        self._root_conduit: Optional[Conduit] = (
            conduit if conduit_type == ConduitState.normal else None
        )
        self._lesser_conduits: Dict[str, Conduit] = {} # [Lesser ConduitID] -> Lesser Conduit
        self._devops_identity: Optional[DevopsIdentity] = None
        if conduit_type is ConduitState.normal:
            self._ensure_devops_identity_registered(
                aetheric_frame.devops_information_registry,
            )

        # Held while a lending rule changes with the loans it reaches, and while any borrowed copy is placed, so that no
        # loan made beside a block gets a copy the block takes (#569). Taken after ward locks, never before one.
        self._lending_lock = threading.RLock()

        try:
            self._policy = self._set_initial_policy(policy)
        except Exception as e:
            self._logger.error(
                f"ConduitWard init failed: {e}",
                method_name="__init__", exc_info=True,
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise

    #region Cleanup
    def cleanup(self) -> None:
        """
        Public API

        Idempotently tear down this ward, its contracts, and lesser lineage.

        Behaviour:
          - Best-effort sever all peer contracts (uses `_remove_contract`, which updates Spellbook maps). This comes
            before the ward's own lock is taken, because each link ends under the locks of both wards, in one order for
            everybody. A link that arrives in between is severed in another round. Until 0.2.8356 it ran under this
            ward's lock alone, and a walk over the peer's contracts, such as that of `cleanup_spell`, could fail beside
            it (GitHub #415).
          - Permanently clean all lesser conduits and clear lineage references. Every child is
            torn down even when one raises; a child's disposal failures (the ExceptionGroup its
            teardown raises after finishing) are collected, other child errors are logged.
          - A lesser's ward then takes its conduit out of its parent's lesser registry, as a pool
            return does (`_detach_for_pool`), so a lesser torn down for good is no longer answered by
            the id walk (`_get_lesser_conduit`, behind `Aether.get_conduit_by_id`). Through 0.2.8318
            only the parent pointer was deleted and the live parent kept the cleaned lesser
            (0.2.8319, GitHub #354). A root ward has no parent and skips this step.
          - Null internal state and mark cleaned. The logger's reference goes last, and only the reference: the ward
            borrows the Conduit's logger, and the Conduit still logs with it until its own teardown is through. Until
            0.2.8355 the ward ended it, and what failed later in that teardown was logged nowhere (GitHub #493).
          - Raises the collected disposal failures last, after this ward is fully cleaned.

        Threading:
            Runs under this ward's lock, but for the links, which end before it is taken. The parent's registry entry is
            popped under this (the child's) lock, the lock `_detach_for_pool` pops it under; every walk of a registry
            takes a snapshot first, so a parent walking its children (its own teardown,
            `cleanup_all_lesser_conduits`) never meets a dict changing size mid-iteration. A parent
            deletes its ward only after its ward has cleaned every child, so the parent's ward is
            live whenever an attached child is cleaned.

        Returns:
            None

        Raises:
            ExceptionGroup: One or more lesser conduits were torn down with disposal failures.
        """
        if self._cleaned:
            return
        # Best-effort sever peer contracts first (updates Spellbook links), then hold this ward's lock for the rest.
        with self._held_without_links():
            if self._cleaned:
                return

            # Clean up lesser conduits; their disposal failures are raised once
            # this ward has finished its own teardown.
            child_failures = self._clean_up_lesser_conduits_links()

            # Leave the parent's lesser registry, as a pool return does, so the id walk never
            # answers a conduit torn down for good (#354). pop(..., None): a conduit already
            # detached (pool return, upgrade, a parent that cleared its registry) is a no-op.
            parent_conduit = self._parent_conduit
            if parent_conduit is not None:
                parent_conduit._conduit_ward._lesser_conduits.pop(self._id, None)

            # Clear lineage/contract state
            self._lesser_conduits.clear()
            self._contracts.clear()
            self._initiated_index.clear()
            self._received_index.clear()
            self._conduit_type = ConduitState.CLEANED
            self._cleaned = True
            self._logger.info(
                "cleanup complete",
                method_name="cleanup",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            del self._parent_conduit
            del self._root_conduit
            del self._policy
            del self._lending_lock
            if self._devops_identity is not None:
                self._devops_identity.cleanup()
            del self._devops_identity
            del self._conduit
            del self._conduit_cloud
            del self._dynamic
            
            # The logger is the Conduit's: let go of it last (still inside the ward lock), and don't end it.
            del self._logger
            if child_failures:
                raise ExceptionGroup(
                    "Lesser conduits torn down with disposal failures.", child_failures
                )


    def _clean_up_lesser_conduits_links(self) -> List[Exception]:
        """
        Internal

        Recursively clean up and detach all lesser conduits (children).

        Contract:
            - Attempts every child: an error from one child's cleanup does not stop its
              siblings.
            - A child's disposal failures - the ExceptionGroup its permanent teardown
              raises after finishing - are collected and returned so the owner raises
              them last.
            - Any other child error is logged, as before, and not returned.

        Returns:
            List[Exception]: Collected disposal failure groups; empty when none failed.
        """
        failures: List[Exception] = []
        if not self._lesser_conduits:
            return failures

        for lesser_conduit in list(self._lesser_conduits.values()):
            try:
                lesser_conduit.permanent_cleanup()
            except ExceptionGroup as disposal_failures:
                failures.append(disposal_failures)
            except Exception as e:
                self._logger.error(
                    f"cleanup lesser link failed: {e}",
                    method_name="_clean_up_lesser_conduits_links", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        self._lesser_conduits.clear()
        return failures

    @contextmanager
    def _held_without_links(self) -> Iterator[None]:
        """
        Internal

        Sever every link of this ward, and hold its lock once none is left.

        Purpose:
            The teardown needs both: links that end under the locks of both wards, and this ward's lock for everything
            after them. It can't take this ward's lock first. When two linked roots end at the same moment, each would
            hold its own lock and wait for the other's (GitHub #415).

        Contract:
            - Severs the links without holding this ward's lock (`_clean_up_links`), then takes the lock and looks. A
              link that has arrived in between sends it round once more, with the lock given back.
            - Goes on with a contract that it couldn't sever. That was tried and logged, and trying again would never
              end.
            - When another thread has cleaned the ward meanwhile, the block runs all the same, and has to look.

        Yields:
            None, with this ward's lock held.
        """
        tried: Set[str] = set()
        while True:
            tried.update(self._clean_up_links())
            with self._lock:
                if self._cleaned or tried.issuperset(self._contracts):
                    yield
                    return

    def _clean_up_links(self) -> Set[str]:
        """
        Internal

        Best-effort sever of all active external contracts and links.

        Delegates to `_sever_all_linked_conduits`, which handles Spellbook
        contract teardown. No-op if already cleaned.

        Returns:
            Set[str]: The ids of the contracts that it went through, severed or not.
        """
        return self._sever_all_linked_conduits()


    def cleanup_all_lesser_conduits(self) -> None:
        """
        Public API

        Cleans up all lesser conduits (children) linked to this conduit.

        This is typically used when the parent conduit is undergoing a state change,
        like an upgrade to a normal state, or as part of a controlled shutdown.

        Contract:
            - Every attached child is torn down for good (`permanent_cleanup()`); an error from one
              is logged and its siblings still run. The registry is empty afterwards.
            - Walks a snapshot of the registry (`list(...)`): each child's own ward cleanup takes
              the child out of this registry while the walk runs (0.2.8319, GitHub #354), so
              iterating the live dict would raise "dictionary changed size during iteration".

        Raises:
            RuntimeError: If the Conduit is cleaned.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._lock:
            for conduit in list(self._lesser_conduits.values()):
                try:
                    conduit.permanent_cleanup()
                except Exception as e:
                    self._logger.error(
                        f"lesser cleanup failed: {e}",
                        method_name="cleanup_all_lesser_conduits", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
            self._lesser_conduits.clear()
        self._logger.info(
            "cleanup_all_lesser_conduits complete",
            method_name="cleanup_all_lesser_conduits",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )

    def _detach_for_pool(self) -> None:
        """
        Internal

        Detach this lesser lineage from its current parent without destroying the ward shell.

        Contract:
            - Recursively soft-cleans descendant lesser conduits.
            - Removes this conduit from its current parent's lesser registry.
            - Clears the lesser-child registry and parent pointer.
            - Keeps the root conduit reference intact for later reuse.
            - Failed descendants remain owned; raises before detaching this ward
              so an ancestor cannot enter the pool while a child is still live.
            - A descendant that finished its pool return but raised its disposal
              failures does not block the detach; those failures are logged here.
              A conduit's own pool return cleans its children first and raises
              them instead, so this path normally finds no children.

        Raises:
            ExceptionGroup: One or more descendant cleanup operations failed.
        """
        parent_conduit: Optional[Conduit] = None
        with self._lock:
            if not self._lesser_conduits:
                parent_conduit = self._parent_conduit
                if (
                        parent_conduit is not None
                        and parent_conduit._conduit_ward is not None
                ):
                    parent_conduit._conduit_ward._lesser_conduits.pop(
                        self._id,
                        None,
                    )
                self._parent_conduit = None
                return

        self._cleanup_children_for_pool()

        with self._lock:
            parent_conduit = self._parent_conduit
            if (
                    parent_conduit is not None
                    and parent_conduit._conduit_ward is not None
            ):
                parent_conduit._conduit_ward._lesser_conduits.pop(self._id, None)
            self._parent_conduit = None
            self._lesser_conduits.clear()

    def _cleanup_children_for_pool(self, collect_finished: bool = False) -> Optional[List[Exception]]:
        """Soft-clean current descendants; keep every child that could not finish for retry.

        Contract:
            Used by a lesser's pool return (first, before its SpellSpaces and its own
            store), by ordinary recursive detach and by named record retirement.
            Snapshot membership under the ward lock because a child that finishes its
            pool return removes its own entry; call children outside that lock and
            attempt every sibling.
            A child whose cleanup raised but which is no longer attached finished its
            pool return (a lesser raises its disposal failures after it re-pools): its
            error is returned when `collect_finished` is True and logged otherwise.
            A child still attached could not finish: it keeps its parent link, and once
            every sibling was tried one ExceptionGroup of the unfinished and finished
            failures is raised before the caller can detach or reuse its scope.
            The ordinary no-children path returns at once without allocating.
        Args:
            collect_finished: Return finished children's failures to the caller instead
                of logging them.
        Returns:
            Optional[List[Exception]]: Finished children's failures when
            `collect_finished` is True and a finished child raised; otherwise None.
        Raises:
            ExceptionGroup: One or more children could not finish; their parent links remain.
        """
        with self._lock:
            if not self._lesser_conduits:
                return None
            children = list(self._lesser_conduits.values())
        retained: List[Exception] = []
        finished: List[Exception] = []
        for lesser_conduit in children:
            try:
                lesser_conduit.cleanup()
            except Exception as error:
                # A child that finished its pool return removed its own entry (under
                # its own lock) before raising its disposal failures.
                with self._lock:
                    still_attached = lesser_conduit._id in self._lesser_conduits
                if not still_attached:
                    finished.append(error)
                    continue
                retained.append(error)
                self._logger.error(
                    f"pool descendant cleanup failed: {error}",
                    method_name="_cleanup_children_for_pool", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        if retained:
            raise ExceptionGroup(
                "Cannot pool a conduit while descendant cleanup is incomplete.",
                [*retained, *finished],
            )
        with self._lock:
            # Normally each child removed itself. Retire any completed snapshot
            # entries still present, without discarding newly attached identities.
            for lesser_conduit in children:
                self._lesser_conduits.pop(lesser_conduit._id, None)
        if not finished:
            return None
        if collect_finished:
            return finished
        for error in finished:
            self._logger.error(
                f"pool descendant returned with disposal failures: {error}",
                method_name="_cleanup_children_for_pool", exc_info=error,
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
        return None
    #endregion Cleanup

    #region Context Manager
    def __enter__(self) -> "ConduitWard":
        """
        Acquire the ward lock and return this ward.

        Contract:
            This is a thin lock-guard convenience only; it does not create any
            transaction or change-control scope on its own.
        """
        self._lock.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[Type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Release the ward lock acquired by `__enter__`.

        Contract:
            Any exception from the wrapped block is allowed to propagate; this
            method only handles lock release.
        """
        self._lock.release()

    #endregion Context Manager
    #region Properties
    @property
    def root_conduit(self) -> Optional[Conduit]:
        """
        Return the root (normal) conduit for this lineage.

        For normal conduits, this is the conduit itself. For lesser conduits,
        this is the owning root conduit that defines the root scope.
        """
        self.check_cleaned()
        root_conduit = self._root_conduit
        if root_conduit is None:
            raise RuntimeError("Root conduit is not set for this lineage.")
        if root_conduit._conduit_state != ConduitState.normal:
            raise RuntimeError("Root conduit must be a normal conduit.")
        return root_conduit
    
    #endregion Properties

    #region Conduit Ward Configuration
    def _ensure_devops_identity_registered(
            self,
            registry: Any,
    ) -> None:
        """
        Internal

        Ensure this normal ward owns one registered dev-ops identity.

        Contract:
            - No-op for non-normal conduit wards.
            - Creates the ward identity on first use only.
            - Registers the identity into the supplied frame registry.
            - Uses the conduit id as the stable owner id so strategy-level
              `("conduit_ward", conduit_id)` identity keys stay valid.

        Args:
            registry (Any):
                Frame-owned dev-ops information registry.

        Returns:
            None.
        """
        if self._conduit_type is not ConduitState.normal:
            return
        if self._devops_identity is None:
            self._devops_identity = DevopsIdentity(
                owner_kind="conduit_ward",
                owner_id=self._id,
                aetheric_frame_name=self._conduit._aetheric_frame_name,
                metadata={
                    "conduit_id": self._conduit._id,
                    "dynamic": self._dynamic,
                    "conduit_state": self._conduit_type.value,
                },
                available_transactions=tuple(),
            )
        self._devops_identity.attach_registry(
            registry,
            object_ref=self,
        )

    def _convert_to_normal_conduit(self) -> None:
        """
        Internal

        Converts this Conduit from a `lesser` state to a `normal` state.

        This method is called internally during the conduit upgrade process.
        It detaches both directions of the parent link and updates policy state.

        Contract:
            The caller holds the former parent's ward lock before entering this
            ward's lock. Only a childless lesser can become an independent root.
            No parent Spellbook, definitions or peer contracts transfer.

        Raises:
            RuntimeError: If the Conduit is not a lesser conduit.
            RuntimeError: If dynamic environment is not enabled.
            RuntimeError: If no parent conduit link is found (unknown error state).
        """
        if self._conduit_type != ConduitState.lesser:
            self._logger.error(
                "convert_to_normal: not a lesser conduit",
                method_name="_convert_to_normal_conduit",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Conduit is not a lesser conduit.")
        with self._lock:
            if not self._dynamic:
                self._logger.error(
                    "convert_to_normal: non-dynamic env",
                    method_name="_convert_to_normal_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError("Dynamic environment is not enabled. Cannot upgrade to normal conduit.")
            if self._parent_conduit is not None and self._conduit_type == ConduitState.lesser and len(self._lesser_conduits) == 0:
                self._parent_conduit._conduit_ward._lesser_conduits.pop(self._id, None)
                self._parent_conduit = None
                self._root_conduit = self._conduit
                self._conduit_type = ConduitState.normal
                self._policy = Policies.default
                self._ensure_devops_identity_registered(
                    self._conduit._aetheric_frame.devops_information_registry,
                )
                self._logger.info(
                    "convert_to_normal: success",
                    method_name="_convert_to_normal_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
            else:
                self._logger.error(
                    "convert_to_normal: missing parent link or children present",
                    method_name="_convert_to_normal_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError("No parent conduit link found. Cannot convert to normal conduit. Unknown error")


    def _set_initial_policy(self, policy: Policies) -> Optional[Policies]:
        """
        Internal

        Set and freeze the ward's initial policy during construction.

        Args:
            policy (Policies): The desired initial policy.

        Returns:
            Optional[Policies]: The set policy.

        Raises:
            TypeError: If `policy` is not an instance of the `Policies` enum.
            RuntimeError: If the policy has already been set.

        Contract:
            This helper is construction-only. After the initial policy is
            accepted, `_policy_set` prevents a second initialization pass from
            silently replacing the ward's starting policy.
        """
        if policy is not None:
            if not isinstance(policy, Policies):
                self._logger.error(
                    f"set_initial_policy: wrong type {type(policy).__name__}",
                    owner_id=self._id, owner_display=self._display_name,
                    method_name="_set_initial_policy",
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise TypeError(f"Expected Policies enum instance, got {type(policy).__name__}")
            self._policy_set = True
            return policy

        with self._lock:
            return Policies.default

    def _set_new_policy(self, policy: Union[str, Policies]) -> None:
        """
        Internal

        Sets a new operational policy for this Conduit.

        This is restricted to `normal` conduits in dynamic mode.

        Args:
            policy (str | Policies): The new policy to set.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If dynamic environment is not enabled.
            RuntimeError: If the Conduit is a lesser Conduit.
            RuntimeError: If attempting to set to `block_all` while contracts exist, or while the Conduit is
                in a cluster: a `block_all` conduit takes part in no contract, and nothing is cut unasked.
                `whitelist_all` only opens more, so it can be set while contracts exist.
        """
        if not self._dynamic:
            self._logger.error(
                "set_new_policy: non-dynamic env",
                method_name="_set_new_policy",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Dynamic environment is not enabled. Cannot set policy.")
        if self._conduit_type is not ConduitState.normal:
            self._logger.error(
                "set_new_policy: on lesser conduit",
                method_name="_set_new_policy",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Cannot set policy on a lesser Conduit. Convert to a normal Conduit first.")

        with self._lock:
            new_policy = EnumHelpers.convert_enum_and_check(policy, Policies)
            opening = self._policy == Policies.block_all and new_policy != Policies.block_all and bool(self._contracts)
            if new_policy == Policies.block_all:
                if len(self._contracts) > 0:
                    self._logger.error(
                        "set_new_policy: block_all with existing contracts",
                        method_name="_set_new_policy",
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise RuntimeError(
                        "Cannot set policy to 'block_all' when there are existing contracts. Sever every "
                        "link first."
                    )
                # A cluster lends over links, so a member leaves first. The Cloud holds its lock while it looks
                # and the policy is written, so that no join comes in between.
                with self._conduit_cloud._outside_clusters(self._conduit._id):
                    self._policy = new_policy
            else:
                self._policy = new_policy
            self._logger.info(
                f"set_new_policy -> {self._policy.name}",
                method_name="_set_new_policy",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
        if opening:
            # Links made for whitelisted spells now open to the rest: held-back loans return, and what's owed is lent.
            book = self._conduit._spellbook
            with book._lock:
                owned = list(book._spells.values()) + list(book._inactive_spells.values())
            refused = self._apply_lending(owned)
            if refused:
                raise RuntimeError("The policy stands, but these borrowers weren't given their copy back: "
                                   + "; ".join(refused))
            self._lend_what_is_owed(owned)

    #endregion Conduit Ward Configuration
    #region Link Management
    def _link(self, target_conduit: Conduit) -> bool:
        """
        Internal

        Attempts to establish a link (contract) with another normal Conduit.

        Contract:
            - A link that exists already stays as it is, with what is lent over it. When
              a pull had made it for a dependency, somebody has asked for it now, so it
              doesn't end with that pull any more (0.2.8370, GitHub #527).

        Args:
            target_conduit (Conduit): The target Conduit to link to.

        Returns:
            bool: True if the contract was established or already exists.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If attempting to link to a lesser conduit.
            RuntimeError: If attempting to link a conduit to itself.
            RuntimeError: If attempting to link to a conduit in a different frame.
            RuntimeError: If dynamic environment is not enabled.
            RuntimeError: If policy forbids initiating outbound links or target forbids inbound links.
            RuntimeError: If either side has policy block_all, which takes part in no contract.
        """
        if target_conduit._conduit_state is ConduitState.lesser:
            self._logger.error(
                "link: target is lesser conduit",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Cannot link to a lesser conduit. Use _link_lesser_conduit instead.")
        if target_conduit._id == self._id:
            self._logger.error(
                "link: self-link attempt",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Cannot link a conduit to itself.")
        if self._conduit._aetheric_frame_name != target_conduit._aetheric_frame_name:
            self._logger.error(
                "link: target conduit is in a different frame",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                "Cannot link conduits across different AethericFrames: "
                "{0} != {1}".format(
                    self._conduit._aetheric_frame_name,
                    target_conduit._aetheric_frame_name,
                )
            )
        if not self._dynamic:
            self._logger.error(
                "link: non-dynamic env",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Dynamic environment is not enabled. Cannot link conduits.")

        # Policy gating for outbound/inbound directions
        if self._policy == Policies.inbound_only:
            self._logger.error(
                "link: outbound link requested while policy=inbound_only",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("This conduit is inbound_only and cannot initiate outbound links.")

        target_ward = target_conduit._conduit_ward
        if target_ward is not None and target_ward._policy == Policies.outbound_only:
            self._logger.error(
                "link: target rejects inbound links (policy=outbound_only)",
                method_name="_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("Target conduit is outbound_only and rejects inbound link requests.")

        if target_conduit._conduit_state == ConduitState.normal:
            linked = self._find_contract(target_conduit)
            if linked is not None:
                linked._made_by_a_pull = False
                linked._made_by_cluster = None
                return True
            return self._create_new_contract(target_conduit)

        self._logger.error(
            "link: target not normal",
            method_name="_link",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )
        return False

    def _link_recorded(self, peer_conduit: Conduit) -> None:
        """
        Internal

        Link to a peer for a loan that a transfer moves or gives back, and record the link as `link()` does (#582).

        Args:
            peer_conduit: The other side. This conduit's saved record lists it.

        Raises:
            RuntimeError: As `_link` raises.
        """
        self._link(peer_conduit)
        self._conduit._emit_conduit_twin()
        contract = self._find_contract(peer_conduit)
        if contract is not None:
            self._emit_contract_record(contract)
        self._conduit._publish_conduit_record_to_nexus()
        peer_conduit._publish_conduit_record_to_nexus()

    def _create_new_contract(self, target_conduit: Conduit, *, for_cluster: bool = False) -> bool:
        """
        Internal

        Creates a new bidirectional contract (link) with the specified target conduit.

        This method handles simultaneous locking of both wards to prevent deadlocks.

        Args:
            target_conduit (Conduit): The conduit to link with.
            for_cluster (bool): A sharing cluster links its members, so a `block_all` one is linked too (#584).

        Returns:
            bool: True if the contract was created successfully.

        Contract:
            - Contract storage and symmetric index updates happen under the
              `SafeGuard` critical section.
            - Link relation reporting originates here because this method is
              the real source of truth for peer-contract creation.
            - Creation is atomic from the caller's view (BUG-004, 2026-07-17
              audit): every fallible step (both spellbook bucket creates and
              `Contract` construction) runs BEFORE the ward registries and
              indexes are published, so a failed link leaves no observable
              topology or sharing state on either side.
            - Rollback removes only buckets this call created; a pre-existing
              bucket (fault residue from an earlier failure) is left untouched.

        Raises:
            Exception: Re-raises whatever the failing bucket create or
                `Contract` construction raised. Rollback of the buckets this
                call created is best-effort: a rollback failure is logged and
                never masks the original error.
        """
        ward_a = self
        ward_b = target_conduit._conduit_ward
        with SafeGuard(ward_a._lock, ward_b._lock):
            target_id = target_conduit._id
            if self._find_contract(target_conduit):
                return True
            # A `block_all` conduit takes part in no contract (#422) unless it whitelists something, which it then lends
            # over the link (#569). Read under both ward locks, so that no `set_new_policy` comes between this and the
            # publication.
            # A sharing cluster links every member: a `block_all` one lends what it whitelists and borrows what the
            # others give, over such a link (#584).
            for ward in (() if for_cluster else (ward_a, ward_b)):
                if ward._policy == Policies.block_all and not ward._lends_something_whitelisted():
                    self._logger.error(
                        "link: a side has policy block_all",
                        method_name="_create_new_contract",
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise RuntimeError(
                        f"Cannot link: conduit '{ward._conduit._name or ward._conduit._id}' has policy block_all, "
                        f"which takes part in no contract."
                    )

            spellbook_a = self._conduit._spellbook
            spellbook_b = ward_b._conduit._spellbook
            # A healthy world only holds a peer bucket while a ward contract
            # exists, and no contract exists here (checked above under both
            # ward locks) - so pre-existence is fault residue. Track it so the
            # rollback below removes ONLY what this call created.
            created_a = target_id not in spellbook_a._contracted_spells
            created_b = self._id not in spellbook_b._contracted_spells
            try:
                # Each side needs a contracted-spell bucket keyed by its peer's
                # conduit id. These are the fallible steps, so they run before
                # any ward-registry publication (BUG-004).
                spellbook_a._create_link_contract(target_id)
                spellbook_b._create_link_contract(self._id)
                contract = Contract(self, ward_b)
            except Exception as e:
                self._logger.error(
                    f"spellbook link create failed: {e}",
                    method_name="_create_new_contract", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                # Best-effort rollback (documented): `_remove_link_contract` is
                # the exact inverse of a fresh, still-empty bucket create, and
                # both ward locks are held so nothing can populate the buckets
                # mid-rollback. Rollback failures are logged and intentionally
                # swallowed so the ORIGINAL failure stays the surfaced error.
                if created_b:
                    try:
                        spellbook_b._remove_link_contract(self._id)
                    except Exception as rollback_error:
                        self._logger.error(
                            f"link rollback failed for target-side bucket: {rollback_error}",
                            method_name="_create_new_contract", exc_info=True,
                            owner_id=self._id, owner_display=self._display_name,
                            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                        )
                if created_a:
                    try:
                        spellbook_a._remove_link_contract(target_id)
                    except Exception as rollback_error:
                        self._logger.error(
                            f"link rollback failed for own-side bucket: {rollback_error}",
                            method_name="_create_new_contract", exc_info=True,
                            owner_id=self._id, owner_display=self._display_name,
                            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                        )
                raise

            # Publication: plain dict writes under both held ward locks. These
            # cannot fail, so ward topology and spellbook sharing state always
            # agree after this method returns or raises.
            self._contracts[contract._id] = contract
            ward_b._contracts[contract._id] = contract
            self._initiated_index[target_id] = contract._id
            ward_b._received_index[self._id] = contract._id

            self._logger.info(
                f"create_contract: success id={contract._id} target={target_id}",
                method_name="_create_new_contract",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            return True


    def _find_contract_id(self, target_conduit: Conduit) -> Optional[str]:
        """
        Internal

        Finds a contract ID associated with the specified target conduit.

        Args:
            target_conduit (Conduit): The target conduit to find the contract for.

        Returns:
            Optional[str]: The ID of the found contract or None if not found.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            TypeError: If `target_conduit` is not an `Conduit` instance.
        """
        if not _is_conduit_surface(target_conduit):
            self._logger.error(
                f"find_contract_id: target not Conduit-compatible ({type(target_conduit).__name__})",
                method_name="_find_contract_id",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise TypeError(f"Expected Conduit-compatible object, got {type(target_conduit).__name__}")
        initiated_contract = self._initiated_index.get(target_conduit._conduit_ward._id, None)
        received_contract = self._received_index.get(target_conduit._conduit_ward._id, None)
        cid = initiated_contract if initiated_contract is not None else received_contract
        return cid

    def _find_contract(self, target_conduit: Conduit) -> Optional[Contract]:
        """
        Internal

        Finds the contract object linked to the given target conduit.

        Args:
            target_conduit (Conduit): The target conduit to find the contract for.

        Returns:
            Optional[Contract]: The contract object if it exists, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            TypeError: If `target_conduit` is not an `Conduit` instance.
        """
        if not _is_conduit_surface(target_conduit):
            self._logger.error(
                f"find_contract: target not Conduit-compatible ({type(target_conduit).__name__})",
                method_name="_find_contract",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise TypeError(f"Expected Conduit-compatible object, got {type(target_conduit).__name__}")
        peer_id = target_conduit._conduit_ward._id
        contract_id = (
            self._initiated_index.get(peer_id)
            or self._received_index.get(peer_id)
        )
        if contract_id is None:
            return None
        contract = self._contracts.get(contract_id)
        return contract

    def _find_contract_by_id(self, conduit_id: str) -> Optional[Contract]:
        """
        Internal

        Finds a contract by the peer's Conduit ID.

        Args:
            conduit_id (str): The ID of the peer conduit in the contract.

        Returns:
            Optional[Contract]: The found contract object or None if not found.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        check_id = (
            self._initiated_index.get(conduit_id)
            or self._received_index.get(conduit_id)
        )
        if check_id is None:
            return None
        contract = self._contracts.get(check_id)
        return contract

    def _sever_link(self, target_conduit: Conduit) -> bool:
        """
        Internal

        Sever the link (contract) between this Conduit and its target Conduit.

        Args:
            target_conduit (Conduit): The target Conduit to sever the link with.

        Returns:
            bool: True if the link was successfully severed.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If no contract is found to sever.
        """
        with SafeGuard(self._lock, target_conduit._conduit_ward._lock):
            if self._find_contract(target_conduit):
                return self._remove_contract(target_conduit)
            self._logger.error(
                "sever_link: no contract found",
                method_name="_sever_link",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError("No contract found to sever with the target conduit.")

    def _remove_contract(self, target_conduit: Conduit) -> bool:
        """
        Internal

        Removes the contract and cleans up internal indices and spellbook links
        through the two-phase sever protocol (BUG-005).

        Contract:
            - Phase 1 (reversible detach): both spellbooks' bucket surfaces are
              popped via `_detach_link_contract`; when the SECOND detach raises,
              the first side is restored exactly via `_reattach_link_contract`
              and the error re-raises, so a failed sever leaves ZERO asymmetric
              state - contract registries and bucket content included.
            - Phase 2 (commit): past the point of no return, registry and index
              removal uses residue-tolerant pops that cannot fail.
            - Phase 3 (destroy): the destructive teardown of both detached
              payloads (`_destroy_detached_link_contract`) runs LAST as loud
              best-effort per side; a destroy failure is logged and can no
              longer resurrect or split the topology truth.
            - Afterward, what each side that borrowed had built on the borrowed
              spells is checked again at its next build; its stored objects stay
              (GitHub #604). The consumers of another lender aren't marked
              (GitHub #405).

        Args:
            target_conduit (Conduit): The conduit whose contract should be removed.

        Returns:
            bool: True if the contract was removed successfully.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            Exception: Whatever the failing Phase 1 detach raised, after the
                already-detached side has been restored.
        """
        self._check_conduit_id_and_conduit(conduit=target_conduit)
        if (contract := self._find_contract(target_conduit)) is not None:
            with contract._lock:
                id_a = contract._ward_a._id
                id_b = contract._ward_b._id
                book_a = contract._ward_a._conduit._spellbook
                book_b = contract._ward_b._conduit._spellbook
                self_detail_map = contract._get_detail_map(self)
                target_detail_map = contract._get_detail_map(
                    target_conduit._conduit_ward
                )
                target_borrows_from_self = bool(self_detail_map)
                self_borrows_from_target = bool(target_detail_map)
                # What each side borrowed over exactly this link, read while the
                # Books still have it.
                keys_borrowed_by_self = self._conduit._spellbook._keys_borrowed_from(target_conduit._id)
                keys_borrowed_by_target = target_conduit._spellbook._keys_borrowed_from(self._id)

                # Phase 1 - reversible detach (BUG-005): pop side A's bucket
                # surface, then side B's; when B refuses, restore A exactly
                # and re-raise so the raised sever leaves both wards' state
                # fully intact (the old one-shot sever left A destroyed).
                detached_a = book_a._detach_link_contract(id_b)
                try:
                    detached_b = book_b._detach_link_contract(id_a)
                except Exception as e:
                    self._logger.error(
                        f"remove_contract spellbook detach failed: {e}",
                        method_name="_remove_contract", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    if detached_a is not None:
                        book_a._reattach_link_contract(id_b, detached_a)
                    raise

                # Phase 2 - commit (point of no return): residue-tolerant
                # pops, so fault residue on either registry or index map can
                # never fail the removal after both sides detached.
                self._contracts.pop(contract._id, None)
                target_conduit._conduit_ward._contracts.pop(contract._id, None)

                if target_conduit._id in self._initiated_index:
                    self._initiated_index.pop(target_conduit._id, None)
                    target_conduit._conduit_ward._received_index.pop(self._id, None)
                elif target_conduit._id in self._received_index:
                    self._received_index.pop(target_conduit._id, None)
                    target_conduit._conduit_ward._initiated_index.pop(self._id, None)

                if self_borrows_from_target:
                    self._conduit._transaction_identity.unregister_provider_conduit(
                        target_conduit._id,
                    )
                if target_borrows_from_self:
                    target_conduit._transaction_identity.unregister_provider_conduit(
                        self._id,
                    )

                # The Books stop tracking the indexes borrowed over this link (until 0.2.8384 they kept them).
                for index_id in contract._get_index_detail_map(target_conduit._conduit_ward):
                    self._conduit._spellbook._remove_contracted_index(index_id)
                for index_id in contract._get_index_detail_map(self):
                    target_conduit._spellbook._remove_contracted_index(index_id)
                try:
                    contract.cleanup()
                except Exception as e:
                    self._logger.error(
                        f"contract cleanup failed: {e}",
                        method_name="_remove_contract", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )

                # Phase 3 - destroy the detached payloads LAST, loud
                # best-effort PER SIDE (one side's destroy failure never
                # blocks the other side's, and never resurrects topology:
                # the removal already committed above).
                for peer_id, book, detached_payload in (
                    (id_b, book_a, detached_a),
                    (id_a, book_b, detached_b),
                ):
                    if detached_payload is None:
                        continue
                    try:
                        book._destroy_detached_link_contract(
                            peer_id, detached_payload,
                        )
                    except Exception as e:
                        self._logger.error(
                            f"remove_contract detached destroy failed for peer {peer_id}: {e}",
                            method_name="_remove_contract", exc_info=True,
                            owner_id=self._id, owner_display=self._display_name,
                            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                        )

                self._logger.info(
                    f"remove_contract: success target={target_conduit._id}",
                    method_name="_remove_contract",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
            # Sever re-resolution (outside the contract lock, mirroring
            # remove_spell_from_contract): the borrowing side's SpellContract
            # consumers are marked to be checked at their next build, and keep
            # what they have stored (#604). Only the consumers of what was borrowed
            # over this link: for those of another lender, nothing has changed.
            if self_borrows_from_target:
                self._invalidate_contract_consumers(keys_borrowed_by_self, let_go=False)
            if target_borrows_from_self:
                target_conduit._conduit_ward._invalidate_contract_consumers(keys_borrowed_by_target, let_go=False)
            # Record: whichever side initiated, its outbound topology just
            # shrank - re-emit BOTH ends' twins (each helper gates itself;
            # a dying conduit's re-emit is swept moments later by its own
            # book-subtree eviction), and evict the severed contract's
            # relationship twin. This single choke point covers sever_link
            # AND the bulk teardown sever.
            record_crystallizer = self._conduit._crystallizer
            if record_crystallizer.activated:
                record_crystallizer.emit_contract_removed(contract._id)
            self._conduit._emit_conduit_twin()
            target_conduit._emit_conduit_twin()
            return True
        return False

    def _link_lesser_conduit(self, lesser_conduit: Conduit) -> None:
        """
        Internal

        Links a lesser conduit (child) to this conduit (parent).

        This establishes the parent-child lineage relationship.

        Args:
            lesser_conduit (Conduit): The lesser conduit to link.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        root_conduit: Optional[Conduit]
        if self._conduit_type == ConduitState.normal:
            root_conduit = self._conduit
        else:
            root_conduit = self._root_conduit
        if root_conduit is None:
            raise RuntimeError("Root conduit is not set for this lineage.")
        if root_conduit._conduit_state != ConduitState.normal:
            raise RuntimeError("Root conduit must be a normal conduit.")
        with self._lock:
            self._lesser_conduits[lesser_conduit._id] = lesser_conduit
            try:
                child_ward: Optional[ConduitWard] = lesser_conduit._conduit_ward
            except Exception:
                child_ward = None
            if child_ward is not None:
                child_ward._parent_conduit = self._conduit
                child_ward._root_conduit = root_conduit
        # Hot path: lesser linking runs once per pooled scope cycle, so skip
        # message and keyword-payload construction entirely when no concrete
        # log sink is attached.
        logger = self._logger
        if logger.is_attached:
            logger.info(
                f"link_lesser: {lesser_conduit._id}",
                method_name="_link_lesser_conduit",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )

    def _get_lesser_conduit(self, conduit_id: str) -> Optional[Conduit]:
        """
        Internal

        Recursively searches for a lesser conduit with the given ID within this conduit's hierarchy.

        Purpose:
            Resolve a live lesser scope (named or anonymous, at any depth) from its conduit id. Used by
            `Conduit.get_lesser_conduit` and, root by root, by `Aether.get_conduit_by_id`.

        Contract:
            - Depth-first over attached children: returns the first child whose `_id` matches, else searches
              that child's own ward, else moves on. Returns None when no attached descendant matches.
            - Walks a SNAPSHOT of `_lesser_conduits` at every level (`dict.copy()`, atomic on the
              free-threaded build), never the live dict. Links write this dict under this ward's lock while a
              returning child pops itself from it under the CHILD's lock (`_detach_for_pool`), so no single
              lock gives a stable view; iterating the live dict could raise "dictionary changed size during
              iteration".
            - Skips a child whose `_conduit_ward` was deleted by hard teardown after the snapshot, and a child
              whose ward is None (a leaf); neither is searched further.
            - Read-only: takes no lock, grants no lease and changes no state. The returned conduit is borrowed.
            - A child attached or detached while the walk runs may or may not be seen; the walk never raises
              for it. A pooled idle shell is detached from its parent, so it never matches, and so is a lesser
              torn down for good, whose ward cleanup leaves its parent's registry (0.2.8319, GitHub #354).

        Threading:
            Safe to call from any thread without holding a ward lock.

        Args:
            conduit_id (str): The ID of the conduit to retrieve.

        Returns:
            Optional[Conduit]: The matched conduit if found, else None.

        Raises:
            None. A cleaned ward has an empty `_lesser_conduits` and returns None.
        """
        for conduit in self._lesser_conduits.copy().values():
            if conduit._id == conduit_id:
                return conduit
            try:
                ward: Optional[ConduitWard] = conduit._conduit_ward
            except AttributeError:
                # Hard teardown deleted this child's ward after the snapshot; its subtree went with it.
                continue
            if ward is not None:
                result = ward._get_lesser_conduit(conduit_id)
                if result is not None:
                    return result
        return None

    def _get_links(self) -> List[Conduit]:
        """
        Internal

        Returns a combined list of all peer conduits this conduit has contracts with (both initiated and provider).

        Returns:
            List[Conduit]: A list of all linked peer conduits.
        """
        with self._lock:
            initiated = [self._get_initiated_conduit(cid) for cid in self._initiated_index.keys()]
            received = [self._get_provider_conduit(cid) for cid in self._received_index.keys()]
            result = [c for c in initiated + received if c is not None]
        return result


    def _get_initiated_conduits(self) -> List[Conduit]:
        """
        Internal

        Retrieves all conduits that this conduit has initiated contracts toward (outbound links).

        Returns:
            List[Conduit]: A list of conduits that this conduit has initiated contracts with.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        result = [
            conduit for conduit_id in self._initiated_index.keys()
            if (conduit := self._get_initiated_conduit(conduit_id)) is not None
        ]
        return result


    def _get_provider_conduits(self) -> List[Conduit]:
        """
        Internal

        Retrieves all conduits that have initiated contracts to this conduit (inbound links).

        Returns:
            List[Conduit]: A list of conduits that have linked to this conduit as a provider.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        result = [
            conduit for conduit_id in self._received_index.keys()
            if (conduit := self._get_provider_conduit(conduit_id)) is not None
        ]
        return result

    def _get_borrowing_conduits(self) -> List[Conduit]:
        """
        Internal

        Return the conduits that borrow something from this one right now.

        Purpose:
            Lets a frame end a borrower before its lender (`AethericFrame._roots_borrowers_first`).

        Contract:
            - Goes by what is shared, and not by who made the link. A peer behind an empty link isn't in it.

        Returns:
            List[Conduit]: The borrowers, in the order of their links.

        Threading:
            - Holds the ward's lock. A peer that ends needs that lock to take its link away, so every peer in here
              still has its conduit.
        """
        with self._lock:
            return [
                contract._get_peer(self)._conduit
                for contract in self._contracts.values()
                if contract._get_detail_map(self)
            ]

    def _get_initiated_conduit(self, conduit_id: str) -> Optional[Conduit]:
        """
        Internal

        Retrieves the conduit that this conduit has initiated a contract *toward*.

        Args:
            conduit_id (str): The ID of the target conduit this conduit linked to.

        Returns:
            Optional[Conduit]: The target conduit if the link exists, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """

        if conduit_id in self._initiated_index:
            contract_id = self._initiated_index[conduit_id]
            contract = self._contracts.get(contract_id, None)
            if contract is not None:
                res = contract._ward_b._conduit if conduit_id == contract._ward_b._id else contract._ward_a._conduit
                return res
        return None

    def _get_provider_conduit(self, conduit_id: str) -> Optional[Conduit]:
        """
        Internal

        Retrieves the conduit that initiated a contract *to this* conduit.

        Args:
            conduit_id (str): The ID of the source conduit that linked to this one.

        Returns:
            Optional[Conduit]: The source conduit if the link exists, otherwise None.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        if conduit_id in self._received_index:
            contract_id = self._received_index[conduit_id]
            contract = self._contracts.get(contract_id, None)
            if contract is not None:
                res = contract._ward_b._conduit if conduit_id == contract._ward_b._id else contract._ward_a._conduit
                return res
        return None

    def _sever_all_linked_conduits(self) -> Set[str]:
        """
        Internal

        Severs all active peer links (contracts) to conduits. Excludes lesser conduits.

        Strategy:
          - Snapshot the contracts and their peer wards under the ward lock.
          - Call `_remove_contract` for each peer (Spellbook link maps are updated there), under the locks of both
            wards, as `_sever_link` does. Until 0.2.8356 the peer ward's lock was left out, although its maps change too
            (GitHub #415).
          - Skip a contract that has gone meanwhile: the peer can end at the same moment, and end the link first.
          - Best-effort: failures are logged and do not stop other peers.

        Returns:
            Set[str]: The ids of the contracts that it went through, severed or not. Empty when already cleaned.

        Threading:
            The caller must not hold this ward's lock: the two locks are taken in one order for everybody, and that can
            be the peer's first.
        """
        if self._cleaned:
            return set()

        # Snapshot peers under lock, then sever contracts one by one.
        with self._lock:
            if self._cleaned:
                return set()
            peer_wards = {contract_id: contract._get_peer(self) for contract_id, contract in self._contracts.items()}

        for contract_id, peer_ward in peer_wards.items():
            try:
                with SafeGuard(self._lock, peer_ward._lock):
                    if contract_id in self._contracts:
                        self._remove_contract(peer_ward._conduit)
            except Exception as e:
                self._logger.error(
                    f"sever_all_links: failed for peer {peer_ward._id}: {e}",
                    method_name="_sever_all_linked_conduits",
                    exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        return set(peer_wards)


    #endregion Link Management
    #region Spellbinding API
    def _check_spell_id_and_spell(
            self,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            aetheric_frame: str = "default"
    ) -> Tuple[str, Spell]:
        """
        Internal

        Validation and resolution helper: ensures both a spell ID and its corresponding spell object are available.

        Contract:
            - If `spell` is an Spell instance, this uses `spell.spell_id` directly.
            - If `spell` is a raw object, the ID is resolved via `inspect_spell`.

        Args:
            spell (Spell, optional): The spell object.
            spell_id (str, optional): The unique ID of the spell.
            aetheric_frame (str): The Aetheric Frame to search within.

        Returns:
            Tuple[str, Spell]: The resolved (spell_id, spell) pair.

        Raises:
            ValueError: If neither `spell` nor `spell_id` is provided.
            TypeError: If types are incorrect.
            RuntimeError: If the spell cannot be resolved or if the provided ID and resolved ID mismatch.
        """
        if spell is None and spell_id is None:
            self._logger.error(
                "check_spell_id_and_spell: neither spell nor spell_id provided",
                method_name="_check_spell_id_and_spell",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise ValueError("Either spell or spell_id must be provided.")

        if spell is None:
            if not isinstance(spell_id, str):
                self._logger.error(
                    f"check_spell_id_and_spell: spell_id wrong type {type(spell_id).__name__}",
                    method_name="_check_spell_id_and_spell",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise TypeError(f"Expected spell_id as str, got {type(spell_id).__name__}")
            spell = self._conduit.get_spell_by_spell_id(spell_id, aetheric_frame)
            if spell is None:
                self._logger.error(
                    f"check_spell_id_and_spell: resolve by id failed ({spell_id})",
                    method_name="_check_spell_id_and_spell",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError(f"Could not resolve spell for spell_id '{spell_id}'.")

        if spell_id is None:
            if not isinstance(spell, Spell):
                self._logger.error(
                    f"check_spell_id_and_spell: spell wrong type {type(spell).__name__}",
                    method_name="_check_spell_id_and_spell",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise TypeError(f"Expected Spell instance, got {type(spell).__name__}")
            resolved_spell_id = spell.spell_id
            spell_id = resolved_spell_id
            if spell_id is None:
                self._logger.error(
                    "check_spell_id_and_spell: spell has no spell_id",
                    method_name="_check_spell_id_and_spell",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError("Could not determine spell_id from spell.")

        if isinstance(spell, Spell):
            inspected_id: Optional[str] = spell.spell_id
            if inspected_id is None:
                self._logger.error(
                    "check_spell_id_and_spell: spell has no spell_id",
                    method_name="_check_spell_id_and_spell",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError("Could not determine spell_id from spell.")
        else:
            inspected_id = self._conduit.inspect_spell(spell, aetheric_frame)
        if spell_id != inspected_id:
            self._logger.error(
                f"check_spell_id_and_spell: mismatch provided={spell_id} inspected={inspected_id}",
                method_name="_check_spell_id_and_spell",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(f"Provided spell_id '{spell_id}' does not match inspected ID '{inspected_id}'.")
        return spell_id, spell


    def _check_conduit_id_and_conduit(self,
                                      conduit: Optional[Conduit] = None,
                                      conduit_id: Optional[str] = None,
                                      aetheric_frame: str = "default") -> Tuple[str, Conduit]:
        """
        Internal

        Validation and resolution helper: ensures both a conduit ID and its corresponding conduit object are available.

        Args:
            conduit (Conduit, optional): The target conduit object.
            conduit_id (str, optional): The unique ID of the target conduit.
            aetheric_frame (str): The Aetheric Frame to search within.

        Returns:
            Tuple[str, Conduit]: The resolved (conduit_id, conduit) pair.

        Raises:
            ValueError: If neither `conduit` nor `conduit_id` is provided.
            TypeError: If types are incorrect.
            RuntimeError: If the conduit cannot be resolved or if IDs mismatch.
        """
        if conduit is None and conduit_id is None:
            self._logger.error(
                "check_conduit_id_and_conduit: neither provided",
                method_name="_check_conduit_id_and_conduit",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise ValueError("Either conduit or conduit_id must be provided.")

        if conduit is None:
            if not isinstance(conduit_id, str):
                self._logger.error(
                    f"check_conduit_id_and_conduit: conduit_id wrong type {type(conduit_id).__name__}",
                    method_name="_check_conduit_id_and_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise TypeError(f"Expected conduit_id as str, got {type(conduit_id).__name__}")
            conduit = self._conduit_cloud.get_conduit_by_id(
                conduit_id,
            )
            if conduit is None:
                self._logger.error(
                    f"check_conduit_id_and_conduit: resolve by id failed ({conduit_id})",
                    method_name="_check_conduit_id_and_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError(f"Could not resolve conduit for conduit_id '{conduit_id}'.")

        if conduit_id is None:
            if not _is_conduit_surface(conduit):
                self._logger.error(
                    f"check_conduit_id_and_conduit: conduit wrong type {type(conduit).__name__}",
                    method_name="_check_conduit_id_and_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise TypeError(f"Expected Conduit-compatible object, got {type(conduit).__name__}")
            conduit_id = conduit._id
            if conduit_id is None:
                self._logger.error(
                    "check_conduit_id_and_conduit: conduit has no id",
                    method_name="_check_conduit_id_and_conduit",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError("Could not determine conduit_id from conduit.")

        inspected_id = conduit._id
        if conduit_id != inspected_id:
            self._logger.error(
                f"check_conduit_id_and_conduit: mismatch provided={conduit_id} inspected={inspected_id}",
                method_name="_check_conduit_id_and_conduit",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Provided conduit_id '{conduit_id}' does not match conduit internal ID '{inspected_id}'.")
        return conduit_id, conduit

    def _create_detail(
            self,
            spell: Spell,
            permissions: Permissions,
            contract_type: ContractTypes,
            *,
            reason: DetailReason = DetailReason.other,
            root_spell_id: Optional[str] = None,
    ) -> Detail:
        """
        Internal

        Factory for a Detail entry: one granted spell and the SpellIndex it is organized under.

        Args:
            spell (Spell): The spell being granted/received.
            permissions (Permissions): The permissions applied to this spell.
            contract_type (ContractTypes): Role of this Detail from the
                perspective of the ward that will own it.
            reason (DetailReason): Why this detail is being added.
            root_spell_id (str | None): Root spell_id responsible for this detail (tracked in sources).

        Returns:
            Detail: A new Detail instance.
        """
        if not isinstance(permissions, Permissions):
            self._logger.error(
                f"_create_detail: permissions wrong type {type(permissions).__name__}",
                method_name="_create_detail",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise TypeError(f"Expected Permissions enum, got {type(permissions).__name__}")

        if not isinstance(contract_type, ContractTypes):
            self._logger.error(
                f"_create_detail: contract_type wrong type {type(contract_type).__name__}",
                method_name="_create_detail",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise TypeError(
                f"Expected ContractTypes enum, got {type(contract_type).__name__}"
            )
        if not isinstance(reason, DetailReason):
            self._logger.error(
                f"_create_detail: reason wrong type {type(reason).__name__}",
                method_name="_create_detail",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise TypeError(f"Expected DetailReason enum, got {type(reason).__name__}")

        spell_index = spell.spell_index
        spell_id = spell.spell_id  # SHA at the moment of contract creation

        return Detail(
            spell_index=spell_index,
            spell_id=spell_id,
            permissions=permissions,
            contract_type=contract_type,
            reason=reason,
            sources={root_spell_id} if root_spell_id is not None else None,
        )

    def _snapshot_detail(self, detail: Detail) -> Dict[str, Any]:
        """
        Internal

        Capture enough Detail state to rebuild it during rollback.

        Args:
            detail (Detail): Detail instance being removed or mutated.

        Returns:
            Dict[str, Any]: Snapshot of the detail contract state.
        """
        sources = detail.sources
        return {
            "spell_index": detail.spell_index,
            "spell_id": detail.spell_id,
            "permissions": detail.permissions,
            "contract_type": detail.contract_type,
            "reason": detail.reason,
            "sources": set(sources) if sources is not None else None,
        }

    def _restore_detail_snapshot(
            self,
            contract: Contract,
            ward: "ConduitWard",
            snapshot: Dict[str, Any],
    ) -> None:
        """
        Internal

        Restore a previously removed Detail back into a contract.

        Args:
            contract (Contract): Contract receiving the restored detail.
            ward (ConduitWard): Ward whose detail map owns the detail.
            snapshot (Dict[str, Any]): Snapshot produced by `_snapshot_detail`.

        Returns:
            None.
        """
        restored_detail = Detail(
            spell_index=snapshot["spell_index"],
            spell_id=snapshot["spell_id"],
            permissions=snapshot["permissions"],
            contract_type=snapshot["contract_type"],
            reason=snapshot["reason"],
            sources=set(snapshot["sources"]) if snapshot["sources"] is not None else None,
        )
        contract._add(ward, restored_detail)

    def _check_part_eligibility(self, root_spell: Spell, part: Spell, owner_conduit: Conduit,
                                permissions: Permissions) -> None:
        """
        Internal

        Check a part that a borrow would bring, as `_check_spell_if_eligible` checks any spell, and name the class and
        the part when it is refused (GitHub #608).

        Contract:
            - Refuses exactly what `_check_spell_if_eligible` refuses; only the message differs.
            - A part bound with `block` says so, whatever permission the borrow asked for.

        Args:
            root_spell: The class that the borrow is for.
            part: The part, at any depth, as its owner has it active.
            owner_conduit: The part's owner.
            permissions: The permission that the part would be lent with.

        Raises:
            RuntimeError: Naming the class, the part and the reason, from the refusal of `_check_spell_if_eligible`.
        """
        try:
            self._check_spell_if_eligible(part, owner_conduit, permissions)
        except RuntimeError as refusal:
            if self._get_spell_permissions(part) == Permissions.block:
                reason = "is bound with permissions=\"block\", so it can't be lent."
            else:
                reason = f"can't be lent. {refusal}"
            raise RuntimeError(
                f"Cannot borrow '{root_spell.spell_name}': its part '{part.spell_name}' {reason} To take "
                f"'{root_spell.spell_name}' without it, borrow with link_dependencies=False and pass the part by name "
                f"when you meld."
            ) from refusal

    def _check_spell_if_eligible(
            self, spell: Spell, conduit: Conduit, permissions: Permissions, *, moving: bool = False,
    ) -> None:
        """
        Internal

        Checks if the provided spell is eligible for contracting based on policy and spell permissions.

        Args:
            spell (Spell): The spell to check.
            conduit (Conduit): The conduit proposing the contract.
            permissions (Permissions): The permissions requested for the contract.
            moving (bool): A transfer is carrying a loan over, so a block doesn't refuse it.

        Raises:
            RuntimeError: If the lender is `block_all` and the spell isn't whitelisted.
            RuntimeError: If the borrower asks for `block`, which nobody can ask for.
            RuntimeError: If the lender blocks the spell, or its SpellIndex (#569); not when `moving`, a transfer
                that carries a loan over, which holds it back instead.
            RuntimeError: If the policy isn't `whitelist_all` and the spell's own permission doesn't allow
                what is asked (`create` needs `create`; `read` needs `read` or `create`; a blocked spell
                allows neither). `whitelist_all` lends every spell that isn't blocked for what is asked.
            RuntimeError: If the spell is not owned by the proposing conduit.
        """
        spell_permissions = self._get_spell_permissions(spell)
        rule = spell._lending_rule_in_force()
        if conduit._conduit_ward._policy == Policies.block_all and rule is not LendingRule.whitelisted:
            self._logger.error(
                "check_spell_if_eligible: policy block_all",
                method_name="_check_spell_if_eligible",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                "Cannot contract spells when policy is set to block_all, unless the lender whitelists them."
            )
        if permissions == Permissions.block:
            self._logger.error(
                "check_spell_if_eligible: block asked",
                method_name="_check_spell_if_eligible",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                "Cannot contract spells with block permissions: `block` is nothing that a borrow can ask for. "
                "Ask for create or read."
            )
        # `whitelist_all` lends every spell for what the borrower asks, but not one that is blocked (#569).
        whitelisted = conduit._conduit_ward._policy == Policies.whitelist_all
        # A spell bound with `block` under another policy is refused below, for its own permission, as before.
        if rule is LendingRule.blocked and not moving and (whitelisted or spell_permissions != Permissions.block):
            raise RuntimeError(f"Cannot contract spell '{spell.spell_name}': its lender blocks it.")
        if not whitelisted and permissions == Permissions.create and spell_permissions != Permissions.create:
            self._logger.error(
                "check_spell_if_eligible: create requested but spell not create",
                method_name="_check_spell_if_eligible",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Spell '{spell.spell_name}' does not have create permissions, cannot contract with create permissions."
            )
        if (
                not whitelisted
                and permissions == Permissions.read
                and spell_permissions not in (Permissions.read, Permissions.create)
        ):
            self._logger.error(
                "check_spell_if_eligible: read requested but spell not read/create",
                method_name="_check_spell_if_eligible",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Spell '{spell.spell_name}' does not have read permissions, cannot contract with read permissions."
            )
        if spell._owner_conduit_id != conduit._id:
            self._logger.error(
                "check_spell_if_eligible: not owner",
                method_name="_check_spell_if_eligible",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Spell '{spell.spell_name}' is not owned by this conduit, cannot contract it."
            )

    def _permission_for_version(
            self,
            spell: Spell,
            asked: Permissions,
            *,
            lower_allowed: bool = False,
            ignore_block: bool = False,
    ) -> Optional[Permissions]:
        """
        Internal

        What a link that asks `asked` hands this owned version over with, or None when the version isn't lent (D90).

        A blocked version is never handed over (#569); under `block_all` only a whitelisted one is. `whitelist_all`
        hands over every other version for what is asked. Otherwise one whose own permission is below what is asked
        (`read` on a `create` link) isn't handed over, unless `lower_allowed`, as for borrow all, where it goes with its
        own lower permission.

        Args:
            spell: A version that this ward's conduit owns.
            asked: The permission that the link asks for, `read` or `create`.
            lower_allowed: Whether a version below `asked` goes with its own permission.
            ignore_block: A transfer is carrying a loan over: a block said by a call doesn't keep it out here, and the
                copy is held back instead (`_give_copy`).

        Returns:
            Optional[Permissions]: The permission the borrower gets, or None.

        Raises:
            RuntimeError: If the spell's permissions are undefined.

        Threading:
            Reads the policy, the spell's permission and its rules; takes the spell's lock only to read its index.
        """
        rule = spell._lending_rule_in_force()
        if rule is LendingRule.blocked and ignore_block and spell.permissions is not Permissions.block:
            rule = None
        if rule is LendingRule.blocked:
            return None
        if self._policy == Policies.whitelist_all:
            return asked
        if self._policy == Policies.block_all and rule is not LendingRule.whitelisted:
            return None
        own = self._get_spell_permissions(spell)
        if own == Permissions.block:
            return None
        if asked == Permissions.create and own != Permissions.create:
            return own if lower_allowed else None
        return asked

    @_reading_lenders
    def _add_spell_to_contract(
            self,
            *,
            spell: Optional[Spell] = None,
            spell_id: Optional[str] = None,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            root_spell_id: Optional[str] = None,
            link_dependencies: Optional[bool] = False,
            moving: bool = False,
    ) -> Optional[bool]:
        """
        Internal

        Adds a single spell to an existing contract with a peer conduit.

        It contracts one version, one member of the spell's SpellIndex. The borrower
        holds a copy of that version: active while the version is its index's
        active member, parked while it is not. A notch away parks it on every
        linked peer and a notch back makes it active again, and the copy's
        consumers revalidate at their next meld; a grant of a parked version
        starts parked and becomes active when the owner notches to it
        (corrected 2026-10-16: this said lookups resolve to each new version,
        which only an index link does). An index link (`_add_index_to_contract`)
        follows the SpellIndex to every newly selected version instead.
        When a new contract entry is added, cached consumer creations that
        declare a matching SpellContract are invalidated so future melds
        re-resolve dependencies.

        With `link_dependencies`, a dependency that can't be contracted ends the
        whole pull: it takes back every share and every link that it has added, and
        leaves alone what was there before, also an empty link (GitHub #414).

        Args:
            spell (Spell, optional): The spell object to contract.
            spell_id (str, optional): The unique version ID of the spell.
            conduit (Conduit, optional): The target peer conduit.
            conduit_id (str, optional): The id of the target peer conduit.
            permissions (str): The permission level granted for this spell.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.
            reason (DetailReason): Why the spell is shared; it stands in the contract entry.
            root_spell_id (str, optional): The root that the share belongs to. The spell itself, when left out.
            link_dependencies (Optional[bool]): True also contracts everything that the spell depends on, and refuses
                a dependency held with another permission. None does the same, and keeps such a one as it is (the
                public calls' default, GitHub #602). False contracts the spell alone.
            moving (bool): A transfer is carrying a loan over, so a block holds its copy back instead of refusing it.

        Returns:
            bool | None: True if the contract was updated, None on internal error.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If this conduit is `block_all`, or the lender blocks the spell.
            RuntimeError: If no contract exists with the target conduit (link required first).
            RuntimeError: If the lender is cleaning the spell up (GitHub #627).
            RuntimeError: If the spell is already contracted with the same permissions.
            RuntimeError: If the contracted spell binding key collides with existing bindings,
                including dependency collisions when link_dependencies is True.
            ValueError/TypeError/RuntimeError: From internal helper checks.
        """
        self._refuse_borrowing_when_closed()
        # Normalize permissions into the enum
        permissions_enum = EnumHelpers.convert_enum_and_check(permissions, Permissions)

        # Resolve spell + spell_id and conduit + conduit_id via your existing helpers
        spell_id, spell = self._check_spell_id_and_spell(spell, spell_id, aetheric_frame)
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        source_root_id = spell_id if root_spell_id is None else root_spell_id

        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            self._logger.error(
                f"add_spell_to_contract: no contract for {conduit_id}",
                method_name="_add_spell_to_contract",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"No contract found for conduit ID '{conduit_id}'. "
                f"Please link to this conduit prior to spell contract initiation."
            )

        if self._leaves(conduit._spellbook, spell):
            # A loan made now would outlive the cleanup that takes the others back (GitHub #627).
            raise RuntimeError(
                f"Spell '{spell_id}' is being cleaned up by its conduit '{conduit_id}', so it can't be lent. Borrow "
                f"another version, or its index, which lends the versions that stay."
            )

        # If this spell already belongs to an index-link on this contract, its
        # per-member detail is auto-generated and its permission is dictated by the
        # index-link. Defer to the index: a matching permission is a no-op; a request
        # to change the permission individually is refused.
        governing_index = self._find_governing_index_link(contract, spell_id)
        if governing_index is not None and not self._is_borrow_all_only(governing_index):
            if not moving and spell._lending_rule_in_force() is LendingRule.blocked:
                raise RuntimeError(f"Cannot contract spell '{spell.spell_name}': its lender blocks it.")
            if governing_index.permissions != permissions_enum:
                raise RuntimeError(
                    f"Spell '{spell_id}' is a member of index-link contract "
                    f"'{governing_index.index_id}' granted "
                    f"'{governing_index.permissions.name}'; its permission is governed "
                    f"by the index and cannot be changed to '{permissions_enum.name}' "
                    f"individually. Re-link the index at the desired permission instead."
                )
            # The index lends the version already. What asks for it now is recorded beside it, so that unlinking
            # the index keeps the loan (#606).
            with contract._lock:
                held = contract._get_detail_map(conduit._conduit_ward).get(spell_id)
                if held is not None:
                    held.add_source(source_root_id)
            return True

        # We still use the original spell_id for duplicate detection
        existing = contract._check_if_exists(conduit._conduit_ward, spell_id)
        existing_same_perms = contract._check_if_exists_and_permissions(conduit._conduit_ward, spell_id, permissions_enum)
        if existing and not existing_same_perms:
            self._logger.error(
                f"add_spell_to_contract: already exists {spell_id} with different permissions",
                method_name="_add_spell_to_contract",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Spell with ID '{spell_id}' is already contracted in this conduit with different permissions."
            )

        # Policy + ownership checks remain unchanged
        self._check_spell_if_eligible(spell, conduit, permissions_enum, moving=moving)

        spellbook = self._conduit._spellbook
        contract_key = spellbook._make_spell_key(
            spell.spellframe,
            spell.spell_name,
            spell.binding_name,
        )
        spellbook._assert_lookup_key_available(
            lookup_key=contract_key,
            spell_index=spell.spell_index,
            context="_add_spell_to_contract",
            check_local=False,
            check_contracted=True,
        )

        if link_dependencies is not False:
            self._preflight_contract_dependency_collisions(
                root_spell=spell,
                root_spell_id=source_root_id,
                requested_permissions=permissions_enum,
                aetheric_frame=aetheric_frame,
            )

        # From this ConduitWard's perspective, the peer's Detail represents
        # a spell that the peer has **received** from us.
        contract_type = ContractTypes.received

        # What a pull that fails has to take back: the links that weren't there, and the shares that it added.
        links_before = set(self._contracts)
        added_shares: set[tuple[str, str]] = set()
        detail = self._create_detail(
            spell,
            permissions_enum,
            contract_type,
            reason=reason,
            root_spell_id=source_root_id,
        )
        added_new_detail = self._share_for_root(
            contract, conduit._conduit_ward, detail, source_root_id, added_shares,
        )

        # Inform the peer spellbook about the contracted spell (SpellIndex-based) only when new
        if added_new_detail:
            try:
                peer_conduit = contract._get_peer(conduit._conduit_ward)._conduit
                # An active owner spell becomes a live borrowed copy; an inactive one
                # is parked on the borrower (off resolution) until the owner notches it.
                conduit._conduit_ward._give_copy(peer_conduit._spellbook, spell)
            except Exception as e:
                try:
                    with contract._lock:
                        contract._remove_source(
                            conduit._conduit_ward,
                            spell_id,
                            source_root_id,
                        )
                except Exception as rollback_error:
                    self._logger.error(
                        f"add_spell_to_contract: rollback failed after spellbook add error: {rollback_error}",
                        method_name="_add_spell_to_contract",
                        exc_info=True,
                        owner_id=self._id,
                        owner_display=self._display_name,
                        mask=True,
                        groups=self._log_groups,
                        system_groups=self._log_sysgroups,
                    )
                self._logger.error(
                    f"add_spell_to_contract: spellbook add failed: {e}",
                    method_name="_add_spell_to_contract",
                    exc_info=True,
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                    )
                raise
            self._conduit._transaction_identity.register_provider_conduit(
                conduit_id,
            )
            self._invalidate_contract_consumers((contract_key,))

        self._logger.info(
            f"add_spell_to_contract: success spell_id={spell_id} conduit_id={conduit_id} perms={permissions_enum.name}",
            method_name="_add_spell_to_contract",
            owner_id=self._id,
            owner_display=self._display_name,
            mask=True,
            groups=self._log_groups,
            system_groups=self._log_sysgroups,
        )

        if link_dependencies is not False:
            try:
                self._link_spell_dependencies(
                    root_spell=spell,
                    root_spell_id=source_root_id,
                    requested_permissions=permissions_enum,
                    added_shares=added_shares,
                    aetheric_frame=aetheric_frame,
                    keep_held=link_dependencies is None,
                )
            except Exception as e:
                try:
                    self._remove_root_from_contracts(
                        root_spell_id=source_root_id,
                        only_shares=added_shares,
                        links_before=links_before,
                    )
                except Exception as rollback_error:
                    self._logger.error(
                        f"add_spell_to_contract: rollback failed after dependency link error: {rollback_error}",
                        method_name="_add_spell_to_contract",
                        exc_info=True,
                        owner_id=self._id,
                        owner_display=self._display_name,
                        mask=True,
                        groups=self._log_groups,
                        system_groups=self._log_sysgroups,
                    )
                self._logger.error(
                    f"add_spell_to_contract: dependency linking failed for root {spell_id}: {e}",
                    method_name="_add_spell_to_contract",
                    exc_info=True,
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                )
                raise
        return True

    @_reading_lenders
    def _add_index_to_contract(
            self,
            *,
            index: SpellIndex,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
            reason: DetailReason = DetailReason.manual,
            moving: bool = False,
            lower_allowed: bool = False,
            sources: Optional[Set[str]] = None,
            link_dependencies: Optional[bool] = False,
    ) -> bool:
        """
        Internal

        Link a whole SpellIndex into the contract with `conduit` as an
        index-link: the borrower follows the index, not a captured version. Every
        version that the lender hands over for this permission is lent, and no
        other (D90, `_permission_for_version`). Mirrors
        `_add_spell_to_contract`, but is identified by `index.id`, records an
        `IndexDetail` whose head is `index.selected_spell_id`, and registers the
        concrete index on the borrower spellbook via `_add_contracted_index`.

        Args:
            index: The owned SpellIndex to share.
            conduit / conduit_id: The owner conduit of the SpellIndex (peer in the
                contract; the borrower is this ward's conduit).
            permissions: Permission to grant (default create).
            aetheric_frame: Frame to resolve entities in.
            reason: Why this index detail exists.
            moving: A transfer moves a link that exists; its active version isn't
                checked, and the borrower has nothing active while it may not go (D86).
            lower_allowed: Lend versions below `permissions` with their own, as borrow all
                had lent them on a link that a transfer moves.
            sources: The reasons of the link when a rollback puts it back; a hand link's
                own reason is the index's id.

        Returns:
            bool: True on success.

        Unless `link_dependencies` is False, the parts of the version that the index has active are borrowed first, so
        a part that can't be lent refuses the link (GitHub #602); None and True as for `_add_spell_to_contract`. The
        internal callers (moves, a saved world's replay) lend exactly what they name.

        Raises:
            RuntimeError: If no contract exists with the conduit, the index is not an
                active owned index of the conduit, or, outside a move, its active
                version fails eligibility.

        A version that the lender is cleaning up is left out; an index whose active version is one is refused,
        as an index that is gone (GitHub #627).
        """
        self.check_cleaned()
        self._refuse_borrowing_when_closed()
        permissions_enum = EnumHelpers.convert_enum_and_check(permissions, Permissions)
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)

        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            self._logger.error(
                f"add_index_to_contract: no contract for {conduit_id}",
                method_name="_add_index_to_contract",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"No contract found for conduit ID '{conduit_id}'. "
                f"Please link to this conduit prior to index contract initiation."
            )

        # The index's current active member must be an owned, eligible spell of the
        # owner conduit. Reuse the spell eligibility on the index's selected spell.
        active_spell = conduit._spellbook.spells.get(index)
        # An active version that is being cleaned up is its index's last one: the index goes with it (GitHub #627).
        if active_spell is None or self._leaves(conduit._spellbook, active_spell):
            self._logger.error(
                f"add_index_to_contract: index {index.id} not an active owned index of {conduit_id}",
                method_name="_add_index_to_contract",
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
            raise RuntimeError(
                f"Index '{index.id}' is not an active owned index of conduit '{conduit_id}'."
            )
        if not moving:
            self._check_spell_if_eligible(active_spell, conduit, permissions_enum)

        if link_dependencies is not False:
            # The parts first, so that one that can't be lent refuses before anything of the index is (#602).
            self._pull_index_parts(
                index, conduit, permissions_enum, lower_allowed, link_dependencies is None, aetheric_frame,
            )

        added_new = False
        with contract._lock:
            index_detail = IndexDetail(
                spell_index=index,
                selected_spell_id=index.selected_spell_id,
                permissions=permissions_enum,
                contract_type=ContractTypes.received,
                reason=reason,
                # A hand link's own reason, which keeps it when borrow all ends on the same index (#565).
                sources=set(sources) if sources else {index.id},
                # A move of a link that borrow all had made lends the lower versions again (#565), and the link
                # goes on handing them over (#609). A rollback gets them back by the marks in `sources`.
                lends_lower_versions=lower_allowed and sources is None,
            )
            added_new = contract._add_index(conduit._conduit_ward, index_detail)

        if added_new:
            try:
                peer_conduit = contract._get_peer(conduit._conduit_ward)._conduit
                peer_conduit._spellbook._add_contracted_index(index)
            except Exception as e:
                try:
                    with contract._lock:
                        contract._remove_index(conduit._conduit_ward, index.id)
                except Exception as rollback_error:
                    self._logger.error(
                        f"add_index_to_contract: rollback failed after spellbook add error: {rollback_error}",
                        method_name="_add_index_to_contract",
                        exc_info=True,
                        owner_id=self._id,
                        owner_display=self._display_name,
                        mask=True,
                        groups=self._log_groups,
                        system_groups=self._log_sysgroups,
                    )
                self._logger.error(
                    f"add_index_to_contract: spellbook add failed: {e}",
                    method_name="_add_index_to_contract",
                    exc_info=True,
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                )
                raise
        # Map every member of the SpellIndex as a per-member spell contract of the
        # index-link's permission (active head -> active borrowed copy, the rest
        # parked). Idempotent per member, so re-links only add newly-seen members. The
        # index is the source of truth for its membership; we do NOT track members on
        # the IndexDetail -- teardown re-reads them off the index.
        owner_ward = conduit._conduit_ward
        owner_book = conduit._spellbook
        for member_id in index.spells_in_index():
            member_spell = owner_book._get_owned_spell(member_id)
            if member_spell is None:
                continue
            granted = owner_ward._permission_for_version(
                member_spell, permissions_enum, lower_allowed=lower_allowed, ignore_block=moving,
            )
            if granted is not None:
                self._contract_member_spell(contract, owner_ward, member_spell, granted, reason)
        return True

    def _pull_index_parts(self, index: SpellIndex, conduit: Conduit, permissions: Permissions, lower_allowed: bool,
                          keep_held: bool, aetheric_frame: str) -> None:
        """
        Internal

        Borrow the parts of the version that an index has active, before the index link is made (GitHub #602).

        Contract:
            - The active version's alone: it is what the borrower builds. A notch brings the new version and not its
              parts, so what a version the lender has left needs refuses nothing.
            - Each part is tagged with that version's spell_id, as a hand pull tags it.
            - A failure takes back what this call added, and nothing else.

        Args:
            index: The owner's SpellIndex.
            conduit: The owner's conduit.
            permissions: The permission the index link asks for.
            lower_allowed: Whether the version may be granted a lower permission.
            keep_held: Whether a part that is contracted already keeps its permission.
            aetheric_frame: The Aetheric Frame to resolve entities in.

        Raises:
            RuntimeError: As `_link_spell_dependencies` raises: a part without an owner, not eligible, or that can't
                be lent.

        Threading:
            The caller holds the link window over both conduits.
        """
        member_id = index.selected_spell_id
        member_spell = None if member_id is None else conduit._spellbook._get_owned_spell(member_id)
        if member_spell is None:
            return
        granted = conduit._conduit_ward._permission_for_version(
            member_spell, permissions, lower_allowed=lower_allowed, ignore_block=False,
        )
        if granted is None:
            return
        links_before = set(self._contracts)
        added_shares: set[tuple[str, str]] = set()
        pulled = False
        try:
            self._link_spell_dependencies(
                root_spell=member_spell, root_spell_id=member_id, requested_permissions=granted,
                added_shares=added_shares, aetheric_frame=aetheric_frame, keep_held=keep_held,
            )
            pulled = True
        finally:
            if not pulled:
                self._remove_root_from_contracts(
                    root_spell_id=member_id, only_shares=added_shares, links_before=links_before,
                )

    def _remove_index_from_contract(
            self,
            *,
            index_id: str,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
            keep_other_reasons: bool = True,
    ) -> None:
        """
        Internal

        Remove an index-link from the contract with `conduit` and drop the borrower's
        concrete index tracking. Idempotent -- a no-op when no contract exists.

        A version that something else brought too (a borrow by hand, a dependency, a cluster's share) stays and
        ends its own way; only what the index alone brought goes (GitHub #606).

        Args:
            index_id: Stable id of the linked index to remove.
            conduit / conduit_id: The owner conduit (peer in the contract).
            aetheric_frame: Frame to resolve entities in.
            keep_other_reasons: False takes every version of the index, as a transfer does before it lends the
                index from the new owner.
        """
        self.check_cleaned()
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            return
        owner_ward = conduit._conduit_ward
        with contract._lock:
            detail_map = contract._get_index_detail_map(owner_ward)
            index_detail = detail_map.get(index_id)
            if keep_other_reasons and index_detail is not None:
                shared = {reason for reason in index_detail.sources if reason.startswith("cluster:")}
                if shared:
                    # A cluster lends over this link too (#599): only what was asked for by hand goes.
                    own = index_detail.sources - shared
                    if not own:
                        cluster_name = next(iter(shared)).rsplit(":", 2)[0].removeprefix("cluster:")
                        raise RuntimeError(
                            f"Cluster '{cluster_name}' shares this SpellIndex with this conduit, so it isn't unlinked "
                            "by hand. Leave the cluster, or stop the share on the conduit that owns it."
                        )
                    for reason in own:
                        index_detail.remove_source(reason)
                    return
            contract._remove_index(owner_ward, index_id)
        if index_detail is not None:
            # Tear down every per-member spell Detail for this index (and the borrower's
            # contracted copies) before disposing the IndexDetail itself, so unlinking an
            # index leaves no orphaned member contracts behind. The index is the source
            # of truth for its members; it is still alive on an explicit unlink, so read
            # them straight off it.
            for member_id in index_detail.spell_index.spells_in_index():
                if keep_other_reasons:
                    with contract._lock:
                        held = contract._get_detail_map(owner_ward).get(member_id)
                        if held is not None and held.sources:
                            continue
                self._uncontract_member_spell(contract, owner_ward, member_id)
            index_detail.cleanup()
        try:
            peer_conduit = contract._get_peer(owner_ward)._conduit
            peer_conduit._spellbook._remove_contracted_index(index_id)
        except Exception as e:
            self._logger.error(
                f"remove_index_from_contract: borrower untrack failed: {e}",
                method_name="_remove_index_from_contract",
                exc_info=True,
                owner_id=self._id,
                owner_display=self._display_name,
                mask=True,
                groups=self._log_groups,
                system_groups=self._log_sysgroups,
            )
        if not contract._cleaned and self._link_ends(contract, conduit):
            self._remove_contract(conduit)

    def _get_index_links(self, index_id: str) -> List[Conduit]:
        """
        Internal

        Return the distinct peer conduits that hold an index-link for `index_id`
        through any of this ward's contracts. The owner uses this to emit SpellIndex
        deltas to the receiving conduits when the index changes (notch/add/remove).

        Args:
            index_id: Stable id of the index whose linked peers are wanted.

        Returns:
            List[Conduit]: Distinct peer conduits linked to the index.
        """
        self.check_cleaned()
        receivers: List[Conduit] = []
        seen = set()
        for contract in self._contracts.values():
            if index_id in contract._index_details_a or index_id in contract._index_details_b:
                peer = contract._get_peer(self)._conduit
                if peer is not None and peer._id not in seen:
                    receivers.append(peer)
                    seen.add(peer._id)
        return receivers

    def _sever_after_cleanup(self, contract: Contract) -> bool:
        """
        Internal

        Sever a link that a cleanup has left with nothing on it and that nobody holds (GitHub #598).

        Contract:
            - Leaves a link whose Books still hold something from each other: a give-back is on its way, and it
              severs the link itself.

        Args:
            contract (Contract): A link that the cleanup took something off.

        Returns:
            bool: True when the link is gone, so there is no record of it to write.

        Threading:
            Runs outside any transaction window, as the cleanup's emissions do. Checks and severs under both wards'
            locks, which `sever_link` takes, so nothing is put on the link between the two.
        """
        with contract._lock:
            peer_ward = None if contract._cleaned else contract._get_peer(self)
        if peer_ward is None:
            return True
        with SafeGuard(self._lock, peer_ward._lock):
            with contract._lock:
                if contract._cleaned:
                    return True
                if not self._link_ends(contract, peer_ward._conduit):
                    return False
            borrowed = self._conduit._spellbook._keys_borrowed_from(peer_ward._conduit._id)
            if borrowed or peer_ward._conduit._spellbook._keys_borrowed_from(self._conduit._id):
                return False
            self._remove_contract(peer_ward._conduit)
        return True

    def _cut_empty_link(self, peer_conduit: Conduit) -> None:
        """
        Internal

        Remove the link to a peer when nothing is on it, whoever holds it: the undo of what made it (GitHub #598).

        Contract:
            - A failed transfer calls it for a link that it made, which wasn't there before it.
            - Does nothing without a link, or while something is on it.

        Args:
            peer_conduit (Conduit): The other side.

        Returns:
            None.
        """
        contract = self._find_contract(peer_conduit)
        if contract is None:
            return
        with contract._lock:
            empty = self._is_contract_empty(contract)
        if empty:
            self._remove_contract(peer_conduit)

    def _mark_new_link(self, peer_conduit: Conduit, made_by_a_pull: bool, made_by_cluster: Optional[str]) -> None:
        """
        Internal

        Give a link that was just made the marks of the one that it replaces, or a cluster's (GitHub #598).

        Contract:
            - A transfer links a borrower to the spell's new owner when they aren't linked. Without the marks, that
              link would count as one the program made with `link()`, and would never be severed by itself.

        Args:
            peer_conduit (Conduit): The other side of the new link.
            made_by_a_pull (bool): Whether only a pull had made the replaced link.
            made_by_cluster (Optional[str]): The cluster that made it, or for whose loan this one is made.

        Returns:
            None.
        """
        contract = self._find_contract(peer_conduit)
        if contract is None:
            return
        with contract._lock:
            contract._made_by_a_pull = made_by_a_pull
            contract._made_by_cluster = made_by_cluster
        self._emit_contract_record(contract)

    def _emit_contract_record(self, contract: Contract) -> None:
        """
        Internal

        Emit one contract's relationship snapshot into the record.

        Contract:
            - NO-OP while the crystallizer is not activated.
            - Full snapshot per emission (replace-on-emit keeps exactly
              one ContractCrystal per live contract).
            - NO-OP for a contract that has ended on another thread since the
              caller took it: its record went with it. Until 0.2.8369 a transfer
              that had gone through raised here (GitHub #545).

        Threading:
            Takes the snapshot under the contract's lock, and emits it without.

        Args:
            contract:
                The contract to snapshot.

        Returns:
            None.
        """
        crystallizer = self._conduit._crystallizer
        if not crystallizer.activated:
            return
        with contract._lock:
            if contract._cleaned:
                return
            crystal = crystallizer.create_contract_crystal(contract)
        crystallizer.emit(crystal)

    @_reading_lenders
    def _emit_index_notch(
            self,
            index: SpellIndex,
            old_spell_id: Optional[str],
            new_spell_id: str,
    ) -> None:
        """
        Internal

        Owner-side emission for a notch of a SpellIndex shared by index link. For every
        index-link contract covering `index`, move the subscription head to
        `new_spell_id` (`IndexDetail.update_selected`) and tell the receiving
        spellbook to park the old version and activate the new one -- index-link
        receivers follow the index's selected spell. Version-anchored borrowers are handled
        separately by the conduit's deactivate and activate fan-outs
        (`Conduit._deactivate_borrowed_spell`, `Conduit._activate_borrowed_spell`).

        Per-receiver calls are idempotent (the borrower spellbook no-ops when it is
        not holding the id), so a receiver that has not yet been given the new
        version is simply skipped until it is contracted (the eager-contract slice).
        A version that may not go over a link is not handed over (D90): the receiver
        has nothing active for the index until an allowed version is.

        Args:
            index: The notched SpellIndex.
            old_spell_id: The outgoing active member id (parked on receivers).
            new_spell_id: The new active member id (activated on receivers).

        Threading:
            Walks this ward's contract registry under the ward lock, the lock link
            (`_create_new_contract`) and sever (`_remove_contract`) write it under.
            The caller runs this after its transaction has ended (notch, index moves,
            bind_inactive) or with none (`Conduit.cleanup_spell`), so the mediator
            does not order it against a link or sever; the ward lock does. Inside it
            the walk takes peer Book and contract locks in the order sever already
            takes (ward -> contract -> Book); contract records, when any, are
            emitted after the lock is released. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        index_id = index.id
        owner_conduit_id = self._conduit._id
        record_affected_contracts = []
        # Under this ward's lock: link and sever write _contracts under it. A notch runs this emission inside its own
        # transaction window (design 2: its seal and freeze cover these peers); the lock still orders it against link
        # and sever on any path the mediator does not (cross_object_lock_gaps, 0.2.8231).
        with self._lock:
            for contract in self._contracts.values():
                index_detail = (
                    contract._index_details_a.get(index_id)
                    or contract._index_details_b.get(index_id)
                )
                if index_detail is None:
                    continue
                index_detail.update_selected(new_spell_id)
                record_affected_contracts.append(contract)
                peer = contract._get_peer(self)._conduit
                if peer is None or peer._spellbook is None:
                    continue
                receiver_book = peer._spellbook
                if old_spell_id is not None:
                    receiver_book._inactivate_contract_spell(owner_conduit_id, old_spell_id)
                # Eager follow: ensure the receiver holds the new active member, minting
                # the contracted copy if it has never seen this version.
                new_spell = self._conduit._spellbook.spells.get(index)
                if new_spell is None:
                    continue
                lent_by_all = BorrowAllWay.indexes.mark in index_detail.sources
                granted = self._permission_for_version(
                    new_spell, index_detail.permissions,
                    lower_allowed=lent_by_all or index_detail.lends_lower_versions,
                )
                if granted is None:
                    continue
                # A version that the link didn't record, kept out when it was added, is recorded as it goes (D90).
                with contract._lock:
                    recorded = contract._get_detail_map(self).get(new_spell.spell_id) is not None
                if not recorded:
                    self._contract_member_spell(
                        contract, self, new_spell, granted, DetailReason.manual,
                        root_spell_id=BorrowAllWay.indexes.mark if lent_by_all else None,
                    )
                receiver_book._ensure_contracted_active(new_spell, owner_conduit_id)
        self._bring_notched_parts(index)
        # Record: subscription heads moved on these contracts.
        for record_contract in record_affected_contracts:
            self._emit_contract_record(record_contract)

    def _bring_notched_parts(self, index: SpellIndex) -> None:
        """
        Internal

        Bring the parts of the version that a notch made active to whoever a cluster lends this conduit's cluster spells
        to with their parts (#599). A version knows what it builds with once it's notched to.

        Contract:
            - Only switches that bring parts, and none whose share of the index was stopped.
            - A part that can't be lent is logged; the notch stands, and the member's meld names the part.

        Args:
            index: The notched SpellIndex.

        Threading:
            Lists the borrowers under this ward's lock and lends outside it, as borrow all does.
        """
        new_spell = self._conduit._spellbook.spells.get(index)
        if new_spell is None or not new_spell.dependencies:
            return
        borrowers = []
        with self._lock:
            for contract in self._contracts.values():
                with contract._lock:
                    names = [
                        name for name, switch in contract._get_cluster_all_map(self).items()
                        if switch.bring_parts and index.id not in switch.stopped
                    ]
                if names:
                    borrowers.append((contract, contract._get_peer(self), names))
        for contract, borrower_ward, names in borrowers:
            for cluster_name in names:
                try:
                    borrower_ward._bring_parts(contract, self, new_spell, cluster_name)
                except (RuntimeError, ValueError, KeyError) as error:
                    self._logger.warning(
                        f"Cluster '{cluster_name}' couldn't bring the parts of {new_spell.spell_name!r} to "
                        f"'{borrower_ward._conduit._name}': {error}",
                        "_bring_notched_parts",
                    )

    def _emit_index_destroy(self, index_id: str, member_ids: Iterable[str]) -> None:
        """
        Internal

        Owner-side emission when a SpellIndex shared by index link is destroyed: for every
        index-link contract covering `index_id`, untrack the index on the receiving
        spellbook (`_remove_contracted_index`), tear down the per-member spell Details,
        and drop (and clean) the contract's IndexDetail, so no receiver keeps a
        subscription to a dead SpellIndex.

        Args:
            index_id: Stable id of the destroyed index.
            member_ids: The index's member version ids still contracted under it,
                captured by the caller BEFORE teardown (the live index is already
                cleaned when this runs); empty from `Conduit.cleanup_spell`, whose
                version left every contract before the disposal
                (`_emit_spell_disposed`; cleanup_releases_contracts_2026_10_19, 0.2.8261).

        Threading:
            Walks this ward's contract registry under the ward lock, the lock link
            (`_create_new_contract`) and sever (`_remove_contract`) write it under.
            `Conduit.add_to_spell_index` runs this inside its transaction (GitHub #623);
            `Conduit.cleanup_spell` runs it with none, so there the mediator does not
            order it against a link or sever, and the ward lock does. Inside it the walk takes peer
            Book and contract locks in the order sever already takes (ward -> contract
            -> Book); contract records, when any, are emitted after the lock is
            released. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        record_affected_contracts = []
        # Under this ward's lock: link and sever write _contracts under it, and not every caller of this emission holds
        # a transaction, so the mediator does not always order it against them (cross_object_lock_gaps, 0.2.8231).
        with self._lock:
            for contract in self._contracts.values():
                detail_map = contract._get_index_detail_map(self)
                index_detail = detail_map.get(index_id)
                if index_detail is None:
                    continue
                record_affected_contracts.append(contract)
                peer = contract._get_peer(self)._conduit
                if peer is not None and peer._spellbook is not None:
                    peer._spellbook._remove_contracted_index(index_id)
                with contract._lock:
                    contract._remove_index(self, index_id)
                # Tear down the per-member spell Details for the destroyed index. The live
                # index is already cleaned by this point (cleanup_spell destroyed it before
                # emitting), so `member_ids` is captured by the caller before teardown.
                for member_id in member_ids:
                    self._uncontract_member_spell(contract, self, member_id)
                index_detail.cleanup()
        # Record: the destroyed index's subscriptions left these contracts.
        for record_contract in record_affected_contracts:
            if not self._sever_after_cleanup(record_contract):
                self._emit_contract_record(record_contract)

    def _contract_member_spell(
            self,
            contract: Contract,
            owner_ward: "ConduitWard",
            member_spell: Spell,
            permission: Permissions,
            reason: DetailReason,
            root_spell_id: Optional[str] = None,
    ) -> bool:
        """
        Internal

        Issue ONE per-member spell contract for an index-link: create a spell Detail
        of `permission` on the owner side of `contract`, and populate the borrower's
        contracted copy -- active if the member is the index's selected spell, parked
        otherwise (`member_spell._active`). No-op if the member is already detailed, or its owner is cleaning it up
        (GitHub #627).

        The owner side is passed explicitly (`owner_ward`) because this runs from both
        the borrower-initiated link path and the owner-driven emission path.

        Args:
            contract: The contract carrying the index link.
            owner_ward: Ward of the conduit that owns the member spell.
            member_spell: The owned member spell to contract.
            permission: Permission to grant (the index-link's permission).
            reason: Why this detail exists.
            root_spell_id: A mark the loan carries, such as borrow all's; None for none.

        Returns:
            None. Idempotent: `contract._add` merges when the member Detail already
            exists, so re-links and re-adds are safe.
        Threading:
            Writes the owner's Detail under the contract lock (the lock its readers
            and `_uncontract_member_spell` hold) and calls the borrower's Book after
            releasing it. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        if self._leaves(owner_ward._conduit._spellbook, member_spell):
            return
        detail = self._create_detail(
            member_spell, permission, ContractTypes.received, reason=reason, root_spell_id=root_spell_id,
        )
        # Under the contract lock, as _uncontract_member_spell removes under it: a borrower's contract
        # inspection walks this detail map under that lock (cross_object_lock_gaps, 0.2.8231).
        with contract._lock:
            added = contract._add(owner_ward, detail)
        if not added:
            return
        borrower = contract._get_peer(owner_ward)._conduit
        if borrower is None or borrower._spellbook is None:
            return
        owner_ward._give_copy(borrower._spellbook, member_spell)

    def _uncontract_member_spell(
            self,
            contract: Contract,
            owner_ward: "ConduitWard",
            member_id: str,
    ) -> None:
        """
        Internal

        Remove ONE per-member spell contract for an index-link: drop (and clean) the
        spell Detail on the owner side and untrack the borrower's contracted copy.
        Also the per-contract removal of a disposed version, a version grant included
        (`_emit_spell_disposed`; cleanup_releases_contracts_2026_10_19, 0.2.8261).
        A version that was never lent (kept out by D90) has no Detail and no borrowed
        copy, and nothing is asked of the borrower. With a Detail and no copy, the
        borrower's removal still raises (`Spellbook._remove_contracted_spell`).

        Args:
            contract: The contract carrying the index link.
            owner_ward: Ward of the conduit that owns the member spell.
            member_id: Version id of the member to uncontract.
        """
        self.check_cleaned()
        with contract._lock:
            detail = contract._get_detail_map(owner_ward).get(member_id)
            contract._remove(owner_ward, member_id)
        if detail is None:
            return
        detail.cleanup()
        borrower = contract._get_peer(owner_ward)._conduit
        if borrower is not None and borrower._spellbook is not None:
            borrower._spellbook._remove_contracted_spell(member_id, owner_ward._conduit._id)

    @_reading_lenders
    def _emit_index_member_added(self, index: SpellIndex, member_id: str) -> None:
        """
        Internal

        Owner-side emission when a member is added to a SpellIndex shared by index link: for
        every index-link contract covering the index, issue a per-member spell
        contract for the new member, of the index-link's permission, when the
        member may go over that link (D90, `_permission_for_version`). Idempotent.

        Args:
            index: The SpellIndex that gained a member.
            member_id: Version id of the newly added member.

        Threading:
            Walks this ward's contract registry under the ward lock, the lock link
            (`_create_new_contract`) and sever (`_remove_contract`) write it under.
            Both callers, `Spellbook.bind_inactive` and `Conduit.add_to_spell_index`,
            run this inside their transaction, so the mediator orders it against a link
            change, which waits for it (GitHub #623). Inside it the walk takes peer
            Book and contract locks in the order sever already takes (ward -> contract
            -> Book); contract records, when any, are emitted after the lock is
            released. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        member_spell = self._conduit._spellbook._get_owned_spell(member_id)
        if member_spell is None:
            return
        borrowers_of_all = self._lend_to_index_borrowers(index.id, member_spell)
        # A loan that doesn't go by the index follows the rule of the index the version has now (#569).
        refused = self._apply_lending([member_spell])
        # A borrower of all takes it its own way, outside this ward's lock: it takes its own ward's.
        refused += self._lend_to_borrowers_of_all([member_spell]) if borrowers_of_all else []
        if refused:
            raise RuntimeError(
                "The version is bound, but these borrowers of all weren't given it: " + "; ".join(refused)
            )

    def _lend_to_index_borrowers(self, index_id: str, member_spell: Spell) -> bool:
        """
        Internal

        Give every borrower of a SpellIndex that doesn't borrow all the version, when it may go over its link.

        Args:
            index_id: The index the version is in.
            member_spell: The owned version.

        Returns:
            bool: True when some borrower borrows all from this conduit.

        Threading:
            Walks this ward's contracts under its lock; lends nothing to borrowers of all, which the caller does
            outside it (`_lend_to_borrowers_of_all`).
        """
        borrowers_of_all = False
        # Under this ward's lock: link and sever write _contracts under it, and this runs outside any transaction
        # window, so the mediator does not order it against them (cross_object_lock_gaps, 0.2.8231).
        with self._lock:
            for contract in self._contracts.values():
                borrowers_of_all = borrowers_of_all or bool(
                    contract._get_borrow_all_map(self) or contract._get_cluster_all_map(self)
                )
                index_detail = contract._get_index_detail_map(self).get(index_id)
                if index_detail is None or any(map(BorrowAllWay.is_mark, index_detail.sources)):
                    continue
                granted = self._permission_for_version(
                    member_spell, index_detail.permissions, lower_allowed=index_detail.lends_lower_versions,
                )
                if granted is not None:
                    self._contract_member_spell(contract, self, member_spell, granted, DetailReason.manual)
        return borrowers_of_all

    def _emit_index_member_removed(self, index_id: str, member_id: str) -> None:
        """
        Internal

        Owner-side emission when a member leaves a SpellIndex shared by index link: for every
        index-link contract covering the index, remove that member's per-member spell
        contract. Idempotent.

        Args:
            index_id: Stable id of the SpellIndex that lost a member.
            member_id: Version id of the removed member.

        Threading:
            Walks this ward's contract registry under the ward lock, the lock link
            (`_create_new_contract`) and sever (`_remove_contract`) write it under.
            `Conduit.add_to_spell_index` runs this inside its transaction (GitHub #623);
            `Conduit.remove_from_spell_index` runs it after its own, so there the
            mediator does not order it against a link or sever, and the ward lock does.
            Inside it the walk takes peer
            Book and contract locks in the order sever already takes (ward -> contract
            -> Book); contract records, when any, are emitted after the lock is
            released. (cross_object_lock_gaps, 0.2.8231)
        """
        self.check_cleaned()
        # Under this ward's lock: link and sever write _contracts under it, and not every caller of this emission holds
        # a transaction, so the mediator does not always order it against them (cross_object_lock_gaps, 0.2.8231).
        with self._lock:
            for contract in self._contracts.values():
                index_detail = contract._get_index_detail_map(self).get(index_id)
                if index_detail is None:
                    continue
                # The index dropped this member; eagerly remove its per-member contract
                # (and the borrower's copy). Idempotent -- a no-op if it was never mapped.
                self._uncontract_member_spell(contract, self, member_id)

        # The version has its own index now, or joins another one: a borrower of all takes it there (#565).
        moved = self._conduit._spellbook._get_owned_spell(member_id)
        if moved is None:
            return
        refused = self._apply_lending([moved]) + self._lend_to_borrowers_of_all([moved])
        if refused:
            raise RuntimeError(
                "The version has moved, but these borrowers of all weren't given it: " + "; ".join(refused)
            )

    def _emit_spell_disposed(self, spell_id: str) -> None:
        """
        Internal

        Owner-side emission when this conduit's Book disposes a version (`cleanup_spell`): every
        contract whose owner side holds a Detail for the version - an index link's member Detail
        or a version grant - drops it, with the borrower's entry, active or parked, and its
        borrowed id, through the per-contract removal the index emissions use
        (`_uncontract_member_spell`). The Book calls it after deciding the disposal and before it
        disposes anything, so no borrower is left holding the version, nor a cleaned Spell.
        (cleanup_releases_contracts_2026_10_19, 0.2.8261)

        Contract:
            - A contract that holds no Detail for the version is untouched. One that this leaves with nothing on
              it, and that nobody holds, is severed (GitHub #598).
            - An active borrower entry going marks the borrower's SpellContract consumers of its
              key for revalidation (`Spellbook._remove_contracted_spell`, rule 2).
            - Each contract it changed is re-emitted into the record after the ward lock is
              released, as `_emit_index_destroy` does; a no-op while the crystallizer is inactive.
            - The index links of an index that dies with the version are dropped after the
              disposal, by `_emit_index_destroy`, not here.

        Args:
            spell_id: The spell_id of the version being disposed.

        Returns:
            None.

        Raises:
            RuntimeError: If this ward is cleaned; from the borrower's Book, if it holds no entry
                for the version under a lender-side Detail (the cleanup then disposes nothing).

        Threading:
            Walks this ward's contract registry under the ward lock, the lock link
            (`_create_new_contract`) and sever (`_remove_contract`) write it under, reads each
            contract's Detail map under the contract lock and reaches the borrower's Book inside
            `_uncontract_member_spell`: ward -> contract -> Book, the order sever and the index
            emissions take. The caller holds no Book lock (`Spellbook._dispose_spell` runs it
            between its two locked sections) and runs outside any transaction.
        """
        self.check_cleaned()
        record_affected_contracts = []
        # Under this ward's lock: link and sever write _contracts under it, and this emission runs outside any
        # transaction window, so the mediator does not order it against them (cross_object_lock_gaps, 0.2.8231).
        with self._lock:
            for contract in self._contracts.values():
                with contract._lock:
                    held = contract._get_detail_map(self).get(spell_id) is not None
                if not held:
                    continue
                record_affected_contracts.append(contract)
                # The version leaves this contract: its Detail, and the borrower's entry and borrowed id.
                self._uncontract_member_spell(contract, self, spell_id)
        # Record: the disposed version left these contracts.
        for record_contract in record_affected_contracts:
            if not self._sever_after_cleanup(record_contract):
                self._emit_contract_record(record_contract)

    #region Block and whitelist

    def _refuse_borrowing_when_closed(self) -> None:
        """
        Internal

        Refuse a borrow by a `block_all` conduit, which may be linked for what it whitelists but borrows nothing.

        Raises:
            RuntimeError: When this conduit is `block_all`.
        """
        if self._policy == Policies.block_all:
            raise RuntimeError(
                "This conduit is block_all: it may lend what it whitelists, and it borrows nothing."
            )

    def _lends_something_whitelisted(self) -> bool:
        """
        Internal

        Whether this conduit whitelists any version that it owns, which is what a `block_all` conduit links for.

        Returns:
            bool: True when an owned version is whitelisted, by its own rule or its index's.

        Threading:
            Reads the Book's owned versions under its lock.
        """
        book = self._conduit._spellbook
        with book._lock:
            owned = list(book._spells.values()) + list(book._inactive_spells.values())
        return any(spell._lending_rule_in_force() is LendingRule.whitelisted for spell in owned)

    def _may_lend(self, spell: Spell) -> bool:
        """
        Internal

        Whether a loan of this version may be in use now: not blocked, and under `block_all` whitelisted.

        Args:
            spell: A version this conduit owns.

        Returns:
            bool: True when a borrower's copy may be in use.
        """
        rule = spell._lending_rule_in_force()
        if rule is LendingRule.blocked:
            return False
        return rule is LendingRule.whitelisted or self._policy != Policies.block_all

    @staticmethod
    def _leaves(owner_book: Spellbook, spell: Spell) -> bool:
        """
        Internal

        Tell whether a version is gone, or a `cleanup_spell` is taking it away, so that no new loan of it is made
        (GitHub #627).

        Args:
            owner_book: The Book that owns the version.
            spell: The version.

        Returns:
            bool: True for a cleaned spell, and for one whose owner is cleaning it up (`_disposing_spell_ids`).

        Threading:
            A method under `_reading_lenders` can trust a False answer for as long as it runs: a cleanup that marks the
            version later waits for it before it takes a loan back or takes the version apart.
        """
        return spell._cleaned or spell.spell_id in owner_book._disposing_spell_ids

    def _give_copy(self, book: Spellbook, spell: Spell) -> None:
        """
        Internal

        Place a borrower's copy of a version this conduit lends: active or parked, as the version is here, or held back
        when it may not be lent now (#569). Every path that lends goes through here, after it has recorded the loan.

        Args:
            book: The borrower's Book.
            spell: The owned version.

        Returns:
            None.

        Raises:
            RuntimeError: From the Book, when it can't take the copy.

        Threading:
            Under this ward's lending lock, so that a block that is being made takes this copy too.
        """
        lender_id = self._conduit._id
        with self._lending_lock:
            if not self._may_lend(spell):
                book._add_held_back_contracted_spell(spell, lender_id)
            elif spell._active:
                book._add_contracted_spell(spell, lender_id)
            else:
                book._add_inactive_contracted_spell(spell, lender_id)

    def _set_lending_rule(
            self, spell_ids: Collection[str], rule: LendingRule, *, apply: bool, whole_index: bool,
    ) -> Tuple[bool, List[Spell]]:
        """
        Internal

        Block or whitelist what this conduit owns, or take such a rule off, and bring every loan of it in line.

        Contract:
            - Every spell_id names a version this conduit owns, and the whole call is checked before anything
              changes: one spell or index is never both blocked and whitelisted, and a version bound with `block`
              can't be unblocked or whitelisted.
            - With `whole_index` the rule goes on each named version's SpellIndex, and every version of it follows.
            - A loan that may no longer be in use has its copy held back; one that may again is given back.

        Args:
            spell_ids: The versions.
            rule: The rule said or taken off.
            apply: True to say it, False to take it off.
            whole_index: Whether it goes on the versions' indexes.

        Returns:
            Tuple[bool, List[Spell]]: Whether anything changed (always True when saying a rule), and every version
            the rule reaches.

        Raises:
            RuntimeError: When a version isn't owned here or the change isn't allowed; when a borrower couldn't be
                given a copy back, after the change stands.

        Threading:
            The caller holds a `CHANGE_LENDING` transaction. Takes this ward's lock and its lending lock.
        """
        self.check_cleaned()
        book = self._conduit._spellbook
        named: List[Spell] = []
        for spell_id in spell_ids:
            spell = book._get_owned_spell(spell_id)
            if spell is None:
                raise RuntimeError(
                    f"Spell '{spell_id}' is not owned by this conduit: only the owner blocks or whitelists a spell."
                )
            named.append(spell)
        with self._lock:
            with self._lending_lock:
                targets = [spell.spell_index for spell in named] if whole_index else named
                self._check_lending_change(named, targets, rule, apply=apply, whole_index=whole_index)
                changed = apply
                for target in targets:
                    if apply:
                        target._lending_rule = rule
                    elif target._lending_rule is rule:
                        target._lending_rule = None
                        changed = True
                if whole_index:
                    reached = [
                        member for index in {index.id: index for index in targets}.values()
                        for member in map(book._get_owned_spell, index.spells_in_index()) if member is not None
                    ]
                else:
                    reached = list({spell.spell_id: spell for spell in named}.values())
                refused = self._apply_lending(reached)
        self._record_lending_rules(named, whole_index=whole_index)
        if refused:
            raise RuntimeError("The change stands, but these borrowers weren't given their copy back: "
                               + "; ".join(refused))
        return changed, reached

    def _check_lending_change(
            self, named: List[Spell], targets: List[Union[Spell, SpellIndex]], rule: LendingRule, *,
            apply: bool, whole_index: bool,
    ) -> None:
        """
        Internal

        Refuse a change that would make one spell or index both blocked and whitelisted, or would open a version bound
        with `block`, before anything changes.

        Args:
            named: The named versions.
            targets: What the rule goes on: the versions, or their indexes.
            rule: The rule said or taken off.
            apply: True to say it, False to take it off.
            whole_index: Whether it goes on indexes, which the messages name.

        Raises:
            RuntimeError: For a change that isn't allowed.
        """
        suffix = "spell_index" if whole_index else "spells"
        if not whole_index:
            for spell in named:
                if spell.permissions is Permissions.block and (not apply or rule is LendingRule.whitelisted):
                    raise RuntimeError(
                        f"Spell '{spell.spell_name}' (spell_id {spell.spell_id}) is bound with `block`: it stays "
                        "blocked, and only a block said by a call comes off."
                    )
        if not apply:
            return
        other, take_off = (
            (LendingRule.whitelisted, f"unwhitelist_{suffix}") if rule is LendingRule.blocked
            else (LendingRule.blocked, f"unblock_{suffix}")
        )
        for target, spell in zip(targets, named):
            if target._lending_rule is other:
                raise RuntimeError(
                    f"Spell '{spell.spell_name}' (spell_id {spell.spell_id}) is {other.value}"
                    f"{' as a whole index' if whole_index else ''}; take that off with {take_off} first."
                )

    def _apply_lending(self, spells: Collection[Spell]) -> List[str]:
        """
        Internal

        Bring every borrower's copy of these versions in line with the rules now: held back when it may not be in use,
        given back when it may again. The loans stay as they are.

        Args:
            spells: Versions this conduit owns.

        Returns:
            List[str]: Each borrower that couldn't be given a copy back, with the reason.

        Threading:
            Takes this ward's lock, under which link and sever write its contracts, then the lending lock; reaches each
            borrower's Book under them (ward, contract, Book: the order of the index emissions).
        """
        refused: List[str] = []
        lender_id = self._conduit._id
        with self._lock:
            with self._lending_lock:
                for contract in self._contracts.values():
                    borrower = contract._get_peer(self)._conduit
                    if borrower is None or borrower._spellbook is None:
                        continue
                    with contract._lock:
                        lent = contract._get_detail_map(self)
                        held = [spell for spell in spells if spell.spell_id in lent]
                    for spell in held:
                        if not self._may_lend(spell):
                            borrower._spellbook._remove_contracted_spell(spell.spell_id, lender_id, hold_back=True)
                            continue
                        try:
                            borrower._spellbook._give_back_contracted_spell(spell.spell_id, lender_id)
                        except (RuntimeError, ValueError, KeyError) as error:
                            refused.append(
                                f"'{spell.spell_name}' (spell_id {spell.spell_id}) to conduit "
                                f"'{borrower._name}' ({borrower._id}): {error}"
                            )
        return refused

    @_reading_lenders
    def _lend_what_is_owed(self, spells: Collection[Spell]) -> None:
        """
        Internal

        Once a rule opens versions, lend them to every borrower that is owed them without a loan on record: a
        borrower of their index, and a borrower of all.

        Args:
            spells: Versions this conduit owns.

        Returns:
            None.

        Raises:
            RuntimeError: When a borrower of all couldn't be given one; the rest is lent.

        Threading:
            Outside this ward's lock for borrowers of all, as a late bind lends.

        A version that this conduit is cleaning up is left out (GitHub #627).
        """
        borrowers_of_all = False
        book = self._conduit._spellbook
        spells = [spell for spell in spells if not self._leaves(book, spell)]
        for spell in spells:
            borrowers_of_all = self._lend_to_index_borrowers(spell.spell_index.id, spell) or borrowers_of_all
        refused = self._lend_to_borrowers_of_all(spells) if borrowers_of_all else []
        if refused:
            raise RuntimeError("The change stands, but these borrowers of all weren't given it: " + "; ".join(refused))

    def _record_lending_rules(self, spells: Collection[Spell], *, whole_index: bool) -> None:
        """
        Internal

        Write the changed rules into the record, when the crystallizer is recording.

        Args:
            spells: The versions that were named.
            whole_index: Whether their indexes changed rather than themselves.

        Returns:
            None.
        """
        self._conduit._spellbook._record_lending_rules(spells, whole_index=whole_index)

    #endregion Block and whitelist

    #region Borrow all

    @staticmethod
    def _is_borrow_all_only(index_detail: IndexDetail) -> bool:
        """
        Internal

        Tell whether only borrow all asks for this index link (#565), so that a hand ask for a member is its own.

        Args:
            index_detail: The index link.

        Returns:
            bool: True when it has reasons and each of them is a borrow all mark.
        """
        return bool(index_detail.sources) and all(BorrowAllWay.is_mark(reason) for reason in index_detail.sources)

    @_reading_lenders
    def _borrow_all(
            self,
            way: BorrowAllWay,
            *,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            permissions: str = "create",
            aetheric_frame: str = "default",
    ) -> bool:
        """
        Internal

        Borrow all from a linked conduit, by SpellIndex or by spell id (#565).

        The link records the way and its permission first, then everything that the lender owns is lent: with
        `indexes` every SpellIndex and each version of it, with `spell_ids` every version by its own id. What the
        lender gets later is lent by `_lend_to_borrowers_of_all`. Each loan carries the way's mark beside any reason
        of its own. A blocked version stays out (#569), and one whose
        permission is below what is asked comes with its own (D90, `_permission_for_version`).

        Args:
            way: `BorrowAllWay.indexes` or `BorrowAllWay.spell_ids`.
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            permissions: `create` or `read`, what each loan asks for.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True, also when the way was on already with the same permission.

        Raises:
            RuntimeError: Without a link to the lender; for `block`; when the way is on with another permission; or
                when one loan fails, and then the way is off again and nothing that it brought stays.

        Threading:
            The way is recorded under this ward's lock and the contract lock before the lender's versions are
            listed, and a bind publishes its version before it announces it, so a bind beside this arrives exactly
            once: a loan asked twice stays one. Runs inside the caller's link transaction.
        """
        self.check_cleaned()
        self._refuse_borrowing_when_closed()
        permission = EnumHelpers.convert_enum_and_check(permissions, Permissions)
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            raise RuntimeError(
                f"No contract found for conduit ID '{conduit_id}'. Please link to this conduit before borrowing all "
                "from it."
            )
        if permission == Permissions.block:
            raise RuntimeError(
                "Cannot borrow all with block permissions: `block` is nothing that a borrow can ask for. Ask for "
                "create or read."
            )
        lender_ward = conduit._conduit_ward
        with self._lock:
            with contract._lock:
                switched = contract._get_borrow_all_map(lender_ward)
                held = switched.get(way)
                if held is not None:
                    if held != permission:
                        raise RuntimeError(
                            f"Borrow all by {way.value} from conduit '{conduit_id}' is on with '{held.name}'; call "
                            f"stop_borrowing_all before asking for '{permission.name}'."
                        )
                    return True
                switched[way] = permission
        versions = lender_ward._owned_versions()
        if way is BorrowAllWay.indexes:
            versions = list({spell.spell_index.id: spell for spell in versions}.values())
        for spell in versions:
            try:
                self._lend_under_way(contract, lender_ward, spell, way, permission)
            except (RuntimeError, ValueError, KeyError) as error:
                self._end_borrow_all_loans(contract, lender_ward, (way,))
                raise RuntimeError(
                    f"Borrow all from conduit '{conduit_id}' was not switched on: '{spell.spell_name}' couldn't be "
                    f"lent: {error}"
                ) from error
        self._emit_contract_record(contract)
        return True

    def _stop_borrowing_all(
            self,
            *,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> bool:
        """
        Internal

        Switch borrow all off, both ways, for one lender, and give back what only borrow all brought (#565).

        Args:
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            aetheric_frame: The frame to resolve the lender in.

        Returns:
            bool: True when a way was on; False when borrow all was off already.

        Raises:
            RuntimeError: Without a link to the lender.
        """
        self.check_cleaned()
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            raise RuntimeError(f"No contract found for conduit ID '{conduit_id}'.")
        lender_ward = conduit._conduit_ward
        with contract._lock:
            ways = tuple(contract._get_borrow_all_map(lender_ward))
        if not ways:
            return False
        self._end_borrow_all_loans(contract, lender_ward, ways)
        if not contract._cleaned and self._link_ends(contract, conduit):
            self._remove_contract(conduit)
        return True

    def _refuse_while_borrowing_all(
            self,
            *,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
    ) -> None:
        """
        Internal

        Refuse giving a loan back by hand while borrow all is on for its lender (#565), or while a sharing cluster
        shares all of the lender with this conduit (#584).

        Args:
            conduit: The lender, or give `conduit_id`.
            conduit_id: The lender's id.
            aetheric_frame: The frame to resolve the lender in.

        Raises:
            RuntimeError: While a way is on; the message says to stop borrowing all first, or for a sharing cluster to
                leave it or to block the spell. A missing link is left to the removal, which reports it.
        """
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is None:
            return
        with contract._lock:
            clusters = [
                name for name, switch in contract._get_cluster_all_map(conduit._conduit_ward).items()
                if not switch.cluster_spells_only
            ]
            switched = contract._get_borrow_all_map(conduit._conduit_ward)
            if not switched and not clusters:
                return
            ways = ", ".join(way.value for way in switched)
        if clusters:
            raise RuntimeError(
                f"Cluster '{clusters[0]}' shares all of conduit '{conduit_id}' with this one, so nothing of it can be "
                "given back on its own. Leave the cluster, or block it on the conduit that owns it."
            )
        raise RuntimeError(
            f"This conduit borrows all from conduit '{conduit_id}' (by {ways}), so nothing of it can be given back "
            "on its own. Call stop_borrowing_all first."
        )

    def _owned_versions(self) -> List[Spell]:
        """
        Internal

        Every version that this ward's conduit owns, active or parked, as borrow all lists them (#565). One that is
        being cleaned up is left out, so that it never stands for its index (GitHub #627).

        Returns:
            List[Spell]: A copy.

        Threading:
            Copies each of the Book's maps in one step, the active one under the Book's lock: a bind may add to them
            beside this call, and a version added later is announced to borrowers of all on its own.
        """
        spellbook = self._conduit._spellbook
        with spellbook._lock:
            active = list(spellbook._spells.values())
        versions = active + list(spellbook._inactive_spells.values())
        return [spell for spell in versions if not self._leaves(spellbook, spell)]

    @_reading_lenders
    def _lend_to_borrowers_of_all(self, spells: Collection[Spell]) -> List[str]:
        """
        Internal

        Lend versions that this conduit has just got to every conduit that borrows all from it (#565), by hand or
        for a sharing cluster (#584).

        Each borrower takes them the way it borrows all: the version's SpellIndex, or the version by its own id. A
        loan that fails is reported and the others go on, as the versions are this conduit's already.

        Args:
            spells: Versions that this conduit owns now.

        Returns:
            List[str]: One line for each loan that failed, naming the version, the borrower and why; [] when all
                went.

        Threading:
            The borrowers are listed under this ward's lock, then each one borrows under its own ward lock and the
            contract lock, so that a stop or a link's end beside this leaves nothing behind.

        A version that this conduit is cleaning up is left out (GitHub #627).
        """
        self.check_cleaned()
        # A switch on cluster spells takes only those, so the others are left out before any member is visited (#599).
        book = self._conduit._spellbook
        spells = [spell for spell in spells if not self._leaves(book, spell)]
        cluster_spells = [spell for spell in spells if self._is_cluster_spell(spell)]
        borrowers = []
        with self._lock:
            for contract in self._contracts.values():
                with contract._lock:
                    switches = list(contract._get_cluster_all_map(self).values())
                    wide = bool(contract._get_borrow_all_map(self)) or any(
                        not switch.cluster_spells_only for switch in switches
                    )
                if wide:
                    borrowers.append((contract, contract._get_peer(self), spells))
                elif switches and cluster_spells:
                    borrowers.append((contract, contract._get_peer(self), cluster_spells))
        refused: List[str] = []
        for contract, borrower_ward, lent in borrowers:
            for spell in lent:
                try:
                    borrower_ward._lend_under_borrow_all(contract, self, spell)
                except (RuntimeError, ValueError, KeyError) as error:
                    refused.append(
                        f"'{spell.spell_name}' (spell_id {spell.spell_id}) to conduit "
                        f"'{borrower_ward._conduit._name}' ({borrower_ward._id}): {error}"
                    )
            if not borrower_ward._cleaned:
                borrower_ward._emit_contract_record(contract)
        # A lender's late bind lends with no session open, so no commit runs the borrowers' judging: run it here (#592).
        if self._conduit._spellbook._get_required_transaction_mediator().get_active_session() is None:
            for _contract, borrower_ward, _lent in borrowers:
                if not borrower_ward._cleaned:
                    borrower_ward._conduit._spellbook._judge_loans()
        return refused

    @_reading_lenders
    def _lend_moved_to_borrowers_of_all(self, index: SpellIndex, dependencies: Collection[str]) -> None:
        """
        Internal

        After a transfer to this ward's conduit, lend what moved to every conduit that borrows all from it (#565).

        The moved index, and each dependency that this conduit owns now; lending a version that a borrower already
        has changes nothing.

        Args:
            index: The moved SpellIndex, with every version.
            dependencies: The dependency spell ids of the transfer's preflight.

        Raises:
            RuntimeError: When a borrower couldn't be given a version; the transfer stands.
        """
        book = self._conduit._spellbook
        indexes = [index]
        for dependency_id in dependencies:
            moved = book._get_owned_spell(dependency_id)
            if moved is not None:
                indexes.append(moved.spell_index)
        spells = [
            spell for moved_index in indexes for spell in map(book._get_owned_spell, moved_index.spells_in_index())
            if spell is not None
        ]
        refused = self._lend_to_borrowers_of_all(spells)
        if refused:
            raise RuntimeError(
                "Ownership was transferred, but these borrowers of all weren't given it: " + "; ".join(refused)
            )

    def _lend_under_borrow_all(self, contract: Contract, lender_ward: "ConduitWard", spell: Spell) -> None:
        """
        Internal

        Take a version that the lender has, under each way that this ward borrows all from it (#565), by hand or for a
        sharing cluster (#584).

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            spell: A version that the lender owns.

        Raises:
            RuntimeError: When the Book or the link refuses the loan.
        """
        if self._cleaned or contract._cleaned:
            return
        with contract._lock:
            if contract._cleaned:
                return
            switched = dict(contract._get_borrow_all_map(lender_ward))
            clusters = list(contract._get_cluster_all_map(lender_ward))
        for way, permission in switched.items():
            self._lend_under_way(contract, lender_ward, spell, way, permission)
        for cluster_name in clusters:
            self._lend_under_cluster_switch(contract, lender_ward, spell, cluster_name)

    def _lend_under_cluster_switch(
            self, contract: Contract, lender_ward: "ConduitWard", spell: Spell, cluster_name: str,
    ) -> None:
        """
        Internal

        Take a version that the lender has, under one cluster's switch on the link (#584, #599).

        Contract:
            - A switch on cluster spells takes only those, and none of an index whose share was stopped.
            - With `bring_parts`, what the lent versions build with is borrowed too: by index every version of the
              index, since a notch may make any of them the active one.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            spell: A version that the lender owns.
            cluster_name: The cluster.

        Raises:
            RuntimeError: When the Book or the link refuses a loan, or a part can't be lent.
        """
        if self._cleaned or contract._cleaned:
            return
        with contract._lock:
            if contract._cleaned:
                return
            switch = contract._get_cluster_all_map(lender_ward).get(cluster_name)
            if switch is None:
                return
            way, narrow, parts = switch.way, switch.cluster_spells_only, switch.bring_parts
            stopped = spell.spell_index.id in switch.stopped
        if stopped or (narrow and not lender_ward._is_cluster_spell(spell)):
            return
        self._lend_under_way(contract, lender_ward, spell, way, Permissions.create, cluster_name)
        if not parts:
            return
        versions = [spell]
        if way is BorrowAllWay.indexes:
            book = lender_ward._conduit._spellbook
            versions = [
                version for version in map(book._get_owned_spell, spell.spell_index.spells_in_index())
                if version is not None
            ]
        for version in versions:
            self._bring_parts(contract, lender_ward, version, cluster_name)

    def _bring_parts(
            self, contract: Contract, lender_ward: "ConduitWard", version: Spell, cluster_name: str,
    ) -> None:
        """
        Internal

        Borrow what a version lent by a cluster's switch builds with, tagged with the cluster's share of it (#599).

        Contract:
            - Only for a version that is on loan. A part held already keeps its permission and gains the reason.
            - A part that can't be lent takes back what this call added; the version stays lent, and its meld names it.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            version: The lent version.
            cluster_name: The cluster.

        Raises:
            RuntimeError: As `_link_spell_dependencies` raises.
        """
        with contract._lock:
            held = None if contract._cleaned else contract._get_detail_map(lender_ward).get(version.spell_id)
        if held is None or not version.dependencies:
            return
        root = BorrowAllWay.cluster_root(cluster_name, lender_ward._conduit._id, version.spell_id)
        links_before = set(self._contracts)
        added: set[tuple[str, str]] = set()
        pulled = False
        try:
            self._link_spell_dependencies(
                root_spell=version, root_spell_id=root, requested_permissions=held.permissions, added_shares=added,
                aetheric_frame=self._conduit._aetheric_frame_name, keep_held=True,
            )
            pulled = True
        finally:
            if not pulled:
                self._remove_root_from_contracts(root_spell_id=root, only_shares=added, links_before=links_before)

    def _is_cluster_spell(self, spell: Spell) -> bool:
        """
        Internal

        Tell whether a version of this ward's conduit is a cluster spell: bound `unique_per_conduit_cluster`, or of an
        index whose active version is (#599).

        Args:
            spell: A version that this ward's conduit owns.

        Returns:
            bool: True for a cluster spell.
        """
        if spell.existence is Existence.unique_per_conduit_cluster:
            return True
        active = self._conduit._spellbook.spells.get(spell.spell_index)
        return active is not None and active.existence is Existence.unique_per_conduit_cluster

    def _lend_under_way(
            self,
            contract: Contract,
            lender_ward: "ConduitWard",
            spell: Spell,
            way: BorrowAllWay,
            permission: Permissions,
            cluster_name: Optional[str] = None,
    ) -> None:
        """
        Internal

        Take one version under one way of borrow all: its whole SpellIndex, or the version by its id.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            spell: A version that the lender owns.
            way: The way.
            permission: The permission that way asks for.
            cluster_name: The sharing cluster that the way is on for; None for a switch by hand.
        """
        if way is BorrowAllWay.indexes:
            self._lend_index_under_all(contract, lender_ward, spell.spell_index, permission, cluster_name)
            return
        granted = lender_ward._permission_for_version(spell, permission, lower_allowed=True)
        if granted is not None:
            self._lend_version(contract, lender_ward, spell, granted, way, cluster_name)

    @staticmethod
    def _switched_mark(contract: Contract, lender_ward: "ConduitWard", way: BorrowAllWay,
                       cluster_name: Optional[str]) -> Optional[str]:
        """
        Internal

        Return the reason that a loan under one switch carries, while that switch is on.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            way: The way.
            cluster_name: The sharing cluster that the way is on for; None for a switch by hand.

        Returns:
            Optional[str]: The mark, or None when the switch is off or the link has ended.

        Threading:
            The caller holds the contract lock.
        """
        if contract._cleaned:
            return None
        if cluster_name is None:
            return way.mark if way in contract._get_borrow_all_map(lender_ward) else None
        if cluster_name not in contract._get_cluster_all_map(lender_ward):
            return None
        return BorrowAllWay.cluster_mark(cluster_name, lender_ward._conduit._id)

    def _lend_index_under_all(
            self,
            contract: Contract,
            lender_ward: "ConduitWard",
            index: SpellIndex,
            permission: Permissions,
            cluster_name: Optional[str] = None,
    ) -> None:
        """
        Internal

        Borrow a whole SpellIndex under borrow all: the index link, marked, and each version that may go.

        An index link that exists, by hand or by borrow all, keeps its permission and gets the mark. A link is made
        also when the active version may not go: the borrower then has nothing active until an allowed one is.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            index: The lender's SpellIndex.
            permission: The permission borrow all asks for.
            cluster_name: The sharing cluster that borrow all is on for; None for a switch by hand.
        """
        way = BorrowAllWay.indexes
        with self._lock:
            if self._cleaned:
                return
            with contract._lock:
                mark = self._switched_mark(contract, lender_ward, way, cluster_name)
                if mark is None:
                    return
                held = contract._get_index_detail_map(lender_ward).get(index.id)
                if held is not None:
                    held.add_source(mark)
                else:
                    contract._add_index(lender_ward, IndexDetail(
                        spell_index=index,
                        selected_spell_id=index.selected_spell_id,
                        permissions=permission,
                        contract_type=ContractTypes.received,
                        reason=DetailReason.manual,
                        sources={mark},
                    ))
            self._conduit._spellbook._add_contracted_index(index)
        lender_book = lender_ward._conduit._spellbook
        for member_id in index.spells_in_index():
            member = lender_book._get_owned_spell(member_id)
            if member is None:
                continue
            granted = lender_ward._permission_for_version(member, permission, lower_allowed=True)
            if granted is not None:
                self._lend_version(contract, lender_ward, member, granted, way, cluster_name)

    def _lend_version(
            self,
            contract: Contract,
            lender_ward: "ConduitWard",
            spell: Spell,
            permission: Permissions,
            way: BorrowAllWay,
            cluster_name: Optional[str] = None,
    ) -> None:
        """
        Internal

        Borrow one version under borrow all: the loan's Detail and the Book's copy, active or parked as the version is.

        A loan that exists, by hand or by the other way, keeps its permission and gets the way's mark beside its own
        reasons. Nothing happens when the way has been switched off or the link has ended meanwhile.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            spell: The version.
            permission: What the loan grants.
            way: The way it comes by.
            cluster_name: The sharing cluster that the way is on for; None for a switch by hand.

        Raises:
            RuntimeError: When the Book refuses the copy; the Detail is taken back.

        Threading:
            Holds this ward's lock while it writes the Detail (under the contract lock too) and the copy, so that a
            stop or a sever, which need that lock, see both or neither.

        A version that the lender is cleaning up isn't lent (GitHub #627).
        """
        if self._leaves(lender_ward._conduit._spellbook, spell):
            return
        lender_id = lender_ward._conduit._id
        with self._lock:
            if self._cleaned:
                return
            with contract._lock:
                mark = self._switched_mark(contract, lender_ward, way, cluster_name)
                if mark is None:
                    return
                held = contract._get_detail_map(lender_ward).get(spell.spell_id)
                if held is not None:
                    held.add_source(mark)
                    return
                detail = self._create_detail(
                    spell, permission, ContractTypes.received, reason=DetailReason.manual, root_spell_id=mark,
                )
                contract._add(lender_ward, detail)
            book = self._conduit._spellbook
            try:
                lender_ward._give_copy(book, spell)
            except BaseException:
                # The loan goes back and the error goes on, so that no Detail stays without a copy.
                with contract._lock:
                    contract._remove(lender_ward, spell.spell_id)
                detail.cleanup()
                raise
            self._conduit._transaction_identity.register_provider_conduit(lender_id)
            contract_key = book._make_spell_key(spell.spellframe, spell.spell_name, spell.binding_name)
        self._invalidate_contract_consumers((contract_key,))

    def _end_borrow_all_loans(
            self,
            contract: Contract,
            lender_ward: "ConduitWard",
            ways: Collection[BorrowAllWay],
    ) -> None:
        """
        Internal

        Switch these ways of borrow all off and give back what only they brought; the link stays (#565).

        A loan with a reason of its own (asked by hand, a dependency, a cluster), and a version that a remaining index
        link hands over, stays; only the ways' marks leave it (GitHub #609).

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            ways: The ways to end.
        """
        marks = {way.mark for way in ways}
        lender_id = lender_ward._conduit._id
        given_back: Set[Tuple[str, str]] = set()
        with self._lock:
            if self._cleaned:
                return
            book = self._conduit._spellbook
            with contract._lock:
                if contract._cleaned:
                    return
                ended = contract._end_borrow_all(lender_ward, ways)
                lent = contract._get_detail_map(lender_ward)
                for spell_id, detail in list(lent.items()):
                    held = marks & detail.sources if detail.sources else set()
                    if not held:
                        continue
                    for mark in held:
                        detail.remove_source(mark)
                    if detail.sources or self._index_link_hands_over(contract, lender_ward, spell_id):
                        continue
                    signature = detail.spell_index.binding_signature
                    if signature is not None:
                        given_back.add((signature[1], signature[2]))
                    if (book._find_contracted_spell_by_id(spell_id, lender_id) is not None
                            or book._is_held_back(spell_id, lender_id)):
                        book._remove_contracted_spell(spell_id, lender_id)
                    del lent[spell_id]
                    detail.cleanup()
                for index_detail in ended:
                    book._remove_contracted_index(index_detail.index_id)
                    index_detail.cleanup()
                emptied = not lent
            if emptied:
                self._conduit._transaction_identity.unregister_provider_conduit(lender_id)
        if given_back:
            self._invalidate_contract_consumers(given_back, let_go=False)
        self._emit_contract_record(contract)

    #endregion Borrow all

    def _end_index_members(self, contract: Contract, lender_ward: "ConduitWard", index_detail: IndexDetail) -> None:
        """
        Internal

        Finish an index link that has lost its last reason: take back the versions that only it brought, and have the
        borrower's Book stop tracking it (#599).

        Args:
            contract: The link; the caller has taken the detail out of its map.
            lender_ward: The lender's ward.
            index_detail: The detail, which is cleaned here.

        Threading:
            The caller holds the contract lock.
        """
        for member_id in index_detail.spell_index.spells_in_index():
            held = contract._get_detail_map(lender_ward).get(member_id)
            if held is not None and not held.sources:
                self._uncontract_member_spell(contract, lender_ward, member_id)
        contract._get_peer(lender_ward)._conduit._spellbook._remove_contracted_index(index_detail.index_id)
        index_detail.cleanup()

    def _find_governing_index_link(self, contract: Contract, spell_id: str) -> Optional[IndexDetail]:
        """
        Internal

        Return the IndexDetail whose index has `spell_id` as a member on `contract`,
        or None. This is the "is this spell governed by an index-link?" oracle for the
        per-spell contract guards: index-linked members are auto-generated bookkeeping
        whose presence and permission are dictated by the index, so a standalone
        per-spell add/remove must defer to (or be refused by) the index-link. Membership
        is read straight off the live index (`IndexDetail.has_spell`), so nothing is
        tracked separately. Both ward sides are checked so the guard is independent of
        which side of the contract carries the index-link.

        Args:
            contract: The contract to inspect.
            spell_id: Version id of the spell being added or removed.

        Returns:
            Optional[IndexDetail]: The governing index-link detail, or None.
        """
        self.check_cleaned()
        for index_detail in contract._index_details_a.values():
            if index_detail.has_spell(spell_id):
                return index_detail
        for index_detail in contract._index_details_b.values():
            if index_detail.has_spell(spell_id):
                return index_detail
        return None

    def _index_link_hands_over(self, contract: Contract, lender_ward: "ConduitWard", spell_id: str) -> bool:
        """
        Internal

        Tell whether a SpellIndex link would hand this version over, so that the loan stays with it when its last
        reason goes (GitHub #605, #609).

        Contract:
            - Looks at the lender's index link that has the version, and asks what lends a version at the link and at
              a notch (`_permission_for_version`). A version whose own permission is below what the link asks isn't
              handed over, unless borrow all marks the link, or a transfer moved it from such a link: both lend
              it with its own.
            - A block that a call has set doesn't count: what was handed over before it is held back, not given up.
            - Unlike `_find_governing_index_link`, a version that the index only lists doesn't count.

        Args:
            contract (Contract): The link between the two conduits.
            lender_ward (ConduitWard): The side that lends the version.
            spell_id (str): The version whose loan loses its last reason.

        Returns:
            bool: True when such a link would hand the version over.

        Threading:
            The caller holds the contract's lock. Reads the lender's Book under its own lock, as removing a loan's copy
            takes the borrower's Book under the contract's lock.
        """
        for index_detail in contract._get_index_detail_map(lender_ward).values():
            if not index_detail.has_spell(spell_id):
                continue
            spell = lender_ward._conduit._spellbook._get_owned_spell(spell_id)
            if spell is None:
                return False
            lower_allowed = (index_detail.lends_lower_versions
                             or any(map(BorrowAllWay.is_mark, index_detail.sources)))
            return lender_ward._permission_for_version(
                spell, index_detail.permissions, lower_allowed=lower_allowed, ignore_block=True,
            ) is not None
        return False

    def _get_spell_permissions(self, spell: Spell) -> Permissions:
        """
        Internal helper to normalize spell permissions from `spell.permissions`.
        """
        perms = spell.permissions
        if perms is None:
            raise RuntimeError("Spell permissions are undefined.")
        permissions_enum: Permissions = EnumHelpers.convert_enum_and_check(
            perms,
            Permissions,
        )
        return permissions_enum

    def _get_spell_contract_keys(self, spell: Spell) -> set[tuple[str, str]]:
        """
        Internal

        Collect canonical SpellContract keys declared on a spell's call signature.

        This inspects the underlying callable for SpellContract defaults and returns
        their canonical `(frame_key, binding_key)` tuples for matching.

        Args:
            spell (Spell): Spell to inspect for SpellContract defaults.

        Returns:
            set[tuple[str, str]]: Canonical keys for SpellContract defaults. Returns
                an empty set when no contracts are declared or the signature cannot
                be inspected.

        Contract:
            - Preserves unresolved Python 3.14 annotation names as ForwardRefs;
              checking defaults must not evaluate TYPE_CHECKING-only imports.

        Threading:
            - Read-only; no internal locks are acquired here.

        Raises:
            None. This helper is best-effort and returns an empty set when
            introspection fails.
        """
        try:
            call_target = spell.spell
        except AttributeError:
            return set()
        try:
            # FORWARDREF: only defaults are read here, and a VALUE-format read
            # raises NameError when an annotation names a TYPE_CHECKING-only type
            # (Python 3.14 lazy annotations). Mirrors the Phase 8 analyzer's
            # SpellOccurrenceGraphAnalyzerStrategy._iter_spell_contract_defaults.
            signature = inspect.signature(call_target, annotation_format=Format.FORWARDREF)
        except (TypeError, ValueError):
            return set()

        keys: set[tuple[str, str]] = set()
        for param_name, parameter in signature.parameters.items():
            if param_name in ("self", "cls"):
                continue
            if parameter.kind in (
                    inspect.Parameter.VAR_POSITIONAL,
                    inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            if parameter.default is inspect.Parameter.empty:
                continue
            default_value = parameter.default
            if isinstance(default_value, SpellContract):
                keys.add(default_value.canonical_key)
        return keys

    def _invalidate_contract_consumers(self, contract_keys: Iterable[tuple[str, str]], *,
                                       let_go: bool = True) -> None:
        """
        Internal

        Mark the consumers that declare SpellContract sockets for these keys, and for a new loan let go of them.

        Contract:
            - Concerns only the consumers that declare a SpellContract with one of
              the `contract_keys`: they are marked for revalidation. With `let_go`,
              for a new loan, this conduit's store lets go of their objects,
              undisposed (D48), so that they are built with what is new. A managed
              consumer keeps its pool (`Creations.let_go_of_spell_creations`).
            - Without `let_go`, where a loan ends, the stored objects stay and are
              handed out as before; only a new object is checked (GitHub #604).
            - Does nothing when this conduit is ending, or its whole frame. Its store
              disposes those objects a moment later, and could no longer do that for
              one that was let go of here (GitHub #403). That also holds when the
              lender ends on another thread at the same moment.

        Args:
            contract_keys (Iterable[tuple[str, str]]):
                Canonical contract keys of what was borrowed, or isn't any more.
            let_go (bool): Whether this conduit's store lets go of the consumers' objects, as for a new loan.

        Returns:
            None.

        Threading:
            - Uses SpellSystemStates internal lock to resolve contract dependents.
            - Uses Creations' internal lock via `let_go_of_spell_creations`.

        Raises:
            None. Best-effort: the contract has changed already, so a failure is
            logged and doesn't stop the caller.
        """
        try:
            conduit = self._conduit
            if conduit._cleaned or conduit._aetheric_frame._cleaned:
                return
            spellbook = conduit._spellbook
            states = spellbook._spell_system_states
            impacted = states.mark_contract_dependents_dirty(
                spellbook_id=spellbook._id,
                contract_keys=contract_keys,
            )
            if not let_go:
                return
            for lineage_id in impacted:
                state = states.get_by_index_id(lineage_id)
                if state is not None:
                    conduit._creations.let_go_of_spell_creations(state.current_spell_id)
        except Exception as e:
            self._logger.error(
                f"invalidate_contract_consumers failed: {e}",
                method_name="_invalidate_contract_consumers", exc_info=True,
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )

    def _has_local_spell_id(self, spell_id: str) -> bool:
        """
        Check if this conduit already has the given spell version locally.
        """
        book = self._conduit._spellbook
        if book is None or book._spells is None:
            return False
        with book._lock:
            for idx in book._spells.keys():
                member_ids = idx._spells_in_index
                if member_ids and spell_id in member_ids:
                    return True
        return False

    def _is_contract_empty(self, contract: Contract) -> bool:
        """
        Determine if a contract has any remaining details, index links, or borrow all on, on either side.

        Contract:
            - An index link counts, also while no version of its index can be lent: the borrower follows it to the
              next one (GitHub #601).
        """
        return not (
            contract._details_a or contract._details_b or contract._borrow_all_a or contract._borrow_all_b
            or contract._cluster_all_a or contract._cluster_all_b
            or contract._index_details_a or contract._index_details_b
        )

    def _another_cluster_holds(self, peer_conduit: Conduit, ending_cluster: Optional[str]) -> bool:
        """
        Internal

        Say whether a cluster other than the ending one has both this conduit and the peer as members (#598).

        Args:
            peer_conduit (Conduit): The other side of the link.
            ending_cluster (Optional[str]): The cluster that is being left or ended, whose memberships don't count;
                None outside a cluster's leave or end.

        Returns:
            bool: True when such a cluster is there.

        Threading:
            Reads the memberships through the cloud, which takes its lock; nothing under the cloud's lock takes a
            ward or a contract lock, so a caller may hold them.
        """
        theirs = set(self._conduit_cloud.get_clusters_for_conduit(peer_conduit._id))
        return any(
            name != ending_cluster and name in theirs
            for name in self._conduit_cloud.get_clusters_for_conduit(self._conduit._id)
        )

    def _link_ends(self, contract: Contract, peer_conduit: Conduit, ending_cluster: Optional[str] = None) -> bool:
        """
        Internal

        Say whether a link that something has just come off is severed (GitHub #598).

        Contract:
            - Severed only when nothing is on it, index links included; when the program didn't make it with `link()`
              (it carries the mark of a pull or of a cluster that made it); and when no cluster other than
              `ending_cluster` has both its ends, also one that has lent nothing over it yet.
            - A link that has ended meanwhile gives False: a cleanup severs outside any transaction window, so it
              can end while a give-back looks at it.

        Args:
            contract (Contract): The link.
            peer_conduit (Conduit): The other side.
            ending_cluster (Optional[str]): The cluster that is being left or ended, if any.

        Returns:
            bool: True when the caller severs it.

        Threading:
            Reads the link under its lock, which may be held already; the memberships are read under the Cloud lock
            inside it, which never takes a link's lock.
        """
        with contract._lock:
            if contract._cleaned or not self._is_contract_empty(contract):
                return False
            if not contract._made_by_a_pull and contract._made_by_cluster is None:
                return False
            return not self._another_cluster_holds(peer_conduit, ending_cluster)

    def _remove_root_from_contracts(
            self,
            *,
            root_spell_id: str,
            conduit: Optional[Conduit] = None,
            conduit_id: Optional[str] = None,
            aetheric_frame: str = "default",
            only_shares: Optional[set[tuple[str, str]]] = None,
            links_before: Optional[set[str]] = None,
    ) -> dict[str, Union[list[str], dict[str, str]]]:
        """
        Internal

        Remove one root-source tag and its dependency-contracted fallout.

        Detail entries can be tagged with `sources` so the ward can tell which
        contracted spells were pulled in transitively for one specific root
        spell. This helper removes one `root_spell_id` source from matching
        details, drops now-orphaned contracted spells from peer spellbooks, and
        severs a contract that it has emptied and that nobody holds (GitHub #598).
        A version that a SpellIndex link hands over isn't orphaned: it loses this
        root and stays with the index (GitHub #605). One that the index only lists
        goes (GitHub #609).

        This is the rollback/cleanup counterpart to dependency-linked contract
        expansion.

        Contract:
            - A release severs only a contract that it has taken the last share
              from, and only when nobody holds it (`_link_ends`, GitHub #598). An empty
              link that it took nothing from stays (GitHub #414).
            - A pull that failed names what it has added. Then only those shares go,
              and only an empty link that wasn't there before the pull is severed.
              A link from before stays, also when the pull was the only one that had
              shared something over it.
            - With `links_before`, this undoes what made a link: an empty link that
              wasn't there before is severed whoever holds it, because it was never
              there without what is undone (GitHub #598).
            - A borrower that has nothing left from a lender is no longer registered
              as borrowing from it.
            - One contract that fails doesn't stop the others.

        Args:
            root_spell_id (str): The root whose shares go.
            conduit (Conduit, optional): Only the contract with this peer. All contracts, when left out.
            conduit_id (str, optional): The peer's id, in place of `conduit`.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.
            only_shares (set[tuple[str, str]], optional):
                What a failed pull has added, as pairs of contract id and spell_id. None for a release.
            links_before (set[str], optional):
                The ids of the contracts from before a failed pull. None for a release.

        Returns:
            dict[str, Union[list[str], dict[str, str]]]: "success" has the ids of the contracts that lost a share,
            "failed" the error for each contract that raised.

        Raises:
            TypeError: If `root_spell_id` is no string.
            RuntimeError: If the peer can't be resolved.
        """
        if not isinstance(root_spell_id, str):
            raise TypeError("root_spell_id must be a string.")

        # Resolve a specific contract if conduit is provided, else scan all.
        target_contracts: list[Contract] = []
        target_peers: list[Conduit] = []

        if conduit is not None or conduit_id is not None:
            _, resolved_conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
            contract = self._find_contract(resolved_conduit)
            if contract is not None:
                target_contracts.append(contract)
                target_peers.append(resolved_conduit)
        else:
            with self._lock:
                target_contracts = list(self._contracts.values())
                target_peers = [c._get_peer(self)._conduit for c in target_contracts if c is not None]

        success_contract_ids: list[str] = []
        failed_contract_ids: dict[str, str] = {}
        contracts_to_sever: list[Conduit] = []

        for idx, contract in enumerate(target_contracts):
            peer_conduit = target_peers[idx] if idx < len(target_peers) else None
            try:
                removed_any = False
                with contract._lock:
                    # A share by hand keeps an index link for its root (#599); a failed pull adds none.
                    if only_shares is None:
                        for ward in (contract._ward_a, contract._ward_b):
                            for index_detail in contract._drop_index_reasons(
                                    ward, lambda reason: reason == root_spell_id):
                                self._end_index_members(contract, ward, index_detail)
                                removed_any = True
                    for ward in (contract._ward_a, contract._ward_b):
                        detail_map = contract._get_detail_map(ward)
                        for spell_id, detail in list(detail_map.items()):
                            if only_shares is not None and (contract._id, spell_id) not in only_shares:
                                continue
                            if detail.sources and root_spell_id in detail.sources:
                                detail_snapshot = self._snapshot_detail(detail)
                                should_delete = detail.remove_source(root_spell_id)
                                # A version that a SpellIndex link hands over stays with the index (#605, #609).
                                if should_delete and not self._index_link_hands_over(contract, ward, spell_id):
                                    # Remove contracted spell from peer spellbook
                                    try:
                                        contract._get_peer(ward)._conduit._spellbook._remove_contracted_spell(spell_id, ward._id)
                                    except Exception as e:
                                        detail_map.pop(spell_id, None)
                                        try:
                                            self._restore_detail_snapshot(
                                                contract,
                                                ward,
                                                detail_snapshot,
                                            )
                                        except Exception as rollback_error:
                                            self._logger.error(
                                                f"_remove_root_from_contracts: rollback failed for {spell_id}: {rollback_error}",
                                                method_name="_remove_root_from_contracts",
                                                exc_info=True,
                                                owner_id=self._id,
                                                owner_display=self._display_name,
                                                mask=True,
                                                groups=self._log_groups,
                                                system_groups=self._log_sysgroups,
                                            )
                                        self._logger.error(
                                            f"_remove_root_from_contracts: spellbook remove failed for {spell_id}: {e}",
                                            method_name="_remove_root_from_contracts",
                                            exc_info=True,
                                            owner_id=self._id,
                                            owner_display=self._display_name,
                                            mask=True,
                                            groups=self._log_groups,
                                            system_groups=self._log_sysgroups,
                                        )
                                        raise
                                    detail_map.pop(spell_id, None)
                                    detail.cleanup()
                                    removed_any = True
                                    if not detail_map:
                                        borrower = contract._get_peer(ward)._conduit
                                        borrower._transaction_identity.unregister_provider_conduit(ward._id)
                if links_before is None:
                    ends_here = removed_any and peer_conduit is not None and self._link_ends(contract, peer_conduit)
                else:
                    # An undo: a link made by what is undone goes with it, also one that a cluster holds (#598).
                    ends_here = contract._id not in links_before and self._is_contract_empty(contract)
                if ends_here and peer_conduit is not None:
                    contracts_to_sever.append(peer_conduit)
                if removed_any:
                    success_contract_ids.append(contract._id)
            except Exception as e:
                failed_contract_ids[contract._id] = str(e)
                self._logger.error(
                    f"_remove_root_from_contracts: failed for contract {contract._id}: {e}",
                    method_name="_remove_root_from_contracts",
                    exc_info=True,
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                )

        for peer in contracts_to_sever:
            if peer is None:
                continue
            try:
                self._remove_contract(peer)
            except Exception as e:
                self._logger.error(
                    f"_remove_root_from_contracts: contract sever failed for peer {peer._id}: {e}",
                    method_name="_remove_root_from_contracts",
                    exc_info=True,
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                )

        return {
            "success": success_contract_ids,
            "failed": failed_contract_ids,
        }

    def _link_for_cluster(self, target_conduit: Conduit, cluster_name: str) -> bool:
        """
        Internal

        Link this conduit and another one for a sharing cluster, in a direction that both link policies allow (#584).

        Contract:
            - A link that exists stays as it is, made by whoever made it.
            - A new link starts from this conduit when it may start one and the other accepts it, else from the other;
              it is marked as the cluster's, and ends once a leave or the cluster's end has emptied it.
            - A `block_all` conduit is linked too: it lends what it whitelists and borrows what the others give.
            - A new link is recorded and published as `Conduit.link` records one; the link hooks don't fire, as they
              don't for a link that a pull makes.

        Args:
            target_conduit (Conduit): The other member.
            cluster_name (str): The cluster.

        Returns:
            bool: False when neither direction is allowed, and nothing changed.

        Raises:
            RuntimeError: As `_create_new_contract` raises.

        Threading:
            The caller holds the cluster's change window over both conduits.
        """
        self.check_cleaned()
        if self._find_contract(target_conduit) is not None:
            return True
        target_ward = target_conduit._conduit_ward
        for start, end in ((self, target_ward), (target_ward, self)):
            if start._policy != Policies.inbound_only and end._policy != Policies.outbound_only:
                start._create_new_contract(end._conduit, for_cluster=True)
                contract = start._find_contract(end._conduit)
                contract._made_by_cluster = cluster_name
                start._conduit._emit_conduit_twin()
                start._emit_contract_record(contract)
                start._conduit._publish_conduit_record_to_nexus()
                end._conduit._publish_conduit_record_to_nexus()
                return True
        return False

    @_reading_lenders
    def _share_all(self, lender_conduit: Conduit, cluster_name: str, way: BorrowAllWay) -> List[str]:
        """
        Internal

        Borrow all of a linked member, as the sharing cluster's own switch, by the way the cluster shares (#584, #599).

        Contract:
            - Everything that the lender owns is lent with `create`, and later ones as borrow all does; a blocked
              version stays out, and a `read` spell comes as `read`.
            - Beside a borrow all by hand, which `stop_borrowing_all` ends and this switch doesn't.
            - A spell that can't be lent doesn't stop the others.

        Args:
            lender_conduit (Conduit): A member that this conduit is linked to.
            cluster_name (str): The cluster.
            way (BorrowAllWay): By SpellIndex or by spell id.

        Returns:
            List[str]: One line for each spell that couldn't be lent; [] when all went.

        Raises:
            RuntimeError: Without a link to the member.

        Threading:
            The caller holds the cluster's change window over both conduits.
        """
        self.check_cleaned()
        contract = self._find_contract(lender_conduit)
        if contract is None:
            raise RuntimeError(f"No link to conduit '{lender_conduit._name}' to share over.")
        lender_ward = lender_conduit._conduit_ward
        self._switch_cluster_on(contract, lender_ward, cluster_name, ClusterSwitch(way))
        return self._lend_all_under_switch(contract, lender_ward, cluster_name, lender_ward._owned_versions(), way)

    @_reading_lenders
    def _share_cluster_spells(
            self, lender_conduit: Conduit, cluster_name: str, way: BorrowAllWay, bring_parts: bool,
    ) -> List[str]:
        """
        Internal

        Borrow a member's cluster spells, as a cluster without share-everything does by itself (#599).

        Contract:
            - The same switch as share-everything, limited to cluster spells, so later versions, later binds, blocks and
              transfers in reach the borrower as borrow all reaches its borrower. A refresh or a join makes it again.
            - Nothing is linked: without a link to the member, nothing happens.

        Args:
            lender_conduit (Conduit): The member.
            cluster_name (str): The cluster.
            way (BorrowAllWay): By SpellIndex or by spell id.
            bring_parts (bool): Whether each lent version's parts are borrowed too.

        Returns:
            List[str]: One line for each spell that couldn't be lent; [] when all went.

        Threading:
            The caller holds the cluster's change window over both conduits.
        """
        self.check_cleaned()
        contract = self._find_contract(lender_conduit)
        if contract is None:
            return []
        lender_ward = lender_conduit._conduit_ward
        switch = ClusterSwitch(way, cluster_spells_only=True, bring_parts=bring_parts)
        self._switch_cluster_on(contract, lender_ward, cluster_name, switch)
        spells = [spell for spell in lender_ward._owned_versions() if lender_ward._is_cluster_spell(spell)]
        return self._lend_all_under_switch(contract, lender_ward, cluster_name, spells, way)

    def _switch_cluster_on(
            self, contract: Contract, lender_ward: "ConduitWard", cluster_name: str, switch: ClusterSwitch,
    ) -> None:
        """
        Internal

        Put a cluster's switch on a link, in place of the one that was there.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            cluster_name: The cluster.
            switch: The new switch, which the contract owns from here.
        """
        with self._lock:
            with contract._lock:
                switches = contract._get_cluster_all_map(lender_ward)
                previous = switches.get(cluster_name)
                switches[cluster_name] = switch
                if previous is not None:
                    previous.cleanup()

    def _lend_all_under_switch(
            self, contract: Contract, lender_ward: "ConduitWard", cluster_name: str, spells: List[Spell],
            way: BorrowAllWay,
    ) -> List[str]:
        """
        Internal

        Lend what a cluster's switch takes of the lender now, one failure at a time.

        Args:
            contract: The link to the lender.
            lender_ward: The lender's ward.
            cluster_name: The cluster.
            spells: The lender's versions that the switch is about.
            way: By SpellIndex or by spell id.

        Returns:
            List[str]: One line for each that couldn't be lent.
        """
        if way is BorrowAllWay.indexes:
            spells = list({spell.spell_index.id: spell for spell in spells}.values())
        refused: List[str] = []
        for spell in spells:
            try:
                self._lend_under_cluster_switch(contract, lender_ward, spell, cluster_name)
            except (RuntimeError, ValueError, KeyError) as error:
                refused.append(
                    f"'{spell.spell_name}' of conduit '{lender_ward._conduit._name}' to conduit "
                    f"'{self._conduit._name}': {error}"
                )
        self._emit_contract_record(contract)
        return refused

    @_reading_lenders
    def _lend_shared_index(
            self, owner_conduit: Conduit, index: SpellIndex, root_spell_id: str, *, moving: Collection[str] = (),
    ) -> None:
        """
        Internal

        Borrow a SpellIndex that a member shared by hand, in a cluster that shares by index (#599).

        Contract:
            - Adds the share's reason to the index link that is there, whoever made it; else makes the link. It lends
              lower versions with their own permission, as borrow all does, and what the index gets later.
            - Each version that may go is lent and carries the reason; one on loan already keeps its permission.
            - Does nothing without a link to the owner, or once this conduit has ended.

        Args:
            owner_conduit: The member that shared it.
            index: Its SpellIndex.
            root_spell_id: The cluster's reason for this share.
            moving: Versions that this conduit held from the old owner of a transfer, so that a blocked one comes held
                back (#569).

        Raises:
            RuntimeError: When the Book refuses a copy.

        An index whose last version the lender is cleaning up is left out (GitHub #627).
        """
        self.check_cleaned()
        contract = self._find_contract(owner_conduit)
        if contract is None:
            return
        owner_ward = owner_conduit._conduit_ward
        owner_book = owner_conduit._spellbook
        active = owner_book.spells.get(index)
        versions = [owner_book._get_owned_spell(member_id) for member_id in index.spells_in_index()]
        if all(version is None or self._leaves(owner_book, version) for version in versions):
            # The index's last version is being cleaned up, and the index goes with it (GitHub #627).
            return
        permission = Permissions.create if active is None else Permissions.for_lending(active.permissions)
        with self._lock:
            if self._cleaned:
                return
            with contract._lock:
                held = contract._get_index_detail_map(owner_ward).get(index.id)
                if held is not None:
                    held.add_source(root_spell_id)
                    permission = held.permissions
                else:
                    contract._add_index(owner_ward, IndexDetail(
                        spell_index=index, selected_spell_id=index.selected_spell_id, permissions=permission,
                        contract_type=ContractTypes.received, reason=DetailReason.root, sources={root_spell_id},
                        lends_lower_versions=True,
                    ))
            self._conduit._spellbook._add_contracted_index(index)
        for member_id in index.spells_in_index():
            member = owner_book._get_owned_spell(member_id)
            if member is None:
                continue
            granted = owner_ward._permission_for_version(
                member, permission, lower_allowed=True, ignore_block=member_id in moving,
            )
            if granted is None:
                continue
            with contract._lock:
                loan = contract._get_detail_map(owner_ward).get(member_id)
                if loan is not None:
                    loan.add_source(root_spell_id)
                    continue
            lent = False
            try:
                self._contract_member_spell(
                    contract, owner_ward, member, granted, DetailReason.root, root_spell_id=root_spell_id,
                )
                lent = True
            finally:
                if not lent:
                    with contract._lock:
                        contract._remove(owner_ward, member_id)
            self._conduit._transaction_identity.register_provider_conduit(owner_conduit._id)
            self._invalidate_contract_consumers((self._conduit._spellbook._make_spell_key(
                member.spellframe, member.spell_name, member.binding_name,
            ),))
        self._emit_contract_record(contract)

    def _give_back_switched_index(self, owner_conduit: Conduit, cluster_name: str, index: SpellIndex) -> None:
        """
        Internal

        Take a cluster's mark off what this conduit borrows of one index of a member; the switch stays (#599).

        Args:
            owner_conduit: The lender.
            cluster_name: The cluster.
            index: The SpellIndex.
        """
        contract = self._find_contract(owner_conduit)
        if contract is None:
            return
        owner_ward = owner_conduit._conduit_ward
        mark = BorrowAllWay.cluster_mark(cluster_name, owner_conduit._id)
        with contract._lock:
            for index_detail in contract._drop_index_reasons(owner_ward, lambda reason: reason == mark, index.id):
                self._end_index_members(contract, owner_ward, index_detail)
            lent = {(contract._id, version) for version in index.spells_in_index()}
        self._remove_root_from_contracts(root_spell_id=mark, conduit=owner_conduit, only_shares=lent)

    @_reading_lenders
    def _lend_switched_index(
            self, lender_conduit: Conduit, cluster_name: str, index: SpellIndex, way: BorrowAllWay, *,
            cluster_spells_only: bool, bring_parts: bool, moving: Collection[str] = (),
    ) -> List[str]:
        """
        Internal

        Lend one index of a member under a cluster's switch, making the switch when the link has none (#599).

        Args:
            lender_conduit: The lender.
            cluster_name: The cluster.
            index: Its SpellIndex.
            way: By SpellIndex or by spell id, for a switch made here.
            cluster_spells_only: Whether a switch made here takes only cluster spells.
            bring_parts: Whether a switch made here brings parts.
            moving: Versions that this conduit held from the old owner of a transfer, so that a blocked one comes held
                back (#569).

        Returns:
            List[str]: One line for each version that couldn't be lent.
        """
        contract = self._find_contract(lender_conduit)
        if contract is None:
            return []
        lender_ward = lender_conduit._conduit_ward
        with contract._lock:
            switch = contract._get_cluster_all_map(lender_ward).get(cluster_name)
        if switch is None:
            self._switch_cluster_on(contract, lender_ward, cluster_name, ClusterSwitch(
                way, cluster_spells_only=cluster_spells_only, bring_parts=bring_parts,
            ))
        book = lender_conduit._spellbook
        versions = [
            spell for spell in map(book._get_owned_spell, index.spells_in_index())
            if spell is not None and not self._leaves(book, spell)
        ]
        refused = self._lend_all_under_switch(contract, lender_ward, cluster_name, versions, way)
        for version in versions:
            if version.spell_id not in moving:
                continue
            with contract._lock:
                if contract._get_detail_map(lender_ward).get(version.spell_id) is not None:
                    continue
            granted = lender_ward._permission_for_version(
                version, Permissions.create, lower_allowed=True, ignore_block=True,
            )
            if granted is not None:
                self._lend_version(contract, lender_ward, version, granted, way, cluster_name)
        return refused

    def _drop_cluster_switch(self, owner_conduit: Conduit, cluster_name: str) -> None:
        """
        Internal

        Take a cluster's switch off the link to a lender, as an undo of one made for a failed move (#599).

        Args:
            owner_conduit: The lender.
            cluster_name: The cluster.
        """
        contract = self._find_contract(owner_conduit)
        if contract is None:
            return
        with contract._lock:
            switch = contract._get_cluster_all_map(owner_conduit._conduit_ward).pop(cluster_name, None)
        if switch is not None:
            switch.cleanup()

    def _stop_cluster_index(
            self, owner_conduit: Conduit, cluster_name: str, index: SpellIndex, roots: Collection[str],
    ) -> None:
        """
        Internal

        Give back what one cluster lent of one SpellIndex, when its owner stops sharing it (#599).

        Contract:
            - The cluster's switch lends the index no more until it is made again.
            - Takes the cluster's mark off the index's link and versions, and the share's reasons off every loan, the
              parts too. What this conduit asked for itself, or another cluster lends, stays.
            - A link that is left empty and that nobody holds ends.

        Args:
            owner_conduit: Who owns the index.
            cluster_name: The cluster.
            index: The SpellIndex.
            roots: The share's reasons, one for each version.
        """
        self.check_cleaned()
        contract = self._find_contract(owner_conduit)
        if contract is not None:
            with contract._lock:
                switch = contract._get_cluster_all_map(owner_conduit._conduit_ward).get(cluster_name)
                if switch is not None:
                    switch.stopped.add(index.id)
        self._give_back_switched_index(owner_conduit, cluster_name, index)
        for root_spell_id in roots:
            self._remove_root_from_contracts(root_spell_id=root_spell_id)
        contract = self._find_contract(owner_conduit)
        if contract is not None:
            self._emit_contract_record(contract)
            if self._link_ends(contract, owner_conduit):
                self._remove_contract(owner_conduit)

    def _end_cluster_link(self, peer_conduit: Conduit, cluster_name: str) -> None:
        """
        Internal

        Once a leave or a cluster's end has taken back what the cluster lent, end the link between two of its
        members if nobody holds it any more (#584, #598).

        Contract:
            - Severed when `_link_ends` says so without this cluster: nothing on it, not made by `link()`, and no
              other cluster with both ends. Else it stays, and keeps the mark of the cluster that made it, so that a
              later last holder can end it.

        Args:
            peer_conduit (Conduit): The other side.
            cluster_name (str): The cluster.

        Returns:
            None.

        Threading:
            The caller holds the cluster's change window over both conduits.
        """
        contract = self._find_contract(peer_conduit)
        if contract is None:
            return
        with contract._lock:
            ends = self._link_ends(contract, peer_conduit, cluster_name)
        if ends:
            self._remove_contract(peer_conduit)
            self._conduit._publish_conduit_record_to_nexus()
            peer_conduit._publish_conduit_record_to_nexus()

    def _drop_built_with(self, index_ids: Collection[str]) -> Set[str]:
        """
        Internal

        Have everything built with spells that this conduit has given back checked again, and name the classes that
        took one of them, for the cluster's team store (design `518_cluster_shares_all` row 6; GitHub #604).

        Contract:
            - Marks what stands on the indexes for revalidation, so the next new object says what is missing.
            - This conduit's own stored objects stay and are handed out as before (#604).
            - Does nothing when this conduit is ending, or its whole frame, as `_invalidate_contract_consumers`
              does.

        Args:
            index_ids (Collection[str]): The SpellIndex ids that went back.

        Returns:
            Set[str]: The spell ids of those classes, whose objects the cluster's team store lets go of.
        """
        built: Set[str] = set()
        conduit = self._conduit
        if not index_ids or conduit._cleaned or conduit._aetheric_frame._cleaned:
            return built
        states = conduit._aetheric_frame.spell_system_states
        consumers: Set[str] = set()
        for index_id in index_ids:
            state = states.get_by_index_id(index_id)
            if state is not None:
                consumers.update(state.direct_dependents)
        states.mark_dependents_for_revalidation(index_ids)
        for consumer_index_id in consumers:
            state = states.get_by_index_id(consumer_index_id)
            if state is not None and state.current_spell_id is not None:
                built.add(state.current_spell_id)
        return built

    def _give_back_shares(self, mark: str) -> Set[str]:
        """
        Internal

        Give back everything that this conduit borrows for roots whose id begins with `mark`.

        Purpose:
            A cluster lends under root ids of its own (`ConduitCluster._cluster_root_id`). With this,
            a member that leaves, or whose cluster ends, gives back whatever carries them: also a
            version that is parked by now, and a dependency that a conduit outside of the cluster
            lends (0.2.8370, GitHub #527).

        Contract:
            - Goes over every link of this conduit, and looks only at what the other side lends: its loans, the
              SpellIndex links, and a sharing cluster's switch with that mark (#584).
            - What another root needs as well stays, and only loses the mark; so does a version that a SpellIndex
              link hands over (#605, #609).
            - What was built with it is checked again at its next build, as after any other removal
              (`_invalidate_contract_consumers`); what this conduit has stored stays (#604).
            - Severs a link that it has emptied and that nobody holds (`_link_ends`, GitHub #598), such as one that
              a pull made for a dependency. Every other link stays, also an empty one; a leave or a deletion then
              ends each link between its members that nobody holds (`_end_cluster_link`).

        Args:
            mark (str): What the root ids begin with.

        Returns:
            Set[str]: The ids of the SpellIndexes that left this conduit's Book.

        Threading:
            The caller holds a change window over this conduit. A link to a conduit that isn't in that
            window can only be changed by whoever holds this one, too.
        """
        with self._lock:
            contracts = list(self._contracts.values())
        addresses: Set[Tuple[str, str]] = set()
        gone: Set[str] = set()
        for contract in contracts:
            addresses.update(self._give_back_over_link(contract, mark, gone))
        if addresses:
            self._invalidate_contract_consumers(addresses, let_go=False)
        return gone

    def _give_back_over_link(
            self,
            contract: Contract,
            mark: str,
            gone: Set[str],
    ) -> Set[Tuple[str, str]]:
        """
        Internal

        Give back over one link what this conduit borrows for roots whose id begins with `mark`.

        Contract:
            - One share that this conduit's Book refuses to drop doesn't stop the others. It's
              logged, and its entry goes all the same: the Book refuses only what it doesn't have.
            - Without anything left from the other side, this conduit is no longer registered as
              borrowing from it.
            - The link's record is written anew when something has changed. The link itself ends when this
              has emptied it and nobody holds it (`_link_ends`). When it can't be ended, that is logged, and it
              stays, empty.
            - Does nothing for a link that has ended meanwhile.

        Args:
            contract (Contract): The link.
            mark (str): What the root ids begin with.
            gone (Set[str]): Gets the ids of the SpellIndexes that have left this conduit's Book.

        Returns:
            Set[Tuple[str, str]]: The addresses of what has gone back.

        Threading:
            Changes the link under its lock. It ends, and its record is written, without that lock.
        """
        addresses: Set[Tuple[str, str]] = set()
        changed = False
        with contract._lock:
            if contract._cleaned:
                return addresses
            lender = contract._get_peer(self)
            lent = contract._get_detail_map(lender)
            # A sharing cluster's switch with this mark, and the SpellIndex links that only it keeps (#584).
            for cluster_name in list(contract._get_cluster_all_map(lender)):
                switched = BorrowAllWay.cluster_mark(cluster_name, lender._conduit._id)
                if not switched.startswith(mark):
                    continue
                changed = True
                for index_detail in contract._end_cluster_all(lender, cluster_name, switched):
                    gone.add(index_detail.index_id)
                    self._end_index_members(contract, lender, index_detail)
            # The index links of shares by hand that only this cluster keeps (#599).
            changed = changed or any(
                reason.startswith(mark)
                for index_detail in contract._get_index_detail_map(lender).values()
                for reason in index_detail.sources
            )
            for index_detail in contract._drop_index_reasons(lender, lambda reason: reason.startswith(mark)):
                gone.add(index_detail.index_id)
                self._end_index_members(contract, lender, index_detail)
            for spell_id, detail in list(lent.items()):
                marked = {root_id for root_id in detail.sources if root_id.startswith(mark)}
                if not marked:
                    continue
                changed = True
                # Only these reasons go when another one, or a link that hands the version over, still holds it
                # (#605, #609).
                if marked != detail.sources or self._index_link_hands_over(contract, lender, spell_id):
                    for root_id in marked:
                        detail.remove_source(root_id)
                    continue
                gone.add(detail.spell_index.id)
                signature = detail.spell_index.binding_signature
                if signature is not None:
                    addresses.add((signature[1], signature[2]))
                try:
                    self._conduit._spellbook._remove_contracted_spell(spell_id, lender._id)
                except Exception as error:
                    self._logger.error(
                        f"_give_back_over_link: the Book didn't drop {spell_id} from {lender._id}: {error}",
                        method_name="_give_back_over_link", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                del lent[spell_id]
                detail.cleanup()
            if changed and not lent:
                self._conduit._transaction_identity.unregister_provider_conduit(lender._id)
            emptied = changed and self._is_contract_empty(contract)
            lender_conduit = lender._conduit
        if changed:
            self._emit_contract_record(contract)
        if emptied and self._link_ends(contract, lender_conduit):
            try:
                self._remove_contract(lender_conduit)
            except Exception as error:
                self._logger.error(
                    f"_give_back_over_link: the empty link {contract._id} couldn't be ended: {error}",
                    method_name="_give_back_over_link", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        return addresses

    @staticmethod
    def _share_for_root(
            contract: Contract,
            lender_ward: ConduitWard,
            detail: Detail,
            root_spell_id: str,
            added_shares: set[tuple[str, str]],
    ) -> bool:
        """
        Internal

        Add one share to a contract, and note it when it's new for this root.

        Purpose:
            A pull that fails later takes back exactly what stands in `added_shares`
            (`_remove_root_from_contracts`), and nothing that the root had before.

        Args:
            contract (Contract): The contract to add to.
            lender_ward (ConduitWard): The ward that lends the spell.
            detail (Detail): The share, tagged with the root.
            root_spell_id (str): The root that the pull is for.
            added_shares (set[tuple[str, str]]): Gets the contract's id and the spell_id, when the share is new.

        Returns:
            bool: True when the spell wasn't shared yet, and False when only the root was added to its share.

        Raises:
            RuntimeError: When the spell is shared already with another permission. Then nothing has changed.

        Threading:
            - Looks and adds in one step under the contract's lock.
        """
        with contract._lock:
            held = contract._get_detail_map(lender_ward).get(detail.spell_id)
            new_for_root = held is None or root_spell_id not in held.sources
            added_new_detail = contract._add(lender_ward, detail)
            if new_for_root:
                added_shares.add((contract._id, detail.spell_id))
        return added_new_detail

    def _link_spell_dependencies(
            self,
            *,
            root_spell: Spell,
            root_spell_id: str,
            requested_permissions: Permissions,
            added_shares: set[tuple[str, str]],
            aetheric_frame: str = "default",
            keep_held: bool = False,
    ) -> None:
        """
        Internal

        Link all transitive dependencies for a root spell by contracting them
        from their owning conduits. Each dependency detail is tagged with
        DetailReason.dependency and source=root_spell_id for reversible teardown.
        A link that has to be made for that is marked as made by a pull
        (`Contract._made_by_a_pull`). What a successful pull added is recorded for a
        saved world (`_record_a_pull`, GitHub #579).

        Args:
            root_spell (Spell): The spell whose dependencies are linked.
            root_spell_id (str): The root that each share is tagged with.
            requested_permissions (Permissions): The most that a dependency is shared with.
            added_shares (set[tuple[str, str]]):
                Gets the contract's id and the spell_id of each share that this call adds, also when it raises
                later. So the caller can take them back.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.
            keep_held (bool): A dependency that is contracted already keeps its permission and only gains this
                root (GitHub #602). False refuses one that is held with another permission.

        Raises:
            RuntimeError: When a dependency has no owner, isn't eligible, or can't be shared. A share that the
                borrower's Book refused is gone again; the ones before it stay for the caller to take back.
        """
        deps = root_spell.dependencies
        if not deps:
            return

        visited: set[str] = set()
        # What a saved world needs of this pull: each contract it adds to, and whether it starts a link.
        added_to: Dict[str, Contract] = {}
        started_a_link = False

        def walk(dep_id: str) -> None:
            """
            Depth-first dependency contracting walk for one root spell.

            Contract:
                - Skips already-visited dependency versions.
                - Contracts only non-local dependency owners.
                - Recurses through transitive dependency spell ids discovered
                  on each newly contracted dependency spell.
                - Notes each contract it shares over, and a link it starts.
            """
            nonlocal started_a_link
            if dep_id in visited:
                return
            visited.add(dep_id)

            # Already local? nothing to contract.
            if self._has_local_spell_id(dep_id):
                return

            owner_conduit = self._conduit.get_conduit_by_spell_id(dep_id, aetheric_frame)
            if owner_conduit is None:
                raise RuntimeError(f"Dependency '{dep_id}' owner not found for root '{root_spell_id}'.")

            # If we own it (but earlier check missed), skip contracting.
            if owner_conduit._id == self._id:
                return

            # Ensure we have a contract; will honor policy gating inside _link.
            contract = self._find_contract(owner_conduit)
            if contract is None:
                self._link(owner_conduit)
                contract = self._find_contract(owner_conduit)
                if contract is None:
                    raise RuntimeError(f"Failed to create contract to owner of dependency '{dep_id}'.")
                contract._made_by_a_pull = True
                started_a_link = True

            # The root was compiled against `dep_id`; a notch may have parked that spell since. The
            # dependency is granted at the version its index has active now, in two explicit steps:
            # the spell that owns `dep_id` (the spell_id lookup answers that spell itself, a parked
            # one included), then the spell its index has active in the owner's Book. Until 0.2.8253
            # the spell_id lookup returned the active spell directly.
            dep_member = owner_conduit.get_spell_by_spell_id(dep_id, aetheric_frame)
            dep_index = (
                dep_member._spell_index_unless_cleaned() if dep_member is not None else None
            )
            dep_spell = (
                owner_conduit._spellbook._find_spell(dep_index) if dep_index is not None else None
            )
            if dep_spell is None or self._leaves(owner_conduit._spellbook, dep_spell):
                raise RuntimeError(f"Dependency '{dep_id}' not found in owner conduit '{owner_conduit._id}'.")

            dep_permissions = self._get_spell_permissions(dep_spell)
            # Choose the safer of requested vs spell's own permissions (never elevate beyond spell).
            if requested_permissions == Permissions.read or dep_permissions == Permissions.read:
                dep_permissions = Permissions.read

            if keep_held:
                # What the borrower holds already is enough to build with, and its loan keeps its permission (#602).
                with contract._lock:
                    held = contract._get_detail_map(owner_conduit._conduit_ward).get(dep_spell.spell_id)
                if held is not None:
                    dep_permissions = held.permissions
            self._check_part_eligibility(root_spell, dep_spell, owner_conduit, dep_permissions)

            detail = self._create_detail(
                dep_spell,
                dep_permissions,
                ContractTypes.received,
                reason=DetailReason.dependency,
                root_spell_id=root_spell_id,
            )
            added_new_detail = self._share_for_root(
                contract, owner_conduit._conduit_ward, detail, root_spell_id, added_shares,
            )
            added_to[contract._id] = contract

            if added_new_detail:
                borrower_conduit = contract._get_peer(owner_conduit._conduit_ward)._conduit
                try:
                    owner_conduit._conduit_ward._give_copy(borrower_conduit._spellbook, dep_spell)
                except Exception:
                    # The Book doesn't have it, so the entry goes here: taking it back later would ask the Book.
                    with contract._lock:
                        contract._remove_source(owner_conduit._conduit_ward, dep_spell.spell_id, root_spell_id)
                    added_shares.discard((contract._id, dep_spell.spell_id))
                    raise

            # Recurse through transitive dependencies
            for child_dep in dep_spell.dependencies:
                walk(child_dep)

        for dep in deps:
            walk(dep)
        # Only after the whole walk: a pull that raises is taken back by the caller, and records nothing.
        self._record_a_pull(added_to.values(), started_a_link=started_a_link)

    def _record_a_pull(self, contracts: Iterable[Contract], *, started_a_link: bool) -> None:
        """
        Internal

        Record what one pull added, so that a saved world holds it (GitHub #579).

        Contract:
            - Records each contract the pull shared over: a pull adds loans with owners the caller never named,
              and nothing else records those.
            - Records this conduit again when the pull started a link, because its record names what it linked to.
            - Records nothing unless the crystallizer is recording, like every record.

        Args:
            contracts (Iterable[Contract]): The contracts the pull shared over.
            started_a_link (bool): Whether the pull made one of them.

        Returns:
            None.

        Threading:
            - Runs inside the change that pulls; each contract is read under its own lock.
        """
        if started_a_link:
            self._conduit._emit_conduit_twin()
        for contract in contracts:
            self._emit_contract_record(contract)

    def _mark_made_by_a_pull(self, peer_conduit: Conduit) -> None:
        """
        Internal

        Mark the link to `peer_conduit` as one that only a pull made, as a load found it saved (GitHub #579).

        Contract:
            - Ending a cluster goes by the mark: a link that only a pull made ends once it is empty.
            - Records the contract again, so a world saved after the load keeps the mark.
            - Does nothing when the two are not linked: a saved contract with no loan and no link.

        Args:
            peer_conduit (Conduit): The other side of the link.

        Returns:
            None.

        Threading:
            - For the load, after the links and loans are back.
        """
        contract = self._find_contract(peer_conduit)
        if contract is None:
            return
        contract._made_by_a_pull = True
        self._emit_contract_record(contract)

    def _preflight_contract_dependency_collisions(
            self,
            *,
            root_spell: Spell,
            root_spell_id: str,
            requested_permissions: Permissions,
            aetheric_frame: str = "default",
    ) -> None:
        """
        Internal

        Purpose:
            Fail fast by checking contracted-binding collisions for a root spell
            and any transitive dependencies before linking.
        Contract:
            - Raises if any dependency is missing or ineligible for contracting.
            - Raises if any contracted binding key would collide with an existing
              contracted spell or another spell in this preflight batch.
            - Does not mutate contracts or spellbooks.
        Args:
            root_spell: Root spell being contracted.
            root_spell_id: Root spell id for dependency source tagging.
            requested_permissions: Requested permissions for dependency linking.
            aetheric_frame: Aetheric frame for conduit/spell lookups.
        Returns:
            None.
        Raises:
            ValueError: If root_spell or root_spell_id are missing.
            RuntimeError: If dependencies are missing, ineligible, or collide.
        Threading:
            Read-only; no contract locks are acquired.
        """
        if root_spell is None:
            raise ValueError("root_spell must not be None.")
        if root_spell_id is None:
            raise ValueError("root_spell_id must not be None.")

        spellbook = self._conduit._spellbook
        if spellbook is None:
            return

        visited: set[str] = set()
        batch_keys: dict[tuple[str, str], Spell] = {}

        def record_spell(spell: Spell, spell_id: str) -> None:
            """
            Record one spell's binding key into the preflight collision set.

            Contract:
                - Raises when two different spells in the same preflight batch
                  would claim the same contracted binding key.
                - Reuses the spellbook's own lookup-key assertion for
                  contracted-key collision checks against current runtime state.
            """
            contract_key = spellbook._make_spell_key(
                spell.spellframe,
                spell.spell_name,
                spell.binding_name,
            )
            existing = batch_keys.get(contract_key)
            if existing is not None and existing is not spell:
                frame_key, bind_key = contract_key
                raise RuntimeError(
                    "Spell binding key collision detected in preflight batch. "
                    f"frame_key='{frame_key}', binding_name='{bind_key}'. "
                    "Use a distinct spellframe or binding_name to disambiguate."
                )
            batch_keys[contract_key] = spell
            spellbook._assert_lookup_key_available(
                lookup_key=contract_key,
                spell_index=spell.spell_index,
                context="_preflight_contract_dependency_collisions",
                check_local=False,
                check_contracted=True,
            )

        visited.add(root_spell_id)
        record_spell(root_spell, root_spell_id)

        try:
            deps = root_spell.dependencies
        except AttributeError:
            deps = []

        if not deps:
            return

        def walk(dep_id: str) -> None:
            """
            Depth-first read-only preflight walk over transitive dependencies.

            Contract:
                - Skips already-visited dependency versions.
                - Resolves each dependency owner/spell and checks contracting
                  eligibility without mutating contracts.
                - Records every reachable dependency into the batch collision
                  set before recursing further.
            """
            if dep_id in visited:
                return
            visited.add(dep_id)

            if self._has_local_spell_id(dep_id):
                return

            owner_conduit = self._conduit.get_conduit_by_spell_id(dep_id, aetheric_frame)
            if owner_conduit is None:
                raise RuntimeError(
                    f"Dependency '{dep_id}' owner not found for root '{root_spell_id}'."
                )

            if owner_conduit._id == self._id:
                return

            # The same two explicit steps as `_link_spell_dependencies`' walk: the spell that owns
            # `dep_id`, then the spell its index has active in the owner's Book - the version the link
            # grants.
            dep_member = owner_conduit.get_spell_by_spell_id(dep_id, aetheric_frame)
            dep_index = (
                dep_member._spell_index_unless_cleaned() if dep_member is not None else None
            )
            dep_spell = (
                owner_conduit._spellbook._find_spell(dep_index) if dep_index is not None else None
            )
            if dep_spell is None:
                raise RuntimeError(
                    f"Dependency '{dep_id}' not found in owner conduit '{owner_conduit._id}'."
                )

            dep_permissions = self._get_spell_permissions(dep_spell)
            if requested_permissions == Permissions.read or dep_permissions == Permissions.read:
                dep_permissions = Permissions.read

            self._check_part_eligibility(root_spell, dep_spell, owner_conduit, dep_permissions)
            record_spell(dep_spell, dep_id)

            try:
                child_deps = dep_spell.dependencies
            except AttributeError:
                child_deps = []
            for child_dep in child_deps or []:
                walk(child_dep)

        for dep in deps:
            walk(dep)


    def _add_spells_to_contract(self, *, spell_ids: Optional[list[str]] = None, conduit: Optional[Conduit] = None,
                                conduit_id: Optional[str] = None, permissions: str = "create",
                                aetheric_frame: str = "default", reason: DetailReason = DetailReason.manual,
                                link_dependencies: Optional[bool] = False,
                                ) -> dict[str, Union[list[str], dict[str, str]]]:
        """
        Internal

        Bulk wrapper over `_add_spell_to_contract(...)`.

        This helper does not introduce new contract semantics. It simply
        applies the single-spell, SpellIndex-aware add path repeatedly and returns
        a per-spell success/failure report so callers can surface partial
        outcomes without losing the first failure.

        Args:
            spell_ids (list[str], optional): List of spell IDs to contract.
            conduit (Conduit, optional): The target peer conduit.
            conduit_id (str, optional): The id of the target peer conduit.
            permissions (str): The permission level to apply to all spells (default is "create").
            aetheric_frame (str): The Aetheric Frame to resolve entities in.

        Returns:
            dict: A dictionary containing a list of successful spell IDs and a
            mapping of failed spell IDs to error messages.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        success_spell_ids: list[str] = []
        failed_spell_ids: dict[str, str] = {}
        for sid in (spell_ids or []):
            try:
                self._add_spell_to_contract(
                    spell_id=sid,
                    conduit=conduit,
                    conduit_id=conduit_id,
                    permissions=permissions,
                    aetheric_frame=aetheric_frame,
                    reason=reason,
                    root_spell_id=sid,
                    link_dependencies=link_dependencies,
                )
                success_spell_ids.append(sid)
            except Exception as e:
                failed_spell_ids[sid] = str(e)
                self._logger.error(
                    f"add_spells_to_contract: {sid} failed: {e}",
                    method_name="_add_spells_to_contract", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        self._logger.info(
            f"add_spells_to_contract done success={len(success_spell_ids)} failed={len(failed_spell_ids)}",
            method_name="_add_spells_to_contract",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )
        return {
            "success": success_spell_ids,
            "failed": failed_spell_ids,
        }

    def _remove_spell_from_contract(self, *, spell: Optional[Spell] = None, spell_id: Optional[str] = None,
                                    conduit: Optional[Conduit] = None, conduit_id: Optional[str] = None,
                                    root_spell_id: Optional[str] = None,
                                    aetheric_frame: str = "default") -> Optional[bool]:
        """
        Internal

        Removes a specific spell from an existing contract.

        When the contract entry is fully removed, cached consumer creations that
        declare a matching SpellContract are invalidated so future melds
        re-resolve dependencies. That goes for a parked version, too: only the
        consumers of its address are concerned (GitHub #405).

        Args:
            spell (Spell, optional): The spell object to remove.
            spell_id (str, optional): The unique ID of the spell to remove.
            conduit (Conduit, optional): The target peer conduit.
            conduit_id (str, optional): The id of the target peer conduit.
            root_spell_id (str, optional): Source root spell_id; if provided, only that source is removed.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.

        Returns:
            bool: True if the spell was successfully removed.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If no contract is found.
            RuntimeError: If the spell ID is not found in the contract.
            ValueError/TypeError/RuntimeError: From internal helper checks.
        """
        spell_id, spell = self._check_spell_id_and_spell(spell, spell_id, aetheric_frame)
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is not None:
            # Index-linked members are contract-locked: a spell that belongs to an
            # index-link on this contract is governed by the index and may only be
            # released by unlinking the whole index (remove_index_from_contract).
            governing_index = self._find_governing_index_link(contract, spell_id)
            if governing_index is not None:
                raise RuntimeError(
                    f"Spell '{spell_id}' is a member of index-link contract "
                    f"'{governing_index.index_id}' and cannot be removed on its own. "
                    f"Use remove_index_from_contract to release the whole index."
                )
            contract_key = self._conduit._spellbook._make_spell_key(
                spell.spellframe,
                spell.spell_name,
                spell.binding_name,
            )
            deleted_detail = False
            detail_snapshot: Optional[Dict[str, Any]] = None
            with contract._lock:
                if contract._check_if_exists(conduit._conduit_ward, spell_id):
                    detail_map = contract._get_detail_map(conduit._conduit_ward)
                    current_detail = detail_map.get(spell_id)
                    if current_detail is not None:
                        detail_snapshot = self._snapshot_detail(current_detail)
                    deleted_detail = contract._remove_source(conduit._conduit_ward, spell_id, root_spell_id)
                else:
                    self._logger.error(
                        f"remove_spell_from_contract: spell not in contract ({spell_id})",
                        method_name="_remove_spell_from_contract",
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise RuntimeError(f"Spell with ID '{spell_id}' does not exist in the contract for conduit ID {conduit_id}.")

            if deleted_detail:
                try:
                    contract._get_peer(conduit._conduit_ward)._conduit._spellbook._remove_contracted_spell(spell_id, conduit_id)
                except Exception as e:
                    if detail_snapshot is not None:
                        try:
                            with contract._lock:
                                detail_map = contract._get_detail_map(conduit._conduit_ward)
                                detail_map.pop(spell_id, None)
                                self._restore_detail_snapshot(
                                    contract,
                                    conduit._conduit_ward,
                                    detail_snapshot,
                                )
                        except Exception as rollback_error:
                            self._logger.error(
                                f"remove_spell_from_contract: rollback failed after spellbook remove error: {rollback_error}",
                                method_name="_remove_spell_from_contract",
                                exc_info=True,
                                owner_id=self._id,
                                owner_display=self._display_name,
                                mask=True,
                                groups=self._log_groups,
                                system_groups=self._log_sysgroups,
                            )
                    self._logger.error(
                        f"remove_spell_from_contract: spellbook remove failed: {e}",
                        method_name="_remove_spell_from_contract", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise
                with contract._lock:
                    # A link that a cleanup has severed meanwhile lends nothing either (#598).
                    if contract._cleaned or not contract._get_detail_map(conduit._conduit_ward):
                        self._conduit._transaction_identity.unregister_provider_conduit(
                            conduit_id,
                        )
                self._invalidate_contract_consumers((contract_key,), let_go=False)

            if self._link_ends(contract, conduit):
                try:
                    self._remove_contract(conduit)
                except Exception as e:
                    self._logger.error(
                        f"remove_spell_from_contract: contract cleanup failed {e}",
                        method_name="_remove_spell_from_contract",
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise

            self._logger.info(
                f"remove_spell_from_contract: success {spell_id}",
                method_name="_remove_spell_from_contract",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            return True
        self._logger.error(
            f"remove_spell_from_contract: no contract for conduit {conduit_id}",
            method_name="_remove_spell_from_contract",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )
        raise RuntimeError(f"No contract found for conduit ID {conduit_id}")


    def _remove_spells_from_contract(self, *, spell_ids: Optional[list[str]] = None, conduit: Optional[Conduit] = None,
                                     conduit_id: Optional[str] = None, root_spell_id: Optional[str] = None,
                                     aetheric_frame: str = "default") -> dict[str, Union[list[str], dict[str, str]]]:
        """
        Internal

        Bulk wrapper over `_remove_spell_from_contract(...)`.

        This helper applies the single-spell removal path repeatedly and
        returns a per-spell success/failure report. It preserves the same
        SpellIndex- and source-aware removal semantics and cleanup behavior as the
        single-item API.

        Args:
            spell_ids (list[str], optional): List of spell IDs to remove.
            conduit (Conduit, optional): The target peer conduit.
            conduit_id (str, optional): The id of the target peer conduit.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.

        Returns:
            dict: A dictionary containing a list of successful spell IDs and a
            mapping of failed spell IDs to error messages.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        success_spell_ids: list[str] = []
        failed_spell_ids: dict[str, str] = {}
        for sid in (spell_ids or []):
            try:
                self._remove_spell_from_contract(
                    spell_id=sid,
                    conduit=conduit,
                    conduit_id=conduit_id,
                    root_spell_id=root_spell_id,
                    aetheric_frame=aetheric_frame,
                )
                success_spell_ids.append(sid)
            except Exception as e:
                failed_spell_ids[sid] = str(e)
                self._logger.error(
                    f"remove_spells_from_contract: {sid} failed: {e}",
                    method_name="_remove_spells_from_contract", exc_info=True,
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
        self._logger.info(
            f"remove_spells_from_contract done success={len(success_spell_ids)} failed={len(failed_spell_ids)}",
            method_name="_remove_spells_from_contract",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )
        return {
            "success": success_spell_ids,
            "failed": failed_spell_ids,
        }

    def _remove_all_spells_from_contract(self, *, conduit: Optional[Conduit] = None, conduit_id: Optional[str] = None,
                                         root_spell_id: Optional[str] = None,
                                         aetheric_frame: str = "default") -> Optional[bool]:
        """
        Internal

        Removes ALL spells from the contract associated with the specified peer conduit.

        Cached consumer creations that declare a SpellContract for one of the removed
        spells are invalidated so future melds re-resolve dependencies after the bulk
        removal. The consumers of another lender keep theirs (GitHub #405).

        Args:
            conduit (Conduit, optional): The target peer conduit.
            conduit_id (str, optional): The id of the target peer conduit.
            aetheric_frame (str): The Aetheric Frame to resolve entities in.

        Returns:
            bool: True if all spells were successfully removed and cleanup performed.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If no contract is found.
            ValueError/TypeError/RuntimeError: From internal helper checks.
        """
        conduit_id, conduit = self._check_conduit_id_and_conduit(conduit, conduit_id, aetheric_frame)
        contract = self._find_contract_by_id(conduit_id)
        if contract is not None:
            with contract._lock:
                self_detail_map = contract._get_detail_map(self)
                target_detail_map = contract._get_detail_map(
                    conduit._conduit_ward
                )
                target_borrows_from_self = bool(self_detail_map)
                self_borrows_from_target = bool(target_detail_map)
                keys_borrowed_by_self = self._conduit._spellbook._keys_borrowed_from(conduit_id)
                ward_a = contract._ward_a
                ward_b = contract._ward_b
                try:
                    ward_a._conduit._spellbook._clear_contracted_spells_for_conduit(ward_b._id)
                    ward_b._conduit._spellbook._clear_contracted_spells_for_conduit(ward_a._id)
                except Exception as e:
                    self._logger.error(
                        f"remove_all_spells_from_contract: spellbook clear failed: {e}",
                        method_name="_remove_all_spells_from_contract", exc_info=True,
                        owner_id=self._id, owner_display=self._display_name,
                        mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                    )
                    raise
                # Giving everything back ends borrow all both ways (#565), so nothing is lent again later.
                for lender_ward, borrower_ward in ((ward_a, ward_b), (ward_b, ward_a)):
                    for index_detail in contract._end_borrow_all(lender_ward, tuple(BorrowAllWay)):
                        borrower_ward._conduit._spellbook._remove_contracted_index(index_detail.index_id)
                        index_detail.cleanup()
                contract._clear_contract()
            if self_borrows_from_target:
                self._conduit._transaction_identity.unregister_provider_conduit(
                    conduit_id,
                )
            if target_borrows_from_self:
                conduit._transaction_identity.unregister_provider_conduit(
                    self._id,
                )
            self._invalidate_contract_consumers(keys_borrowed_by_self, let_go=False)
            self._logger.info(
                f"remove_all_spells_from_contract: success conduit_id={conduit_id}",
                method_name="_remove_all_spells_from_contract",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            return True
        self._logger.error(
            f"remove_all_spells_from_contract: no contract for {conduit_id}",
            method_name="_remove_all_spells_from_contract",
            owner_id=self._id, owner_display=self._display_name,
            mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
        )
        raise RuntimeError(f"No contract found for conduit ID {conduit_id}")

    def _get_all_spells_in_contracts(
            self,
            validate: bool = True,
    ) -> Optional[dict[str, list[Tuple[str, Spell]]]]:
        """
        Internal

        Gather every spell version that peers lend to this conduit, active and parked ones.

        For each peer conduit, this returns a list of:
            (spell_id, Spell)

        Semantics:
            * Each row is one borrowed version: its own spell_id and the borrowed copy of exactly that version,
              from this conduit's Book (`Spellbook._find_contracted_spell_by_id`), active or parked (GitHub #558).
              A parked one can be looked up and listed, and meld refuses it.
            * A link to a whole index lends every version of it, so each of them is a row.
            * Until #558 each row was resolved through its SpellIndex: a parked loan raised or was left out,
              and a borrowed index listed the version it had active once for each of its rows.

        Contract:
            - Optionally validates all contracts first and fails fast if any are
              inconsistent.
            - With `validate`, a row whose copy the Book doesn't hold raises; without it, the row is left out.

        Args:
            validate: Whether to validate the contracts first and to raise on a row without a copy.

        Returns:
            Optional[dict[str, list[Tuple[str, Spell]]]]: Peer conduit id to its rows, or None when nothing
            is borrowed.

        Raises:
            RuntimeError: With `validate`, when a contract is invalid or a row has no copy.

        Threading:
            Holds this ward's lock for the walk of its contracts and each contract's lock while it copies the ids
            of that contract's rows (the peer writes them); the copies are read after, lock-free.
        """
        if validate:
            validation = self._validate_contracts_and_define()
            if not all(validation.values()):
                self._logger.error(
                    "get_all_spells_in_contracts: validation failed",
                    method_name="_get_all_spells_in_contracts",
                    owner_id=self._id,
                    owner_display=self._display_name,
                    mask=True,
                    groups=self._log_groups,
                    system_groups=self._log_sysgroups,
                )
                raise RuntimeError(
                    "One or more contracts are invalid. Please validate contracts before retrieving spells."
                )

        spells_in_contracts: dict[str, list[Tuple[str, Spell]]] = {}

        with self._lock:
            spellbook = self._conduit._spellbook
            for contract_id, contract in self._contracts.items():
                peer_ward = contract._get_peer(self)
                # We want spells the peer has GRANTED to this conduit, which live in the peer's detail map.
                with contract._lock:
                    borrowed_ids = list(contract._get_detail_map(peer_ward))
                spells: list[Tuple[str, Spell]] = []
                for spell_id in borrowed_ids:
                    spell = spellbook._find_contracted_spell_by_id(spell_id, peer_ward._id)
                    if spell is None:
                        if spellbook._is_held_back(spell_id, peer_ward._id):
                            continue
                        if validate:
                            raise RuntimeError(
                                f"Failed to inspect contract {contract_id}: no copy of borrowed spell {spell_id}."
                            )
                        continue
                    spells.append((spell_id, spell))
                if spells:
                    spells_in_contracts[peer_ward._id] = spells

        return spells_in_contracts if spells_in_contracts else None



    def _get_spell_in_contracts(self, spell_id: str) -> Optional[tuple[str, Spell]]:
        """
        Internal

        Find the peer that lends this conduit the version named by a spell_id, and the borrowed copy of it.

        Contract:
            - Answers exactly that version, active or parked, from this conduit's Book, never another version
              of its index (GitHub #558; D33). Until then it answered the version the index had active here, for
              any id of the index, and nothing for a parked loan.
            - None when no peer lends that version to this conduit.

        Args:
            spell_id (str): The version ID (SHA) to search for.

        Returns:
            Optional[tuple[str, Spell]]: (peer_conduit_id, Spell) if found, else None.

        Threading:
            Holds this ward's lock for the walk of its contracts; reads the Book's by-id maps of each peer,
            lock-free and O(1) (cross_object_lock_gaps, 0.2.8231).
        """
        with self._lock:
            spellbook = self._conduit._spellbook
            for contract in self._contracts.values():
                peer_ward = contract._get_peer(self)
                spell = spellbook._find_contracted_spell_by_id(spell_id, peer_ward._id)
                if spell is not None:
                    return peer_ward._id, spell

        return None



    def _get_spells_in_contract_by_conduit(self, conduit_id: str) -> Optional[dict[str, list[tuple[str, Spell]]]]:
        """
        Internal

        Retrieves all spells exchanged with a specific conduit by its unique ID.

        - "inbound": spells the peer has granted to this conduit, one row for each version, with the borrowed
          copy of exactly that version, active or parked (GitHub #558).
        - "outbound": spells this conduit has granted to the peer.

        Args:
            conduit_id (str): The id of the target conduit.

        Returns:
            dict[str, list[tuple[str, Spell]]] | None: A dictionary mapping roles
            ("inbound", "outbound") to lists of (spell_id, Spell) tuples, or None
            if no such conduit is linked. If a contract exists but has no spells,
            the lists are empty.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        Threading:
            Holds this ward's lock throughout and the contract's lock while it walks
            the two detail maps; resolves each id by key through this conduit's Book,
            taking no conduit lock (link and sever take the conduit lock before the
            ward lock, and the Conduit lookups used here before deadlocked with
            them). (cross_object_lock_gaps, 0.2.8231)
        """
        with self._lock:
            contract = self._find_contract_by_id(conduit_id)
            if not contract:
                return None

            spells_result: dict[str, list[tuple[str, Spell]]] = {"inbound": [], "outbound": []}

            peer_ward = contract._get_peer(self)
            spellbook = self._conduit._spellbook

            # Walk both detail maps under the contract lock their writers hold and resolve each id by key
            # through this conduit's Book. Never through the Conduit lookups: find_contracted_spell takes the
            # conduit lock, which link and sever hold before the ward lock held here, and the two deadlocked
            # (cross_object_lock_gaps, 0.2.8231).
            with contract._lock:
                # Inbound: spells the peer has granted to us (live in peer's detail map).
                for sid in contract._get_detail_map(peer_ward):
                    spell = spellbook._find_contracted_spell_by_id(sid, peer_ward._id)
                    if spell:
                        spells_result["inbound"].append((sid, spell))

                # Outbound: spells we have granted to the peer (live in our detail map), each the spell that
                # owns the granted spell_id, answered from this Book's own id maps in O(1).
                for sid in contract._get_detail_map(self):
                    owned_spell = spellbook.find_spell_by_spell_id(sid)
                    if owned_spell is not None:
                        spells_result["outbound"].append((sid, owned_spell))

        return spells_result


    def _get_spells_in_contract_by_conduit_name(self,
                                                conduit_name: str) -> Optional[dict[str, list[tuple[str, Spell]]]]:
        """
        Internal

        Retrieves all spells exchanged with a specific conduit by its declared name.

        Mirrors `_get_spells_in_contract_by_conduit` but performs lookup by name.

        Args:
            conduit_name (str): The name identifier of the target conduit.

        Returns:
            dict[str, list[tuple[str, Spell]]] | None: A dictionary of spells exchanged (inbound/outbound), or None if not found.
            When a contract exists but contains no spells, inbound/outbound lists are empty.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            ValueError: If `conduit_name` is empty or not a string.
        """
        if not conduit_name or not isinstance(conduit_name, str):
            self._logger.error(
                "get_spells_in_contract_by_conduit_name: invalid name",
                method_name="_get_spells_in_contract_by_conduit_name",
                owner_id=self._id, owner_display=self._display_name,
                mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
            )
            raise ValueError("Conduit name must be a non-empty string.")

        with self._lock:
            for contract in self._contracts.values():
                peer_ward = contract._get_peer(self)
                peer_conduit = peer_ward._conduit
                if peer_conduit._name == conduit_name:
                    res = self._get_spells_in_contract_by_conduit(peer_ward._id)
                    return res

        return None

    def _get_contracted_conduits(self) -> Optional[list[Tuple[str, Conduit]]]:
        """
        Internal

        Returns all conduits that currently have active spell contracts with this conduit.

        Args:
            None

        Returns:
            list[Tuple[str, Conduit]] | None: A list of (`conduit_id`, `Conduit`) tuples. Returns None if no links exist.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        contracted_conduits = []
        with self._lock:
            for contract_id, contract in self._contracts.items():
                peer_ward = contract._get_peer(self)
                peer_conduit = peer_ward._conduit
                contracted_conduits.append((peer_ward._id, peer_conduit))
        return contracted_conduits if contracted_conduits else None

    #region Ownership Transfer
    def _transfer_spell_ownership(
            self,
            *,
            spell: Union[Spell, str, SpellIndex],
            target_conduit: Conduit,
            move_creations: bool = True,
            include_dependencies: bool = False,
            force_unshare: bool = True,
            invalidate_after_transfer: bool = True,
            mark_dependencies_dirty: bool = False,
    ) -> dict:
        """
        Internal

        Transfer stewardship of a spell to another conduit (dynamic mode only).

        This performs a preflight to summarize borrowers/deps/creations, then executes
        the transfer according to the provided options.

        Args:
            spell: Spell object, spell_id, or SpellIndex to transfer; a spell_id or
                SpellIndex resolves to the spell its index has active (the whole
                index moves).
            target_conduit: The conduit that will become the new steward.
            move_creations: True (the default since 0.2.8239, as on
                `Conduit.transfer_spell_ownership`) moves this conduit's stored
                instances of every index member into the target's store with
                the spell; False takes the active member's instances out of this
                conduit's store without moving or disposing them. A transfer
                disposes nothing, except the idle objects of a managed pool that
                was left behind, when its spell comes back (D72).
            include_dependencies: If True, transfer owned dependencies as well.
            force_unshare: If True, strip all contracts/shares for this spell during transfer.
            invalidate_after_transfer: If True, mark the moved SpellIndex dirty after transfer.
            mark_dependencies_dirty: If True, mark the dependencies' indexes dirty (even if not moved).

        Contract:
            - The transfer's helper is cleaned up before this returns, also when the transfer failed (0.2.8355,
              GitHub #490). It empties its own summary with that, so the caller gets a copy.

        Returns:
            dict: Preflight summary of the transfer plan; `execute` fills its `cluster_members_without_it`.
        """
        if not self._dynamic:
            raise RuntimeError("Ownership transfer requires dynamic mode.")

        resolved_spell: Optional[Spell]
        if isinstance(spell, Spell):
            resolved_spell = spell
        elif isinstance(spell, SpellIndex):
            resolved_spell = self._conduit.get_spell_by_index_id(spell.id)
        else:
            # A spell_id names one member, and the transfer moves its whole index: resolve the spell
            # that owns the spell_id (a parked one included), then the spell its index has active
            # here - the SpellIndex branch above. Until 0.2.8253 the spell_id lookup returned the
            # active spell directly.
            member = self._conduit.get_spell_by_spell_id(
                spell,
                self._conduit._aetheric_frame_name,
            )
            member_index = (
                member._spell_index_unless_cleaned() if member is not None else None
            )
            resolved_spell = (
                self._conduit.get_spell_by_index_id(member_index.id)
                if member_index is not None
                else None
            )

        if resolved_spell is None:
            raise RuntimeError("Could not resolve spell for ownership transfer.")

        transfer = TransferOfOwnership(
            source_conduit=self._conduit,
            target_conduit=target_conduit,
            spell=resolved_spell,
            move_creations=move_creations,
            include_dependencies=include_dependencies,
            force_unshare=force_unshare,
            invalidate_after_transfer=invalidate_after_transfer,
            mark_dependencies_dirty=mark_dependencies_dirty,
        )
        try:
            summary = dict(transfer.preflight())
            transfer.execute()
        finally:
            transfer.cleanup()
        return summary
    #endregion Ownership Transfer

    def _describe_contract(self, conduit_id: str) -> dict:
        """
        Internal

        Returns a detailed diagnostic summary of a contract established with a specific peer conduit ID.

        Args:
            conduit_id (str): id of the peer conduit whose contract you wish to examine.

        Returns:
            dict: Dictionary containing contract metadata, including spell list and permissions.

        Raises:
            RuntimeError: If the Conduit is cleaned.
            RuntimeError: If no contract is found with the given conduit ID.
        """
        with self._lock:
            contract = self._find_contract_by_id(conduit_id)
            if not contract:
                self._logger.error(
                    f"_describe_contract: no contract {conduit_id}",
                    method_name="_describe_contract",
                    owner_id=self._id, owner_display=self._display_name,
                    mask=True, groups=self._log_groups, system_groups=self._log_sysgroups,
                )
                raise RuntimeError(f"No contract found with conduit ID: {conduit_id}")

            peer_ward = contract._get_peer(self)
            peer_conduit = peer_ward._conduit
            detail_map = contract._get_detail_map(self)

            result = {
                "contract_id": contract._id,
                "peer_conduit_name": getattr(peer_conduit, "_name", "Unknown"),
                "spell_count": len(detail_map),
                "spells": [
                    {
                        "spell_id": sid,
                        "permissions": detail.permissions.name,
                    }
                    for sid, detail in detail_map.items()
                ]
            }
        return result

    def _validate_contracts_and_define(self) -> dict[str, bool]:
        """
        Internal

        Validate all active contracts attached to this conduit for symmetry and
        contracted-spell integrity.

        This ensures both sides list the same spells and that every referenced
        spell is present in the **peer's contracted spellbook view**. Contract
        validation does not consult local spell registries, because contracted
        spell availability is the authoritative signal for shared usage.

        Args:
            None

        Returns:
            dict[str, bool]: Dictionary mapping contract id to validation results (True/False).

        Contract:
            This is a best-effort integrity pass over the active contract set. It does not mutate contracts; it only
            reports whether each row has its borrowed copy. A row is one version, and a parked copy counts
            (GitHub #558): until then a link with a parked loan was reported as invalid. A link whose check fails
            is reported invalid; the call doesn't raise for it.

        Raises:
            RuntimeError: If the Conduit is cleaned.

        Threading:
            Holds this ward's lock, and each contract's lock while it walks that contract's two detail maps (the
            peer writes them); the copies are read lock-free.
        """
        results = {}
        with self._lock:
            for contract_id, contract in self._contracts.items():
                try:
                    valid = True
                    with contract._lock:
                        for ward in (contract._ward_a, contract._ward_b):
                            peer_book = contract._get_peer(ward)._conduit._spellbook
                            if any(
                                    peer_book._find_contracted_spell_by_id(spell_id, ward._id) is None
                                    and not peer_book._is_held_back(spell_id, ward._id)
                                    for spell_id in contract._get_detail_map(ward)
                            ):
                                valid = False
                                break
                    results[contract_id] = valid
                except Exception:
                    # This call reports a link's state and doesn't raise (its contract): a link whose check
                    # fails for any reason is reported invalid.
                    results[contract_id] = False
        return results


    def _validate_received_contracts(self) -> bool:
        """
        Internal

        Return whether every active contract currently validates cleanly.

        This is the boolean convenience wrapper over
        `_validate_contracts_and_define()`.

        Args:
            None

        Returns:
            bool: True if all active contracts pass validation, False otherwise.

        Raises:
            RuntimeError: If the Conduit is cleaned.
        """
        results = self._validate_contracts_and_define()
        ok = all(results.values()) if results else False
        return ok

#endregion Spellbinding API
#endregion ConduitWard
