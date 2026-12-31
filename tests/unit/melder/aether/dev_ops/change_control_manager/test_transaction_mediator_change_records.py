"""
Unit tests for the change record the TransactionMediator writes at every root end.

Contract under test (component_patch_transaction_admission_plane.md, "TransactionMediator"):
- `record_change_fn` (keyword, default None) receives one `ChangeRecord` per root end, after `on_end`, on every
  exit path: `committed`, `aborted` (abort-only rolled back) or `failed` (the commit or the abort path raised).
- The record's fields come from the request, the staged metadata (`spell_id`, `spell_index_id` or `index_id`,
  `change_reason`) and the live submitter identity.
- A nested join writes nothing until the root leave; a refused admission writes nothing; None writes nothing.
- A raising `record_change_fn` propagates after `on_end` ran once, chained over an error already in flight.

Every run uses the GIL off (`-X gil=0`).
"""
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.aetheric_frame.dev_ops.change_control_manager.conflict_manager.conflict_manager import (
    ChangeControlConflictManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.embargo_manager.embargo_manager import (
    ChangeControlEmbargoManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.orchestrator import (
    ChangeControlOrchestrator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_manager import (
    ChangeControlTransactionManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
    TransactionMediator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeControlAdmissionResult,
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.devops_identity import DevopsIdentity
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry


class _Recorder:
    """
    A `record_change_fn` that keeps every record it receives, thread-safely.

    Contract:
    - `records` lists the records in arrival order.
    """

    def __init__(self) -> None:
        """
        Start with no records.
        """
        self._lock = threading.Lock()
        self.records: List[ChangeRecord] = []

    def __call__(self, record: ChangeRecord) -> None:
        """
        Keep one record.

        Args:
            record: The record the mediator wrote.
        """
        with self._lock:
            self.records.append(record)


class _StrategyBuilder:
    """
    A strategy-builder stand-in that counts `on_end` calls and can make `on_end` raise.

    Contract:
    - `resolve` accepts every transaction; `apply_commit_delta` does nothing; `on_end` counts and, when
      `fail_on_end` is set, raises it.
    """

    def __init__(self, fail_on_end: Optional[BaseException] = None) -> None:
        """
        Args:
            fail_on_end: The error `on_end` raises, or None.
        """
        self.fail_on_end = fail_on_end
        self.on_end_calls = 0

    def resolve(self, _transaction_name: str) -> object:
        """
        Resolve any transaction to a placeholder strategy.

        Returns:
            object: A placeholder.
        """
        return object()

    def apply_commit_delta(self, **_kwargs: Any) -> None:
        """
        Apply nothing.
        """
        return None

    def on_end(self, **_kwargs: Any) -> None:
        """
        Count the call and raise the configured error, if any.

        Raises:
            BaseException: `fail_on_end`, when set.
        """
        self.on_end_calls += 1
        if self.fail_on_end is not None:
            raise self.fail_on_end


def _identity() -> Tuple[DevopsInformationRegistry, DevopsIdentity]:
    """
    Build a registry-backed spellbook identity that may originate a bind.

    Returns:
        Tuple[DevopsInformationRegistry, DevopsIdentity]: The registry and the identity.
    """
    registry = DevopsInformationRegistry("frame-1")
    identity = DevopsIdentity(
        owner_kind="spellbook",
        owner_id="book-1",
        aetheric_frame_name="frame-1",
        metadata={"conjured": False},
        available_transactions=("bind",),
    )
    registry.register_identity(identity)
    return registry, identity


def _mediator(
        *,
        record_change_fn: Optional[Callable[[ChangeRecord], None]],
        registry: Optional[DevopsInformationRegistry] = None,
        admit_request_fn: Optional[Callable[[Any], ChangeControlAdmissionResult]] = None,
) -> Tuple[ChangeControlTransactionManager, ChangeControlOrchestrator, TransactionMediator]:
    """
    Build a mediator over fresh collaborators.

    Returns:
        Tuple: The transaction manager, the orchestrator and the mediator.
    """
    transaction_manager = ChangeControlTransactionManager()
    orchestrator = ChangeControlOrchestrator()
    mediator = TransactionMediator(
        transaction_manager=transaction_manager,
        conflict_manager=ChangeControlConflictManager(),
        embargo_manager=ChangeControlEmbargoManager(),
        orchestrator=orchestrator,
        devops_information_registry=registry,
        admit_request_fn=admit_request_fn,
        record_change_fn=record_change_fn,
    )
    return transaction_manager, orchestrator, mediator


class _Collaborators:
    """
    One set of change-control collaborators, for tests that admit requests themselves and host them with
    `begin_frame` (a session with no submitter identity).

    Contract:
    - `admit(book)` builds and admits one bind request scoped to that Book and returns it with its staged mutation.
    - `mediator(record_change_fn)` builds a mediator over these same collaborators.
    """

    def __init__(self) -> None:
        """
        Build fresh collaborators.
        """
        self.transaction_manager = ChangeControlTransactionManager()
        self.conflict_manager = ChangeControlConflictManager()
        self.embargo_manager = ChangeControlEmbargoManager()
        self.orchestrator = ChangeControlOrchestrator()

    def admit(self, book: str) -> Tuple[Any, Any]:
        """
        Build and admit one bind request scoped to `book`.

        Returns:
            Tuple: The admitted request and its staged mutation.
        """
        request = self.transaction_manager.build_request(
            request_type=ChangeTransactionType.BIND,
            initiator_conduit_id=f"conduit-of-{book}",
            spellbook_id=book,
            scope_keys=[f"scope:spellbook:{book}"],
        )
        admission = self.orchestrator.admit_request(
            request,
            transaction_manager=self.transaction_manager,
            conflict_manager=self.conflict_manager,
            embargo_manager=self.embargo_manager,
        )
        assert admission.admitted is True
        staged = self.orchestrator.get_staged(request.request_id)
        assert staged is not None
        return request, staged

    def mediator(self, record_change_fn: Optional[Callable[[ChangeRecord], None]]) -> TransactionMediator:
        """
        Build a mediator over these collaborators.

        Returns:
            TransactionMediator: The mediator.
        """
        return TransactionMediator(
            transaction_manager=self.transaction_manager,
            conflict_manager=self.conflict_manager,
            embargo_manager=self.embargo_manager,
            orchestrator=self.orchestrator,
            devops_information_registry=None,
            record_change_fn=record_change_fn,
        )


def _begin_bind(
        mediator: TransactionMediator, identity: DevopsIdentity, metadata: Dict[str, object],
) -> TransactionSession:
    """
    Begin one bind root for the identity.

    Returns:
        TransactionSession: The root session.
    """
    return mediator.begin_transaction(
        identity=identity,
        transaction_type="bind",
        spellbook_id="book-1",
        conduit_ids=("conduit-1", "conduit-2"),
        scope_keys=["scope:spellbook:book-1"],
        metadata=metadata,
    )


def test_a_committed_root_writes_one_record_from_request_metadata_and_identity() -> None:
    """
    Verify the record of a committed root.

    Contract:
    - One record: the request id and lowercase type, the identity's kind and id, the request's Book and conduits,
      the metadata's spell id, index id and change reason, outcome committed, recorded no earlier than created.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(
        mediator, identity, {"spell_id": "spell-1", "spell_index_id": "idx-1", "change_reason": "upgrade"},
    )

    mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert len(recorder.records) == 1
    record = recorder.records[0]
    assert record.change_id == session.request.request_id
    assert record.change_type == "bind"
    assert (record.initiator_kind, record.initiator_id) == ("spellbook", "book-1")
    assert record.spellbook_id == "book-1"
    assert record.conduit_ids == ("conduit-1", "conduit-2")
    assert (record.spell_id, record.spell_index_id, record.why) == ("spell-1", "idx-1", "upgrade")
    assert record.outcome == ChangeRecord.OUTCOME_COMMITTED
    assert record.recorded_at >= session.request.created_at


def test_an_abort_only_root_records_aborted() -> None:
    """
    Verify `success=False` rolls the root back and records `aborted`.

    Contract:
    - One record, outcome aborted.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(mediator, identity, {})

    mediator.end_transaction_by_request_id(session.request.request_id, success=False)

    assert [record.outcome for record in recorder.records] == [ChangeRecord.OUTCOME_ABORTED]


def test_a_raising_commit_validator_records_failed_and_propagates() -> None:
    """
    Verify a commit that fails and is rolled back records `failed`.

    Contract:
    - The validator's error propagates; exactly one record, outcome failed.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(mediator, identity, {})

    def refuse(_staged: Any) -> None:
        """
        Refuse the commit.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("refused at commit")

    session.register_commit_validator(refuse)
    with pytest.raises(RuntimeError, match="refused at commit"):
        mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert [record.outcome for record in recorder.records] == [ChangeRecord.OUTCOME_FAILED]


def test_a_raising_on_end_after_a_commit_keeps_the_committed_record() -> None:
    """
    Verify the change stands when `on_end` raises after a commit.

    Contract:
    - The `on_end` error propagates; one record, outcome committed.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    builder = _StrategyBuilder(fail_on_end=RuntimeError("reopen failed"))
    session = _begin_bind(mediator, identity, {})
    mediator._strategy_builder = builder

    with pytest.raises(RuntimeError, match="reopen failed"):
        mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert builder.on_end_calls == 1
    assert [record.outcome for record in recorder.records] == [ChangeRecord.OUTCOME_COMMITTED]


def test_a_raising_abort_path_records_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Verify an abort path that itself raises records `failed`.

    Contract:
    - The orchestrator's abort raising propagates; one record, outcome failed.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(mediator, identity, {})

    def refuse_abort(self: ChangeControlOrchestrator, *_args: Any, **_kwargs: Any) -> None:
        """
        Refuse the abort.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("abort refused")

    monkeypatch.setattr(ChangeControlOrchestrator, "abort_request", refuse_abort)
    with pytest.raises(RuntimeError, match="abort refused"):
        mediator.end_transaction_by_request_id(session.request.request_id, success=False)

    assert [record.outcome for record in recorder.records] == [ChangeRecord.OUTCOME_FAILED]


def test_a_nested_join_writes_one_record_at_the_root_leave() -> None:
    """
    Verify only the root leave records.

    Contract:
    - The nested leave writes nothing; the root leave writes the one record.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(mediator, identity, {})
    mediator.begin_transaction(
        identity=identity, transaction_type="bind", existing_request_id=session.request.request_id,
    )

    mediator.end_transaction_by_request_id(session.request.request_id, success=True)
    assert recorder.records == []
    mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert [record.change_id for record in recorder.records] == [session.request.request_id]


def test_a_refused_admission_writes_no_record() -> None:
    """
    Verify a non-waitable denial records nothing: no session ever existed.

    Contract:
    - begin_transaction raises; no record.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(
        record_change_fn=recorder,
        registry=registry,
        admit_request_fn=lambda _request: ChangeControlAdmissionResult(admitted=False),
    )

    with pytest.raises(RuntimeError, match="denied"):
        _begin_bind(mediator, identity, {})

    assert recorder.records == []


def test_without_a_record_function_the_root_still_commits() -> None:
    """
    Verify `record_change_fn=None` (the unit-test posture) writes nothing and changes nothing else.

    Contract:
    - The root commits.
    """
    registry, identity = _identity()
    _tm, _orch, mediator = _mediator(record_change_fn=None, registry=registry)
    session = _begin_bind(mediator, identity, {})

    mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert session.status == session.STATUS_COMMITTED


def test_a_begin_frame_session_records_no_initiator() -> None:
    """
    Verify a session with no submitter identity records no initiator.

    Contract:
    - initiator_kind and initiator_id are None; the rest comes from the request.
    """
    recorder = _Recorder()
    collaborators = _Collaborators()
    mediator = collaborators.mediator(recorder)
    request, staged = collaborators.admit("book-1")

    mediator.begin_frame(request=request, staged=staged)
    mediator.end_frame(success=True)

    assert len(recorder.records) == 1
    record = recorder.records[0]
    assert (record.initiator_kind, record.initiator_id) == (None, None)
    assert (record.change_id, record.spellbook_id) == (request.request_id, "book-1")
    assert record.outcome == ChangeRecord.OUTCOME_COMMITTED


def test_a_raising_record_function_propagates_after_on_end() -> None:
    """
    Verify a record-write failure is never silent and never skips `on_end`.

    Contract:
    - After a commit, the record error propagates and `on_end` ran exactly once.
    """
    registry, identity = _identity()
    builder = _StrategyBuilder()

    def refuse(_record: ChangeRecord) -> None:
        """
        Refuse the record, as a closed queue would.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("queue closed")

    _tm, _orch, mediator = _mediator(record_change_fn=refuse, registry=registry)
    session = _begin_bind(mediator, identity, {})
    mediator._strategy_builder = builder

    with pytest.raises(RuntimeError, match="queue closed"):
        mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert builder.on_end_calls == 1


def test_a_raising_record_function_chains_over_a_commit_failure_in_flight() -> None:
    """
    Verify the record error chains over the commit failure already in flight, as `on_end`'s does.

    Contract:
    - The raised error is the record error; its context is the commit failure.
    """
    registry, identity = _identity()

    def refuse(_record: ChangeRecord) -> None:
        """
        Refuse the record, as a closed queue would.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("queue closed")

    _tm, _orch, mediator = _mediator(record_change_fn=refuse, registry=registry)
    session = _begin_bind(mediator, identity, {})

    def refuse_commit(_staged: Any) -> None:
        """
        Refuse the commit.

        Raises:
            ValueError: Always.
        """
        raise ValueError("refused at commit")

    session.register_commit_validator(refuse_commit)
    with pytest.raises(RuntimeError, match="queue closed") as raised:
        mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    assert isinstance(raised.value.__context__, ValueError)


@pytest.mark.parametrize(
    "metadata, expected",
    [
        ({"spell_id": "", "spell_index_id": 5, "index_id": "idx-2", "change_reason": None}, (None, "idx-2", None)),
        ({"spell_id": 7, "index_id": "idx-3", "change_reason": ""}, (None, "idx-3", None)),
        ({"spell_index_id": "idx-1", "index_id": "idx-ignored"}, (None, "idx-1", None)),
    ],
)
def test_metadata_values_that_are_not_text_give_none(
        metadata: Dict[str, object], expected: Tuple[Optional[str], Optional[str], Optional[str]],
) -> None:
    """
    Verify the metadata reads: a value that is not a non-empty str gives None, and `index_id` is read when
    `spell_index_id` gives none.

    Contract:
    - (spell_id, spell_index_id, why) as expected.
    """
    registry, identity = _identity()
    recorder = _Recorder()
    _tm, _orch, mediator = _mediator(record_change_fn=recorder, registry=registry)
    session = _begin_bind(mediator, identity, metadata)

    mediator.end_transaction_by_request_id(session.request.request_id, success=True)

    record = recorder.records[0]
    assert (record.spell_id, record.spell_index_id, record.why) == expected


def test_root_ends_on_eight_threads_leave_one_record_each() -> None:
    """
    Verify concurrent root ends over disjoint scopes with the GIL off.

    Contract:
    - Eight roots ended on eight threads leave eight records, one per request id.
    """
    recorder = _Recorder()
    collaborators = _Collaborators()
    mediator = collaborators.mediator(recorder)
    requests = [collaborators.admit(f"book-{index}") for index in range(8)]
    failures: List[BaseException] = []
    start = threading.Barrier(8)

    def run(request: Any, staged: Any) -> None:
        """
        Host and end one root once every thread is ready, keeping any failure.
        """
        try:
            start.wait()
            mediator.begin_frame(request=request, staged=staged)
            mediator.end_frame(success=True)
        except BaseException as exc:
            failures.append(exc)

    threads = [threading.Thread(target=run, args=pair) for pair in requests]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    assert sorted(record.change_id for record in recorder.records) == sorted(
        request.request_id for request, _staged in requests
    )
