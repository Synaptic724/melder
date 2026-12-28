"""
Unit tests for the incident lifecycle the IncidentManager keeps (patch incidents_and_change_records_2026_12_15).

Contract under test (code_description_patch_incident_lifecycle.md, O, V, S, L and Q;
component_patch_devops_incidents.md):
- `open_broken_spell_incident` opens or refreshes the `spell_broken` root of (Book, lineage), converts a
  `validation_required` or `impacted_by_dependency` incident on the key in place, and opens or refreshes one
  `impacted_by_dependency` incident per dependent pair, each on its own Book, linked both ways.
- `open_validation_required_incident` opens or refreshes `validation_required` (the latest change id wins) and
  leaves a key holding another kind as it is.
- `on_lineage_settled` resolves by announcement - "validated" a Book's incidents except dependents, "removed" a
  Book's (or, with no Book, every Book's) incidents of every kind - then the dependents of every resolved root
  ("root_resolved"), then retention (256 resolved per frame).
- `list_records` returns detached records of one Book, open first.
- Argument errors raise before anything changes; times are asserted by relation only.

Every run uses the GIL off (`-X gil=0`), as every test run in this repository.
"""
import threading
from dataclasses import FrozenInstanceError
from typing import Any, Dict, Iterator, List, Sequence, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import IncidentSeverity
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager


