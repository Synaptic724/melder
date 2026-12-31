"""
Unit tests for pointing a class at the cause of its failure (GitHub #529, design D25 and D99).

Contract under test:
- `IncidentManager.open_impacted_by_dependency_incident` points a class's key at the first cause holding a
  `spell_broken` incident: a new `impacted_by_dependency`, or a `validation_required` or `spell_broken` incident
  converted in place (what pointed to a converted root points to the new one); an incident that already points
  somewhere keeps its root; with no cause root nothing changes.
- `broken_spell_incident_id` names a key's `spell_broken` incident.
- `fault_sources` tells a class's own fault from the faults of the classes it is built on.
- `only_visibility_gaps` is a borrower refused for what it doesn't hold.

Every run uses the GIL off (`-X gil=0`), as every test run in this repository.
"""
from collections.abc import Iterator
from typing import Any, List, Optional, Sequence, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.spellbook.spell_compiler.system.system_diagnostic import (
    SystemDiagnostic,
    SystemDiagnosticSeverity,
)


@pytest.fixture
def manager() -> Iterator[IncidentManager]:
    """
    Yield a fresh IncidentManager over its own registry, both cleaned after the test.

    Yields:
        IncidentManager: The manager under test.
    """
    registry = DevopsInformationRegistry("pointing-frame")
    built = IncidentManager(registry)
    yield built
    built.cleanup()
    registry.cleanup()


def _root(manager: IncidentManager, *, lineage: str = "idx-cause", spell_id: str = "spell-cause",
          dependents: Sequence[Tuple[str, str]] = ()) -> str:
    """
    Returns:
        str: The id of a `spell_broken` root on (book-1, lineage).
    """
    return manager.open_broken_spell_incident(
        spellbook_id="book-1", spell_index_id=lineage, spell_id=spell_id, spell_name="Cause",
        summary="Spell 'Cause' is broken.", root_cause_code="scope_ordering_violation",
        root_cause_details="Cause holds a shorter one", change_id=None, found_by="meld", conduit_ids=("conduit-1",),
        dependents=dependents,
    )


def _point(manager: IncidentManager, *, lineage: str = "idx-class", book: str = "book-1",
           causes: Sequence[Tuple[str, str, str]] = (("book-1", "idx-cause", "Cause"),),
           found_by: Optional[str] = "meld", change_id: Optional[str] = None) -> Optional[str]:
    """
    Returns:
        Optional[str]: What pointing (book, lineage) at `causes` returns.
    """
    return manager.open_impacted_by_dependency_incident(
        spellbook_id=book, spell_index_id=lineage, causes=causes, change_id=change_id, found_by=found_by,
        conduit_ids=("conduit-2",),
    )


def _record(manager: IncidentManager, incident_id: str, book: str = "book-1") -> IncidentRecord:
    """
    Returns:
        IncidentRecord: One incident of a Book.
    """
    return {record.incident_id: record for record in manager.list_records(spellbook_id=book)}[incident_id]


def test_a_key_with_nothing_opens_a_pointing_incident(manager: IncidentManager) -> None:
    """The new incident is a warning under the root, with its cause, naming it; the root lists it."""
    root_id = _root(manager)

    pointed = _point(manager)

    record = _record(manager, pointed)
    assert (record.kind, record.severity, record.status) == ("impacted_by_dependency", "warning", "open")
    assert (record.root_incident_id, record.found_by, record.change_id) == (root_id, "meld", None)
    assert (record.root_cause_code, record.root_cause_details) == (
        "scope_ordering_violation", "Cause holds a shorter one")
    assert record.summary == (
        f"Broken only because spell 'Cause' (spell_id spell-cause) in Spellbook book-1, which it depends on, is "
        f"broken (incident {root_id}); it resolves with that incident.")
    assert _record(manager, root_id).dependent_incident_ids == (pointed,)


def test_a_validation_required_incident_converts_in_place(manager: IncidentManager) -> None:
    """A class that owed a check and fails for its cause keeps its incident's id and change id."""
    root_id = _root(manager)
    pending = manager.open_validation_required_incident(
        spellbook_id="book-1", spell_index_id="idx-class", spell_id="spell-class", spell_name="Class",
        summary="owes a check", change_id="tx-7", conduit_ids=("conduit-1",),
    )

    assert _point(manager) == pending

    record = _record(manager, pending)
    assert (record.kind, record.root_incident_id, record.change_id) == ("impacted_by_dependency", root_id, "tx-7")
    assert record.occurrence_count == 2
    assert set(record.conduit_ids) == {"conduit-1", "conduit-2"}


