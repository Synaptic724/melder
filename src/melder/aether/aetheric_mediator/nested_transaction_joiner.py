"""
Nested transactions on the Aetheric Mediator plane (GitHub #382, 0.2.8341).

Dependency-free beyond the standard library and this package by design: the plane is constructed before any
`AethericFrame` exists, so nothing here may import `melder.aether` outside `aetheric_mediator`.
"""

from typing import TYPE_CHECKING, Any, Mapping, Optional

from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.aether.aetheric_mediator.admission_orchestrator import AdmissionOrchestrator
    from melder.aether.aetheric_mediator.claim_table import ClaimTable
    from melder.aether.aetheric_mediator.identity import Identity
    from melder.aether.aetheric_mediator.strategy_builder import StrategyBuilder
    from melder.aether.aetheric_mediator.transaction_session import TransactionSession
    from melder.aether.aetheric_mediator.transaction_type import TransactionType


class NestedTransactionJoiner(Cleanable):
    """
    Join one call to an open session and claim the call's plan into that session's identity.

    Purpose:
        The plane's nesting rules, in an object of their own (GitHub #382, 0.2.8341; the owner's direction of
        2026-12-19 to model them on the frame-level DevOps mediator, with each responsibility in its own class).
        `Mediator.begin` decides WHICH open session a call joins - the one its `existing_request_id` names, or the
        caller's own identity's session on its thread - and hands the join here. The frame-level counterparts are
        `TransactionMediator._start_strategy_transaction`'s join of `get_session_for_identity`, the
        `existing_request_id` join of `TransactionMediator.begin_transaction`, and
        `TransactionMediator._update_active_staged_metadata` with `EmbargoManager.extend_embargoes`. The code is the
        plane's own; only the responsibilities are copied, and the two systems share no object.

    Contract:
        - The strategy plans the nested call first, so an unregistered type raises KeyError before anything changes.
        - `TransactionSession.join` then raises the outer session's depth. It refuses another thread and any status
          but OPEN: a session belongs to its thread, as an identity does (`Identity`).
        - `AdmissionOrchestrator.extend` claims the plan into the outer session's identity, never waiting: scopes the
          identity covers are skipped, free scopes are added, and another holder's claim - or an upgrade of the
          identity's own weaker claim - refuses the call at once.
        - Refused: the depth goes back down and a RuntimeError names the nested call, the session's request and the
          blocking evidence; nothing else changed. The depth also goes back down when the extension itself raises
          (a plane torn down meanwhile), so the outer session can still end at depth 0.
        - No strategy `on_start` or `on_end` runs for a joined call. Its added claims live with the outer session
          and are released at its end, with the rest of its identity's claims.
        - Different from the frame-level mediator by design: a claim belongs to the identity (there, to the
          request); a stronger mode on a scope already held is refused (there, `extend_embargoes` skips a scope its
          request already holds, whatever the mode); every join claims its plan (there, only an explicit
          `existing_request_id` join extends - a same-identity, same-type join claims nothing); and a same-identity
          join does not need the same transaction type (there, it does).

    Owned State:
        Nothing of its own. It BORROWS the plane's strategy registry, admission orchestrator and claim table; the
        `Mediator` owns those three and this joiner.

    Threading:
        Stateless between calls. Each `join` runs on the calling thread, which must own the outer session; the
        extension takes the admission lock, then the claim table's condition - the plane's one lock order - and
        never parks.

    Lifecycle / Cleanup:
        `Cleanable`. Built by `Mediator.__init__` and cleaned first by `Mediator.cleanup` (borrowers before owners):
        cleanup drops the three borrowed references and cleans none of them.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Joins a nested call to an open session on its thread and claims the call's scopes into
        the session's identity, refusing at once on conflict.
    """

    __slots__ = Cleanable.__slots__ + ["_strategy_builder", "_orchestrator", "_claim_table"]

    def __init__(
            self,
            *,
            strategy_builder: StrategyBuilder,
            orchestrator: AdmissionOrchestrator,
            claim_table: ClaimTable,
    ) -> None:
        """
        Build the joiner over the plane's own registry, admission and claim table.

        Args:
            strategy_builder: The plane's strategy registry, borrowed - it plans each nested call.
            orchestrator: The plane's admission orchestrator, borrowed - it extends the outer session's claims.
            claim_table: The plane's claim table, borrowed - the orchestrator extends claims in it.

        Returns:
            None.
        """
        super().__init__()
        self._strategy_builder: StrategyBuilder = strategy_builder
        self._orchestrator: AdmissionOrchestrator = orchestrator
        self._claim_table: ClaimTable = claim_table

    def cleanup(self) -> None:
        """
        Idempotently drop the three borrowed references, cleaning none of them.

        Contract:
            Called by `Mediator.cleanup` before it cleans the registry, the orchestrator and the claim table, which
            it owns. A join after cleanup raises RuntimeError.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        del self._strategy_builder
        del self._orchestrator
        del self._claim_table

    def join(
            self,
            *,
            outer: TransactionSession,
            transaction_type: TransactionType,
            submitter: Identity,
            metadata: Optional[Mapping[str, Any]],
    ) -> TransactionSession:
        """
        Public API

        Join `outer` for one nested call and claim the call's plan into `outer`'s identity.

        Args:
            outer: The open session the call works under - on the calling thread.
            transaction_type: The nested call's vocabulary member.
            submitter: The nested call's identity - `outer`'s own, or another nested explicitly.
            metadata: The nested call's strategy inputs.

        Returns:
            TransactionSession: `outer`, one level deeper. The caller ends its part with `leave()` and commits or
                fails only when that returns 0, which a nested call's `leave()` never does.

        Raises:
            KeyError: If no strategy is registered for `transaction_type`.
            RuntimeError: If the joiner is cleaned, `outer` belongs to another thread or is not OPEN, or the
                extension is refused - the message carries the blocking evidence.
        """
        self.check_cleaned()
        strategy = self._strategy_builder.resolve(transaction_type)
        plan = strategy.build_start_plan(submitter=submitter, metadata=dict(metadata or {}))
        outer.join()
        try:
            verdict = self._orchestrator.extend(
                holder=outer.holder, requested=plan, claim_table=self._claim_table,
            )
        except BaseException:
            # Put the depth back before the error leaves: the outer session must
            # still be able to reach depth 0 and end.
            outer.leave()
            raise
        if not verdict.admitted:
            outer.leave()
            refusal = "nested {0} by {1} inside request {2} was refused: {3}".format(
                transaction_type.value,
                submitter.describe(),
                outer.request.request_id,
                verdict.describe(),
            )
            verdict.cleanup()
            raise RuntimeError(refusal)
        verdict.cleanup()
        return outer