@pytest.fixture
def registry() -> Iterator[DevopsInformationRegistry]:
    """
    Yield a frame-owned dev-ops information registry, cleaned after the test.

    Yields:
        DevopsInformationRegistry: The registry the manager borrows.
    """
    registry = DevopsInformationRegistry("lifecycle-frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def manager(registry: DevopsInformationRegistry) -> Iterator[IncidentManager]:
    """
    Yield a fresh IncidentManager, cleaned after the test.

    Yields:
        IncidentManager: The manager under test.
    """
    manager = IncidentManager(registry)
    yield manager
    manager.cleanup()


def _open_root(
        manager: IncidentManager,
        *,
        book: str = "book-1",
        lineage: str = "idx-root",
        spell_id: str = "spell-root",
        spell_name: str = "Root",
        summary: str = "Spell 'Root' is broken.",
        code: str = "STRUCTURE_NOT_VALID",
        details: str = "root cause",
        change_id: Any = "tx-1",
        found_by: Any = None,
        conduit_ids: Sequence[str] = ("conduit-1",),
        dependents: Sequence[Tuple[str, str]] = (),
) -> str:
    """
    Open or refresh one `spell_broken` root with sensible defaults.

    Returns:
        str: The root incident's id.
    """
    return manager.open_broken_spell_incident(
        spellbook_id=book,
        spell_index_id=lineage,
        spell_id=spell_id,
        spell_name=spell_name,
        summary=summary,
        root_cause_code=code,
        root_cause_details=details,
        change_id=change_id,
        found_by=found_by,
        conduit_ids=conduit_ids,
        dependents=dependents,
    )


def _open_pending(
        manager: IncidentManager,
        *,
        book: str = "book-1",
        lineage: str = "idx-root",
        spell_id: str = "spell-root",
        change_id: str = "tx-1",
        summary: str = "Spell 'Root' owes its full check.",
) -> str:
    """
    Open or refresh one `validation_required` incident with sensible defaults.

    Returns:
        str: The incident's id.
    """
    return manager.open_validation_required_incident(
        spellbook_id=book,
        spell_index_id=lineage,
        spell_id=spell_id,
        spell_name="Root",
        summary=summary,
        change_id=change_id,
        conduit_ids=("conduit-1",),
    )


def _records(manager: IncidentManager, book: str = "book-1") -> Dict[str, IncidentRecord]:
    """
    Return one Book's records keyed by incident id.

    Returns:
        Dict[str, IncidentRecord]: The Book's records.
    """
    return {record.incident_id: record for record in manager.list_records(spellbook_id=book)}


def _record(manager: IncidentManager, incident_id: str, book: str = "book-1") -> IncidentRecord:
    """
    Return the record of one incident of a Book.

    Returns:
        IncidentRecord: The record.
    """
    return _records(manager, book)[incident_id]


# ----------------------------------------------------------------------
# O. open_broken_spell_incident
# ----------------------------------------------------------------------

def test_a_root_opens_with_every_field(manager: IncidentManager) -> None:
    """
    Verify a first detection opens an unresolved `spell_broken` root carrying every field it was given.

    Contract:
    - kind spell_broken, severity error, status open, one occurrence, no resolution, no root, no dependents.
    - opened_at == last_seen_at.
    """
    root_id = _open_root(manager)
    record = _record(manager, root_id)

    assert record.kind == IncidentManager.KIND_SPELL_BROKEN
    assert record.severity == IncidentSeverity.error
    assert record.status == IncidentStatus.open
    assert record.summary == "Spell 'Root' is broken."
    assert (record.spellbook_id, record.spell_index_id) == ("book-1", "idx-root")
    assert record.root_ids == ("spell-root",)
    assert record.conduit_ids == ("conduit-1",)
    assert (record.change_id, record.found_by) == ("tx-1", None)
    assert (record.root_cause_code, record.root_cause_details) == ("STRUCTURE_NOT_VALID", "root cause")
    assert record.root_incident_id is None
    assert record.dependent_incident_ids == ()
    assert record.occurrence_count == 1
    assert record.opened_at == record.last_seen_at
    assert (record.resolved_at, record.resolved_by) == (None, None)


def test_the_same_key_refreshes_the_root(manager: IncidentManager) -> None:
    """
    Verify a re-detection on the same (Book, lineage) refreshes the root.

    Contract:
    - Same id, occurrence count 2, the root cause and summary replaced, an empty change id filled, found_by kept,
      conduit ids added, last_seen_at not before opened_at.
    """
    first = _open_root(manager, change_id=None, found_by=IncidentManager.FOUND_BY_MELD, conduit_ids=("c-1",))
    second = _open_root(
        manager, change_id="tx-2", found_by=None, code="CODE-2", details="new cause", summary="Broken again.",
        conduit_ids=("c-2", "c-1"),
    )
    record = _record(manager, first)

    assert second == first
    assert record.occurrence_count == 2
    assert (record.root_cause_code, record.root_cause_details) == ("CODE-2", "new cause")
    assert record.summary == "Broken again."
    assert record.change_id == "tx-2"
    assert record.found_by == IncidentManager.FOUND_BY_MELD
    assert record.conduit_ids == ("c-1", "c-2")
    assert record.opened_at <= record.last_seen_at


def test_a_refresh_keeps_the_change_that_surfaced_the_root(manager: IncidentManager) -> None:
    """
    Verify a refresh fills an empty change id but never replaces one.

    Contract:
    - The change id of the first detection stands; a later detection by a check fills found_by.
    """
    root_id = _open_root(manager, change_id="tx-1")
    _open_root(manager, change_id=None, found_by=IncidentManager.FOUND_BY_VALIDATE_RESOLUTION)
    record = _record(manager, root_id)

    assert record.change_id == "tx-1"
    assert record.found_by == IncidentManager.FOUND_BY_VALIDATE_RESOLUTION


def test_another_books_key_opens_another_incident(manager: IncidentManager) -> None:
    """
    Verify the key is (Book, lineage): the same lineage in another Book opens its own incident.

    Contract:
    - Two ids, one record in each Book.
    """
    first = _open_root(manager, book="book-1")
    second = _open_root(manager, book="book-2")

    assert first != second
    assert list(_records(manager, "book-1")) == [first]
    assert list(_records(manager, "book-2")) == [second]


def test_one_root_and_five_dependents_across_two_books(manager: IncidentManager) -> None:
    """
    Verify the owner's example: one root and five dependents, two of them in another Book.

    Contract:
    - Six incidents, each pinned to its own Book; the dependents are `impacted_by_dependency` (warning) with the
      root's cause and the call's change id; links run both ways.
    - A second identical call refreshes all six: the same ids, each seen twice.
    """
    pairs = [
        ("book-1", "idx-a"), ("book-1", "idx-b"), ("book-1", "idx-c"), ("book-2", "idx-d"), ("book-2", "idx-e"),
    ]
    root_id = _open_root(manager, dependents=pairs)
    first_pass = {**_records(manager, "book-1"), **_records(manager, "book-2")}
    _open_root(manager, dependents=pairs)
    second_pass = {**_records(manager, "book-1"), **_records(manager, "book-2")}

    assert len(first_pass) == 6
    dependents = [record for record in first_pass.values() if record.incident_id != root_id]
    assert sorted((record.spellbook_id, record.spell_index_id) for record in dependents) == sorted(pairs)
    for record in dependents:
        assert record.kind == IncidentManager.KIND_IMPACTED_BY_DEPENDENCY
        assert record.severity == IncidentSeverity.warning
        assert record.root_incident_id == root_id
        assert (record.root_cause_code, record.root_cause_details) == ("STRUCTURE_NOT_VALID", "root cause")
        assert record.change_id == "tx-1"
    assert set(first_pass[root_id].dependent_incident_ids) == {record.incident_id for record in dependents}
    assert set(second_pass) == set(first_pass)
    assert all(record.occurrence_count == 2 for record in second_pass.values())


def test_dependents_skip_repeats_and_the_roots_own_key(manager: IncidentManager) -> None:
    """
    Verify only the first occurrence of each dependent pair counts, and the root's own key is never a dependent.

    Contract:
    - Two distinct other pairs give two dependents, each seen once.
    """
    root_id = _open_root(
        manager,
        dependents=[("book-1", "idx-a"), ("book-1", "idx-root"), ("book-1", "idx-a"), ("book-1", "idx-b")],
    )
    records = _records(manager)

    assert len(records) == 3
    assert len(records[root_id].dependent_incident_ids) == 2
    assert all(record.occurrence_count == 1 for record in records.values())


def test_the_dependent_line_names_its_root(manager: IncidentManager) -> None:
    """
    Verify a dependent's summary is one line naming the root spell, its spell id, its Book and its incident.

    Contract:
    - The line names 'Root', spell-root, book-1 and the root id, and says the dependent resolves with its root.
    """
    root_id = _open_root(manager, dependents=[("book-2", "idx-a")])
    dependent = next(iter(_records(manager, "book-2").values()))

    assert "\n" not in dependent.summary
    for fragment in ("Root", "spell-root", "book-1", root_id, "resolves with"):
        assert fragment in dependent.summary


def test_validation_required_converts_into_spell_broken_keeping_id_and_change_id(manager: IncidentManager) -> None:
    """
    Verify a failed full check converts `validation_required` into the `spell_broken` root in place.

    Contract:
    - The same id; kind spell_broken, severity error; the notch's change id kept beside found_by "meld";
      occurrence count 2; the root cause set.
    """
    pending_id = _open_pending(manager, change_id="tx-notch")
    root_id = _open_root(manager, change_id=None, found_by=IncidentManager.FOUND_BY_MELD, code="CODE")
    record = _record(manager, root_id)

    assert root_id == pending_id
    assert record.kind == IncidentManager.KIND_SPELL_BROKEN
    assert record.severity == IncidentSeverity.error
    assert (record.change_id, record.found_by) == ("tx-notch", IncidentManager.FOUND_BY_MELD)
    assert record.occurrence_count == 2
    assert record.root_cause_code == "CODE"


def test_a_dependent_converts_and_leaves_its_former_roots_list(manager: IncidentManager) -> None:
    """
    Verify a dependent whose own check fails becomes a root of its own (Settled Choice 6).

    Contract:
    - The dependent keeps its id, becomes spell_broken with no root, and its former root no longer lists it.
    """
    root_id = _open_root(manager, dependents=[("book-1", "idx-a")])
    dependent_id = _record(manager, root_id).dependent_incident_ids[0]
    converted_id = _open_root(manager, lineage="idx-a", spell_id="spell-a", change_id=None, found_by="meld")
    records = _records(manager)

    assert converted_id == dependent_id
    assert records[dependent_id].kind == IncidentManager.KIND_SPELL_BROKEN
    assert records[dependent_id].root_incident_id is None
    assert records[root_id].dependent_incident_ids == ()


def test_a_validation_required_request_on_a_broken_key_changes_nothing(manager: IncidentManager) -> None:
    """
    Verify `open_validation_required_incident` leaves a `spell_broken` key as it is.

    Contract:
    - It returns the root's id; the root's kind, count and change id are unchanged.
    """
    root_id = _open_root(manager)
    before = _record(manager, root_id)
    returned = _open_pending(manager, change_id="tx-9")
    after = _record(manager, root_id)

    assert returned == root_id
    assert after == before
    assert after.occurrence_count == 1


def test_a_validation_required_request_on_a_dependent_key_changes_nothing(manager: IncidentManager) -> None:
    """
    Verify `open_validation_required_incident` leaves an `impacted_by_dependency` key as it is (U22).

    Contract:
    - It returns the dependent's id, which stays a dependent of its root.
    """
    root_id = _open_root(manager, dependents=[("book-1", "idx-a")])
    dependent_id = _record(manager, root_id).dependent_incident_ids[0]
    returned = _open_pending(manager, lineage="idx-a", spell_id="spell-a")
    record = _record(manager, dependent_id)

    assert returned == dependent_id
    assert record.kind == IncidentManager.KIND_IMPACTED_BY_DEPENDENCY
    assert record.root_incident_id == root_id


def test_validation_required_refresh_takes_the_latest_change_id(manager: IncidentManager) -> None:
    """
    Verify the latest change wins on a `validation_required` refresh (the owed check is the version it names).

    Contract:
    - The same id; change id tx-2; occurrence count 2; summary replaced; no root cause.
    """
    first = _open_pending(manager, change_id="tx-1")
    second = _open_pending(manager, change_id="tx-2", summary="Owes its check after the second notch.")
    record = _record(manager, first)

    assert second == first
    assert record.kind == IncidentManager.KIND_VALIDATION_REQUIRED
    assert record.severity == IncidentSeverity.warning
    assert record.change_id == "tx-2"
    assert record.occurrence_count == 2
    assert record.summary == "Owes its check after the second notch."
    assert (record.root_cause_code, record.root_cause_details) == (None, None)


def test_a_dependent_key_holding_validation_required_is_left_unlinked(manager: IncidentManager) -> None:
    """
    Verify a dependent pair whose key holds `validation_required` is left as it is and not linked (U21).

    Contract:
    - The pending incident keeps its kind, count and missing root; the root does not list it.
    """
    pending_id = _open_pending(manager, lineage="idx-a", spell_id="spell-a")
    root_id = _open_root(manager, dependents=[("book-1", "idx-a")])
    records = _records(manager)

    assert records[pending_id].kind == IncidentManager.KIND_VALIDATION_REQUIRED
    assert records[pending_id].occurrence_count == 1
    assert records[pending_id].root_incident_id is None
    assert records[root_id].dependent_incident_ids == ()


@pytest.mark.parametrize(
    "overrides",
    [
        {"book": ""},
        {"lineage": ""},
        {"spell_id": ""},
        {"spell_name": ""},
        {"summary": ""},
        {"code": ""},
        {"change_id": "tx-1", "found_by": "meld"},
        {"change_id": None, "found_by": None},
        {"change_id": "", "found_by": "meld"},
        {"change_id": "tx-1", "found_by": ""},
        {"dependents": [("book-1", "")]},
        {"dependents": [("", "idx-a")]},
    ],
)
def test_broken_spell_argument_errors_leave_nothing_behind(
        manager: IncidentManager, overrides: Dict[str, Any],
) -> None:
    """
    Verify every argument error raises ValueError before anything changes.

    Contract:
    - ValueError for an empty Book, lineage, spell id, spell name, summary or root-cause code, a dependent pair with
      an empty member, or unless exactly one of change_id and found_by is a non-empty string.
    - Nothing is recorded and no id is spent.
    """
    with pytest.raises(ValueError):
        _open_root(manager, **overrides)

    assert manager.list_records(spellbook_id="book-1") == ()
    assert _open_root(manager) == "inc-1"


@pytest.mark.parametrize("field", ["spellbook_id", "spell_index_id", "spell_id", "spell_name", "summary", "change_id"])
def test_validation_required_argument_errors_leave_nothing_behind(manager: IncidentManager, field: str) -> None:
    """
    Verify every empty argument of `open_validation_required_incident` raises ValueError before anything changes.

    Contract:
    - Nothing is recorded and no id is spent.
    """
    arguments: Dict[str, Any] = {
        "spellbook_id": "book-1", "spell_index_id": "idx-1", "spell_id": "spell-1", "spell_name": "Root",
        "summary": "owes its check", "change_id": "tx-1", "conduit_ids": (),
    }
    arguments[field] = ""

    with pytest.raises(ValueError):
        manager.open_validation_required_incident(**arguments)

    assert manager.list_records(spellbook_id="book-1") == ()
    assert _open_pending(manager) == "inc-1"


# ----------------------------------------------------------------------
# S. on_lineage_settled
# ----------------------------------------------------------------------

def test_validated_resolves_that_books_incidents_but_no_dependent(manager: IncidentManager) -> None:
    """
    Verify "validated" for (Book, lineage) resolves that Book's incidents of the lineage except dependents.

    Contract:
    - A dependent's own lineage settling leaves it unresolved (it resolves with its root).
    - The root's lineage settling resolves the root "validated" and its dependent "root_resolved".
    - Another Book's incident on the same lineage stays unresolved.
    """
    root_id = _open_root(manager, dependents=[("book-1", "idx-a")])
    dependent_id = _record(manager, root_id).dependent_incident_ids[0]
    other_book_id = _open_root(manager, book="book-2")

    manager.on_lineage_settled("book-1", "idx-a", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert _record(manager, dependent_id).status == IncidentStatus.open

    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED)
    records = _records(manager)

    assert records[root_id].status == IncidentStatus.resolved
    assert records[root_id].resolved_by == RiskManager.LINEAGE_SETTLED_VALIDATED
    assert records[dependent_id].status == IncidentStatus.resolved
    assert records[dependent_id].resolved_by == IncidentManager.RESOLVED_WITH_ROOT
    assert records[root_id].last_seen_at <= records[root_id].resolved_at
    assert _record(manager, other_book_id, "book-2").status == IncidentStatus.open


def test_removed_with_a_book_resolves_that_books_incidents_of_every_kind(manager: IncidentManager) -> None:
    """
    Verify "removed" with a Book resolves that Book's incidents of the lineage of every kind.

    Contract:
    - A dependent and a per-event transfer incident on (book-1, idx-a) resolve "removed".
    - The same lineage's incident in book-2 stays unresolved.
    """
    root_id = _open_root(manager, dependents=[("book-1", "idx-a")])
    dependent_id = _record(manager, root_id).dependent_incident_ids[0]
    transfer = manager.create_incident(
        kind="ownership_transfer_failed", severity=IncidentSeverity.error, summary="boom",
        spellbook_id="book-1", spell_index_id="idx-a", root_cause_code="RuntimeError", root_cause_details="boom",
    )
    other_book_id = _open_root(manager, book="book-2", lineage="idx-a")

    manager.on_lineage_settled("book-1", "idx-a", RiskManager.LINEAGE_SETTLED_REMOVED)
    records = _records(manager)

    assert records[dependent_id].resolved_by == RiskManager.LINEAGE_SETTLED_REMOVED
    assert records[transfer.id].resolved_by == RiskManager.LINEAGE_SETTLED_REMOVED
    assert records[root_id].status == IncidentStatus.open
    assert _record(manager, other_book_id, "book-2").status == IncidentStatus.open


def test_removed_without_a_book_resolves_every_books_incidents(manager: IncidentManager) -> None:
    """
    Verify "removed" with no Book (the lineage left the frame) resolves the lineage's incidents in every Book.

    Contract:
    - Incidents on the lineage in book-1 and book-2 both resolve "removed"; their dependents resolve with them.
    """
    first = _open_root(manager, book="book-1", dependents=[("book-3", "idx-z")])
    second = _open_root(manager, book="book-2")

    manager.on_lineage_settled(None, "idx-root", RiskManager.LINEAGE_SETTLED_REMOVED)

    assert _record(manager, first).resolved_by == RiskManager.LINEAGE_SETTLED_REMOVED
    assert _record(manager, second, "book-2").resolved_by == RiskManager.LINEAGE_SETTLED_REMOVED
    dependent = next(iter(_records(manager, "book-3").values()))
    assert dependent.resolved_by == IncidentManager.RESOLVED_WITH_ROOT


def test_a_repeated_announcement_and_an_unknown_lineage_are_no_ops(manager: IncidentManager) -> None:
    """
    Verify settlement is idempotent.

    Contract:
    - A second identical announcement changes no record; an announcement for a lineage with no incident does
      nothing.
    """
    root_id = _open_root(manager)
    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED)
    before = _record(manager, root_id)

    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_REMOVED)
    manager.on_lineage_settled("book-1", "idx-unknown", RiskManager.LINEAGE_SETTLED_VALIDATED)
    after = _record(manager, root_id)

    assert after == before
    assert (after.resolved_at, after.resolved_by) == (before.resolved_at, RiskManager.LINEAGE_SETTLED_VALIDATED)