def test_a_root_of_its_own_converts_and_what_pointed_to_it_moves(manager: IncidentManager) -> None:
    """A class that was broken by itself and now fails only for a cause points there, and so do its dependents."""
    own = manager.open_broken_spell_incident(
        spellbook_id="book-1", spell_index_id="idx-class", spell_id="spell-class", spell_name="Class",
        summary="Spell 'Class' is broken.", root_cause_code="AMBIGUOUS_PROVIDER", root_cause_details="two",
        change_id=None, found_by="meld", conduit_ids=(), dependents=(("book-1", "idx-above"),),
    )
    [above] = _record(manager, own).dependent_incident_ids
    root_id = _root(manager)

    assert _point(manager) == own

    converted = _record(manager, own)
    moved = _record(manager, above)
    assert (converted.kind, converted.root_incident_id, converted.dependent_incident_ids) == (
        "impacted_by_dependency", root_id, ())
    assert (moved.kind, moved.root_incident_id, moved.root_cause_code) == (
        "impacted_by_dependency", root_id, "scope_ordering_violation")
    assert "'Cause' (spell_id spell-cause)" in moved.summary
    assert set(_record(manager, root_id).dependent_incident_ids) == {own, above}
    manager.on_lineage_settled("book-1", "idx-cause", "validated")
    assert [_record(manager, item).status for item in (root_id, own, above)] == ["resolved"] * 3


def test_a_pointing_incident_keeps_its_root(manager: IncidentManager) -> None:
    """An incident keeps one cause: pointing it again, even at another root, changes nothing."""
    first = _root(manager)
    pointed = _point(manager)
    _root(manager, lineage="idx-other", spell_id="spell-other")

    again = _point(manager, causes=(("book-1", "idx-other", "Cause"),))

    assert again == pointed
    assert (_record(manager, pointed).root_incident_id, _record(manager, pointed).occurrence_count) == (first, 1)


@pytest.mark.parametrize("causes", [(), (("book-1", "idx-nothing", "Cause"),), (("book-1", "idx-pending", "Cause"),)],
                         ids=["no causes", "cause without incident", "cause only owing a check"])
def test_without_a_cause_root_nothing_changes(manager: IncidentManager,
                                              causes: Sequence[Tuple[str, str, str]]) -> None:
    """None is returned and nothing opens."""
    manager.open_validation_required_incident(
        spellbook_id="book-1", spell_index_id="idx-pending", spell_id="spell-p", spell_name="P", summary="owes",
        change_id="tx-1", conduit_ids=(),
    )
    before = manager.list_records(spellbook_id="book-1")

    assert _point(manager, causes=causes) is None

    assert manager.list_records(spellbook_id="book-1") == before


def test_the_first_cause_with_a_root_is_used(manager: IncidentManager) -> None:
    """Causes are tried in order; a borrower's cause in the owner's Book is found."""
    root_id = manager.open_broken_spell_incident(
        spellbook_id="book-owner", spell_index_id="idx-cause", spell_id="spell-cause", spell_name="Cause",
        summary="broken", root_cause_code="STRUCTURE_NOT_VALID", root_cause_details="d", change_id=None,
        found_by="meld", conduit_ids=(), dependents=(),
    )

    pointed = _point(manager, causes=(("book-1", "idx-cause", "Cause"), ("book-owner", "idx-cause", "Cause")))

    assert _record(manager, pointed).root_incident_id == root_id


def test_a_class_and_cause_on_one_key_are_left_alone(manager: IncidentManager) -> None:
    """Pointing a root at itself changes nothing."""
    root_id = _root(manager)

    assert _point(manager, lineage="idx-cause") == root_id

    record = _record(manager, root_id)
    assert (record.kind, record.root_incident_id, record.dependent_incident_ids) == ("spell_broken", None, ())


