import pytest
from threading import Thread
from typing import Any, Dict
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident import Incident
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import IncidentSeverity
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.spellbook.existence.existence import Existence
from tests._cleanup_recheck_support import CleanupRecheckHandshake

# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------

@pytest.fixture
def valid_args():
    return {
        "incident_id": "inc-1",
        "kind": "validation_error",
        "severity": IncidentSeverity.error,
        "summary": "Something went wrong",
        "spellbook_id": "book-1",
        "opened_at": 100.0,
        "spell_index_id": "spell-123",
        "root_ids": ["root-A", "root-B"],
        "details": {"error_code": 500}
    }

@pytest.fixture
def incident(valid_args):
    return Incident(**valid_args)

# ----------------------------------------------------------------------
# 1. Initialization
# ----------------------------------------------------------------------

def test_init_success(incident, valid_args):
    """
    Verify successful initialization populates all fields.

    Contract:
    - ID, kind, severity, summary, and linkage fields match inputs.
    - Status defaults to 'open'.
    - Collections are populated correctly.
    """
    assert incident.id == valid_args["incident_id"]
    assert incident.kind == valid_args["kind"]
    assert incident.severity == valid_args["severity"]
    assert incident.summary == valid_args["summary"]
    assert incident.spell_index_id == valid_args["spell_index_id"]
    assert incident.status == IncidentStatus.open
    assert incident.spellbook_id == valid_args["spellbook_id"]

    # Check collections
    assert incident.root_ids == valid_args["root_ids"]
    assert incident.details == valid_args["details"]

    # A new incident is open, seen once, unresolved and linked to nothing.
    assert incident.occurrence_count == 1
    assert incident.opened_at == valid_args["opened_at"]
    assert incident.last_seen_at == incident.opened_at
    assert incident.resolved_at is None
    assert incident.resolved_by is None
    assert incident.dependent_incident_ids == ()

def test_init_validates_required_fields(valid_args):
    """
    Verify input validation during initialization.

    Contract:
    - incident_id, kind, summary and spellbook_id are mandatory non-empty strings.
    - ValueError is raised if any are missing/empty.
    """
    # Missing Book
    args = valid_args.copy()
    args["spellbook_id"] = ""
    with pytest.raises(ValueError, match="spellbook_id cannot be empty"):
        Incident(**args)

    # Missing ID
    args = valid_args.copy()
    args["incident_id"] = ""
    with pytest.raises(ValueError, match="incident_id cannot be empty"):
        Incident(**args)
        
    # Missing Kind
    args = valid_args.copy()
    args["kind"] = ""
    with pytest.raises(ValueError, match="kind cannot be empty"):
        Incident(**args)
        
    # Missing Summary
    args = valid_args.copy()
    args["summary"] = ""
    with pytest.raises(ValueError, match="summary cannot be empty"):
        Incident(**args)

def test_init_handles_defaults():
    inc = Incident(
        incident_id="inc-2",
        kind="info",
        severity=IncidentSeverity.info,
        summary="Just info",
        spellbook_id="book-1",
        opened_at=5.0,
    )
    assert inc.spell_index_id is None
    assert inc.root_ids == []
    assert inc.details == {}
    assert inc.conduit_ids == ()
    assert inc.change_id is None
    assert inc.found_by is None
    assert inc.root_cause_code is None
    assert inc.root_cause_details is None
    assert inc.root_incident_id is None

# ----------------------------------------------------------------------
# 2. Properties & Snapshots
# ----------------------------------------------------------------------

def test_root_ids_returns_copy(incident):
    """
    Verify `root_ids` property returns a safe copy.

    Contract:
    - Modifying the returned list must NOT affect the internal state.
    """
    roots = incident.root_ids
    roots.append("mutated")
    assert "mutated" not in incident.root_ids

def test_details_returns_copy(incident):
    """
    Verify `details` property returns a safe copy.

    Contract:
    - Modifying the returned dictionary must NOT affect the internal state.
    """
    details = incident.details
    details["mutated"] = True
    assert "mutated" not in incident.details

# ----------------------------------------------------------------------
# 3. State Transitions
# ----------------------------------------------------------------------

def test_acknowledge(incident):
    """Verify transition to 'acknowledged' status."""
    assert incident.status == IncidentStatus.open
    incident.acknowledge()
    assert incident.status == IncidentStatus.acknowledged

def test_resolve(incident):
    """
    Verify transition to 'resolved' status.

    Contract:
    - `resolve` records when and why the incident was resolved.
    """
    incident.resolve(resolved_at=200.0, resolved_by="validated")
    assert incident.status == IncidentStatus.resolved
    assert incident.resolved_at == 200.0
    assert incident.resolved_by == "validated"

