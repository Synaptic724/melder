"""
Unit tests: `Conduit.validate_resolution()` records the broken classes its check finds (producer P7; patch
incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section E; Settled Choice 8; story #372,
melder 0.2.8335; the check taken class by class by GitHub #531).

WHY THIS EXISTS. `validate_resolution()` checks each class owed a check through the meld's gates and, in a dynamic
frame, records one `spell_broken` incident per cause of its refusal, in order: pinned to the lineage's owner Book (the
spell's own Book when the registry records no owner), found by "validate_resolution", no change id, the resolution
conduit, the root cause from the spell's Phase-4 errors or its pass's findings, and the dependents that have an open
reason in their Book (their owner Book, or the pinned one when none is recorded); then the post-open check. One cause
raises its own error; several raise one report naming them all. A class refused only for what it
is built on records none of its own and is named in a note. A recording failure is a note on the error and the next
cause still records. An automatic frame records nothing.

The conduits are the conftest's, over a stub Book whose classes a meld double refuses with the errors each test
builds, and a stub frame whose DevOps plane holds a recording IncidentManager double and a RiskManager double.
"""
from types import SimpleNamespace
from typing import ClassVar, Dict, Iterable, List, Optional, Set, Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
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


class _State:
    """A conduit's resolution state with no findings and no verdict for any class."""

    def copy_diagnostics(self) -> list:
        """Return no findings."""
        return []

    def get_spell_validity(self, spell_id: str) -> None:
        """Return no spell verdict."""

    def get_root_validity(self, root_id: str) -> None:
        """Return no root verdict."""


class _Registry:
    """The registry reads the check and P7 make: verdicts, owner Books and the dependents walk."""

    def __init__(self, owners: Dict[str, str], dependents: Dict[str, Set[str]]) -> None:
        """
        Args:
            owners: Lineage id -> owner Book id.
            dependents: Lineage id -> its downstream lineages.
        """
        self.owners = owners
        self.dependents = dependents
        self.state = _State()
        self.late_bind_thread_ids: Dict[str, int] = {}
        self.marked: List[List[str]] = []

    def mark_dependents_for_revalidation(self, index_ids: Iterable[str]) -> None:
        """Record what the check marks above broken classes."""
        self.marked.append(list(index_ids))

    def record_conduit_diagnostics(self, conduit_id: str, diagnostics: list) -> None:
        """Keep nothing: the check's findings aren't under test here."""

    def owner_spellbook_id(self, index_id: str) -> Optional[str]:
        """Return the owner Book, or None."""
        return self.owners.get(index_id)

    def dependents_of(self, index_ids: Iterable[str]) -> Set[str]:
        """Return the downstream lineages of the seeds."""
        result: Set[str] = set()
        for index_id in index_ids:
            result |= self.dependents.get(index_id, set())
        return result

    def get_conduit_resolution_state(self, conduit_id: str) -> _State:
        """The state `validate_resolution` returns when nothing is broken."""
        return self.state