@pytest.mark.parametrize("overrides", [
    {"book": ""}, {"lineage": ""}, {"found_by": None}, {"change_id": "tx-1"}, {"found_by": ""},
], ids=["no book", "no lineage", "neither", "both", "empty check"])
def test_arguments_are_checked_before_anything_changes(manager: IncidentManager, overrides: dict) -> None:
    """A bad argument raises and nothing opens."""
    _root(manager)
    before = manager.list_records(spellbook_id="book-1")

    with pytest.raises(ValueError):
        _point(manager, **overrides)

    assert manager.list_records(spellbook_id="book-1") == before


def test_broken_spell_incident_id_names_only_a_spell_broken_root(manager: IncidentManager) -> None:
    """Nothing, a pointing incident and a resolved root answer None."""
    assert manager.broken_spell_incident_id("book-1", "idx-cause") is None
    root_id = _root(manager)
    assert manager.broken_spell_incident_id("book-1", "idx-cause") == root_id
    _point(manager)
    assert manager.broken_spell_incident_id("book-1", "idx-class") is None
    manager.on_lineage_settled("book-1", "idx-cause", "validated")
    assert manager.broken_spell_incident_id("book-1", "idx-cause") is None


def test_the_new_calls_refuse_a_cleaned_manager() -> None:
    """After cleanup both raise."""
    registry = DevopsInformationRegistry("pointing-cleaned")
    cleaned = IncidentManager(registry)
    cleaned.cleanup()
    registry.cleanup()

    with pytest.raises(RuntimeError):
        cleaned.broken_spell_incident_id("book-1", "idx")
    with pytest.raises(RuntimeError):
        _point(cleaned)


def _finding(code: str, spell_id: Optional[str] = None, root_id: Optional[str] = None,
             severity: SystemDiagnosticSeverity = SystemDiagnosticSeverity.ERROR) -> SystemDiagnostic:
    """
    Returns:
        SystemDiagnostic: One finding of a check.
    """
    return SystemDiagnostic(code=code, message=f"{code} message", severity=severity, spell_id=spell_id,
                            root_id=root_id)


@pytest.mark.parametrize("findings, expected", [
    ([], (False, ())),
    ([_finding("scope_ordering_violation", spell_id="cause")], (False, ("cause",))),
    ([_finding("scope_ordering_violation", spell_id="me")], (True, ())),
    ([_finding("broken_spell_in_dag", spell_id="cause", root_id="me"), _finding("root_not_viable", root_id="me")],
     (False, ("cause",))),
    ([_finding("root_not_viable", root_id="me")], (False, ())),
    ([_finding("cycle_detected")], (True, ())),
    ([_finding("visibility_gap_dependency_filtered", spell_id="missing")], (True, ())),
    ([_finding("scope_ordering_violation", spell_id="cause"), _finding("lineage_conduit_conflict")],
     (True, ("cause",))),
    ([_finding("scope_ordering_violation", spell_id="b"), _finding("contract_key_missing", spell_id="a"),
      _finding("identity_mixing_detected", spell_id="b")], (False, ("b", "a"))),
    ([_finding("scope_ordering_violation", spell_id="cause", severity=SystemDiagnosticSeverity.WARNING)],
     (False, ())),
], ids=["nothing", "another's", "own", "broken below", "restating only", "graph fault", "gap is own", "both",
        "causes in order, once", "warnings don't count"])
def test_fault_sources_tells_own_faults_from_the_causes(findings: List[SystemDiagnostic],
                                                        expected: Tuple[bool, Tuple[str, ...]]) -> None:
    """Own faults and the named classes, from the findings' codes and spell ids."""
    assert IncidentManager.fault_sources("me", findings) == expected


@pytest.mark.parametrize("findings, expected", [
    ([], False),
    ([_finding("visibility_gap_dependency_filtered", spell_id="x")], True),
    ([_finding("visibility_gap_dependency_filtered", spell_id="x"), _finding("scope_ordering_violation", "y")], False),
    ([_finding("visibility_gap_dependency_filtered", "x", severity=SystemDiagnosticSeverity.WARNING)], False),
], ids=["nothing", "a gap", "a gap and a fault", "a warned gap"])
def test_only_visibility_gaps_is_a_borrower_missing_parts(findings: List[SystemDiagnostic], expected: bool) -> None:
    """Every ERROR finding is a class the Book can't see, and there is one."""
    assert IncidentManager.only_visibility_gaps(findings) is expected
