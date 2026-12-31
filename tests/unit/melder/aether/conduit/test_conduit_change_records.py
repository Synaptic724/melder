"""
Unit tests: `Conduit.cleanup_spell` writes its own change record (patch incidents_and_change_records_2026_12_15,
component_patch_transaction_admission_plane.md section "Conduit.cleanup_spell"; architecture Scope 5 and Invariant 6;
story #372, melder 0.2.8335).

WHY THIS EXISTS. Every root transaction that ends leaves one `ChangeRecord`, written by the TransactionMediator.
`cleanup_spell` stays outside the mediator (the owner, 2026-12-12), so it writes its own: one record per call that
reached the Book's disposal - change id `op-` plus a uuid4 hex, type `cleanup_spell`, the conduit's identity as the
initiator (None on a lesser conduit, which has none), the Book, the conduit, the spell id, the index id only when the
disposal destroyed the index, no `why`, and `committed` when the disposal and the destroy emission returned or
`failed` when either raised (the error propagating unchanged). A call refused before its target resolved - an
automatic frame, a refused posture, a bad argument - writes none.

The conduits are the conftest's, over a stub Book (`_id` "spellbook-1") and a stub frame whose ChangeControlManager is
a MagicMock, so each test reads the exact record `record_change` received.
"""
from types import SimpleNamespace
from typing import Dict, Iterator, List
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.change_record.change_record import ChangeRecord
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.conduit.conduit_ward.policies.policies import Policies


class _Disposal:
    """
    The Book side of one `cleanup_spell`: the owned version, the root ward and the disposal's answer.

    Contract:
        - `spell` is the version `_get_owned_spell("v1")` returns.
        - `_dispose_spell` returns `destroyed_index_id` (default "index-1"), or raises `dispose_error`.
        - `records` is what the frame's `record_change` received.
    """

    def __init__(self, spellbook_stub: MagicMock, conduit: Conduit) -> None:
        """
        Wire the doubles into the stub Book and the conduit's stub frame.

        Args:
            spellbook_stub: The conftest's Book double.
            conduit: The conduit under test.
        """
        self.spell = SimpleNamespace(spell_id="v1")
        self.ward = MagicMock()
        self.book = spellbook_stub
        spellbook_stub._get_owned_spell = MagicMock(side_effect=lambda spell_id: (
            self.spell if spell_id == "v1" else None
        ))
        spellbook_stub._refuse_spell_cleanup_where_bind_is_refused = MagicMock()
        spellbook_stub._conduit = SimpleNamespace(_conduit_ward=self.ward)
        spellbook_stub._dispose_spell = MagicMock(return_value="index-1")
        self.record_change: MagicMock = conduit._aetheric_frame.dev_ops_manager.change_control_manager.record_change

    @property
    def records(self) -> List[ChangeRecord]:
        """
        Returns:
            List[ChangeRecord]: Every record `record_change` received, in order.
        """
        return [call.args[0] for call in self.record_change.call_args_list]


@pytest.fixture()
def disposal(spellbook_stub: MagicMock, conduit_dynamic_normal: Conduit) -> Iterator[_Disposal]:
    """
    A dynamic normal conduit over a stub Book that owns "v1".

    Yields:
        _Disposal: The doubles.
    """
    yield _Disposal(spellbook_stub, conduit_dynamic_normal)


def _dynamic_lesser(
        spellbook_stub: MagicMock,
        aetheric_frame_stub: MagicMock,
        dev_ops_manager_stub: MagicMock,
        root: Conduit,
) -> Conduit:
    """
    Build a dynamic lesser conduit of `root`, over the same stub Book and frame.

    Args:
        spellbook_stub: The conftest's Book double.
        aetheric_frame_stub: The conftest's frame double.
        dev_ops_manager_stub: The conftest's DevOps double (its gate controller).
        root: The dynamic normal root conduit, registered in the frame's conduits.

    Returns:
        Conduit: The lesser conduit; the caller cleans it.
    """
    return Conduit(
        spellbook=spellbook_stub,
        configuration=root._configuration,
        conduit_state=ConduitState.lesser,
        aetheric_frame_name="default",
        aetheric_frame=aetheric_frame_stub,
        policy=Policies.default,
        dynamic=True,
        root_conduit_id=root._id,
        creation_gate_controller=dev_ops_manager_stub.creation_gate_controller,
    )


