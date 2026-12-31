"""
Unit tests: the meld gate's incident producers P3, P4 and P5 (patch incidents_and_change_records_2026_12_15,
component_patch_meld_resolution_runtime.md; story #372, melder 0.2.8335).

WHY THIS EXISTS. Until 0.2.8334 the gate pinned a broken spell invalid and raised SpellbookValidationError, and nothing
recorded what broke. Since 0.2.8335 a dynamic Meld records it: its own structural rerun failing (P3), a stale
dependency's refresh failing (P4), or the full check failing at resolution (P5, in the gate, the deferred lane and
`_run_full_target_pass`) opens or refreshes the lineage's `spell_broken` incident through the frame's IncidentManager -
P3 and P4 pinned to the lineage's owner Book, or to the spell's own Book when the registry records no owner; P5 to
the Meld's own Book, where the failed resolution's verdict and reason live (melder_0's ruling of 2026-12-15) - names the
dependents that have an open reason in their Book, runs the post-open check, and raises today's error with a first
line naming the incident. An automatic Meld and a failure that only restates a broken dependency (C4) open nothing and
raise today's error; a recording failure becomes a note on it naming the spell.

The Meld here is a real `ConduitMeld` over doubles: a Book exposing the maps a Meld reads and a frame whose DevOps
plane holds a recording IncidentManager and a RiskManager answering `lineage_has_open_reason` from a set; the spells
carry a registry double answering the owner Book and the dependents walk. `IncidentManager.root_cause_of` runs for real
on the spell doubles.
"""
from threading import RLock
from types import SimpleNamespace
from typing import ClassVar, Dict, Iterable, List, Optional, Sequence, Set, Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.creations.conduit_creations import ConduitCreations
from melder.aether.conduit.meld.conduit_meld import ConduitMeld
from melder.aether.spellbook.spell_compiler.system.system_diagnostic import (
    SystemDiagnostic,
    SystemDiagnosticSeverity,
)
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.synchronization.running_checks import RunningChecks


