"""
Unit tests: `Conduit.validate_resolution()` records the broken spells its structural run finds (producer P7; patch
incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section E; Settled Choice 8; story #372,
melder 0.2.8335).

WHY THIS EXISTS. `validate_resolution()` runs what it ran before - the Book's structural phases, then the conduit's
resolution phases - and when the structural run raises SpellbookValidationError it now records, in a dynamic frame,
one `spell_broken` incident per broken spell of that error, in order: pinned to the lineage's owner Book (the spell's
own Book when the registry records no owner), found by "validate_resolution", no change id, the resolution conduit,
the root cause from the spell's Phase-4 errors, and the dependents that have an open reason in their Book (their owner
Book, or the pinned one when none is recorded); then the post-open check. The same error object is re-raised
with no first line added; a recording failure is a note on it and the next spell still records. An automatic frame
runs no phase and records nothing (0.2.8347, GitHub #392).

The conduits are the conftest's, over a stub Book whose structural run raises the error each test builds, and a stub
frame whose DevOps plane holds a recording IncidentManager double and a RiskManager double.
"""
from types import SimpleNamespace
from typing import ClassVar, Dict, Iterable, List, Optional, Set, Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


def _notes(error: BaseException) -> List[str]:
    """
    Return the notes added to an error, or none.

    Args:
        error: The raised error.

    Returns:
        List[str]: Its `__notes__`; empty when no note was added (the attribute exists only after `add_note`).
    """
    try:
        return list(error.__notes__)
    except AttributeError:
        return []