def test_a_lineage_that_breaks_again_opens_a_new_incident(manager: IncidentManager) -> None:
    """
    Verify a resolved incident is never refreshed: the next detection opens a new one.

    Contract:
    - A new id, one occurrence; the resolved incident is unchanged.
    """
    first = _open_root(manager)
    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED)
    second = _open_root(manager)

    assert second != first
    assert _record(manager, second).occurrence_count == 1
    assert _record(manager, first).occurrence_count == 1


@pytest.mark.parametrize(
    "spellbook_id, lineage_id, outcome",
    [
        ("book-1", "", "validated"),
        ("book-1", "idx-1", "settled"),
        (None, "idx-1", "validated"),
        ("", "idx-1", "removed"),
    ],
)
def test_on_lineage_settled_refuses_a_malformed_announcement(
        manager: IncidentManager, spellbook_id: Any, lineage_id: str, outcome: str,
) -> None:
    """
    Verify a malformed announcement - a RiskManager bug - raises ValueError.

    Contract:
    - ValueError for an empty lineage, an outcome other than the RiskManager's two, "validated" without a Book, or an
      empty-string Book.
    """
    if outcome == "validated":
        outcome = RiskManager.LINEAGE_SETTLED_VALIDATED
    elif outcome == "removed":
        outcome = RiskManager.LINEAGE_SETTLED_REMOVED

    with pytest.raises(ValueError):
        manager.on_lineage_settled(spellbook_id, lineage_id, outcome)


