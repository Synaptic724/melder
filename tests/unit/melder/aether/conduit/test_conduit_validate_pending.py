"""
Unit tests: `Conduit.validate_pending(*, spell_ids=None)` (patch incidents_and_change_records_2026_12_15,
component_patch_conduit_runtime.md section B; architecture Scope 4; story #372, melder 0.2.8335).

WHY THIS EXISTS. A notch or a late bind leaves a version owing its full check, recorded as a `validation_required`
incident; its next direct meld runs that check, and `validate_pending()` runs the owed checks of a whole batch in one
call. It checks the active version of each lineage with an unresolved `validation_required` incident in the conduit's
Book, in list order, through the conduit's own Meld - the gate, the deferred lane when the spell is flagged, then the
full target pass whatever the verdicts read - each under one creation-gate ticket, as a meld holds one. It returns the
passing spell ids; failed checks are collected and raised as one SpellbookValidationError after the rest were checked;
any other error stops the batch at once. Arguments are refused before anything is read; an automatic frame has no
incident and returns ().

The conduits are the conftest's, over a stub Book and a stub frame. The incident records are real `IncidentRecord`
values; the spells are doubles the stub Book answers by lineage; the Meld's three checks are patched on `ConduitMeld`
so each test sees which spells were checked, in which order and under which ticket.
"""
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Callable, Dict, List, Optional, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.conduit_meld import ConduitMeld
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


def _record(lineage_id: str, *, kind: str = "validation_required", status: str = "open") -> IncidentRecord:
    """
    Build one incident record pinned to the stub Book.

    Args:
        lineage_id: The record's lineage.
        kind: Its kind.
        status: Its status value.

    Returns:
        IncidentRecord: The record.
    """
    return IncidentRecord(
        incident_id=f"inc-{lineage_id}", kind=kind, severity="warning", status=status, summary="owed",
        spellbook_id="spellbook-1", spell_index_id=lineage_id, root_ids=(f"{lineage_id}-1",), conduit_ids=(),
        change_id="tx-1", found_by=None, root_cause_code=None, root_cause_details=None, root_incident_id=None,
        dependent_incident_ids=(), occurrence_count=1, opened_at=1.0, last_seen_at=1.0,
        resolved_at=2.0 if status == "resolved" else None, resolved_by="validated" if status == "resolved" else None,
        details={},
    )