def test_suppress(incident):
    """Verify transition to 'suppressed' status."""
    incident.suppress()
    assert incident.status == IncidentStatus.suppressed

def test_acknowledge_idempotent(incident):
    """Verify `acknowledge` is safe to call multiple times."""
    incident.acknowledge()
    incident.acknowledge()
    assert incident.status == IncidentStatus.acknowledged

def test_resolve_idempotent(incident):
    """
    Verify `resolve` is safe to call multiple times and the first resolution stands.

    Contract:
    - A second `resolve` changes neither the time nor the reason the first one recorded.
    """
    incident.resolve(resolved_at=200.0, resolved_by="validated")
    incident.resolve(resolved_at=300.0, resolved_by="removed")
    assert incident.status == IncidentStatus.resolved
    assert incident.resolved_at == 200.0
    assert incident.resolved_by == "validated"

def test_resolve_refuses_an_empty_reason(incident: Incident) -> None:
    """
    Verify `resolve` names why the incident was resolved.

    Contract:
    - An empty `resolved_by` raises ValueError and leaves the incident unresolved.
    """
    with pytest.raises(ValueError, match="resolved_by"):
        incident.resolve(resolved_at=200.0, resolved_by="")
    assert incident.status == IncidentStatus.open

def test_suppress_idempotent(incident):
    """Verify `suppress` is safe to call multiple times."""
    incident.suppress()
    incident.suppress()
    assert incident.status == IncidentStatus.suppressed

def test_concurrency_state_change(incident):
    """
    Verify labels applied from many threads leave a label, never a resolution.

    Contract:
    - Labels move freely between acknowledged and suppressed under concurrent callers (GIL off in this suite).
    - No label call raises while the incident is unresolved.
    """
    failures = []

    def worker():
        try:
            for _ in range(100):
                incident.acknowledge()
                incident.suppress()
        except BaseException as exc:
            failures.append(exc)

    threads = [Thread(target=worker) for _ in range(5)]
    for t in threads: t.start()
    for t in threads: t.join()

    assert failures == []
    assert incident.status in (IncidentStatus.acknowledged, IncidentStatus.suppressed)

def test_labels_race_a_resolution_and_it_stands(incident: Incident) -> None:
    """
    Verify a resolution racing label callers is never undone.

    Contract:
    - Every label call either lands before the resolution or raises RuntimeError after it.
    - The incident ends resolved, with the resolution's reason.
    """
    unexpected = []
    refusals = []

    def labeller() -> None:
        """
        Apply both labels 200 times, keeping each refusal and anything unexpected.
        """
        for _ in range(200):
            try:
                incident.acknowledge()
                incident.suppress()
            except RuntimeError as refused:
                refusals.append(refused)
            except BaseException as exc:
                unexpected.append(exc)

    threads = [Thread(target=labeller) for _ in range(4)]
    for t in threads: t.start()
    incident.resolve(resolved_at=200.0, resolved_by="removed")
    for t in threads: t.join()

    assert unexpected == []
    assert all("inc-1" in str(refused) for refused in refusals)
    assert incident.status == IncidentStatus.resolved
    assert incident.resolved_by == "removed"

def test_labels_move_freely_while_unresolved(incident: Incident) -> None:
    """
    Verify open, acknowledged and suppressed move freely into one another.

    Contract:
    - acknowledge, suppress and acknowledge again each take effect.
    """
    incident.acknowledge()
    incident.suppress()
    incident.acknowledge()
    assert incident.status == IncidentStatus.acknowledged

def test_labels_refuse_a_resolved_incident(incident: Incident) -> None:
    """
    Verify a label cannot reopen what only melder resolves.

    Contract:
    - acknowledge and suppress on a resolved incident raise RuntimeError naming the incident.
    - The incident stays resolved.
    """
    incident.resolve(resolved_at=200.0, resolved_by="validated")
    with pytest.raises(RuntimeError, match="inc-1"):
        incident.acknowledge()
    with pytest.raises(RuntimeError, match="inc-1"):
        incident.suppress()
    assert incident.status == IncidentStatus.resolved

def test_init_optional_lists_none():
    inc = Incident(
        "id", "k", IncidentSeverity.info, "s", spellbook_id="book-1", opened_at=1.0, root_ids=None, details=None,
        conduit_ids=None,
    )
    assert inc.root_ids == []
    assert inc.details == {}
    assert inc.conduit_ids == ()

def test_repr_smoke(incident):
    """Verify repr does not crash."""
    r = repr(incident)
    assert isinstance(r, str)
    # Default repr includes class name
    assert "Incident" in r

# ----------------------------------------------------------------------
# 4. Cleanup
# ----------------------------------------------------------------------

