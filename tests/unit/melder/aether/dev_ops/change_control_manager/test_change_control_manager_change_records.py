"""
Unit tests for the change-record queue the ChangeControlManager keeps, and for `ChangeRecord` itself.

Contract under test (component_patch_devops_control_plane.md, "ChangeControlManager and ChangeRecord"):
- `record_change` appends one frozen `ChangeRecord` under the queue's own leaf lock; the queue keeps the last
  `CHANGE_RECORD_LIMIT` (256) records, oldest dropped.
- `list_change_records` returns a detached tuple, oldest first.
- Both raise RuntimeError after cleanup; a non-record raises TypeError; cleanup is idempotent.
- The mediator the manager constructs writes through `record_change` at every root end.
- `ChangeRecord` is frozen and refuses a field of the wrong type, an empty id or type, and an unknown outcome.

Every run uses the GIL off (`-X gil=0`).
"""
import threading
from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from typing import Any, Dict, Iterator, List

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_control_manager import ChangeControlManager
from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)


def _record(index: int = 0, **overrides: Any) -> ChangeRecord:
    """
    Build one valid ChangeRecord, overriding the named fields.

    Args:
        index: Distinguishes records: the change id is `tx-<index>` and `recorded_at` is the index.
        **overrides: Field values replacing the defaults.

    Returns:
        ChangeRecord: The record.
    """
    fields: Dict[str, Any] = {
        "change_id": f"tx-{index}",
        "change_type": "bind",
        "initiator_kind": "spellbook",
        "initiator_id": "book-1",
        "spellbook_id": "book-1",
        "conduit_ids": ("conduit-1",),
        "spell_id": None,
        "spell_index_id": None,
        "why": None,
        "outcome": ChangeRecord.OUTCOME_COMMITTED,
        "recorded_at": float(index),
    }
    fields.update(overrides)
    return ChangeRecord(**fields)


@pytest.fixture
def manager() -> Iterator[ChangeControlManager]:
    """
    Yield a ChangeControlManager over a frameless SpellSystemStates stand-in, cleaned after the test.

    Yields:
        ChangeControlManager: The manager under test.
    """
    manager = ChangeControlManager(SimpleNamespace(_frame=None))
    yield manager
    manager.cleanup()


# ----------------------------------------------------------------------
# The queue
# ----------------------------------------------------------------------

def test_the_queue_keeps_the_last_256_records(manager: ChangeControlManager) -> None:
    """
    Verify the bound: 257 records keep the last 256, oldest dropped.

    Contract:
    - CHANGE_RECORD_LIMIT is 256 (settled choice 2).
    - After 257 appends the first record is gone and the rest come oldest first.
    """
    records = [_record(index) for index in range(257)]
    for record in records:
        manager.record_change(record)

    kept = manager.list_change_records()

    assert ChangeControlManager.CHANGE_RECORD_LIMIT == 256
    assert len(kept) == 256
    assert kept == tuple(records[1:])


def test_a_tuple_read_before_an_append_does_not_change(manager: ChangeControlManager) -> None:
    """
    Verify `list_change_records` returns a detached snapshot.

    Contract:
    - A tuple read before an append still holds what it held; a later read holds both.
    """
    first = _record(1)
    manager.record_change(first)
    snapshot = manager.list_change_records()
    second = _record(2)
    manager.record_change(second)

    assert snapshot == (first,)
    assert manager.list_change_records() == (first, second)


def test_a_non_record_raises_type_error(manager: ChangeControlManager) -> None:
    """
    Verify only ChangeRecord values enter the queue.

    Contract:
    - A dict shaped like a record raises TypeError and the queue stays empty.
    """
    with pytest.raises(TypeError, match="ChangeRecord"):
        manager.record_change({"change_id": "tx-1"})

    assert manager.list_change_records() == ()


def test_the_queue_refuses_use_after_cleanup_and_cleanup_is_idempotent() -> None:
    """
    Verify the queue's lifecycle.

    Contract:
    - After cleanup, `record_change` and `list_change_records` raise RuntimeError.
    - A second cleanup returns; the queue and its lock are dropped (post-cleanup field contract).
    """
    manager = ChangeControlManager(SimpleNamespace(_frame=None))
    manager.record_change(_record())
    manager.cleanup()
    manager.cleanup()

    with pytest.raises(RuntimeError):
        manager.record_change(_record())
    with pytest.raises(RuntimeError):
        manager.list_change_records()
    assert not hasattr(manager, "_change_records")
    assert not hasattr(manager, "_change_records_lock")