class _Check:
    """
    One `validate_resolution()` whose per-class checks refuse the `broken` classes.

    Contract:
        - Spells `<name lower>-1` of lineage `lin-<name lower>`, with one Phase-4 error ("CODE_<NAME>"), each owed a
          check; a class in `restated` is refused for what it is built on.
        - `errors` maps each spell_id to the error its check raises.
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
            restated: Iterable[str] = (),
    ) -> None:
        """
        Wire the doubles into the stub Book, the conduit's meld and its stub frame.

        Args:
            spellbook_stub: The conftest's Book double.
            conduit: The conduit under test.
            broken: The names of the refused classes, in the order they are checked.
            owners: Lineage id -> owner Book id.
            dependents: Lineage id -> downstream lineages.
            open_lineages: The pairs with an open reason.
            open_errors: Spell id -> the error its open raises.
            restated: The names refused only for what they are built on.
        """
        self.registry = _Registry(owners, dependents if dependents is not None else {})
        self.spells = [self._spell(name) for name in broken]
        self.errors = {spell.spell_id: SpellbookValidationError([spell]) for spell in self.spells}
        restated_ids = {f"{name.lower()}-1" for name in restated}
        self.incidents = _IncidentManagerDouble(open_errors)
        spellbook_stub._spell_system_states = self.registry
        spellbook_stub._spell_id_pool = {spell.spell_id: spell for spell in self.spells}
        spellbook_stub._invalid_index_ids = MagicMock(return_value=[])
        self.meld = MagicMock()
        self.meld._get_resolution_validity.return_value = SpellValidity.invalid
        self.meld._recorded_diagnostics.return_value = []
        self.meld._restates_broken_dependency.side_effect = lambda spell, _found: spell.spell_id in restated_ids
        self.meld._check_for_validation.side_effect = self._judge
        conduit._meld = self.meld
        dev_ops_manager = conduit._aetheric_frame.dev_ops_manager
        dev_ops_manager.incident_manager = self.incidents
        dev_ops_manager.risk_manager = _RiskManagerDouble(open_lineages)

    def _judge(self, spell: SimpleNamespace, book: MagicMock, *, refresh_structural: bool) -> None:
        """Refuse a class with its error."""
        raise self.errors[spell.spell_id]

    def _spell(self, name: str) -> SimpleNamespace:
        """
        Returns:
            SimpleNamespace: A broken class double named `name`, whose own Book's id is `book-own`.
        """
        key = name.lower()
        return SimpleNamespace(
            spell_name=name, spell_id=f"{key}-1", spell_index=SimpleNamespace(id=f"lin-{key}",
                                                                              selected_spell_id=f"{key}-1"),
            cleaned=False, resolvable=True, system_state=None, dependencies=[],
            _spell_system_states=self.registry, _spellbook=SimpleNamespace(id="book-own"),
            validation_result_phase4=SimpleNamespace(
                errors=[SimpleNamespace(code=f"CODE_{name.upper()}", message=f"{name} is broken")],
            ),
        )


def test_validate_resolution_opens_one_root_per_broken_spell_and_reports_them_together(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    Each cause opens `spell_broken` on its owner Book, in order, found by "validate_resolution", with the conduit, its
    Phase-4 root cause and its filtered dependents - each paired with its owner Book or, with none recorded, the
    incident's pinned Book, and kept only with an open reason there (lin-w and lin-x are named; lin-y and lin-z are
    not); the two causes raise one report naming both, with no note.
    """
    check = _Check(
        spellbook_stub, conduit_dynamic_normal, broken=["Alpha", "Beta"],
        owners={"lin-alpha": "book-1", "lin-beta": "book-1", "lin-x": "book-1", "lin-y": "book-2"},
        dependents={"lin-alpha": {"lin-w", "lin-x", "lin-y", "lin-z"}},
        open_lineages={("book-1", "lin-alpha"), ("book-1", "lin-beta"), ("book-1", "lin-w"), ("book-1", "lin-x")},
    )

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Alpha, Beta."
    assert _notes(raised.value) == []
    assert [spell.spell_name for spell in raised.value.broken_spells] == ["Alpha", "Beta"]
    assert check.incidents.opened == [
        {
            "spellbook_id": "book-1", "spell_index_id": "lin-alpha", "spell_id": "alpha-1", "spell_name": "Alpha",
            "summary": (
                "'Alpha' (spell_id alpha-1) is broken: validate_resolution() found it failing its check; "
                + _Check.TAIL
            ),
            "root_cause_code": "CODE_ALPHA", "root_cause_details": "Alpha is broken",
            "change_id": None, "found_by": "validate_resolution", "conduit_ids": (conduit_dynamic_normal._id,),
            "dependents": [("book-1", "lin-w"), ("book-1", "lin-x")],
        },
        {
            "spellbook_id": "book-1", "spell_index_id": "lin-beta", "spell_id": "beta-1", "spell_name": "Beta",
            "summary": (
                "'Beta' (spell_id beta-1) is broken: validate_resolution() found it failing its check; "
                + _Check.TAIL
            ),
            "root_cause_code": "CODE_BETA", "root_cause_details": "Beta is broken",
            "change_id": None, "found_by": "validate_resolution", "conduit_ids": (conduit_dynamic_normal._id,),
            "dependents": [],
        },
    ]
    assert check.incidents.settled == []


def test_a_recording_failure_is_a_note_on_the_error_and_the_next_spell_still_records(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """
    Invariant 9: one cause's recording failing becomes one more note on the raised error, naming that class; the
    following cause is still recorded.
    """
    check = _Check(
        spellbook_stub, conduit_dynamic_normal, broken=["Alpha", "Beta"],
        owners={"lin-alpha": "book-1", "lin-beta": "book-1"},
        open_lineages={("book-1", "lin-alpha"), ("book-1", "lin-beta")},
        open_errors={"alpha-1": RuntimeError("boom")},
    )

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert _notes(raised.value)[-1] == (
        "The incident for 'Alpha' (spell_id alpha-1) could not be recorded: RuntimeError: boom")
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

    assert raised.value is check.errors["alpha-1"]
    assert [(opened["spellbook_id"], opened["spell_index_id"]) for opened in check.incidents.opened] == [
        ("book-own", "lin-alpha"),
    ]
    assert check.incidents.settled == [("book-own", "lin-alpha", "validated")]


def test_an_automatic_frame_records_nothing_and_reraises_the_same_error(
        spellbook_stub: MagicMock,
        conduit_normal: Conduit,
) -> None:
    """Invariant 7: an automatic conduit's `validate_resolution()` raises what it raised before and records nothing."""
    check = _Check(
        spellbook_stub, conduit_normal, broken=["Alpha"], owners={"lin-alpha": "book-1"},
        open_lineages={("book-1", "lin-alpha")},
    )

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_normal.validate_resolution()

    assert raised.value is check.errors["alpha-1"]
    assert check.incidents.opened == []


def test_a_class_refused_for_what_it_is_built_on_records_no_incident_of_its_own(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """The cause raises its own error and opens its incident; the class above it is named in a note."""
    check = _Check(spellbook_stub, conduit_dynamic_normal, broken=["Alpha", "Beta"], restated=["Beta"],
                   owners={"lin-alpha": "book-1", "lin-beta": "book-1"},
                   open_lineages={("book-1", "lin-alpha")})

    with pytest.raises(SpellbookValidationError) as raised:
        conduit_dynamic_normal.validate_resolution()

    assert raised.value is check.errors["alpha-1"]
    assert _notes(raised.value) == ["Also refused, for what they are built on: Beta."]
    assert [opened["spell_id"] for opened in check.incidents.opened] == ["alpha-1"]


def test_a_check_with_nothing_broken_records_nothing_and_returns_the_state(
        spellbook_stub: MagicMock,
        conduit_dynamic_normal: Conduit,
) -> None:
    """With nothing owed, `validate_resolution()` checks no class, returns the state and records nothing."""
    check = _Check(spellbook_stub, conduit_dynamic_normal, broken=[], owners={})

    result = conduit_dynamic_normal.validate_resolution()

    assert result is check.registry.state
    check.meld._check_for_validation.assert_not_called()
    assert check.incidents.opened == []