def test_cleanup_clears_state(incident):
    """
    Verify `cleanup` resets all internal state.

    Contract:
    - cleaned flag is True.
    - internal collections are nulled.
    """
    incident.cleanup()
    
    assert incident._cleaned
    assert not hasattr(incident, '_root_ids')
    assert not hasattr(incident, '_details')
    assert not hasattr(incident, '_id')
    # The lifecycle fields go with the rest (post-cleanup field contract).
    assert not hasattr(incident, '_conduit_ids')
    assert not hasattr(incident, '_dependent_incident_ids')
    assert not hasattr(incident, '_spellbook_id')
    assert not hasattr(incident, '_resolved_by')

def test_cleanup_is_idempotent(incident):
    incident.cleanup()
    incident.cleanup() # Should be safe

def test_access_after_cleanup_raises(incident):
    """
    Verify public accessors raise RuntimeError after cleanup.
    """
    incident.cleanup()
    
    with pytest.raises((RuntimeError, AttributeError)):
        _ = incident.id
        
    with pytest.raises((RuntimeError, AttributeError)):
        _ = incident.summary
        
    with pytest.raises((RuntimeError, AttributeError)):
        incident.acknowledge()

# ----------------------------------------------------------------------
# 5. Thread Safety (Basic)
# ----------------------------------------------------------------------

def test_lock_creation(incident):
    from threading import RLock
    assert isinstance(incident._lock, type(RLock()))


def test_cleanup_rechecks_cleaned_inside_lock(incident: Incident) -> None:
    """
    Verify the inner cleanup re-check under concurrent teardown.

    Contract:
    - A second cleanup caller may pass the outer `_cleaned` check.
    - The inner `_cleaned` check inside the lock returns safely without error.
    - The handshake holds the first caller inside the lock until the second has passed the outer check and is
      about to block; the first caller then runs the real cleanup, and the second must return at the inner check.
      Without that check the teardown would run twice and a caller would raise on an attribute the other had
      already deleted.
    - Both callers must finish without raising; the incident must read cleaned with its `_lock` dropped.
    - The callers are ordered by the handshake, not by timing: the earlier hand-made lock could lose its signal
      and failed on CI (GitHub #206; TASK-2026-11-08-deterministic_cleanup_recheck_handshake).

    Args:
        incident: A live incident from the `incident` fixture.

    Returns:
        None.
    """
    handshake = CleanupRecheckHandshake()
    incident._lock = handshake.lock

    handshake.run(incident.cleanup)

    assert incident._cleaned is True
    assert not hasattr(incident, '_lock')


# ----------------------------------------------------------------------
# 6. Manager-only lifecycle methods: refresh, convert, links
# ----------------------------------------------------------------------

def test_refresh_counts_the_occurrence_and_replaces_what_it_is_given(incident: Incident) -> None:
    """
    Verify `_refresh` records a re-detection.

    Contract:
    - occurrence_count + 1; last_seen_at moves to the given time and never backwards.
    - A given summary, root cause, root ids, change id and found_by replace the held ones; None keeps them.
    - Conduit ids are added in first-occurrence order, without duplicates.
    - The label and the id are kept.
    """
    incident.acknowledge()
    incident._refresh(
        seen_at=150.0, summary="Seen again", root_cause_code="CODE", root_cause_details="why",
        root_ids=("spell-2",), conduit_ids=("c-1", "c-2", "c-1"), change_id="tx-2",
    )
    incident._refresh(seen_at=120.0, conduit_ids=("c-2", "c-3"))

    assert incident.occurrence_count == 3
    assert incident.last_seen_at == 150.0
    assert incident.summary == "Seen again"
    assert (incident.root_cause_code, incident.root_cause_details) == ("CODE", "why")
    assert incident.root_ids == ["spell-2"]
    assert incident.conduit_ids == ("c-1", "c-2", "c-3")
    assert incident.change_id == "tx-2"
    assert incident.found_by is None
    assert incident.status == IncidentStatus.acknowledged
    assert incident.id == "inc-1"

def test_convert_turns_the_incident_into_another_kind_in_place(valid_args: Dict[str, Any]) -> None:
    """
    Verify `_convert` changes the kind in place.

    Contract:
    - kind, severity, summary, root cause and root ids take the given values; the id stays.
    - A None change id or found_by keeps the held one; a given one replaces it.
    - The root link is cleared (a converted dependent becomes a root of its own) and the label is kept.
    - occurrence_count + 1.
    """
    args = dict(valid_args, kind="impacted_by_dependency", severity=IncidentSeverity.warning,
                change_id="tx-1", root_incident_id="inc-9")
    dependent = Incident(**args)
    dependent.suppress()

    dependent._convert(
        kind="spell_broken", severity=IncidentSeverity.error, summary="Broken itself",
        root_cause_code="CODE", root_cause_details="why", root_ids=("spell-7",), conduit_ids=("c-9",),
        change_id=None, found_by="meld", seen_at=160.0,
    )

    assert dependent.id == "inc-1"
    assert dependent.kind == "spell_broken"
    assert dependent.severity == IncidentSeverity.error
    assert dependent.summary == "Broken itself"
    assert dependent.root_ids == ["spell-7"]
    assert dependent.change_id == "tx-1"
    assert dependent.found_by == "meld"
    assert dependent.root_incident_id is None
    assert dependent.status == IncidentStatus.suppressed
    assert dependent.occurrence_count == 2
    assert dependent.last_seen_at == 160.0