def test_eight_threads_appending_leave_the_last_256(manager: ChangeControlManager) -> None:
    """
    Verify concurrent appends with the GIL off.

    Contract:
    - 8 threads appending 100 records each raise nothing and leave exactly 256 records.
    """
    failures: List[BaseException] = []
    start = threading.Barrier(8)

    def append(thread_index: int) -> None:
        """
        Append 100 records once every thread is ready, keeping any failure.
        """
        try:
            start.wait()
            for index in range(100):
                manager.record_change(_record(thread_index * 1000 + index))
        except BaseException as exc:
            failures.append(exc)

    threads = [threading.Thread(target=append, args=(index,)) for index in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    assert len(manager.list_change_records()) == 256


def test_the_managers_mediator_writes_one_record_per_root_end(manager: ChangeControlManager) -> None:
    """
    Verify the wiring: the mediator the manager constructs writes through `record_change`.

    Contract:
    - One admitted root, begun and ended, leaves one committed record of its request in the manager's queue.
    """
    request = manager.transaction_manager().build_request(
        request_type=ChangeTransactionType.BIND,
        initiator_conduit_id="conduit-1",
        spellbook_id="book-1",
        scope_keys=["scope:spellbook:book-1"],
    )
    assert manager.admit_request(request).admitted is True
    staged = manager.orchestrator().get_staged(request.request_id)
    mediator = manager.transaction_mediator()

    mediator.begin_frame(request=request, staged=staged)
    mediator.end_frame(success=True)

    records = manager.list_change_records()
    assert len(records) == 1
    assert records[0].change_id == request.request_id
    assert records[0].change_type == "bind"
    assert records[0].outcome == ChangeRecord.OUTCOME_COMMITTED


# ----------------------------------------------------------------------
# ChangeRecord
# ----------------------------------------------------------------------

def test_a_change_record_is_frozen() -> None:
    """
    Verify a record refuses assignment.

    Contract:
    - FrozenInstanceError; the value stays.
    """
    record = _record()

    with pytest.raises(FrozenInstanceError):
        record.outcome = ChangeRecord.OUTCOME_FAILED
    assert record.outcome == ChangeRecord.OUTCOME_COMMITTED


def test_the_change_record_constants() -> None:
    """
    Verify the class constants name the three outcomes and the cleanup type.

    Contract:
    - "committed", "aborted", "failed" and "cleanup_spell".
    """
    assert (ChangeRecord.OUTCOME_COMMITTED, ChangeRecord.OUTCOME_ABORTED, ChangeRecord.OUTCOME_FAILED) == (
        "committed", "aborted", "failed",
    )
    assert ChangeRecord.TYPE_CLEANUP_SPELL == "cleanup_spell"


@pytest.mark.parametrize(
    "overrides",
    [
        {"change_id": 1},
        {"change_type": None},
        {"initiator_kind": 5},
        {"initiator_id": ("x",)},
        {"spellbook_id": 3.0},
        {"conduit_ids": ["conduit-1"]},
        {"conduit_ids": ("conduit-1", 2)},
        {"spell_id": b"spell"},
        {"spell_index_id": 7},
        {"why": 1},
        {"outcome": 3},
        {"recorded_at": "now"},
        {"recorded_at": True},
    ],
)
def test_a_change_record_refuses_a_field_of_the_wrong_type(overrides: Dict[str, Any]) -> None:
    """
    Verify `__post_init__` checks every field's type.

    Contract:
    - TypeError for each wrongly typed field.
    """
    with pytest.raises(TypeError):
        _record(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [{"change_id": ""}, {"change_type": ""}, {"outcome": "rolled_back"}],
)
def test_a_change_record_refuses_an_empty_id_or_type_and_an_unknown_outcome(overrides: Dict[str, Any]) -> None:
    """
    Verify the value checks.

    Contract:
    - ValueError for an empty change id or change type, or an outcome other than the three.
    """
    with pytest.raises(ValueError):
        _record(**overrides)


def test_a_change_record_accepts_its_optional_fields_empty() -> None:
    """
    Verify the optional fields take None and the conduit tuple may be empty.

    Contract:
    - A record of a change with no identity, Book, conduit, spell or reason is valid.
    """
    record = _record(
        initiator_kind=None, initiator_id=None, spellbook_id=None, conduit_ids=(), spell_id=None,
        spell_index_id=None, why=None, outcome=ChangeRecord.OUTCOME_ABORTED,
    )

    assert record.initiator_kind is None and record.conduit_ids == ()