def test_cleanup_spell_writes_one_committed_record_naming_its_targets(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    A disposal that destroyed the index writes one record: an `op-` id, type `cleanup_spell`, the conduit's identity,
    the Book, the conduit, the spell, the destroyed index, no `why`, outcome `committed`; the destroy is emitted.
    """
    conduit_dynamic_normal.cleanup_spell(spell_id="v1")

    [record] = disposal.records
    assert record.change_id.startswith("op-")
    assert len(record.change_id) == len("op-") + 32
    int(record.change_id[3:], 16)
    assert record.change_type == ChangeRecord.TYPE_CLEANUP_SPELL
    assert (record.initiator_kind, record.initiator_id) == ("conduit", conduit_dynamic_normal._id)
    assert record.spellbook_id == "spellbook-1"
    assert record.conduit_ids == (conduit_dynamic_normal._id,)
    assert (record.spell_id, record.spell_index_id, record.why) == ("v1", "index-1", None)
    assert record.outcome == ChangeRecord.OUTCOME_COMMITTED
    assert isinstance(record.recorded_at, float)
    disposal.ward._emit_index_destroy.assert_called_once_with("index-1", ())


def test_cleanup_spell_records_no_index_when_the_disposal_kept_it(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A disposal that kept the index (another member stays) records no index id and emits no destroy."""
    disposal.book._dispose_spell.return_value = None

    conduit_dynamic_normal.cleanup_spell(spell=disposal.spell)

    [record] = disposal.records
    assert record.spell_index_id is None
    assert record.outcome == ChangeRecord.OUTCOME_COMMITTED
    disposal.ward._emit_index_destroy.assert_not_called()


def test_cleanup_spell_records_a_refused_disposal_as_failed_and_raises_its_error_unchanged(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A disposal the Book refuses is a failed attempt: one `failed` record, no index, and the Book's own error."""
    refusal = RuntimeError("spell 'v1' has already been disposed")
    disposal.book._dispose_spell.side_effect = refusal

    with pytest.raises(RuntimeError) as raised:
        conduit_dynamic_normal.cleanup_spell(spell_id="v1")

    assert raised.value is refusal
    [record] = disposal.records
    assert (record.outcome, record.spell_id, record.spell_index_id) == (ChangeRecord.OUTCOME_FAILED, "v1", None)


def test_cleanup_spell_records_a_failed_destroy_emission_as_failed(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """The disposal returned but the destroy emission raised: `failed`, with the destroyed index, and its error."""
    emission_error = RuntimeError("receiver gone")
    disposal.ward._emit_index_destroy.side_effect = emission_error

    with pytest.raises(RuntimeError) as raised:
        conduit_dynamic_normal.cleanup_spell(spell_id="v1")

    assert raised.value is emission_error
    [record] = disposal.records
    assert (record.outcome, record.spell_index_id) == (ChangeRecord.OUTCOME_FAILED, "index-1")


def test_cleanup_spell_writes_its_record_from_values_read_before_the_disposal(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    A root teardown can land while the disposal waits for the Book lock (direct_spell_cleanup_lock_order): it deletes
    the conduit's fields, and the call still returns for the spell the teardown cleaned. The record is written from
    what the call read before the disposal - here the disposal itself removes those fields, as the teardown does - so
    it still names the conduit's identity, Book and id, and nothing raises.
    """
    conduit = conduit_dynamic_normal
    saved = (conduit._transaction_identity, conduit._id, conduit._aetheric_frame, conduit._spellbook)

    def _torn_down_meanwhile(spell: object, *, release_contracts: object, change_id: str) -> None:
        """The root's teardown, landing inside the disposal: the fields the record names are gone."""
        del conduit._transaction_identity
        del conduit._id
        del conduit._aetheric_frame
        del conduit._spellbook

    disposal.book._dispose_spell.side_effect = _torn_down_meanwhile
    try:
        conduit.cleanup_spell(spell_id="v1")
    finally:
        conduit._transaction_identity, conduit._id, conduit._aetheric_frame, conduit._spellbook = saved

    [record] = disposal.records
    assert (record.initiator_kind, record.initiator_id) == ("conduit", saved[1])
    assert (record.spellbook_id, record.conduit_ids) == ("spellbook-1", (saved[1],))
    assert (record.spell_id, record.spell_index_id, record.outcome) == ("v1", None, ChangeRecord.OUTCOME_COMMITTED)
    # The disposal gets the record's id, which the incidents of the classes that took the version carry (#387).
    assert disposal.book._dispose_spell.call_args.kwargs["change_id"] == record.change_id


def test_cleanup_spell_raises_a_record_write_failure_after_the_disposal(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A record the frame cannot keep (its ChangeControlManager cleaned) raises after the disposal happened."""
    disposal.record_change.side_effect = RuntimeError("ChangeControlManager has already been cleaned.")

    with pytest.raises(RuntimeError, match="already been cleaned"):
        conduit_dynamic_normal.cleanup_spell(spell_id="v1")

    disposal.book._dispose_spell.assert_called_once()


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"spell_id": "v1", "spell": SimpleNamespace(spell_id="v1")}, ValueError),
        ({}, ValueError),
        ({"spell_id": "nope"}, ValueError),
        ({"spell_id": 3}, TypeError),
    ],
)
def test_cleanup_spell_writes_no_record_for_a_refused_argument(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
        kwargs: Dict[str, object],
        error: type,
) -> None:
    """A call refused before its target resolved writes no record and reaches no disposal."""
    with pytest.raises(error):
        conduit_dynamic_normal.cleanup_spell(**kwargs)

    assert disposal.records == []
    disposal.book._dispose_spell.assert_not_called()


def test_cleanup_spell_writes_no_record_for_a_refused_posture(
        disposal: _Disposal,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A dynamic frame that refuses a bind after conjure refuses the cleanup first: no record."""
    disposal.book._refuse_spell_cleanup_where_bind_is_refused.side_effect = RuntimeError(
        "cleanup_spell is disabled for the current frame posture",
    )

    with pytest.raises(RuntimeError, match="disabled for the current frame posture"):
        conduit_dynamic_normal.cleanup_spell(spell_id="v1")

    assert disposal.records == []


def test_cleanup_spell_writes_no_record_in_an_automatic_frame(
        spellbook_stub: MagicMock,
        conduit_normal: Conduit,
) -> None:
    """An automatic frame refuses `cleanup_spell` before anything is read: no record."""
    record_change = conduit_normal._aetheric_frame.dev_ops_manager.change_control_manager.record_change

    with pytest.raises(RuntimeError, match="Dynamic environment is not enabled"):
        conduit_normal.cleanup_spell(spell_id="v1")

    record_change.assert_not_called()


def test_a_lesser_conduits_cleanup_record_has_no_initiator(
        spellbook_stub: MagicMock,
        aetheric_frame_stub: MagicMock,
        dev_ops_manager_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """A lesser conduit has no transaction identity, so its record names no initiator; it names the lesser."""
    disposal = _Disposal(spellbook_stub, conduit_dynamic_normal)
    lesser = _dynamic_lesser(spellbook_stub, aetheric_frame_stub, dev_ops_manager_stub, conduit_dynamic_normal)
    try:
        lesser.cleanup_spell(spell_id="v1")
    finally:
        lesser.permanent_cleanup()

    [record] = disposal.records
    assert (record.initiator_kind, record.initiator_id) == (None, None)
    assert record.conduit_ids == (lesser._id,)
    assert record.spellbook_id == "spellbook-1"