class _IncidentManagerDouble:
    """
    Records the producer's calls the IncidentManager receives.

    Contract:
        - `open_broken_spell_incident(**kwargs)` records its keyword arguments and returns `incident_id`, or raises
          `open_error` when one is given.
        - `on_lineage_settled(...)` records the announcement.
    """

    def __init__(self, *, incident_id: str = "inc-7", open_error: Optional[Exception] = None) -> None:
        """
        Args:
            incident_id: The id `open_broken_spell_incident` returns.
            open_error: An error `open_broken_spell_incident` raises instead, or None.
        """
        self.incident_id = incident_id
        self.open_error = open_error
        self.opened: List[Dict[str, object]] = []
        self.settled: List[Tuple[Optional[str], str, str]] = []

    def open_broken_spell_incident(self, **kwargs: object) -> str:
        """
        Record one open.

        Returns:
            str: `incident_id`.

        Raises:
            Exception: `open_error`, when given.
        """
        if self.open_error is not None:
            raise self.open_error
        self.opened.append(dict(kwargs))
        return self.incident_id

    def on_lineage_settled(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Record one settled announcement."""
        self.settled.append((spellbook_id, lineage_id, outcome))

    def broken_spell_incident_id(self, spellbook_id: str, spell_index_id: str) -> Optional[str]:
        """Return None: no class has a `spell_broken` incident here."""
        return None

    def open_impacted_by_dependency_incident(self, **kwargs: object) -> Optional[str]:
        """Return None: with no cause root, nothing is pointed."""
        return None


class _RiskManagerDouble:
    """
    Answers `lineage_has_open_reason` from a set of (Book id, lineage id) pairs and records each question.
    """

    LINEAGE_SETTLED_VALIDATED = "validated"

    def __init__(self, open_lineages: Iterable[Tuple[str, str]]) -> None:
        """
        Args:
            open_lineages: The (Book id, lineage id) pairs that have an open reason.
        """
        self.open_lineages: Set[Tuple[str, str]] = set(open_lineages)
        self.questions: List[Tuple[str, str]] = []

    def lineage_has_open_reason(self, spellbook_id: str, lineage_id: str) -> bool:
        """
        Returns:
            bool: Whether the pair is in `open_lineages`.
        """
        self.questions.append((spellbook_id, lineage_id))
        return (spellbook_id, lineage_id) in self.open_lineages


class _ResolutionStateDouble:
    """
    A conduit resolution state: spell-level verdicts by version id and the recorded diagnostics.
    """

    def __init__(self, *, verdict: SpellValidity, diagnostics: Sequence[SystemDiagnostic] = ()) -> None:
        """
        Args:
            verdict: The spell-level verdict every version id reads until a pass changes it.
            diagnostics: What `list_diagnostics()` returns.
        """
        self.verdict = verdict
        self.diagnostics: List[SystemDiagnostic] = list(diagnostics)

    def get_spell_validity(self, spell_id: str) -> SpellValidity:
        """Return the spell-level verdict."""
        return self.verdict

    def get_root_validity(self, root_id: str) -> SpellValidity:
        """Return the same verdict (no spell here is a Phase-5 root)."""
        return self.verdict

    def set_spell_validity(self, spell_id: str, validity: SpellValidity, *, change_reason: object = None) -> None:
        """Record a gated verdict, as `_force_resolution_revalidation` writes it."""
        self.verdict = validity

    def set_root_validity(self, root_id: str, validity: SpellValidity, *, change_reason: object = None) -> None:
        """Record a root-level verdict."""
        self.verdict = validity

    def list_diagnostics(self) -> List[SystemDiagnostic]:
        """Return the recorded diagnostics."""
        return list(self.diagnostics)

    def copy_diagnostics(self) -> List[SystemDiagnostic]:
        """
        Return copies the caller owns, as the real state does; a state whose read fails, fails here too.

        Returns:
            List[SystemDiagnostic]: A copy of each recorded diagnostic.
        """
        return [
            SystemDiagnostic(
                code=item.code, message=item.message, severity=item.severity, spell_id=item.spell_id,
                root_id=item.root_id,
            )
            for item in self.list_diagnostics()
        ]


class _RegistryDouble:
    """
    The registry reads the producers make: owner Books, the dependents walk and the resolution state.

    Contract:
        - `owner_spellbook_id` answers from `owners` (None for an unknown id) and records each read.
        - `dependents_of` answers from `dependents` for the one seed it is given.
        - No topology is recorded, so no stale-dependency walk runs, and no late bind is open.
    """

    def __init__(
            self,
            *,
            owners: Dict[str, str],
            dependents: Optional[Dict[str, Set[str]]] = None,
            resolution_state: Optional[_ResolutionStateDouble] = None,
    ) -> None:
        """
        Args:
            owners: Lineage id -> owner Book id.
            dependents: Lineage id -> the lineages downstream of it.
            resolution_state: The state every conduit id answers with, or None.
        """
        self.owners = owners
        self.dependents: Dict[str, Set[str]] = dependents if dependents is not None else {}
        self.resolution_state = resolution_state
        self.owner_reads: List[str] = []
        self.late_bind_thread_ids: Dict[str, int] = {}

    def owner_spellbook_id(self, index_id: str) -> Optional[str]:
        """Return the owner Book of a lineage, or None."""
        self.owner_reads.append(index_id)
        return self.owners.get(index_id)

    def dependents_of(self, index_ids: Iterable[str]) -> Set[str]:
        """Return the lineages downstream of the seeds."""
        result: Set[str] = set()
        for index_id in index_ids:
            result |= self.dependents.get(index_id, set())
        return result

    def get_conduit_resolution_state(self, conduit_id: str) -> Optional[_ResolutionStateDouble]:
        """Return the resolution state."""
        return self.resolution_state

    def get_local_topology_by_id(self, spell_id: str) -> None:
        """No topology is recorded."""
        return None

    def get_by_spell_id(self, spell_id: str) -> None:
        """No lineage state is recorded by version id."""
        return None


class _SystemStateDouble:
    """A SpellIndex's structural state: its validity and the pins written to it."""

    def __init__(self, validity: SpellValidity) -> None:
        """
        Args:
            validity: The starting validity.
        """
        self.validity = validity
        self.pins: List[SpellValidity] = []

    def set_validity(self, validity: SpellValidity) -> None:
        """Record a pin."""
        self.validity = validity
        self.pins.append(validity)


class _SpellDouble:
    """
    The Spell surface the gate and the producers read.

    Contract:
        - Its structural rerun (the compiler double's `run_structural_phases`) sets `is_broken` to `broken_after_run`
          and the state's validity to `validity_after_run` when given.
        - `validation_result_phase4` carries `phase4_errors` once the rerun ran (a broken spell's Phase-4 errors).
    """

    def __init__(
            self,
            *,
            name: str,
            spell_id: str,
            lineage_id: str,
            registry: _RegistryDouble,
            spellbook: object,
            state: Optional[_SystemStateDouble],
            broken_after_run: bool = False,
            validity_after_run: Optional[SpellValidity] = None,
            phase4_errors: Sequence[Tuple[str, str]] = (),
            resolution_required: bool = False,
    ) -> None:
        """
        Args:
            name: The spell's name.
            spell_id: Its version id.
            lineage_id: Its SpellIndex id.
            registry: The frame's registry double.
            spellbook: The Book double that owns it.
            state: Its structural state, or None when its index has none registered.
            broken_after_run: `is_broken` after its structural rerun.
            validity_after_run: Its state's validity after its structural rerun, or None to leave it.
            phase4_errors: (code, message) pairs of its Phase-4 errors after the rerun.
            resolution_required: The deferred-lane flag.
        """
        self.spell_name = name
        self.spell_id = spell_id
        self.spell_index = SimpleNamespace(id=lineage_id, selected_spell_id=spell_id)
        self._spell_system_states = registry
        self._spellbook = spellbook
        self.system_state = state
        self.is_broken = False
        self.validation_result_phase4: Optional[SimpleNamespace] = None
        self._broken_after_run = broken_after_run
        self._validity_after_run = validity_after_run
        self._phase4_errors = [SimpleNamespace(code=code, message=message) for code, message in phase4_errors]
        self._lock = RLock()
        self._creation_gate = None
        self.resolution_required = resolution_required
        self.resolution_complete = not resolution_required
        self.is_existing_creation = False
        self._resolvable = True
        self._door_epoch = 0

    def run_structural_phases(self) -> None:
        """Apply the rerun's outcome."""
        self.is_broken = self._broken_after_run
        self.validation_result_phase4 = SimpleNamespace(errors=list(self._phase4_errors))
        if self._validity_after_run is not None and self.system_state is not None:
            self.system_state.validity = self._validity_after_run


class _World:
    """
    One Meld over a Book double, the frame's DevOps doubles and a registry double.

    Contract:
        - The Meld's Book - every spell's own Book - has the id `book-own`; the registry's `owners` name the Books an
          incident is pinned to (usually `book-1`), so the fallback to a spell's own Book is visible. The Meld's
          conduit and resolution conduit are `conduit-1`.
        - `book._run_resolution_phases_for_target_spell` is a MagicMock (a no-op until a test gives it a side effect).
    """

    def __init__(
            self,
            *,
            dynamic: bool,
            owners: Dict[str, str],
            open_lineages: Iterable[Tuple[str, str]] = (),
            dependents: Optional[Dict[str, Set[str]]] = None,
            resolution_state: Optional[_ResolutionStateDouble] = None,
            incident_manager: Optional[_IncidentManagerDouble] = None,
    ) -> None:
        """
        Args:
            dynamic: Whether the Meld is dynamic.
            owners: Lineage id -> owner Book id, for the registry double.
            open_lineages: The (Book id, lineage id) pairs with an open reason.
            dependents: Lineage id -> its downstream lineages.
            resolution_state: The conduit resolution state, or None.
            incident_manager: The IncidentManager double; a fresh one by default.
        """
        self.incidents = incident_manager if incident_manager is not None else _IncidentManagerDouble()
        self.risk = _RiskManagerDouble(open_lineages)
        self.registry = _RegistryDouble(owners=owners, dependents=dependents, resolution_state=resolution_state)
        dev_ops_manager = SimpleNamespace(incident_manager=self.incidents, risk_manager=self.risk)
        self.book = SimpleNamespace(
            _id="book-own",
            id="book-own",
            _spells={},
            _contracted_spells={},
            _spells_by_id={},
            _contracted_spells_by_id={},
            _spell_id_pool={},
            _lookup_spells={},
            _lookup_contracted_spells={},
            _aetheric_frame_name=None,
            _aether=None,
            _aetheric_frame=SimpleNamespace(dev_ops_manager=dev_ops_manager, _running_checks=RunningChecks()),
            _run_resolution_phases_for_target_spell=MagicMock(),
            _run_deferred_resolution_phases_for_target_spell=MagicMock(),
        )
        self.meld = ConduitMeld(
            conduit_creations=ConduitCreations(conduit_id="conduit-1"),
            spellbook=self.book,
            conduit_id="conduit-1",
            resolution_conduit_id="conduit-1",
            dynamic_environment=dynamic,
        )
        self.meld._spell_compiler_system = SimpleNamespace(
            run_structural_phases=lambda spellbook, spell: spell.run_structural_phases(),
            is_current_spell_phase5_root=lambda spell: False,
            clear_phase5_artifacts=lambda spell: None,
            cleanup=lambda: None,
        )

    def spell(
            self,
            name: str,
            *,
            validity: Optional[SpellValidity] = SpellValidity.valid,
            broken_after_run: bool = False,
            validity_after_run: Optional[SpellValidity] = None,
            phase4_errors: Sequence[Tuple[str, str]] = (),
            resolution_required: bool = False,
    ) -> _SpellDouble:
        """
        Build a spell of this world: spell id `<name lower>-1`, lineage `lin-<name lower>`.

        Args:
            name: The spell's name.
            validity: Its structural validity, or None for no registered state.
            broken_after_run: `is_broken` after its rerun.
            validity_after_run: Its validity after its rerun.
            phase4_errors: Its Phase-4 errors after its rerun.
            resolution_required: The deferred-lane flag.

        Returns:
            _SpellDouble: The spell.
        """
        key = name.lower()
        return _SpellDouble(
            name=name,
            spell_id=f"{key}-1",
            lineage_id=f"lin-{key}",
            registry=self.registry,
            spellbook=self.book,
            state=_SystemStateDouble(validity) if validity is not None else None,
            broken_after_run=broken_after_run,
            validity_after_run=validity_after_run,
            phase4_errors=phase4_errors,
            resolution_required=resolution_required,
        )


class _Text:
    """
    The fixed text these tests compare, kept on one class rather than at module scope.

    Contract:
        - SUMMARY_TAIL: the end of every gate incident's summary (Settled Choice 11).
    """

    SUMMARY_TAIL: ClassVar[str] = (
        "it stays broken until its cause is fixed and a check passes - after a fix that does not re-gate it (such "
        "as disposing one of two competing providers), run validate_resolution()."
    )


def _incident_line(incident_id: str, spellbook_id: str) -> str:
    """
    Args:
        incident_id: The incident's id.
        spellbook_id: The Book it is pinned to.

    Returns:
        str: The tail every preface ends with.
    """
    return (
        f"incident {incident_id} is open for it on Spellbook {spellbook_id} "
        "(devops_list_incidents in a Nexus capability or codegen room)."
    )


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


def _diagnostic(code: str, *, spell_id: Optional[str] = None, root_id: Optional[str] = None) -> SystemDiagnostic:
    """
    Returns:
        SystemDiagnostic: An ERROR diagnostic with `code` and a message naming it.
    """
    return SystemDiagnostic(
        code=code, message=f"{code} message", severity=SystemDiagnosticSeverity.ERROR,
        spell_id=spell_id, root_id=root_id,
    )


def test_p3_a_dynamic_meld_opens_the_spells_root_and_its_error_names_the_incident() -> None:
    """
    P3: the spell's own structural rerun fails at a dynamic meld.

    Contract:
        - The lineage is pinned invalid, then `spell_broken` opens on its owner Book with found_by "meld", no change
          id, the Meld's conduit, the root cause from the spell's Phase-4 errors and the P3 summary.
        - Dependents are the registry's downstream lineages, sorted, each paired with its owner Book or - with no
          owner recorded - the incident's own pinned Book, and kept only when it has an open reason in that Book:
          beta (owner book-1, open) and delta (no owner, so book-1, open) are named; gamma (book-2, no open reason)
          and epsilon (no owner, no open reason in book-1) are not.
        - The error's first line names the incident and the Book; today's report follows as its second line.
        - The lineage still has an open reason, so the post-open check announces nothing.
    """
    world = _World(
        dynamic=True,
        owners={"lin-alpha": "book-1", "lin-beta": "book-1", "lin-gamma": "book-2"},
        open_lineages={("book-1", "lin-alpha"), ("book-1", "lin-beta"), ("book-1", "lin-delta")},
        dependents={"lin-alpha": {"lin-beta", "lin-gamma", "lin-delta", "lin-epsilon"}},
    )
    alpha = world.spell(
        "Alpha", validity=SpellValidity.gated, broken_after_run=True,
        phase4_errors=[("AMBIGUOUS_PROVIDER", "two providers")],
    )

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_lineage_resolvable(alpha)

    lines = str(raised.value).splitlines()
    assert lines[0] == "'Alpha' (spell_id alpha-1) failed its structural check at this meld; " + _incident_line(
        "inc-7", "book-1",
    )
    assert lines[1].startswith("Spellbook validation failed. Broken spells: Alpha.")
    assert raised.value.broken_spells == [alpha]
    assert alpha.system_state.pins == [SpellValidity.invalid]
    assert world.incidents.opened == [{
        "spellbook_id": "book-1",
        "spell_index_id": "lin-alpha",
        "spell_id": "alpha-1",
        "spell_name": "Alpha",
        "summary": f"'Alpha' (spell_id alpha-1) failed its structural check at a meld; {_Text.SUMMARY_TAIL}",
        "root_cause_code": "AMBIGUOUS_PROVIDER",
        "root_cause_details": "two providers",
        "change_id": None,
        "found_by": "meld",
        "conduit_ids": ("conduit-1",),
        "dependents": [("book-1", "lin-beta"), ("book-1", "lin-delta")],
    }]
    assert world.incidents.settled == []


def test_p3_the_post_open_check_settles_a_lineage_whose_reasons_closed_before_the_open() -> None:
    """
    The post-open check (lifecycle P, step 3): when the lineage has no open reason in its Book after the open, the
    IncidentManager is told it settled there ("validated"), so no incident stays open without a reason.
    """
    world = _World(dynamic=True, owners={"lin-alpha": "book-1"})
    alpha = world.spell("Alpha", validity=SpellValidity.gated, broken_after_run=True,
                        phase4_errors=[("AMBIGUOUS_PROVIDER", "two providers")])

    with pytest.raises(SpellbookValidationError):
        world.meld._ensure_lineage_resolvable(alpha)

    assert len(world.incidents.opened) == 1
    assert world.incidents.settled == [("book-1", "lin-alpha", "validated")]


def test_p3_an_automatic_meld_raises_todays_error_and_records_nothing() -> None:
    """
    No incident opens in an automatic frame (Invariant 7): the pin and today's error are unchanged, the registry is
    not asked for an owner and the IncidentManager is not called.
    """
    world = _World(dynamic=False, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")})
    alpha = world.spell("Alpha", validity=SpellValidity.gated, broken_after_run=True,
                        phase4_errors=[("AMBIGUOUS_PROVIDER", "two providers")])

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_lineage_resolvable(alpha)

    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Alpha."
    assert _notes(raised.value) == []
    assert alpha.system_state.pins == [SpellValidity.invalid]
    assert world.registry.owner_reads == []
    assert world.incidents.opened == []


def test_p3_a_lineage_with_no_recorded_owner_is_pinned_to_the_spells_own_book() -> None:
    """
    melder_0's ruling of 2026-12-15 (every producer's pin): a lineage the registry records no owner Book for is pinned
    to the reported spell's own Book (`spell._spellbook.id`), never left unrecorded; the preface names that Book, and
    the post-open check settles the incident there, since nothing is open for the lineage in that Book.
    """
    world = _World(dynamic=True, owners={})
    alpha = world.spell("Alpha", validity=SpellValidity.gated, broken_after_run=True)

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_lineage_resolvable(alpha)

    assert str(raised.value).splitlines()[0] == (
        "'Alpha' (spell_id alpha-1) failed its structural check at this meld; " + _incident_line("inc-7", "book-own")
    )
    [opened] = world.incidents.opened
    assert (opened["spellbook_id"], opened["spell_index_id"]) == ("book-own", "lin-alpha")
    assert world.incidents.settled == [("book-own", "lin-alpha", "validated")]


def test_p3_a_broken_spell_without_registered_state_is_not_pinned_and_opens_nothing() -> None:
    """A broken spell whose index has no registered state is neither pinned nor recorded, as before the patch."""
    world = _World(dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")})
    alpha = world.spell("Alpha", validity=None, broken_after_run=True)

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_lineage_resolvable(alpha)

    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Alpha."
    assert world.incidents.opened == []


def test_a_recording_failure_becomes_a_note_on_todays_error() -> None:
    """
    Invariant 9: the recording is best-effort. An IncidentManager that raises leaves today's error - no incident
    line - with one note naming the spell and the failure, in the text every producer uses; nothing is swallowed and
    the pin stands.
    """
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")},
        incident_manager=_IncidentManagerDouble(open_error=RuntimeError("boom")),
    )
    alpha = world.spell("Alpha", validity=SpellValidity.gated, broken_after_run=True)

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_lineage_resolvable(alpha)

    assert str(raised.value).splitlines()[0] == "Spellbook validation failed. Broken spells: Alpha."
    assert raised.value.__notes__ == [
        "The incident for 'Alpha' (spell_id alpha-1) could not be recorded: RuntimeError: boom",
    ]
    assert alpha.system_state.pins == [SpellValidity.invalid]


def test_p4_a_dependencys_failed_refresh_opens_its_root_and_names_the_melded_consumer() -> None:
    """
    P4: a stale dependency's refresh fails while a meld of its consumer walks it.

    Contract:
        - `spell_broken` opens for the dependency on its owner Book; the consumer's lineage is added to the
          dependents (the registry recorded no edge here) because it has an open reason in its Book.
        - The preface says the consumer cannot be melded and names the dependency and the incident.
    """
    world = _World(
        dynamic=True,
        owners={"lin-mid": "book-1", "lin-top": "book-1"},
        open_lineages={("book-1", "lin-mid"), ("book-1", "lin-top")},
    )
    top = world.spell("Top", validity=SpellValidity.gated)
    mid = world.spell("Mid", validity=SpellValidity.gated, broken_after_run=True,
                      phase4_errors=[("AMBIGUOUS_PROVIDER", "two providers")])

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._refresh_dependency_structure(mid, top)

    lines = str(raised.value).splitlines()
    assert lines[0] == (
        "Cannot meld 'Top': its dependency 'Mid' (spell_id mid-1) failed its structural check; "
        + _incident_line("inc-7", "book-1")
    )
    assert lines[1].startswith("Spellbook validation failed. Broken spells: Mid.")
    assert mid.system_state.pins == [SpellValidity.invalid]
    [opened] = world.incidents.opened
    assert opened["spell_index_id"] == "lin-mid"
    assert opened["summary"] == (
        "'Mid' (spell_id mid-1) failed its structural check while a meld of 'Top' refreshed it; "
        + _Text.SUMMARY_TAIL
    )
    assert opened["dependents"] == [("book-1", "lin-top")]
    assert opened["found_by"] == "meld"


def test_p4_a_consumer_with_no_open_reason_in_its_book_is_not_named() -> None:
    """A dependent - the melded consumer included - is named only when its lineage has an open reason in its Book."""
    world = _World(
        dynamic=True,
        owners={"lin-mid": "book-1", "lin-top": "book-1"},
        open_lineages={("book-1", "lin-mid")},
    )
    top = world.spell("Top", validity=SpellValidity.valid)
    mid = world.spell("Mid", validity=SpellValidity.gated, broken_after_run=True)

    with pytest.raises(SpellbookValidationError):
        world.meld._refresh_dependency_structure(mid, top)

    [opened] = world.incidents.opened
    assert opened["dependents"] == []
    assert ("book-1", "lin-top") in world.risk.questions


def test_p4_the_stale_walk_hands_the_melded_spell_to_the_refresh_as_its_consumer(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`_refresh_stale_dependencies(spell)` passes the spell it started from as the consumer of every refresh."""
    world = _World(dynamic=True, owners={})
    top = world.spell("Top", validity=SpellValidity.gated)
    mid = world.spell("Mid", validity=SpellValidity.gated)
    refreshed: List[Tuple[str, str]] = []

    def _planned(meld: ConduitMeld, current: _SpellDouble, spellbook: object, states: object) -> List[_SpellDouble]:
        """Top plans Mid; Mid plans nothing."""
        return [mid] if current is top else []

    def _record(meld: ConduitMeld, dependency: _SpellDouble, consumer: _SpellDouble) -> None:
        """Record the pair instead of refreshing."""
        refreshed.append((dependency.spell_name, consumer.spell_name))

    # A Meld has no instance dict (slots), so the two seams are patched on the class for this test only.
    monkeypatch.setattr(ConduitMeld, "_iter_planned_dependencies", _planned)
    monkeypatch.setattr(ConduitMeld, "_refresh_dependency_structure", _record)
    world.meld._refresh_stale_dependencies(top)

    assert refreshed == [("Mid", "Top")]


def test_p5_a_target_pass_that_raises_is_reported_with_its_diagnostics_and_chained() -> None:
    """
    P5, first shape: the gate's target pass raises SpellbookValidationError.

    Contract:
        - `spell_broken` opens on the Meld's Book (`book-own`), where the failed resolution's reason lives, with
          failure code RESOLUTION_NOT_VALID and the root cause the conduit's recorded ERROR diagnostic naming the
          spell gives; the summary names the resolution conduit. The reason is still open there, so the post-open
          check announces nothing.
        - The raised error is rebuilt from the pass's broken spells with the same diagnostics and the P5 preface, and
          chained from the pass's error.
    """
    scope = _diagnostic("scope_ordering_violation", spell_id="alpha-1", root_id="alpha-1")
    state = _ResolutionStateDouble(verdict=SpellValidity.gated, diagnostics=[scope])
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-own", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")
    original = SpellbookValidationError([alpha], system_diagnostics=[scope])
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    assert raised.value is not original
    assert raised.value.__cause__ is original
    assert raised.value.broken_spells == [alpha]
    lines = str(raised.value).splitlines()
    assert lines[0] == "'Alpha' (spell_id alpha-1) failed its full check at this meld; " + _incident_line(
        "inc-7", "book-own",
    )
    assert "scope_ordering_violation message" in str(raised.value)
    [opened] = world.incidents.opened
    assert opened["spellbook_id"] == "book-own"
    assert world.incidents.settled == []
    assert opened["summary"] == (
        "'Alpha' (spell_id alpha-1) failed its full check at a meld: its resolution for conduit conduit-1 is not "
        f"valid; {_Text.SUMMARY_TAIL}"
    )
    assert (opened["root_cause_code"], opened["root_cause_details"]) == (
        "scope_ordering_violation", "scope_ordering_violation message",
    )
    assert opened["found_by"] == "meld" and opened["change_id"] is None


def test_p5_a_verdict_left_not_valid_by_a_visibility_failure_is_reported_with_its_root_cause() -> None:
    """
    P5, second shape: the pass returns and the verdict is still not valid (a visibility failure recorded invalid
    verdicts and its ERROR under the missing dependency's id). The report stays `[spell]` without diagnostics; the
    root cause is the recorded `visibility_gap_dependency_filtered` diagnostic (root_cause_of, step 3).
    """
    gap = _diagnostic("visibility_gap_dependency_filtered", spell_id="missing-1")
    state = _ResolutionStateDouble(verdict=SpellValidity.gated, diagnostics=[gap])
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-own", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")

    def _visibility_failure(conduit_id: str, spell: _SpellDouble) -> None:
        """Record an invalid verdict and return, as a visibility failure does."""
        state.verdict = SpellValidity.invalid

    world.book._run_resolution_phases_for_target_spell.side_effect = _visibility_failure

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    lines = str(raised.value).splitlines()
    assert lines[0] == "'Alpha' (spell_id alpha-1) failed its full check at this meld; " + _incident_line(
        "inc-7", "book-own",
    )
    assert "visibility_gap_dependency_filtered message" not in str(raised.value)
    [opened] = world.incidents.opened
    assert (opened["root_cause_code"], opened["root_cause_details"]) == (
        "visibility_gap_dependency_filtered", "visibility_gap_dependency_filtered message",
    )


def test_p5_is_pinned_to_the_melds_book_where_its_reason_lives_and_p3_to_the_lineages_owner() -> None:
    """
    melder_0's ruling of 2026-12-15: a resolution verdict belongs to one conduit, so a failed full check (P5) is
    pinned to the Book of the Meld whose check failed - where that verdict, and the reason holding the flag up, live -
    not to the lineage's owner. Pinned to a lender that has no reason open, the post-open check would settle the
    incident at once, while the borrower's flag stays up with nothing listed. A structural failure (P3) is the
    lineage's own, open in every Book tracking it, and stays pinned to the owner.

    Contract:
        - A borrower-shaped world: the registry names `book-lender` as the owner; the Meld's Book is `book-own`, and
          only it has the lineage's reason open.
        - P5: the incident opens on `book-own`, the preface names `book-own`, the post-open check asks about
          `book-own` and announces nothing.
        - P3 in the same world: the incident opens on `book-lender`.
    """
    state = _ResolutionStateDouble(verdict=SpellValidity.gated)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-lender"},
        open_lineages={("book-own", "lin-alpha"), ("book-lender", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")

    def _invalid(conduit_id: str, spell: _SpellDouble) -> None:
        """Leave the verdict invalid and return, as a resolution failure in this conduit does."""
        state.verdict = SpellValidity.invalid

    world.book._run_resolution_phases_for_target_spell.side_effect = _invalid
    world.risk.open_lineages.discard(("book-lender", "lin-alpha"))

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    assert str(raised.value).splitlines()[0].endswith(_incident_line("inc-7", "book-own"))
    [opened] = world.incidents.opened
    assert (opened["spellbook_id"], opened["spell_index_id"]) == ("book-own", "lin-alpha")
    assert ("book-own", "lin-alpha") in world.risk.questions
    assert world.incidents.settled == []

    world.risk.open_lineages.add(("book-lender", "lin-alpha"))
    broken = world.spell("Alpha", validity=SpellValidity.gated, broken_after_run=True)
    with pytest.raises(SpellbookValidationError):
        world.meld._ensure_lineage_resolvable(broken)

    assert world.incidents.opened[1]["spellbook_id"] == "book-lender"


def test_p5_a_diagnostics_read_that_fails_becomes_a_note_and_never_replaces_the_checks_error() -> None:
    """
    Invariant 9: P5 reads the conduit's recorded diagnostics inside the recording's best-effort block. A read that
    fails - a resolution state cleaned by a frame teardown - leaves the target pass's own error raised, the same
    object, with one note naming the spell and the failure; nothing opens.
    """

    class _CleanedState(_ResolutionStateDouble):
        """A resolution state whose diagnostics read fails, as a cleaned one does."""

        def list_diagnostics(self) -> List[SystemDiagnostic]:
            """
            Raises:
                RuntimeError: Always.
            """
            raise RuntimeError("ConduitResolutionState has already been cleaned.")

    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-own", "lin-alpha")},
        resolution_state=_CleanedState(verdict=SpellValidity.gated),
    )
    alpha = world.spell("Alpha")
    original = SpellbookValidationError([alpha])
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    assert raised.value is original
    assert raised.value.__notes__ == [
        "The incident for 'Alpha' (spell_id alpha-1) could not be recorded: RuntimeError: "
        "ConduitResolutionState has already been cleaned.",
    ]
    assert world.incidents.opened == []


def test_c4_a_full_check_failing_only_on_a_broken_dependency_opens_nothing() -> None:
    """
    C4: when every ERROR diagnostic naming the target is a restating code (`broken_spell_in_dag`,
    `root_not_viable`), the target fails only because a dependency is broken: nothing opens and the pass's own error
    is raised as it is.
    """
    restating = [
        _diagnostic("broken_spell_in_dag", spell_id="dep-1", root_id="alpha-1"),
        _diagnostic("root_not_viable", root_id="alpha-1"),
    ]
    state = _ResolutionStateDouble(verdict=SpellValidity.gated, diagnostics=restating)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")
    original = SpellbookValidationError([alpha], system_diagnostics=restating)
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    assert raised.value is original
    assert raised.value.__cause__ is None
    assert world.incidents.opened == []


def test_c4_does_not_hold_when_an_error_of_its_own_names_the_target() -> None:
    """A restating diagnostic beside an error of the target's own is not C4: the incident opens."""
    diagnostics = [
        _diagnostic("broken_spell_in_dag", spell_id="dep-1", root_id="alpha-1"),
        _diagnostic("scope_ordering_violation", root_id="alpha-1"),
    ]
    state = _ResolutionStateDouble(verdict=SpellValidity.gated, diagnostics=diagnostics)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")
    world.book._run_resolution_phases_for_target_spell.side_effect = SpellbookValidationError(
        [alpha], system_diagnostics=diagnostics,
    )

    with pytest.raises(SpellbookValidationError):
        world.meld._ensure_resolution_resolvable(alpha)

    assert len(world.incidents.opened) == 1


def test_p5_an_automatic_meld_reraises_the_target_pass_error_unchanged() -> None:
    """An automatic Meld raises the pass's own error object, unchained, and records nothing."""
    state = _ResolutionStateDouble(verdict=SpellValidity.gated)
    world = _World(dynamic=False, owners={"lin-alpha": "book-1"}, resolution_state=state)
    alpha = world.spell("Alpha")
    original = SpellbookValidationError([alpha])
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    assert raised.value is original
    assert raised.value.__cause__ is None
    assert world.incidents.opened == []


def test_u25_the_deferred_lanes_own_target_pass_failure_is_reported_and_keeps_its_flags() -> None:
    """
    U25: a flagged spell's own full target pass failing in the deferred lane is a P5 site; the lane still leaves the
    spell owing its resolution (`resolution_required` True, `resolution_complete` False).
    """
    state = _ResolutionStateDouble(verdict=SpellValidity.unknown)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-own", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha", resolution_required=True)
    original = SpellbookValidationError([alpha])
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_runtime_resolution_ready(alpha)

    assert raised.value.__cause__ is original
    assert str(raised.value).splitlines()[0].endswith(_incident_line("inc-7", "book-own"))
    assert alpha.resolution_required is True
    assert alpha.resolution_complete is False


def test_u25_the_deferred_lanes_verdict_left_not_valid_is_reported() -> None:
    """The deferred lane's own target pass returning with the verdict not valid is P5's second shape."""
    state = _ResolutionStateDouble(verdict=SpellValidity.invalid)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-own", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha", resolution_required=True)

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_runtime_resolution_ready(alpha)

    assert str(raised.value).splitlines()[0] == (
        "'Alpha' (spell_id alpha-1) failed its full check at this meld; " + _incident_line("inc-7", "book-own")
    )
    assert alpha.resolution_required is True


def test_the_full_target_pass_runs_whatever_the_verdict_reads_and_changes_no_flag() -> None:
    """
    `_run_full_target_pass` (for `Conduit._validate_pending`) runs the target pass even over a valid verdict - the
    narrow case a meld cannot clear - and changes neither deferred-lane flag.
    """
    state = _ResolutionStateDouble(verdict=SpellValidity.valid)
    world = _World(dynamic=True, owners={"lin-alpha": "book-1"}, resolution_state=state)
    alpha = world.spell("Alpha")

    world.meld._run_full_target_pass(alpha)

    world.book._run_resolution_phases_for_target_spell.assert_called_once_with("conduit-1", alpha)
    assert (alpha.resolution_required, alpha.resolution_complete) == (False, True)
    assert world.incidents.opened == []


def test_the_full_target_pass_reports_both_failure_shapes() -> None:
    """Its pass raising is reported as P5's first shape; a verdict left not valid as its second."""
    state = _ResolutionStateDouble(verdict=SpellValidity.valid)
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1"}, open_lineages={("book-1", "lin-alpha")},
        resolution_state=state,
    )
    alpha = world.spell("Alpha")
    original = SpellbookValidationError([alpha])
    world.book._run_resolution_phases_for_target_spell.side_effect = original

    with pytest.raises(SpellbookValidationError) as first:
        world.meld._run_full_target_pass(alpha)

    assert first.value.__cause__ is original

    def _invalid(conduit_id: str, spell: _SpellDouble) -> None:
        """Leave the verdict invalid and return."""
        state.verdict = SpellValidity.invalid

    world.book._run_resolution_phases_for_target_spell.side_effect = _invalid
    with pytest.raises(SpellbookValidationError) as second:
        world.meld._run_full_target_pass(alpha)

    assert str(second.value).splitlines()[0].startswith("'Alpha' (spell_id alpha-1) failed its full check")
    assert len(world.incidents.opened) == 2


def test_the_full_target_pass_refuses_a_meld_without_a_resolution_conduit() -> None:
    """With no resolution conduit id the full target pass raises RuntimeError before anything runs."""
    world = _World(dynamic=True, owners={})
    alpha = world.spell("Alpha")
    world.meld._resolution_conduit_id = None

    with pytest.raises(RuntimeError, match="resolution conduit id"):
        world.meld._run_full_target_pass(alpha)

    world.book._run_resolution_phases_for_target_spell.assert_not_called()


def _built_on_dep(world_errors: Optional[BaseException] = None) -> Tuple[_World, _SpellDouble, SystemDiagnostic]:
    """
    Returns:
        Tuple[_World, _SpellDouble, SystemDiagnostic]: A dynamic world whose Alpha fails only for Dep, which the
        Book holds, and the finding that names Dep.
    """
    scope = _diagnostic("scope_ordering_violation", spell_id="dep-1")
    state = _ResolutionStateDouble(verdict=SpellValidity.gated, diagnostics=[scope])
    world = _World(
        dynamic=True, owners={"lin-alpha": "book-1", "lin-dep": "book-1"},
        open_lineages={("book-own", "lin-alpha")}, resolution_state=state,
    )
    alpha = world.spell("Alpha")
    world.book._spell_id_pool["dep-1"] = world.spell("Dep")
    world.book._run_resolution_phases_for_target_spell.side_effect = SpellbookValidationError(
        [alpha], system_diagnostics=[scope],
    )
    return world, alpha, scope


@pytest.mark.parametrize("outcome", [
    None,
    PhaseExecutionError("resolution", [RuntimeError("cannot run")]),
    MeldExecutionError(spell_id="dep-1", spell_name="Dep", message="late bind", late_bind_open=True),
], ids=["passes", "cannot run", "late bind open"])
def test_a_cause_that_records_nothing_leaves_the_class_recorded_by_itself(
        monkeypatch: pytest.MonkeyPatch, outcome: Optional[BaseException]) -> None:
    """
    A finding names a class that then records nothing - it passes its own check, its pass can't run, or another
    thread's late bind reaches it - so there is no incident to point at and the class is recorded as before (#529).
    """
    world, alpha, _scope = _built_on_dep()
    check = MagicMock(side_effect=outcome)
    monkeypatch.setattr(ConduitMeld, "_check_for_validation", check)

    with pytest.raises(SpellbookValidationError):
        world.meld._ensure_resolution_resolvable(alpha)

    check.assert_called_once()
    assert [opened["spell_id"] for opened in world.incidents.opened] == ["alpha-1"]


def test_a_causes_check_that_fails_otherwise_becomes_a_note(monkeypatch: pytest.MonkeyPatch) -> None:
    """A cause's check raising anything else is a recording failure (Invariant 9): a note, and nothing opened."""
    world, alpha, _scope = _built_on_dep()
    dirty = MeldExecutionError(spell_id="dep-1", spell_name="Dep", message="dirty")
    monkeypatch.setattr(ConduitMeld, "_check_for_validation", MagicMock(side_effect=dirty))

    with pytest.raises(SpellbookValidationError) as raised:
        world.meld._ensure_resolution_resolvable(alpha)

    [note] = _notes(raised.value)
    assert note.startswith("The incident for 'Alpha' (spell_id alpha-1) could not be recorded: MeldExecutionError: ")
    assert world.incidents.opened == []
