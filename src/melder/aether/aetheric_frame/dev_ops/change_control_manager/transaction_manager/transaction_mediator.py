import threading
import time
import sys
from enum import Enum
from typing import (
    Iterable,
    Optional,
    Dict,
    List,
    Callable,
    Mapping,
    TYPE_CHECKING,
    ClassVar,
    Any,
)

from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.conflict_manager.conflict_manager import (
    ChangeControlConflictManager,
)
from melder.aether.aetheric_frame.dev_ops.devops_identity import (
    DevopsIdentity,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.strategies.transaction_strategy_builder import (
    TransactionStrategyBuilder,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeControlAdmissionResult,
    ChangeTransactionType,
)

if TYPE_CHECKING:
    from melder.utilities.synchronization.load_gate import LoadGate
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.embargo_manager.embargo_manager import (
        ChangeControlEmbargoManager,
    )
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.orchestrator import (
        ChangeControlOrchestrator,
    )
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.staged_mutation import (
        ChangeControlStagedMutation,
    )
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_manager import (
        ChangeControlTransactionManager,
    )
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
        ChangeControlTransactionRequest,
    )

class TransactionMediator(Cleanable):
    """
    Frame-local live transaction session mediator.

    Purpose:
        Own the runtime session layer that sits above immutable request/staged
        payloads. This mediator tracks same-thread recursion, root-session
        ownership, and root commit/abort finalization without replacing the
        existing request builder, embargo manager, or orchestrator.

    Contract:
        - Root sessions are keyed by admitted request id.
        - Same-thread nested work joins the active root session.
        - Cross-thread root starts are always allowed; overlap is decided by
          scope-claim acquisition at admission, not by thread arbitration.
        - A request blocked by scope overlap waits scope-locally (woken on
          claim release) and retries admission until it admits or the
          configured wait bound expires.
        - Only the outermost frame finalizes commit or abort through the
          existing orchestrator path; strategy commit deltas run after the
          session commit pipeline and before orchestrator commit, while the
          transaction still holds its scopes.
        - Every root transaction that ends leaves exactly one `ChangeRecord`
          (patch incidents_and_change_records_2026_12_15): written through the
          injected `record_change_fn` after the strategy's `on_end`, on every
          exit path, with outcome `committed`, `aborted` or `failed`. A refused
          admission, a nested leave and a session that never ends write none,
          and neither does a check (`VALIDATE`), which changes nothing.

    Threading:
        - Shared mediator state is guarded by an internal `RLock`.
        - Active execution frame stacks are stored in `threading.local()`.
        - Scope waiting blocks on the embargo manager's condition, never while
          holding the mediator lock.

    Registration:
        MELDER KERNEL - guarded. Frame-local change-control machinery: the
        Spellbook / ChangeControlManager path drives it; it is never bound or
        constructed by a user.

    Subsystem Context:
        The live session layer of the `change_control_manager` transaction
        subsystem. It sits ABOVE the immutable request/staged payloads and
        BELOW the orchestrator: `TransactionStrategyBuilder` supplies the
        per-transaction strategies, admission runs through the embargo manager's
        scope claims, and only the outermost frame finalizes through
        `_finalize_root_session` (where a strategy's `on_end` fires exactly
        once). `TransactionSession` is the per-frame record it stacks per
        thread; `ChangeControlManager` owns the surrounding admit -> stage ->
        commit flow it plugs into.

    System Context:
        The concurrency heart of DevOps change control - how the DGR keeps
        structural mutations (bind, link, cluster, transfer, notch) serialized
        without a global lock. Overlap is decided by SCOPE-CLAIM acquisition at
        admission - a blocked request waits scope-locally and retries rather
        than being arbitrated by thread - so same-thread nesting joins one root
        session while cross-thread starts contend only where their claimed
        scopes actually overlap. Strategy commit deltas run while the
        transaction still holds its scopes, which is what lets downstream
        mirrors (link edges, cluster membership) be maintained eagerly and
        race-free at the mutation site.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Frame-local live transaction session mediator. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_wait_condition",
        "_transaction_manager",
        "_conflict_manager",
        "_embargo_manager",
        "_orchestrator",
        "_devops_information_registry",
        "_max_transaction_wait_time_in_seconds",
        "_admit_request",
        "_record_change",
        "_strategy_builder",
        "_sessions_by_request_id",
        "_thread_local",
        "_load_gate",
    ]

    def __init__(
            self,
            *,
            transaction_manager: "ChangeControlTransactionManager",
            conflict_manager: "ChangeControlConflictManager",
            embargo_manager: "ChangeControlEmbargoManager",
            orchestrator: "ChangeControlOrchestrator",
            devops_information_registry: Optional[DevopsInformationRegistry],
            max_transaction_wait_time_in_seconds: float = 30.0,
            admit_request_fn: Optional[Callable[["ChangeControlTransactionRequest"], ChangeControlAdmissionResult]] = None,
            record_change_fn: Optional[Callable[[ChangeRecord], None]] = None,
            load_gate: Optional["LoadGate"] = None,
    ) -> None:
        """
        Initialize the live transaction mediator.

        Args:
            transaction_manager:
                In-flight request registry helper.
            conflict_manager:
                Conflict helper used during admission.
            embargo_manager:
                Embargo helper used by orchestrator commit/abort paths.
            orchestrator:
                Admission/commit/abort orchestration helper.
            max_transaction_wait_time_in_seconds:
                Maximum seconds a scope-blocked root start may wait for its
                claims before admission times out.
            admit_request_fn:
                Optional frame-owned admission facade. When supplied, root
                transaction admission goes through that facade instead of
                calling the orchestrator directly so manager-level policy like
                change-control disablement still applies.
            record_change_fn:
                Optional frame-owned writer of change records - the
                ChangeControlManager passes its bound `record_change`. When
                supplied, every root end writes one `ChangeRecord` through it
                (`_finalize_root_session`); a failure it raises propagates.
                None writes nothing (unit-test posture, as for
                `admit_request_fn`). Borrowed, never cleaned here.
            load_gate:
                Optional Aether-owned LoadGate (borrowed, never cleaned here).
                When supplied, every NEW-ROOT start waits for passage first:
                while a crystallizer load holds system authority, the loading
                thread passes free and all other threads park until release
                (bounded by max_transaction_wait_time_in_seconds). Nested
                same-thread joins never consult the gate. None constructs an
                ungated mediator (unit-test posture).

        Raises:
            ValueError: If required collaborators are missing.

        Returns:
            None.
        """
        super().__init__()
        if transaction_manager is None:
            raise ValueError("transaction_manager must not be None.")
        if conflict_manager is None:
            raise ValueError("conflict_manager must not be None.")
        if embargo_manager is None:
            raise ValueError("embargo_manager must not be None.")
        if orchestrator is None:
            raise ValueError("orchestrator must not be None.")
        if (
            not isinstance(max_transaction_wait_time_in_seconds, (int, float))
            or isinstance(max_transaction_wait_time_in_seconds, bool)
        ):
            raise TypeError(
                "max_transaction_wait_time_in_seconds must be a float or int."
            )
        if max_transaction_wait_time_in_seconds <= 0:
            raise ValueError(
                "max_transaction_wait_time_in_seconds must be greater than 0."
            )

        self._lock: threading.RLock = threading.RLock()
        self._wait_condition: threading.Condition = threading.Condition(self._lock)
        self._transaction_manager: ChangeControlTransactionManager = transaction_manager
        self._conflict_manager: ChangeControlConflictManager = conflict_manager
        self._embargo_manager: ChangeControlEmbargoManager = embargo_manager
        self._orchestrator: ChangeControlOrchestrator = orchestrator
        self._devops_information_registry: Optional[DevopsInformationRegistry] = (
            devops_information_registry
        )
        self._max_transaction_wait_time_in_seconds: float = float(
            max_transaction_wait_time_in_seconds
        )
        self._admit_request = admit_request_fn
        self._record_change: Optional[Callable[[ChangeRecord], None]] = record_change_fn
        self._strategy_builder: TransactionStrategyBuilder = (
            TransactionStrategyBuilder(
                transaction_manager,
                devops_information_registry,
            )
        )
        self._sessions_by_request_id: Dict[str, TransactionSession] = {}
        self._thread_local: threading.local = threading.local()
        self._load_gate: Optional["LoadGate"] = load_gate

    def cleanup(self) -> None:
        """
        Idempotently clear mediator-owned live session state.

        Contract:
            - Does not commit or abort in-flight requests implicitly.
            - Drops local session references and thread-local stacks only.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            if self._sessions_by_request_id is not None:
                for session in list(self._sessions_by_request_id.values()):
                    try:
                        # Best-effort teardown of abandoned sessions; mediator
                        # cleanup must complete even when one session resists.
                        session.cleanup()
                    except Exception:
                        pass
                self._sessions_by_request_id.clear()
            del self._sessions_by_request_id
            del self._transaction_manager
            del self._conflict_manager
            del self._embargo_manager
            del self._orchestrator
            del self._max_transaction_wait_time_in_seconds
            del self._admit_request
            del self._record_change
            del self._strategy_builder
            del self._thread_local
            del self._load_gate
            del self._wait_condition
        del self._lock

    def configure(
            self,
            *,
            max_transaction_wait_time_in_seconds: float,
    ) -> None:
        """
        Update mediator root-session policy.

        Args:
            max_transaction_wait_time_in_seconds:
                Maximum seconds a scope-blocked root start may wait for its
                claims before admission times out.

        Returns:
            None.
        """
        if (
            not isinstance(max_transaction_wait_time_in_seconds, (int, float))
            or isinstance(max_transaction_wait_time_in_seconds, bool)
        ):
            raise TypeError(
                "max_transaction_wait_time_in_seconds must be a float or int."
            )
        if max_transaction_wait_time_in_seconds <= 0:
            raise ValueError(
                "max_transaction_wait_time_in_seconds must be greater than 0."
            )
        with self._lock:
            self._max_transaction_wait_time_in_seconds = float(
                max_transaction_wait_time_in_seconds
            )

    def begin_frame(
            self,
            *,
            request: Optional["ChangeControlTransactionRequest"] = None,
            staged: Optional["ChangeControlStagedMutation"] = None,
            capabilities: Optional[Iterable[str]] = None,
            required_capabilities: Optional[Iterable[str]] = None,
    ) -> TransactionSession:
        """
        Begin one root session or join the active root session on the current thread.

        Args:
            request:
                Root admitted request for a new root session.
            staged:
                Root staged payload for a new root session.
            capabilities:
                Granted capabilities for a new root session or required
                capabilities for a nested join.
            required_capabilities:
                Explicit nested-join capability requirement. When provided, this
                is used for same-thread join checks instead of `capabilities`.

        Returns:
            TransactionSession: The active root session for this frame.

        Raises:
            RuntimeError: If nested different-root start is attempted.
            RuntimeError: If strict mode rejects a cross-thread root collision.
        """
        
        current_thread_id = threading.get_ident()
        active = self.get_active_session()
        if active is not None:
            if request is not None and request.request_id != active.request.request_id:
                raise RuntimeError(
                    "Nested root transaction is not allowed while a session is already active on this thread."
                )
            join_requirements = required_capabilities
            if join_requirements is None:
                join_requirements = capabilities
            active.join(
                thread_id=current_thread_id,
                required_capabilities=join_requirements,
            )
            self._get_stack().append(active.request.request_id)
            return active

        if request is None:
            raise ValueError(
                "request must be supplied when starting a new root transaction session."
            )
        if staged is None:
            raise ValueError(
                "staged must be supplied when starting a new root transaction session."
            )

        # NEW-ROOT starts only: while a crystallizer load holds system
        # authority, foreign threads park here (the loading thread passes
        # free). Joins above never reach this line. The wait runs on the
        # gate's own condition, never while holding the mediator lock.
        if self._load_gate is not None:
            self._load_gate.wait_for_passage(
                timeout=self._max_transaction_wait_time_in_seconds,
            )

        with self._lock:
            existing = self._sessions_by_request_id.get(request.request_id)
            if existing is not None:
                # One admitted request owns exactly one root session. Hosting
                # the same request from a second thread would silently alias
                # the session registry entry, so cross-thread re-begin fails
                # fast instead.
                raise RuntimeError(
                    "Transaction request '{0}' is already hosted by an active "
                    "root session on thread {1}.".format(
                        request.request_id,
                        existing.owner_thread_id,
                    )
                )
            session = TransactionSession(
                request=request,
                staged=staged,
                submitter_identity=None,
                owner_thread_id=current_thread_id,
                capabilities=capabilities,
            )
            self._sessions_by_request_id[request.request_id] = session
            self._register_transaction_session_locked(session)
        self._get_stack().append(request.request_id)
        return session

    def begin_transaction(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: Any,
            existing_request_id: Optional[str] = None,
            initiator_conduit_id: Optional[str] = None,
            spellbook_id: Optional[str] = None,
            conduit_ids: Optional[Iterable[str]] = None,
            scope_keys: Optional[Iterable[str]] = None,
            scope_claims: Optional[Iterable[tuple[str, str]]] = None,
            scope_hashes: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[tuple[str, str, str]]] = None,
            metadata: Optional[Dict[str, object]] = None,
            capabilities: Optional[Iterable[str]] = None,
            required_capabilities: Optional[Iterable[str]] = None,
    ) -> TransactionSession:
        """
        Route one transaction start through root-session creation or same-thread join.

        Purpose:
            Provide the first live transaction ingress surface that callers can
            use without manually building and admitting requests outside the
            mediator. This method handles:
            - identity validation
            - same-thread nested joins for one already-active local request
            - scope-local waiting and admission retry for scope-blocked starts
            - request building
            - orchestrator admission
            - root session creation

        Args:
            identity:
                Submitter identity entering the frame mutation domain.
            transaction_type:
                Requested transaction kind (enum or string).
            existing_request_id:
                Existing root request id to join for same-owner recursion.
            initiator_conduit_id:
                Optional explicit initiator id used when the submitter
                identity is not itself the conduit id that should appear on the
                request payload.
            spellbook_id:
                Optional spellbook id associated with the request.
            conduit_ids:
                Optional participating conduits.
            scope_keys:
                Optional normalized scope keys.
            scope_claims:
                Optional `(scope_key, mode)` pairs declaring per-scope claim
                modes for acquisition; unspecified keys default to exclusive.
            scope_hashes:
                Optional normalized scope hashes.
            binding_keys:
                Optional binding keys.
            contract_keys:
                Optional contract keys.
            metadata:
                Optional structured metadata.
            capabilities:
                Granted capabilities for a new root session.
            required_capabilities:
                Capability requirements for nested same-thread joins.

        Returns:
            TransactionSession: The active root session for this frame.

        Raises:
            ValueError: If `identity` is None.
            RuntimeError: If the identity doesn't support the kind, or the change isn't admitted.
            BaseException: Whatever else fails while the root session starts, unchanged, after its claims are given
                back (GitHub #564).
        """

        if identity is None:
            raise ValueError("identity must not be None.")

        transaction_name = self._normalize_transaction_name(transaction_type)
        if not identity.supports_transaction(transaction_name):
            raise RuntimeError(
                f"DevopsIdentity does not declare support for '{transaction_name}'."
            )

        current_thread_id = threading.get_ident()
        normalized_metadata: Dict[str, object] = {}
        if metadata is not None:
            normalized_metadata.update(metadata)
        normalized_metadata.setdefault("transaction_identity", identity.describe())

        if existing_request_id is not None:
            active = self._get_session_or_raise(existing_request_id)
            join_requirements = required_capabilities
            if join_requirements is None:
                join_requirements = capabilities
            # Same-thread recursion is explicit. Callers must pass the current
            # local request id when they intend to keep working inside the same
            # root transaction instead of starting a parallel root.
            active.join(
                thread_id=current_thread_id,
                required_capabilities=join_requirements,
            )
            self._get_stack().append(active.request.request_id)
            self._update_active_staged_metadata(
                session=active,
                scope_keys=scope_keys,
                binding_keys=binding_keys,
                contract_keys=contract_keys,
                metadata=normalized_metadata,
            )
            return active

        # NEW-ROOT starts only: while a crystallizer load holds system
        # authority, foreign threads park here (the loading thread passes
        # free). The explicit-join branch above never reaches this line, and
        # both start_transaction and _start_strategy_transaction funnel
        # through here, so this single check covers every strategy ingress.
        if self._load_gate is not None:
            self._load_gate.wait_for_passage(
                timeout=self._max_transaction_wait_time_in_seconds,
            )

        request = self._transaction_manager.build_request(
            request_type=transaction_type,
            initiator_conduit_id=(
                initiator_conduit_id
                if initiator_conduit_id is not None
                else identity.owner_id
            ),
            spellbook_id=spellbook_id,
            conduit_ids=conduit_ids,
            scope_keys=scope_keys,
            scope_claims=scope_claims,
            scope_hashes=scope_hashes,
            binding_keys=binding_keys,
            contract_keys=contract_keys,
            metadata=normalized_metadata,
        )
        try:
            self._admit_with_scope_wait(request)
            session = self._open_root_session(request, identity, current_thread_id, capabilities)
            self._get_stack().append(request.request_id)
        except BaseException:
            # All or nothing (GitHub #564): a start that fails after taking its claims would keep them until the
            # process ends, and every later change of those scopes would time out.
            self._withdraw_start(request.request_id)
            raise
        return session

    def _open_root_session(
            self,
            request: ChangeControlTransactionRequest,
            identity: DevopsIdentity,
            thread_id: int,
            capabilities: Optional[Iterable[str]],
    ) -> TransactionSession:
        """
        Internal

        Make the root session of an admitted request, record it and register it.

        Args:
            request: The admitted request.
            identity: The submitter's identity.
            thread_id: The thread that owns the session.
            capabilities: The capabilities granted to the session.

        Returns:
            TransactionSession: The new root session.

        Raises:
            BaseException: Whatever building or registering the session raises; the caller withdraws the start.

        Threading:
            Holds the mediator lock.
        """
        with self._lock:
            staged = self._orchestrator.get_staged(request.request_id)
            if staged is None:
                from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.staged_mutation import (
                    ChangeControlStagedMutation,
                )
                staged = ChangeControlStagedMutation.from_request(
                    request_id=request.request_id,
                    request_type=request.request_type,
                    initiator_conduit_id=request.initiator_conduit_id,
                    spellbook_id=request.spellbook_id,
                    conduit_ids=request.conduit_ids,
                    scope_keys=request.scope_keys,
                    binding_keys=request.binding_keys,
                    contract_keys=request.contract_keys,
                    metadata=request.metadata,
                )
            session = TransactionSession(
                request=request,
                staged=staged,
                submitter_identity=identity,
                owner_thread_id=thread_id,
                capabilities=capabilities,
            )
            self._sessions_by_request_id[request.request_id] = session
            self._register_transaction_session_locked(session)
        return session

    def _withdraw_start(self, request_id: str) -> None:
        """
        Internal

        Take back whatever a start that failed had made: its session, its registry entry, its admission and its claims.

        Contract:
            - Safe for a start that was never admitted, such as one that was refused or gave up waiting: every step
              does nothing then (releasing claims that aren't held only wakes the waiting starts).

        Args:
            request_id: The failed start's request id.

        Returns:
            None.

        Threading:
            The session and registry entry go under the mediator lock; the admission and claims under the
            orchestrator's and the lock table's own locks.
        """
        with self._lock:
            if self._sessions_by_request_id.pop(request_id, None) is not None:
                self._unregister_transaction_session_locked(request_id)
        self._orchestrator.abort_request(
            request_id,
            transaction_manager=self._transaction_manager,
            embargo_manager=self._embargo_manager,
        )
        self._embargo_manager.release_owner(request_id)

    def get_session_for_identity(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: Any,
    ) -> Optional[TransactionSession]:
        """
        Return the newest local session matching one identity and transaction kind.

        Purpose:
            Let a caller re-enter its own in-flight transaction (nested
            change-control ops) by finding the session it already opened for a
            given identity + transaction kind, instead of opening a second one.

        Contract:
            - Walks the CALLING THREAD's transaction stack newest-first and
              returns the first session whose submitter identity matches on both
              `owner_id` and `owner_kind` and whose request type normalizes to
              the same transaction name.
            - Thread-local: only sessions on this thread's stack are considered;
              a session opened on another thread is invisible here.
            - Read-only: opens, mutates, and closes nothing.
            - Returns None when no matching session is on the stack.

        Args:
            identity:
                Submitter identity to match (by owner_id + owner_kind).
            transaction_type:
                Transaction kind to match (normalized to a transaction name).

        Returns:
            Optional[TransactionSession]: The newest matching session, or None.

        Raises:
            ValueError: If `identity` is None.
        """

        if identity is None:
            raise ValueError("identity must not be None.")
        transaction_name = self._normalize_transaction_name(transaction_type)
        stack = self._get_stack()
        for request_id in reversed(stack):
            session = self.get_session_by_request_id(request_id)
            if session is None:
                continue
            submitter_identity = session.submitter_identity
            if submitter_identity is None:
                continue
            if submitter_identity.owner_id != identity.owner_id:
                continue
            if submitter_identity.owner_kind != identity.owner_kind:
                continue
            session_transaction_name = self._normalize_transaction_name(
                session.request.request_type,
            )
            if session_transaction_name != transaction_name:
                continue
            return session
        return None

    def update_transaction_for_identity(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: Any,
            scope_keys: Optional[Iterable[str]] = None,
            binding_keys: Optional[Iterable[tuple[str, str]]] = None,
            contract_keys: Optional[Iterable[tuple[str, str, str]]] = None,
            metadata: Optional[Dict[str, object]] = None,
    ) -> bool:
        """
        Update staged metadata for the active session matching one identity.

        Purpose:
            Give thin runtime callers a mediator-owned way to extend staged
            metadata for an already-active transaction without reaching through
            to `ChangeControlManager` directly.

        Contract:
            - Returns `False` when no matching session is active.
            - Delegates staged metadata and embargo extension through the same
              internal path used for same-thread join widening.
            - Does not create or end sessions.
            - A widening into a scope key another request holds is refused
              (`ChangeControlEmbargoManager.extend_embargoes`, 0.2.8327, GitHub
              #361): the RuntimeError propagates and no key is claimed.

        Args:
            identity:
                Submitter identity that owns the active transaction.
            transaction_type:
                Transaction kind whose active session should be updated.
            scope_keys:
                Optional additional normalized scope keys.
            binding_keys:
                Optional additional binding keys.
            contract_keys:
                Optional additional contract keys.
            metadata:
                Optional metadata merged into the staged request.

        Returns:
            bool:
                `True` when an active matching session was found and updated,
                otherwise `False`.

        Raises:
            ValueError: If `identity` is None.
            RuntimeError: If another request holds one of the widened scope
                keys; nothing is claimed.
        """
        
        if identity is None:
            raise ValueError("identity must not be None.")
        session = self.get_session_for_identity(
            identity=identity,
            transaction_type=transaction_type,
        )
        if session is None:
            return False
        self._update_active_staged_metadata(
            session=session,
            scope_keys=scope_keys,
            binding_keys=binding_keys,
            contract_keys=contract_keys,
            metadata=metadata,
        )
        return True

    def start_transaction(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: ChangeTransactionType,
            metadata: Optional[Dict[str, object]] = None,
    ) -> TransactionSession:
        """
        Start one high-level transaction for an explicit transaction type.

        Purpose:
            Callers already know exactly which transaction they are opening, so
            they pass the ChangeTransactionType member directly. The mediator
            does no normalization, coercion, or allow-list guarding: the enum is
            the type, and the strategy registry decides what is actionable.
        """
        return self._start_strategy_transaction(
            identity=identity,
            transaction_type=transaction_type,
            metadata=dict(metadata) if metadata is not None else {},
        )

    def end_transaction_for_identity(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: Any,
    ) -> TransactionSession:
        """
        End one high-level transaction by identity and transaction kind.

        Purpose:
            Close the caller's own in-flight transaction without threading the
            request id back through the call site - the identity + kind locate
            the session opened earlier on this thread.

        Contract:
            - Resolves the session via `get_session_for_identity` (thread-local,
              newest-first); raises when no matching session is active.
            - Derives success from the ambient exception state: the end counts
              as successful only when no exception is in flight
              (`sys.exc_info()` is clear) AND the session is not marked
              ABORT_ONLY.
            - Delegates the actual close to `end_transaction_by_request_id`;
              strategy `on_end` is NOT dispatched here (it fires exactly once
              per ROOT end from `_finalize_root_session`, on every exit path).

        Args:
            identity:
                Submitter identity whose active session is closed.
            transaction_type:
                Expected transaction kind, asserted during the close.

        Returns:
            TransactionSession: The session whose frame was ended.

        Raises:
            RuntimeError: If no active session matches this identity/kind.
        """

        session = self.get_session_for_identity(
            identity=identity,
            transaction_type=transaction_type,
        )
        if session is None:
            raise RuntimeError("No active transaction session exists for this identity.")
        exc_type, _exc, _tb = sys.exc_info()
        success = exc_type is None and session.status != TransactionSession.STATUS_ABORT_ONLY
        # Strategy on_end now dispatches from _finalize_root_session (exactly
        # once per ROOT end, every exit path). Dispatching here as well would
        # double-fire it - and the old here-only dispatch also fired on nested
        # leaves, which no coordination strategy may rely on.
        return self.end_transaction_by_request_id(
            session.request.request_id,
            expected_type=transaction_type,
            success=success,
        )

    def get_session_by_request_id(
            self,
            request_id: str,
    ) -> Optional[TransactionSession]:
        """
        Return one live session by request id, if present.

        Contract:
            - Validates that `request_id` is a non-empty string.
            - Reads the session registry under the mediator lock.
            - Cross-thread readable: unlike the stack-based lookups, this reaches
              any registered session regardless of which thread opened it.
            - Returns None when no session is registered under the id.

        Args:
            request_id:
                Non-empty request id to look up.

        Returns:
            Optional[TransactionSession]: The registered session, or None.

        Raises:
            TypeError: If `request_id` is not a string.
            ValueError: If `request_id` is empty or whitespace.

        Threading:
            Holds the mediator lock for the registry read.
        """

        if not isinstance(request_id, str):
            raise TypeError("request_id must be a string.")
        if not request_id.strip():
            raise ValueError("request_id must not be empty.")
        with self._lock:
            return self._sessions_by_request_id.get(request_id)

    def end_transaction(
            self,
            *,
            expected_type: Optional[Any] = None,
            success: bool = True,
    ) -> TransactionSession:
        """
        End the active transaction frame for the current thread.

        Args:
            expected_type:
                Optional transaction kind assertion for the active root request.
            success:
                Whether the current frame exited successfully.

        Returns:
            TransactionSession: The session whose frame was ended.
        """
        
        session = self.get_active_session()
        if session is None:
            raise RuntimeError("No active transaction session exists on this thread.")
        if expected_type is not None:
            expected_name = self._normalize_transaction_name(expected_type)
            active_name = self._normalize_transaction_name(
                session.request.request_type
            )
            if active_name != expected_name:
                raise RuntimeError(
                    "Active transaction session does not match the requested type."
                )
        return self.end_frame(success=success)

    def end_transaction_by_request_id(
            self,
            request_id: str,
            *,
            expected_type: Optional[Any] = None,
            success: bool = True,
    ) -> TransactionSession:
        """
        End one specific active transaction frame identified by request id.

        Purpose:
            The single close primitive every other end path funnels through: it
            pops one frame of a (possibly nested) transaction and, when the last
            frame leaves, finalizes and unregisters the root session.

        Contract:
            - Only the OWNER THREAD that opened the session may end it (raises
              otherwise).
            - Optionally asserts the active request type matches `expected_type`.
            - Pops the request id from this thread's stack; a `success=False`
              leave marks the whole session ABORT_ONLY so the root cannot commit.
            - Decrements session depth via `leave()`. On a NESTED leave
              (remaining depth > 0) it returns immediately without finalizing.
            - On the ROOT leave (depth reaches 0) it runs
              `_finalize_root_session` (where strategy `on_end` fires exactly
              once), then - in a finally, under the mediator lock - unregisters
              the session, drops it from the registry, and notifies all waiters.

        Args:
            request_id:
                Request id of the frame to end.
            expected_type:
                Optional transaction-kind assertion for the frame.
            success:
                False marks the session abort-only before leaving.

        Returns:
            TransactionSession: The session whose frame was ended.

        Raises:
            RuntimeError: If the session is missing, the caller is not the owner
                thread, or the active type does not match `expected_type`.

        Threading:
            Owner-thread only. Root finalization holds the mediator lock to
            unregister and wake waiters.
        """

        session = self._get_session_or_raise(request_id)
        current_thread_id = threading.get_ident()
        if session.owner_thread_id != current_thread_id:
            raise RuntimeError(
                "Only the owner thread may end an active transaction session."
            )
        if expected_type is not None:
            expected_name = self._normalize_transaction_name(expected_type)
            active_name = self._normalize_transaction_name(
                session.request.request_type
            )
            if active_name != expected_name:
                raise RuntimeError(
                    "Active transaction session does not match the requested type."
                )
        self._remove_request_id_from_stack(request_id)
        if not success:
            session.mark_abort_only("Nested transaction frame exited with failure.")
        remaining_depth = session.leave()
        if remaining_depth > 0:
            return session
        after_release: List[Callable[[], None]] = []
        try:
            after_release = self._finalize_root_session(session)
        finally:
            with self._lock:
                self._unregister_transaction_session_locked(request_id)
                self._sessions_by_request_id.pop(request_id, None)
                self._wait_condition.notify_all()
        # Only a committed root has any: they run with its claims released and its session gone (GitHub #592).
        for callback in after_release:
            callback()
        return session

    def end_frame(self, *, success: bool = True) -> TransactionSession:
        """
        End the current execution frame and finalize the root session if outermost.

        Args:
            success:
                Whether the current frame exited successfully.

        Returns:
            TransactionSession: The session that owned the exiting frame.

        Raises:
            RuntimeError: If no active session exists on the current thread.
            Exception: Propagates commit pipeline failures after abort cleanup.
        """
        
        stack = self._get_stack()
        if not stack:
            raise RuntimeError("No active transaction session exists on this thread.")
        request_id = stack.pop()
        session = self._get_session_or_raise(request_id)
        if not success:
            session.mark_abort_only("Nested transaction frame exited with failure.")
        remaining_depth = session.leave()
        if remaining_depth > 0:
            return session
        after_release: List[Callable[[], None]] = []
        try:
            after_release = self._finalize_root_session(session)
        finally:
            with self._lock:
                self._unregister_transaction_session_locked(request_id)
                self._sessions_by_request_id.pop(request_id, None)
                self._wait_condition.notify_all()
        # Only a committed root has any: they run with its claims released and its session gone (GitHub #592).
        for callback in after_release:
            callback()
        return session

    def mark_active_session_abort_only(
            self,
            *,
            reason: str,
            error: Optional[BaseException] = None,
    ) -> None:
        """
        Mark the current active session abort-only on the current thread.

        Purpose:
            Poison the in-flight transaction so its eventual root end can only
            roll back, never commit - used when a caller detects a failure it
            wants to survive to finalization rather than raise immediately.

        Contract:
            - Targets the ACTIVE (top-of-stack) session on the calling thread;
              raises when none is open.
            - Delegates to `session.mark_abort_only`, recording the reason and
              optional causing error; the flag is sticky - once abort-only, the
              root cannot commit regardless of later successful leaves.

        Args:
            reason:
                Human-readable justification recorded on the session.
            error:
                Optional causing exception to attach.

        Returns:
            None.

        Raises:
            RuntimeError: If no active session exists on this thread.
        """

        session = self.get_active_session()
        if session is None:
            raise RuntimeError("No active transaction session exists on this thread.")
        session.mark_abort_only(reason, error)

    def get_active_session(self) -> Optional[TransactionSession]:
        """
        Return the active session for the current thread, if any.

        Contract:
            The active session is the TOP of this thread's transaction stack -
            the innermost frame the calling thread has open. Reads the
            thread-local stack and resolves the id in the registry under the
            mediator lock; returns None when this thread has no frame open. A
            session active on another thread is not returned.

        Returns:
            Optional[TransactionSession]: The innermost active session on this
                thread, or None.

        Threading:
            Holds the mediator lock for the registry read.
        """

        stack = self._get_stack()
        if not stack:
            return None
        request_id = stack[-1]
        with self._lock:
            return self._sessions_by_request_id.get(request_id)

    def get_active_request(self) -> Optional["ChangeControlTransactionRequest"]:
        """
        Return the active root request for the current thread, if any.
        """
        
        session = self.get_active_session()
        if session is None:
            return None
        return session.request

    def has_active_session(self) -> bool:
        """
        Return whether the current thread has an active session frame.
        """
        
        return self.get_active_session() is not None

    def describe(self) -> dict:
        """
        Return a detached diagnostic snapshot of mediator state.

        Contract:
            Read under the mediator lock; returns plain values only (no live
            session objects), so the snapshot is safe to log or serialize - the
            configured max wait time, the count of registered sessions, and a
            sorted tuple of their request ids. Cross-thread: reflects every
            registered session, not just this thread's.

        Returns:
            dict: {"max_transaction_wait_time_in_seconds",
                "active_session_count", "request_ids"} - a detached diagnostic
                view.

        Threading:
            Holds the mediator lock for a consistent snapshot.
        """

        with self._lock:
            return {
                "max_transaction_wait_time_in_seconds": (
                    self._max_transaction_wait_time_in_seconds
                ),
                "active_session_count": len(self._sessions_by_request_id),
                "request_ids": tuple(sorted(self._sessions_by_request_id.keys())),
            }

    def _finalize_root_session(self, session: TransactionSession) -> List[Callable[[], None]]:
        """
        Commit or abort one root session through the existing orchestrator path.

        Contract:
            - Strategy `on_end` dispatches from the finally block, so it fires
              EXACTLY ONCE per root session end on every exit path (commit,
              abort, or commit-pipeline failure). This is the reliability law
              coordination strategies depend on: a strategy that froze runtime
              gates in `on_start` (e.g. the notch conduit-lineage freeze, the
              unelect leader freeze) is guaranteed its reopen. Before the
              notch_conduit_gate_freeze_2026_07_12 patch this dispatch lived
              only on the identity-end and start-failure paths, so plain
              `end_transaction` callers leaked their freeze on success.
            - One `ChangeRecord` is written after `on_end`, on every exit path
              (patch incidents_and_change_records_2026_12_15; invariant 6), in
              a nested finally so a record failure never skips `on_end`. Its
              outcome is fixed by the branch that completed: `committed` once
              the orchestrator committed (also when `on_end` raises after it -
              the change stands); `aborted` once an abort-only session's
              rollback completed; `failed` when the commit pipeline, the
              strategy delta or the orchestrator commit raised and the session
              was rolled back, or when the abort path itself raised.
            - A record-write failure propagates (the mediator holds no logger,
              and a silent loss would break the one-record-per-end law); with
              an error already in flight it chains over it, as `on_end`'s does.

        Returns:
            List[Callable[[], None]]: What the session registered to run after its claims' release, for a committed
            root only (GitHub #592); the caller runs it once the session is unregistered. Empty otherwise.
        """
        # Holds until a branch completes: an exit that raises before that is a failed change.
        outcome = ChangeRecord.OUTCOME_FAILED
        try:
            if session.status == TransactionSession.STATUS_ABORT_ONLY:
                session.run_abort_pipeline()
                session.mark_aborted()
                self._orchestrator.abort_request(
                    session.request.request_id,
                    transaction_manager=self._transaction_manager,
                    embargo_manager=self._embargo_manager,
                )
                outcome = ChangeRecord.OUTCOME_ABORTED
                return []

            session.mark_committing()
            try:
                session.run_commit_pipeline()
                self._apply_strategy_commit_delta(session)
                self._orchestrator.commit_request(
                    session.request.request_id,
                    transaction_manager=self._transaction_manager,
                    embargo_manager=self._embargo_manager,
                )
            except BaseException as exc:
                # An interrupt rolls the commit back as well, or the claims would stay held (0.2.8357, GitHub #483).
                session.mark_abort_only("Commit pipeline failed.", exc)
                session.run_abort_pipeline()
                session.mark_aborted()
                self._orchestrator.abort_request(
                    session.request.request_id,
                    transaction_manager=self._transaction_manager,
                    embargo_manager=self._embargo_manager,
                )
                raise
            else:
                session.mark_committed()
                outcome = ChangeRecord.OUTCOME_COMMITTED
        finally:
            try:
                self._dispatch_strategy_on_end(session)
            finally:
                # Runs even when on_end raises: every root end of a change leaves its record.
                self._write_change_record(session, outcome)
        return session.take_after_release()

    def _write_change_record(self, session: TransactionSession, outcome: str) -> None:
        """
        Write the change record of one root end through the injected writer.

        Purpose:
            The single seam between the mediator and the ChangeControlManager's
            change-record queue: `_finalize_root_session` calls it once per
            root end, after `on_end`.

        Contract:
            - No writer (`record_change_fn=None`): writes nothing.
            - A check (`VALIDATE`) writes nothing: a record stands for a change,
              and a check of the Book, or a late bind's compile inside one,
              changes nothing.
            - Otherwise builds the record from the session
              (`_change_record_for`) and hands it to the writer; whatever the
              writer raises propagates.
            - No mediator lock is held here (the close primitives unregister
              the session only after finalization), so the writer may take its
              own leaf lock.

        Args:
            session:
                The root session that ended.
            outcome:
                `ChangeRecord.OUTCOME_COMMITTED`, `OUTCOME_ABORTED` or
                `OUTCOME_FAILED`.

        Returns:
            None.

        Raises:
            Exception: Whatever building the record or the writer raises (a
                cleaned ChangeControlManager raises RuntimeError).
        """
        if self._record_change is None:
            return
        # A check changes nothing, so it leaves no change record (GitHub #531).
        if session.request.request_type is ChangeTransactionType.VALIDATE:
            return
        self._record_change(self._change_record_for(session, outcome))

    def _change_record_for(self, session: TransactionSession, outcome: str) -> ChangeRecord:
        """
        Build the change record of one root end from the session alone.

        Contract:
            - change_id: the request id; change_type: the request type's
              lowercase name (`bind`, `notch`, ...); spellbook_id and
              conduit_ids: the request's.
            - initiator_kind / initiator_id: the live submitter identity's
              `owner_kind` / `owner_id` (as `on_end` reads it), None for a
              session with no identity (`begin_frame`).
            - spell_id, spell_index_id (or, when absent, `index_id`, the key
              the contract verbs use) and why (`change_reason`, the notch's)
              come from the staged metadata, which merges every join's;
              `_metadata_text` keeps only non-empty str values.
            - recorded_at: `time.time()` now - the clock of the request's
              `created_at`.

        Args:
            session:
                The root session that ended.
            outcome:
                The record's outcome.

        Returns:
            ChangeRecord: The record.

        Raises:
            RuntimeError: If the submitter identity was cleaned before its
                root ended (it is read live).
            ValueError: If the outcome is not one of the three.
        """
        request = session.request
        metadata = session.staged.metadata
        identity = session.submitter_identity
        return ChangeRecord(
            change_id=request.request_id,
            change_type=self._normalize_transaction_name(request.request_type),
            initiator_kind=identity.owner_kind if identity is not None else None,
            initiator_id=identity.owner_id if identity is not None else None,
            spellbook_id=request.spellbook_id,
            conduit_ids=request.conduit_ids,
            spell_id=self._metadata_text(metadata, "spell_id"),
            spell_index_id=(
                self._metadata_text(metadata, "spell_index_id") or self._metadata_text(metadata, "index_id")
            ),
            why=self._metadata_text(metadata, "change_reason"),
            outcome=outcome,
            recorded_at=time.time(),
        )

    @staticmethod
    def _metadata_text(metadata: Mapping[str, object], key: str) -> Optional[str]:
        """
        Read one text value from transaction metadata.

        Contract:
            - Metadata values are untyped (`Dict[str, Any]` on the request and
              the staged mutation), so only a non-empty str is returned; any
              other value - absent, None, empty, a number - gives None.

        Args:
            metadata:
                The staged mutation's metadata.
            key:
                The key to read.

        Returns:
            Optional[str]: The value, or None.
        """
        value = metadata.get(key)
        if isinstance(value, str) and value:
            return value
        return None

    def _dispatch_strategy_on_end(self, session: TransactionSession) -> None:
        """
        Dispatch the owning strategy's `on_end` for one ending root session.

        Purpose:
            Make strategy end-side coordination (gate reopens, freeze
            teardown) as reliable as claim release: called from
            `_finalize_root_session`'s finally, it runs once per root end
            regardless of how the session exited.

        Contract:
            - Skips silently when the session has no submitter identity (raw
              `begin_frame` sessions) or when no strategy family is
              registered for the request type - mirroring
              `_apply_strategy_commit_delta`.
            - `on_end` failures propagate loudly; when a commit/abort
              exception is already in flight, the `on_end` error chains over
              it (context preserved) - a freeze left closed must never be
              silent.

        Args:
            session:
                Root session being finalized.

        Returns:
            None.
        """
        identity = session.submitter_identity
        if identity is None:
            return
        transaction_name = self._normalize_transaction_name(
            session.request.request_type
        )
        try:
            self._strategy_builder.resolve(transaction_name)
        except NotImplementedError:
            return
        self._strategy_builder.on_end(
            transaction_type=transaction_name,
            identity=identity,
            metadata=dict(session.request.metadata),
        )

    def _apply_strategy_commit_delta(self, session: TransactionSession) -> None:
        """
        Apply the owning strategy's registry commit delta for one root session.

        Purpose:
            Make transactions the maintainers of mirrored registry truth:
            after the session commit pipeline succeeds and before the
            orchestrator releases the transaction's scope claims, the family
            strategy applies its registry delta and stamps last-reported fact
            records.

        Contract:
            - Runs while the transaction still holds its scopes, so deltas are
              race-free against overlapping writers by construction.
            - Skips silently when the session has no submitter identity (raw
              `begin_frame` sessions) or when no strategy family is registered
              for the request type.
            - Delta failures propagate and poison the commit exactly like
              commit-hook failures.

        Args:
            session:
                Root session being committed.

        Returns:
            None.
        """
        identity = session.submitter_identity
        if identity is None:
            return
        transaction_name = self._normalize_transaction_name(
            session.request.request_type
        )
        try:
            self._strategy_builder.resolve(transaction_name)
        except NotImplementedError:
            return
        self._strategy_builder.apply_commit_delta(
            transaction_type=transaction_name,
            identity=identity,
            staged=session.staged,
        )

    def _get_stack(self) -> List[str]:
        """
        Return the thread-local request-id stack for the current thread.
        """
        try:
            stack = self._thread_local.request_stack
        except AttributeError:
            stack = []
            self._thread_local.request_stack = stack
        return stack

    def _admit_with_scope_wait(
            self,
            request: "ChangeControlTransactionRequest",
    ) -> ChangeControlAdmissionResult:
        """
        Admit one request, waiting scope-locally while claims are blocked.

        Purpose:
            Own the pending model for root starts: a request rejected for
            scope overlap waits on the lock table's release condition and
            retries admission until it admits or the configured wait bound
            expires.

        Contract:
            - Admission attempts route through the frame-owned facade when one
              was supplied, so manager-level policy (change-control
              disablement) still applies.
            - Only rejections that carry blocking-scope evidence are waitable;
              any other rejection raises immediately.
            - The mediator lock is never held while waiting.
            - Timeout raises `RuntimeError` naming the blocking scope keys and
              holder request ids from the last rejection.

        Args:
            request:
                Built immutable request to admit.

        Returns:
            ChangeControlAdmissionResult: The successful admission result.

        Raises:
            RuntimeError: On non-waitable denial or on scope-wait timeout.
        """
        deadline = time.monotonic() + self._max_transaction_wait_time_in_seconds
        while True:
            if self._admit_request is not None:
                admission = self._admit_request(request)
            else:
                admission = self._orchestrator.admit_request(
                    request,
                    transaction_manager=self._transaction_manager,
                    conflict_manager=self._conflict_manager,
                    embargo_manager=self._embargo_manager,
                )
            if admission.admitted:
                return admission
            waitable = bool(admission.embargoes)
            remaining = deadline - time.monotonic()
            if not waitable or remaining <= 0:
                details: List[str] = []
                if admission.conflicts:
                    details.append(f"holders={admission.conflicts}")
                if admission.embargoes:
                    details.append(f"blocking_scopes={admission.embargoes}")
                detail_msg = (
                    "; ".join(details) if details else "no blocking metadata available"
                )
                if waitable:
                    raise RuntimeError(
                        "[TRANSACTION_MEDIATOR] Timed out waiting for blocked "
                        f"scopes (reasons={admission.reasons}). {detail_msg}"
                    )
                raise RuntimeError(
                    "[TRANSACTION_MEDIATOR] Change-control admission denied "
                    f"(reasons={admission.reasons}). {detail_msg}"
                )
            # Wait in bounded slices: a release notification that lands in the
            # narrow window between this admission attempt and the wait would
            # otherwise be missed until the full deadline; slicing caps that
            # worst case at one second per retry.
            self._embargo_manager.wait_for_release(timeout=min(remaining, 1.0))

    def _remove_request_id_from_stack(self, request_id: str) -> None:
        """
        Remove the most recent occurrence of one request id from the thread stack.
        """
        stack = self._get_stack()
        for index in range(len(stack) - 1, -1, -1):
            if stack[index] == request_id:
                del stack[index]
                return
        raise RuntimeError(
            "Active transaction request id is not present on this thread stack."
        )

    def _update_active_staged_metadata(
            self,
            *,
            session: TransactionSession,
            scope_keys: Optional[Iterable[str]],
            binding_keys: Optional[Iterable[tuple[str, str]]],
            contract_keys: Optional[Iterable[tuple[str, str, str]]],
            metadata: Optional[Dict[str, object]],
    ) -> None:
        """
        Extend staged metadata for the current root request after a same-thread join.
        """
        request_id = session.request.request_id
        normalized_scope_keys = tuple(scope_keys) if scope_keys is not None else None
        normalized_binding_keys = tuple(binding_keys) if binding_keys is not None else None
        normalized_contract_keys = tuple(contract_keys) if contract_keys is not None else None
        updated = self._orchestrator.update_staged(
            request_id,
            scope_keys=normalized_scope_keys,
            binding_keys=normalized_binding_keys,
            contract_keys=normalized_contract_keys,
            metadata=metadata,
        )
        if not updated:
            return
        staged = self._orchestrator.get_staged(request_id)
        if staged is None:
            return
        with session._lock:
            session._staged = staged
        scope_key_values = self._embargo_manager.collect_scope_keys_from_staged(staged)
        if scope_key_values:
            self._embargo_manager.extend_embargoes(
                owner_request_id=request_id,
                scope_keys=scope_key_values,
                reason_tag=(
                    staged.request_type.wire_value
                    if isinstance(staged.request_type, ChangeTransactionType)
                    else (
                        staged.request_type.value
                        if hasattr(staged.request_type, "value")
                        else str(staged.request_type)
                    )
                ),
            )

    def _get_session_or_raise(self, request_id: str) -> TransactionSession:
        """
        Resolve one session by request id or raise if missing.
        """
        with self._lock:
            session = self._sessions_by_request_id.get(request_id)
        if session is None:
            raise RuntimeError("Active transaction session could not be resolved.")
        return session

    def _register_transaction_session_locked(
            self,
            session: TransactionSession,
    ) -> None:
        """
        Register one live root session in the dev-ops information registry.

        Caller contract:
            The mediator lock must already be held.
        """
        registry = self._devops_information_registry
        if registry is None:
            return
        identity_keys = set()
        submitter_identity = session.submitter_identity
        if submitter_identity is not None:
            identity_keys.add(
                (submitter_identity.owner_kind, submitter_identity.owner_id)
            )
        registry.register_transaction(
            transaction_id=session.request.request_id,
            transaction_object=session,
            transaction_type=self._normalize_transaction_name(
                session.request.request_type,
            ),
            identity_keys=identity_keys,
            scope_keys=session.request.scope_keys,
        )

    def _unregister_transaction_session_locked(self, request_id: str) -> None:
        """
        Remove one live root session from the dev-ops information registry.

        Caller contract:
            The mediator lock must already be held.
        """
        registry = self._devops_information_registry
        if registry is None:
            return
        registry.unregister_transaction(request_id)

    @staticmethod
    def _normalize_transaction_name(transaction_type: Any) -> str:
        """
        Normalize one transaction type value into a lowercase string name.
        """
        value = transaction_type
        if not isinstance(transaction_type, str):
            if isinstance(transaction_type, Enum):
                value = transaction_type.value
            else:
                try:
                    value = transaction_type.value
                except AttributeError as exc:
                    raise TypeError(
                        "transaction_type must be a string-like value."
                    ) from exc
        if not isinstance(value, str):
            raise TypeError("transaction_type must be a string-like value.")
        normalized_value = value.strip().lower()
        if not normalized_value:
            raise ValueError("transaction_type must not be empty.")
        return normalized_value

    def _start_strategy_transaction(
            self,
            *,
            identity: DevopsIdentity,
            transaction_type: ChangeTransactionType,
            metadata: Dict[str, object],
    ) -> TransactionSession:
        """
        Resolve and start one strategy-owned transaction.

        Contract:
            - Joins the thread's active session of the same identity and kind,
              when there is one; the strategy starts nothing then.
            - Otherwise admits the request, and then runs the strategy's
              `on_start`. When that raises, the transaction ends as failed
              before the error goes on, so that `on_end` opens again what
              `on_start` has closed. That goes for an interrupt such as
              KeyboardInterrupt too (0.2.8357, GitHub #483): a notch waits here
              for the running melds, and until then a Ctrl+C in that wait left
              the gates closed for good and the claims held.

        Args:
            identity: The submitter's identity.
            transaction_type: The kind of the change.
            metadata: The caller's metadata, which the strategy plans with.

        Returns:
            TransactionSession: The session that was joined or started.

        Raises:
            RuntimeError: When the change is not admitted, or its strategy
                refuses the start.
            BaseException: Whatever else `on_start` raises, unchanged.
        """
        
        active = self.get_session_for_identity(
            identity=identity,
            transaction_type=transaction_type,
        )
        if active is not None:
            active.join(
                thread_id=threading.get_ident(),
                required_capabilities=None,
            )
            self._get_stack().append(active.request.request_id)
            return active

        bind_request = self._strategy_builder.build_start_plan(
            transaction_type=transaction_type,
            identity=identity,
            metadata=metadata,
        )
        session = self.begin_transaction(
            identity=identity,
            transaction_type=transaction_type,
            initiator_conduit_id=bind_request["initiator_conduit_id"],
            spellbook_id=bind_request["spellbook_id"],
            conduit_ids=bind_request["conduit_ids"],
            scope_keys=bind_request["scope_keys"],
            scope_claims=bind_request.get("scope_claims"),
            scope_hashes=bind_request["scope_hashes"],
            binding_keys=bind_request["binding_keys"],
            contract_keys=bind_request["contract_keys"],
            metadata=bind_request["metadata"],
            capabilities=bind_request.get("granted_capabilities"),
            required_capabilities=bind_request.get("required_capabilities"),
        )
        try:
            self._strategy_builder.on_start(
                transaction_type=transaction_type,
                identity=identity,
                metadata=dict(bind_request["metadata"]),
            )
            return session
        except BaseException:
            session.mark_abort_only(
                f"{transaction_type.wire_value} transaction start strategy failed.",
            )
            # end_transaction_by_request_id finalizes the root session, and
            # _finalize_root_session dispatches strategy on_end in its finally
            # - so a failed on_start (e.g. a gate-freeze drain timeout) still
            # gets its reopen without an explicit second dispatch here.
            self.end_transaction_by_request_id(
                session.request.request_id,
                expected_type=transaction_type,
                success=False,
            )
            raise