def test_dependents_are_added_once_and_removed(incident: Incident) -> None:
    """
    Verify the root side of the dependent links.

    Contract:
    - `_add_dependent` appends in order and ignores a repeat; `_remove_dependent` drops an id and ignores an
      unknown one.
    - `dependent_incident_ids` is a tuple snapshot.
    """
    incident._add_dependent("inc-2")
    incident._add_dependent("inc-3")
    incident._add_dependent("inc-2")
    snapshot = incident.dependent_incident_ids
    incident._remove_dependent("inc-2")
    incident._remove_dependent("inc-404")

    assert snapshot == ("inc-2", "inc-3")
    assert incident.dependent_incident_ids == ("inc-3",)

def test_a_resolved_incident_is_never_refreshed_converted_or_linked(incident: Incident) -> None:
    """
    Verify resolved incidents are final.

    Contract:
    - `_refresh`, `_convert` and `_add_dependent` on a resolved incident raise RuntimeError and change nothing.
    """
    incident.resolve(resolved_at=200.0, resolved_by="validated")

    with pytest.raises(RuntimeError, match="inc-1"):
        incident._refresh(seen_at=300.0)
    with pytest.raises(RuntimeError, match="inc-1"):
        incident._convert(
            kind="spell_broken", severity=IncidentSeverity.error, summary="s", root_cause_code="C",
            root_cause_details="d", root_ids=(), conduit_ids=(), change_id=None, found_by="meld", seen_at=300.0,
        )
    with pytest.raises(RuntimeError, match="inc-1"):
        incident._add_dependent("inc-2")
    assert incident.occurrence_count == 1
    assert incident.dependent_incident_ids == ()


# ----------------------------------------------------------------------
# 7. Value-only details and records
# ----------------------------------------------------------------------

def test_details_are_stored_as_values(valid_args: Dict[str, Any]) -> None:
    """
    Verify details pass through `IncidentRecord.value_details` at construction.

    Contract:
    - An Enum member becomes its value; a value that is not a value type raises TypeError at the producer's call.
    - The details property returns a copy a caller cannot use to change the incident.
    """
    stored = Incident(**dict(valid_args, details={"creations": {"existence": Existence.unique}, "ids": ["a"]}))
    copy = stored.details
    copy["ids"].append("b")

    assert stored.details == {"creations": {"existence": "unique"}, "ids": ["a"]}
    with pytest.raises(TypeError, match="details"):
        Incident(**dict(valid_args, details={"bad": object()}))

def test_to_record_copies_every_field(incident: Incident) -> None:
    """
    Verify `to_record` returns a detached IncidentRecord of the incident.

    Contract:
    - Every field is copied; severity and status are the enums' plain values.
    - The record does not follow a later refresh.
    """
    incident._add_dependent("inc-2")
    record = incident.to_record()
    incident._refresh(seen_at=150.0, summary="later")

    assert isinstance(record, IncidentRecord)
    assert record.incident_id == "inc-1"
    assert record.kind == "validation_error"
    assert record.severity == "error" and record.severity == IncidentSeverity.error
    assert record.status == "open" and record.status == IncidentStatus.open
    assert record.summary == "Something went wrong"
    assert record.spellbook_id == "book-1"
    assert record.spell_index_id == "spell-123"
    assert record.root_ids == ("root-A", "root-B")
    assert record.dependent_incident_ids == ("inc-2",)
    assert record.occurrence_count == 1
    assert record.opened_at == record.last_seen_at == 100.0
    assert record.resolved_at is None and record.resolved_by is None
    assert record.details == {"error_code": 500}

def test_to_record_refuses_an_incident_without_a_lineage(valid_args: Dict[str, Any]) -> None:
    """
    Verify a record always names its lineage.

    Contract:
    - An incident built without a spell_index_id (only possible outside the IncidentManager) has no record:
      `to_record` raises RuntimeError naming it.
    """
    orphan = Incident(**dict(valid_args, spell_index_id=None))
    with pytest.raises(RuntimeError, match="inc-1"):
        orphan.to_record()