def test_an_announcement_after_cleanup_records_nothing(registry: DevopsInformationRegistry) -> None:
    """
    Verify the listener is the one non-throwing method: it returns without effect once the manager is cleaned.

    Contract:
    - No error, even for an announcement that would be malformed.
    """
    manager = IncidentManager(registry)
    _open_root(manager)
    manager.cleanup()

    assert manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED) is None
    assert manager.on_lineage_settled(None, "", "anything") is None


# ----------------------------------------------------------------------
# L. Labels
# ----------------------------------------------------------------------

def test_labels_keep_an_incident_unresolved_and_refuse_once_resolved(manager: IncidentManager) -> None:
    """
    Verify labels are an agent's only acts and change no index.

    Contract:
    - An acknowledged root keeps its key: a re-detection refreshes it with its label kept.
    - It resolves like any other, after which a label raises RuntimeError.
    """
    root_id = _open_root(manager)
    root = manager.get_incident(root_id)
    assert root is not None
    root.acknowledge()

    assert _open_root(manager) == root_id
    assert _record(manager, root_id).status == IncidentStatus.acknowledged
    assert _record(manager, root_id).occurrence_count == 2

    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert _record(manager, root_id).status == IncidentStatus.resolved
    with pytest.raises(RuntimeError):
        root.suppress()