class _IncidentManagerDouble:
    """
    Records the opens and announcements; raises `open_errors[spell_id]` for a planned failure.
    """

    def __init__(self, open_errors: Optional[Dict[str, Exception]] = None) -> None:
        """
        Args:
            open_errors: Spell id -> the error its open raises.
        """
        self.open_errors: Dict[str, Exception] = open_errors if open_errors is not None else {}
        self.opened: List[Dict[str, object]] = []
        self.settled: List[Tuple[Optional[str], str, str]] = []

    def open_broken_spell_incident(self, **kwargs: object) -> str:
        """
        Record one open.

        Returns:
            str: "inc-<n>", n counting the recorded opens.
        """
        planned = self.open_errors.get(str(kwargs["spell_id"]))
        if planned is not None:
            raise planned
        self.opened.append(dict(kwargs))
        return f"inc-{len(self.opened)}"

    def on_lineage_settled(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Record one announcement."""
        self.settled.append((spellbook_id, lineage_id, outcome))


class _RiskManagerDouble:
    """Answers `lineage_has_open_reason` from a set of (Book id, lineage id) pairs."""

    LINEAGE_SETTLED_VALIDATED: ClassVar[str] = "validated"

    def __init__(self, open_lineages: Iterable[Tuple[str, str]]) -> None:
        """
        Args:
            open_lineages: The pairs with an open reason.
        """
        self.open_lineages: Set[Tuple[str, str]] = set(open_lineages)

    def lineage_has_open_reason(self, spellbook_id: str, lineage_id: str) -> bool:
        """
        Returns:
            bool: Whether the pair has an open reason.
        """
        return (spellbook_id, lineage_id) in self.open_lineages


class _Registry:
    """The registry reads P7 makes: owner Books and the dependents walk."""

    def __init__(self, owners: Dict[str, str], dependents: Dict[str, Set[str]]) -> None:
        """
        Args:
            owners: Lineage id -> owner Book id.
            dependents: Lineage id -> its downstream lineages.
        """
        self.owners = owners
        self.dependents = dependents

    def owner_spellbook_id(self, index_id: str) -> Optional[str]:
        """Return the owner Book, or None."""
        return self.owners.get(index_id)

    def dependents_of(self, index_ids: Iterable[str]) -> Set[str]:
        """Return the downstream lineages of the seeds."""
        result: Set[str] = set()
        for index_id in index_ids:
            result |= self.dependents.get(index_id, set())
        return result

    def get_conduit_resolution_state(self, conduit_id: str) -> str:
        """The state `validate_resolution` returns when nothing is broken."""
        return f"state-of-{conduit_id}"


class _Check:
    """
    One `validate_resolution()` whose structural run finds `broken` spells.

    Contract:
        - Spells `<name lower>-1` of lineage `lin-<name lower>`, with one Phase-4 error ("CODE_<NAME>").
        - `error` is the structural run's SpellbookValidationError over the broken spells.
    """

    TAIL: ClassVar[str] = (
        "it stays broken until its cause is fixed and a check passes - after a fix that does not re-gate it (such "
        "as disposing one of two competing providers), run validate_resolution()."
    )

    def __init__(
            self,
            spellbook_stub: MagicMock,
            conduit: Conduit,
            *,
            broken: Iterable[str],
            owners: Dict[str, str],
            dependents: Optional[Dict[str, Set[str]]] = None,
            open_lineages: Iterable[Tuple[str, str]] = (),
            open_errors: Optional[Dict[str, Exception]] = None,
    ) -> None:
        """
        Wire the doubles into the stub Book and the conduit's stub frame.

        Args:
            spellbook_stub: The conftest's Book double.
            conduit: The conduit under test.
            broken: The names of the broken spells, in the error's order.
            owners: Lineage id -> owner Book id.
            dependents: Lineage id -> downstream lineages.
            open_lineages: The pairs with an open reason.
            open_errors: Spell id -> the error its open raises.
        """
        self.registry = _Registry(owners, dependents if dependents is not None else {})
        self.spells = [self._spell(name) for name in broken]
        self.error = SpellbookValidationError(list(self.spells))
        self.incidents = _IncidentManagerDouble(open_errors)
        spellbook_stub._spell_system_states = self.registry
        spellbook_stub._run_structural_phases = MagicMock(side_effect=self.error)
        spellbook_stub._run_resolution_phases_for_conduit = MagicMock()
        dev_ops_manager = conduit._aetheric_frame.dev_ops_manager
        dev_ops_manager.incident_manager = self.incidents
        dev_ops_manager.risk_manager = _RiskManagerDouble(open_lineages)

    def _spell(self, name: str) -> SimpleNamespace:
        """
        Returns:
            SimpleNamespace: A broken spell double named `name`, whose own Book's id is `book-own`.
        """
        key = name.lower()
        return SimpleNamespace(
            spell_name=name, spell_id=f"{key}-1", spell_index=SimpleNamespace(id=f"lin-{key}"),
            _spell_system_states=self.registry, _spellbook=SimpleNamespace(id="book-own"),
            validation_result_phase4=SimpleNamespace(
                errors=[SimpleNamespace(code=f"CODE_{name.upper()}", message=f"{name} is broken")],
            ),
        )


def test_validate_resolution_opens_one_root_per_broken_spell_and_reraises_the_same_error(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    Each broken spell of the structural run's error opens `spell_broken` on its owner Book, in order, found by
    "validate_resolution", with the conduit, its Phase-4 root cause and its filtered dependents - each paired with its
    owner Book or, with none recorded, the incident's pinned Book, and kept only with an open reason there (lin-w and
    lin-x are named; lin-y and lin-z are not); the error raised is that very error with no first line added and no
    note, and the resolution run does not start.
    """
    check = _Check(
        spellbook_stub, conduit_dynamic_normal, broken=["Alpha", "Beta"],
        owners={"lin-alpha": "book-1", "lin-beta": "book-1", "lin-x": "book-1", "lin-y": "book-2"},
        dependents={"lin-alpha": {"lin-w", "lin-x", "lin-y", "lin-z"}},
        open_lineages={("book-1", "lin-alpha"), ("book-1", "lin-beta"), ("book-1", "lin-w"), ("book-1", "lin-x")},
    )

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert raised.value is check.error
    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Alpha, Beta."
    assert _notes(raised.value) == []
    assert check.incidents.opened == [
        {
            "spellbook_id": "book-1", "spell_index_id": "lin-alpha", "spell_id": "alpha-1", "spell_name": "Alpha",
            "summary": (
                "'Alpha' (spell_id alpha-1) is broken: validate_resolution() found it failing its structural check; "
                + _Check.TAIL
            ),
            "root_cause_code": "CODE_ALPHA", "root_cause_details": "Alpha is broken",
            "change_id": None, "found_by": "validate_resolution", "conduit_ids": (conduit_dynamic_normal._id,),
            "dependents": [("book-1", "lin-w"), ("book-1", "lin-x")],
        },
        {
            "spellbook_id": "book-1", "spell_index_id": "lin-beta", "spell_id": "beta-1", "spell_name": "Beta",
            "summary": (
                "'Beta' (spell_id beta-1) is broken: validate_resolution() found it failing its structural check; "
                + _Check.TAIL
            ),
            "root_cause_code": "CODE_BETA", "root_cause_details": "Beta is broken",
            "change_id": None, "found_by": "validate_resolution", "conduit_ids": (conduit_dynamic_normal._id,),
            "dependents": [],
        },
    ]
    assert check.incidents.settled == []
    spellbook_stub._run_resolution_phases_for_conduit.assert_not_called()


def test_a_recording_failure_is_a_note_on_the_error_and_the_next_spell_still_records(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    Invariant 9: one spell's recording failing becomes one note on the re-raised error, naming that spell; the
    following spell is still recorded.
    """
    check = _Check(
        spellbook_stub, conduit_dynamic_normal, broken=["Alpha", "Beta"],
        owners={"lin-alpha": "book-1", "lin-beta": "book-1"},
        open_lineages={("book-1", "lin-alpha"), ("book-1", "lin-beta")},
        open_errors={"alpha-1": RuntimeError("boom")},
    )

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert raised.value is check.error
    assert raised.value.__notes__ == [
        "The incident for 'Alpha' (spell_id alpha-1) could not be recorded: RuntimeError: boom",
    ]
    assert [opened["spell_id"] for opened in check.incidents.opened] == ["beta-1"]


def test_the_post_open_check_settles_a_lineage_with_no_open_reason_left(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """When the lineage has no open reason in its Book after the open, the IncidentManager is told it settled."""
    check = _Check(spellbook_stub, conduit_dynamic_normal, broken=["Alpha"], owners={"lin-alpha": "book-1"})

    with pytest.raises(SpellbookValidationError):
        conduit_dynamic_normal.validate_resolution()

    assert check.incidents.settled == [("book-1", "lin-alpha", "validated")]


def test_a_broken_spell_with_no_recorded_owner_is_pinned_to_its_own_book(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    melder_0's ruling of 2026-12-15 (every producer's pin): a lineage the registry records no owner Book for is pinned
    to the spell's own Book (`spell._spellbook.id`), never left unrecorded; the post-open check settles it there, and
    the error is re-raised as it is.
    """
    check = _Check(spellbook_stub, conduit_dynamic_normal, broken=["Alpha"], owners={})

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert raised.value is check.error
    assert [(opened["spellbook_id"], opened["spell_index_id"]) for opened in check.incidents.opened] == [
        ("book-own", "lin-alpha"),
    ]
    assert check.incidents.settled == [("book-own", "lin-alpha", "validated")]


def test_an_automatic_frame_runs_nothing_and_records_nothing(
        spellbook_stub: MagicMock,
        conduit_normal: Conduit,
) -> None:
    """
    Invariant 7: an automatic conduit's `validate_resolution()` records nothing. Since 0.2.8347 it runs no phase either
    (GitHub #392), so it returns the recorded state where the structural run would have raised.
    """
    check = _Check(
        spellbook_stub, conduit_normal, broken=["Alpha"], owners={"lin-alpha": "book-1"},
        open_lineages={("book-1", "lin-alpha")},
    )

    assert conduit_normal.validate_resolution() == f"state-of-{conduit_normal._id}"

    spellbook_stub._run_structural_phases.assert_not_called()
    assert check.incidents.opened == []


def test_a_clean_structural_run_records_nothing_and_runs_the_resolution_phases(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """With nothing broken, `validate_resolution()` runs and returns what it did before, and records nothing."""
    check = _Check(spellbook_stub, conduit_dynamic_normal, broken=[], owners={})
    spellbook_stub._run_structural_phases = MagicMock(return_value={})

    result = conduit_dynamic_normal.validate_resolution()

    assert result == f"state-of-{conduit_dynamic_normal._id}"
    spellbook_stub._run_resolution_phases_for_conduit.assert_called_once_with(conduit_dynamic_normal._id)
    assert check.incidents.opened == []