class _Batch:
    """
    The doubles one test works on: the Book's spells by lineage, its records, and what the patched checks saw.

    Contract:
        - `spells` maps a lineage id to the spell double the stub Book's `get_spell_by_index_id` answers;
          `book._spells_by_id` holds them by spell id (the Book's active map).
        - `checks` records ("gate" | "deferred" | "full", spell id, tickets held) for every check call, in order.
        - `failures` maps a spell id to the error its full target pass raises.
    """

    def __init__(self, conduit: Conduit, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Wire the doubles into the conduit's stub Book and frame, and patch the Meld's three checks.

        Args:
            conduit: The dynamic conduit under test.
            monkeypatch: Pytest's monkeypatch, for the class-level check seams.
        """
        self.conduit = conduit
        self.spells: Dict[str, SimpleNamespace] = {}
        self.records: List[IncidentRecord] = []
        self.checks: List[Tuple[str, str, int]] = []
        self.failures: Dict[str, Exception] = {}
        book = conduit._spellbook
        book.get_spell_by_index_id.side_effect = self.spells.get
        book._spells_by_id = {}
        reader = conduit._aetheric_frame.dev_ops_manager.incident_manager.list_records
        reader.side_effect = lambda **kwargs: tuple(self.records)
        monkeypatch.setattr(ConduitMeld, "_ensure_lineage_resolvable", self._seam("gate"))
        monkeypatch.setattr(ConduitMeld, "_ensure_runtime_resolution_ready", self._seam("deferred"))
        monkeypatch.setattr(ConduitMeld, "_run_full_target_pass", self._seam("full"))

    def add(
            self,
            lineage_id: str,
            *,
            record: Optional[IncidentRecord] = None,
            resolvable: bool = True,
            resolution_required: bool = False,
            in_book: bool = True,
    ) -> SimpleNamespace:
        """
        Add one lineage: its record and, when `in_book`, its active spell `<lineage>-1`.

        Returns:
            SimpleNamespace: The spell double.
        """
        spell = SimpleNamespace(
            spell_id=f"{lineage_id}-1", spell_index=SimpleNamespace(id=lineage_id), resolvable=resolvable,
            resolution_required=resolution_required,
        )
        if in_book:
            self.spells[lineage_id] = spell
            self.conduit._spellbook._spells_by_id[spell.spell_id] = spell
        self.records.append(record if record is not None else _record(lineage_id))
        return spell

    def checked(self, stage: str) -> List[str]:
        """
        Returns:
            List[str]: The spell ids one stage was called with, in order.
        """
        return [spell_id for seen_stage, spell_id, _tickets in self.checks if seen_stage == stage]

    def _seam(self, stage: str) -> Callable[[ConduitMeld, SimpleNamespace], None]:
        """
        Build one patched check: record the call and the tickets held, and raise a planned failure.

        Args:
            stage: "gate", "deferred" or "full".

        Returns:
            Callable[[ConduitMeld, SimpleNamespace], None]: The replacement method.
        """
        def _check(meld: ConduitMeld, spell: SimpleNamespace) -> None:
            """Record the check; the full pass raises the spell's planned failure."""
            self.checks.append((stage, spell.spell_id, self.conduit._creation_gate.active_ticket_count()))
            if stage == "full" and spell.spell_id in self.failures:
                raise self.failures[spell.spell_id]

        return _check


@pytest.fixture()
def batch(conduit_dynamic_normal: Conduit, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Batch]:
    """
    A dynamic normal conduit over a stub Book whose pending incidents and spells each test adds.

    Yields:
        _Batch: The doubles and the conduit.
    """
    yield _Batch(conduit_dynamic_normal, monkeypatch)


@pytest.mark.parametrize(
    ("given", "error", "match"),
    [
        ("lin-a-1", TypeError, "a sequence of spell ids"),
        ({"lin-a-1"}, TypeError, "set"),
        (["lin-a-1", 7], TypeError, "int"),
        (["lin-a-1", ""], ValueError, "empty"),
    ],
)
def test_validate_pending_refuses_bad_spell_ids_before_anything_is_read(
        batch: _Batch,
        given: object,
        error: type,
        match: str,
) -> None:
    """
    `spell_ids` is None or a sequence of non-empty str: a str, a set or a non-str entry raises TypeError and an empty
    id ValueError, before any record is read or any check runs.
    """
    batch.add("lin-a")
    reader = batch.conduit._aetheric_frame.dev_ops_manager.incident_manager.list_records

    with pytest.raises(error, match=match):
        batch.conduit.validate_pending(spell_ids=given)

    reader.assert_not_called()
    assert batch.checks == []


def test_validate_pending_in_an_automatic_frame_returns_an_empty_tuple_and_reads_nothing(
        conduit_normal: Conduit,
) -> None:
    """No incident can exist in an automatic frame (Invariant 7): () comes back and nothing is read."""
    reader = conduit_normal._aetheric_frame.dev_ops_manager.incident_manager.list_records

    assert conduit_normal.validate_pending() == ()
    assert conduit_normal.validate_pending(spell_ids=["x"]) == ()
    reader.assert_not_called()


def test_validate_pending_on_a_cleaned_conduit_raises(batch: _Batch) -> None:
    """A cleaned conduit raises RuntimeError before anything is read."""
    batch.conduit._cleaned = True
    try:
        with pytest.raises(RuntimeError):
            batch.conduit.validate_pending()
    finally:
        batch.conduit._cleaned = False
    assert batch.checks == []


def test_validate_pending_checks_every_unresolved_validation_required_lineage_in_list_order(batch: _Batch) -> None:
    """
    The targets are the active versions of the lineages whose `validation_required` incident is not resolved -
    open, acknowledged and suppressed alike - in the order the records come; another kind and a resolved one are not
    checked. Each check is the gate, then the full target pass, under one ticket; the passing ids come back in order.
    """
    batch.add("lin-a")
    batch.add("lin-b", record=_record("lin-b", kind="spell_broken"))
    batch.add("lin-c", record=_record("lin-c", status="resolved"))
    batch.add("lin-d", record=_record("lin-d", status="acknowledged"))
    batch.add("lin-e", record=_record("lin-e", status="suppressed"))

    result = batch.conduit.validate_pending()

    assert result == ("lin-a-1", "lin-d-1", "lin-e-1")
    assert batch.checks == [
        ("gate", "lin-a-1", 1), ("full", "lin-a-1", 1),
        ("gate", "lin-d-1", 1), ("full", "lin-d-1", 1),
        ("gate", "lin-e-1", 1), ("full", "lin-e-1", 1),
    ]
    assert batch.conduit._creation_gate.active_ticket_count() == 0
    reader = batch.conduit._aetheric_frame.dev_ops_manager.incident_manager.list_records
    reader.assert_called_once_with(spellbook_id="spellbook-1")


def test_validate_pending_runs_the_deferred_lane_for_a_flagged_spell_only(batch: _Batch) -> None:
    """A spell flagged `resolution_required` runs the deferred lane between the gate and the full pass."""
    batch.add("lin-a", resolution_required=True)
    batch.add("lin-b")

    batch.conduit.validate_pending()

    assert [(stage, spell_id) for stage, spell_id, _tickets in batch.checks] == [
        ("gate", "lin-a-1"), ("deferred", "lin-a-1"), ("full", "lin-a-1"),
        ("gate", "lin-b-1"), ("full", "lin-b-1"),
    ]


def test_validate_pending_skips_a_lineage_that_left_the_book_and_a_non_resolvable_version(batch: _Batch) -> None:
    """A lineage the Book no longer answers and a resolvable=False version (it owes no check, U24) are skipped."""
    batch.add("lin-gone", in_book=False)
    batch.add("lin-dead", resolvable=False)
    batch.add("lin-a")

    assert batch.conduit.validate_pending() == ("lin-a-1",)
    assert batch.checked("gate") == ["lin-a-1"]


def test_validate_pending_narrows_the_batch_to_the_lineages_of_the_given_ids(batch: _Batch) -> None:
    """
    `spell_ids` keeps the pending lineages whose active version one of the ids names; an id not active in the Book,
    or one whose lineage has nothing pending, is neither checked nor returned (U27).
    """
    batch.add("lin-a")
    batch.add("lin-b")
    batch.add("lin-c")
    idle = SimpleNamespace(spell_id="lin-idle-1", spell_index=SimpleNamespace(id="lin-idle"))
    batch.conduit._spellbook._spells_by_id[idle.spell_id] = idle

    result = batch.conduit.validate_pending(spell_ids=["lin-c-1", "unknown-1", "lin-idle-1", "lin-a-1"])

    assert result == ("lin-a-1", "lin-c-1")
    assert batch.checked("gate") == ["lin-a-1", "lin-c-1"]


def test_validate_pending_with_an_empty_list_checks_nothing(batch: _Batch) -> None:
    """An empty `spell_ids` narrows the batch to nothing: () and no check."""
    batch.add("lin-a")

    assert batch.conduit.validate_pending(spell_ids=[]) == ()
    assert batch.checks == []


def test_validate_pending_raises_one_error_for_the_failed_checks_after_checking_the_rest(batch: _Batch) -> None:
    """
    A failed check (SpellbookValidationError) is collected and the batch goes on; at the end one
    SpellbookValidationError names every failed spell, its first line counts them, and each failed spell's own error
    message is one note.
    """
    batch.add("lin-a")
    second = batch.add("lin-b")
    batch.add("lin-c")
    own_error = SpellbookValidationError(
        [second], preface="'lin-b' failed its full check at this meld; incident inc-9 is open for it",
    )
    batch.failures["lin-b-1"] = own_error

    with pytest.raises(SpellbookValidationError) as raised:
        batch.conduit.validate_pending()

    assert raised.value.broken_spells == [second]
    assert str(raised.value).splitlines()[0] == (
        "validate_pending: 1 of 3 pending spells failed their full check; each failure's own error is a note "
        "below, and Conduit.list_incidents() shows what melder recorded for it."
    )
    assert raised.value.__notes__ == [str(own_error)]
    assert batch.checked("full") == ["lin-a-1", "lin-b-1", "lin-c-1"]
    assert batch.conduit._creation_gate.active_ticket_count() == 0


def test_validate_pending_stops_at_an_error_that_is_not_a_failed_check(batch: _Batch) -> None:
    """
    Any other error - a late-bind refusal here - propagates at once after the check's ticket is released; the spells
    after it stay pending (U28).
    """
    batch.add("lin-a")
    batch.add("lin-b")
    batch.add("lin-c")
    refusal = MeldExecutionError(spell_id="lin-b-1", spell_name="B", message="is being late-bound by another thread")
    batch.failures["lin-b-1"] = refusal

    with pytest.raises(MeldExecutionError) as raised:
        batch.conduit.validate_pending()

    assert raised.value is refusal
    assert batch.checked("full") == ["lin-a-1", "lin-b-1"]
    assert batch.conduit._creation_gate.active_ticket_count() == 0