# ----------------------------------------------------------------------
# Retention
# ----------------------------------------------------------------------

def test_retention_drops_and_cleans_the_oldest_resolved(manager: IncidentManager) -> None:
    """
    Verify at most 256 resolved incidents are kept per frame, oldest dropped first, and unresolved ones never.

    Contract:
    - After 257 settlements the first resolved incident is gone (`get_incident` answers None) and cleaned.
    - 300 unresolved incidents are all kept.
    """
    assert IncidentManager.RESOLVED_RETENTION == 256
    first_id = _open_root(manager, lineage="idx-0")
    first = manager.get_incident(first_id)
    assert first is not None
    manager.on_lineage_settled("book-1", "idx-0", RiskManager.LINEAGE_SETTLED_VALIDATED)
    for index in range(1, 257):
        _open_root(manager, lineage=f"idx-{index}")
        manager.on_lineage_settled("book-1", f"idx-{index}", RiskManager.LINEAGE_SETTLED_VALIDATED)
    for index in range(300):
        _open_root(manager, lineage=f"open-{index}")

    records = manager.list_records(spellbook_id="book-1")
    resolved = [record for record in records if record.status == IncidentStatus.resolved]
    unresolved = [record for record in records if record.status != IncidentStatus.resolved]

    assert manager.get_incident(first_id) is None
    assert first.cleaned is True
    assert len(resolved) == 256
    assert len(unresolved) == 300


# ----------------------------------------------------------------------
# Q. list_records
# ----------------------------------------------------------------------

def test_records_are_ordered_open_acknowledged_suppressed_resolved(manager: IncidentManager) -> None:
    """
    Verify records come open first, then acknowledged, suppressed and resolved, by opening within each.

    Contract:
    - Six incidents in mixed states come back in status rank, opening order inside a rank.
    """
    ids = [_open_root(manager, lineage=f"idx-{index}") for index in range(6)]
    for position in (0, 3):
        incident = manager.get_incident(ids[position])
        assert incident is not None
        incident.suppress()
    acknowledged = manager.get_incident(ids[4])
    assert acknowledged is not None
    acknowledged.acknowledge()
    manager.on_lineage_settled("book-1", "idx-1", RiskManager.LINEAGE_SETTLED_VALIDATED)

    order = [record.incident_id for record in manager.list_records(spellbook_id="book-1")]

    assert order == [ids[2], ids[5], ids[4], ids[0], ids[3], ids[1]]


def test_records_are_detached_and_frozen(manager: IncidentManager) -> None:
    """
    Verify a record is a frozen snapshot.

    Contract:
    - Assignment raises FrozenInstanceError; a later refresh does not reach an earlier record.
    """
    root_id = _open_root(manager)
    record = _record(manager, root_id)
    _open_root(manager)

    with pytest.raises(FrozenInstanceError):
        record.occurrence_count = 5
    assert record.occurrence_count == 1
    assert _record(manager, root_id).occurrence_count == 2


def test_list_records_filters_by_book_and_status(manager: IncidentManager) -> None:
    """
    Verify `list_records` reads one Book, optionally one status.

    Contract:
    - Only book-1's records; with a status, only that status.
    - ValueError for an empty Book; TypeError for a status that is not an IncidentStatus (a plain str included).
    """
    open_id = _open_root(manager, lineage="idx-1")
    resolved_id = _open_root(manager, lineage="idx-2")
    _open_root(manager, book="book-2", lineage="idx-1")
    manager.on_lineage_settled("book-1", "idx-2", RiskManager.LINEAGE_SETTLED_VALIDATED)

    assert [record.incident_id for record in manager.list_records(spellbook_id="book-1")] == [open_id, resolved_id]
    resolved = manager.list_records(spellbook_id="book-1", status=IncidentStatus.resolved)
    assert [record.incident_id for record in resolved] == [resolved_id]
    with pytest.raises(ValueError):
        manager.list_records(spellbook_id="")
    with pytest.raises(TypeError):
        manager.list_records(spellbook_id="book-1", status="open")


def test_create_incident_records_the_transfer_kinds_outside_the_key(manager: IncidentManager) -> None:
    """
    Verify per-event incidents are never deduplicated and never take a keyed kind's key.

    Contract:
    - Two `create_incident` calls on one lineage give two incidents; a keyed open on the same key opens its own.
    - All three resolve when the Book announces the lineage settled.
    """
    arguments: Dict[str, Any] = {
        "kind": "ownership_transfer_failed", "severity": IncidentSeverity.error, "summary": "boom",
        "spellbook_id": "book-1", "spell_index_id": "idx-root", "root_cause_code": "RuntimeError",
        "root_cause_details": "boom", "conduit_ids": ("source", "target"), "change_id": "tx-7",
    }
    first = manager.create_incident(**arguments)
    second = manager.create_incident(**arguments)
    root_id = _open_root(manager)

    assert len({first.id, second.id, root_id}) == 3
    manager.on_lineage_settled("book-1", "idx-root", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert all(record.status == IncidentStatus.resolved for record in manager.list_records(spellbook_id="book-1"))


# ----------------------------------------------------------------------
# Concurrency (GIL off)
# ----------------------------------------------------------------------

def test_threads_opening_one_key_leave_one_incident_seen_by_each(manager: IncidentManager) -> None:
    """
    Verify N threads opening one key leave one incident counted N times.

    Contract:
    - 8 threads x 50 opens: one incident, occurrence count 400, no error.
    """
    failures: List[BaseException] = []
    start = threading.Barrier(8)

    def opener() -> None:
        """
        Open the same root 50 times once every thread is ready, keeping any failure.
        """
        try:
            start.wait()
            for _ in range(50):
                _open_root(manager)
        except BaseException as exc:
            failures.append(exc)

    threads = [threading.Thread(target=opener) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    records = manager.list_records(spellbook_id="book-1")
    assert failures == []
    assert len(records) == 1
    assert records[0].occurrence_count == 400


def test_opens_racing_settlements_keep_each_key_consistent(manager: IncidentManager) -> None:
    """
    Verify opens racing settlements leave every incident either resolved or the one unresolved incident of its key.

    Contract:
    - At most one unresolved keyed incident per (Book, lineage) at the end.
    - Settling every key afterwards resolves everything, and the next open on a key opens a new incident.
    """
    keys = [f"idx-{index}" for index in range(4)]
    failures: List[BaseException] = []
    start = threading.Barrier(6)

    def opener(offset: int) -> None:
        """
        Open a root 100 times across the keys, starting at `offset`, keeping any failure.
        """
        try:
            start.wait()
            for round_index in range(100):
                _open_root(manager, lineage=keys[(round_index + offset) % len(keys)])
        except BaseException as exc:
            failures.append(exc)

    def settler(offset: int) -> None:
        """
        Settle the keys 100 times, starting at `offset`, keeping any failure.
        """
        try:
            start.wait()
            for round_index in range(100):
                manager.on_lineage_settled(
                    "book-1", keys[(round_index + offset) % len(keys)], RiskManager.LINEAGE_SETTLED_VALIDATED,
                )
        except BaseException as exc:
            failures.append(exc)

    threads = [threading.Thread(target=opener, args=(offset,)) for offset in range(4)]
    threads += [threading.Thread(target=settler, args=(offset,)) for offset in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    unresolved = [
        record for record in manager.list_records(spellbook_id="book-1") if record.status != IncidentStatus.resolved
    ]
    assert len({record.spell_index_id for record in unresolved}) == len(unresolved)
    for key in keys:
        manager.on_lineage_settled("book-1", key, RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert all(
        record.status == IncidentStatus.resolved for record in manager.list_records(spellbook_id="book-1")
    )
    reopened = _open_root(manager, lineage=keys[0])
    assert _record(manager, reopened).occurrence_count == 1


def test_an_incident_that_owes_a_repair_is_closed_only_when_its_lineage_leaves_the_book(
        manager: IncidentManager,
) -> None:
    """
    A passed check settles what a check can settle, and a repair isn't that (GitHub #475).

    Contract:
    - "validated" closes the ordinary transfer incident, and passes over the one that owes a repair.
    - A label works on it as on any other.
    - "removed" closes it.
    """
    arguments: Dict[str, Any] = {
        "kind": "ownership_transfer_failed", "severity": IncidentSeverity.error, "summary": "boom",
        "spellbook_id": "book-1", "spell_index_id": "idx-a", "root_cause_code": "RuntimeError",
        "root_cause_details": "boom",
    }
    undone = manager.create_incident(**arguments)
    incomplete = manager.create_incident(**arguments, repair_owed=True)
    assert (undone.repair_owed, incomplete.repair_owed) == (False, True)

    manager.on_lineage_settled("book-1", "idx-a", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert undone.status is IncidentStatus.resolved
    assert incomplete.status is IncidentStatus.open
    incomplete.acknowledge()
    manager.on_lineage_settled("book-1", "idx-a", RiskManager.LINEAGE_SETTLED_VALIDATED)
    assert incomplete.status is IncidentStatus.acknowledged

    manager.on_lineage_settled("book-1", "idx-a", RiskManager.LINEAGE_SETTLED_REMOVED)
    assert incomplete.status is IncidentStatus.resolved
    assert incomplete.resolved_by == RiskManager.LINEAGE_SETTLED_REMOVED
