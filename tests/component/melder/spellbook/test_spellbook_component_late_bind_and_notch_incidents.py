"""
Component tests: a late bind and a notch record what their checks found as incidents, pinned to the owning Book.

WHY THIS EXISTS. Story #372, patch incidents_and_change_records_2026_12_15 (melder 0.2.8335;
component_patch_spellbook_core D0-D2). In a dynamic frame two Spellbook producers now open incidents in the frame's
IncidentManager:
- the late bind, at its window's end (`_compile_committed_late_binds`): `spell_broken` for each broken late-bound spell,
  with the window's request id as its change id, its root cause and its dependents; `validation_required` for each
  one that passed its structural check and still owes its full check;
- the notch (`_notch_spell`, given the NOTCH request id as `change_id`): `spell_broken` for a version that failed its
  check, with the dependents its marking reached, each pinned to its own Book; `validation_required` for one that
  passed, or that no check ran for.
Every producer still raises or returns exactly what it did; a failure to record an incident becomes a note on the
error the producer raises, or an ERROR log line when it raises nothing. Before 0.2.8335 none of this was recorded.

The notch tests call the Book's notch entry directly with an explicit change id, inside no NOTCH transaction: the
Conduit's side (`Conduit.notch_spell` passing its NOTCH request id, the borrower fan-out, the raise after the commit) is
the Conduit Runtime's. Each test runs in a fresh Aether with its own dynamic frame and creation caching off.
"""
from collections.abc import Iterator
from typing import ClassVar, Dict, List, Optional, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.logger.safe_logger import SafeLogger


class Seed:
    """A spell bound before conjure, so a late-bind world has something to conjure."""


class GoodX:
    """A late-bound spell with no dependencies: its structural check always passes."""


class SelfDependent:
    """A late-bound spell whose compile fails (SELF_DEPENDENCY): its constructor takes its own class."""

    def __init__(self, other: "SelfDependent") -> None:
        """
        Keep the injected instance (never built: the compile finds the spell broken).

        Args:
            other (SelfDependent): An instance of this class.
        """
        self.other = other


class Greeter(Protocol):
    """The contract every version of the notched index implements."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The index's first version, active before the notch."""

    def greet(self) -> str:
        """Return hello."""
        return "hello"


class Spanish:
    """A sound second version: a notch to it passes its check."""

    def greet(self) -> str:
        """Return hola."""
        return "hola"


class SelfMade:
    """Broken once active: its Greeter parameter resolves to itself (SELF_DEPENDENCY)."""

    def __init__(self, other: Greeter) -> None:
        """
        Keep the other greeter (never built: the notch's check finds the version broken).

        Args:
            other (Greeter): A greeter.
        """
        self.other = other

    def greet(self) -> str:
        """Never reached."""
        return "self"


class Listener:
    """A dependent of the index in the lender's Book, by registry edge."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter.

        Args:
            greeter (Greeter): The index's active version.
        """
        self.greeter = greeter


class Audience:
    """A dependent two hops from the index, in the lender's Book."""

    def __init__(self, listener: Listener) -> None:
        """
        Keep the listener.

        Args:
            listener (Listener): The Listener.
        """
        self.listener = listener


class Speaker:
    """The borrower Book's consumer of the lender's index, reached by its contract key."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter.

        Args:
            greeter (Greeter): The lender's active version, through the contract.
        """
        self.greeter = greeter


class IncidentContract:
    """
    The values these tests read in incident records, kept on one class rather than at module scope.

    Contract:
        - NOT_RECORDED: the words every recording-failure note and log line carries.
        - BOUND_BROKEN: the words of the first line of a failed late bind's error.
        - NOTCH_CHANGE_ID: the change id the notch tests pass, standing in for the Conduit's NOTCH request id.
    """

    NOT_RECORDED: ClassVar[str] = "could not be recorded"
    BOUND_BROKEN: ClassVar[str] = "is bound but broken"
    NOTCH_CHANGE_ID: ClassVar[str] = "tx-notch-under-test"


class NotchWorld:
    """
    The world of the C15 probe, conjured and melded once: the lender Book holds English (active under (Greeter,
    'greeter')), Listener and Audience; the borrower Book holds Speaker and contracts the lender's index.

    Contract:
        - `lender_book`, `lender`, `borrower_book`, `borrower`, `index` and the spell ids are set by `build`.
        - `stage(target)` parks `target` on the index with `bind_inactive` and returns the parked Spell.
        - Owns nothing: the fixture's Aether reset tears the frame down.
    """

    def __init__(self, frame_name: str) -> None:
        """
        Build the world on its own frame.

        Args:
            frame_name (str): The frame both Books live on.
        """
        self.lender_book = _book(frame_name)
        self.borrower_book = Spellbook(
            aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults(),
        )
        self.english_id = self.lender_book.bind(
            spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )
        self.listener_id = self.lender_book.bind(spell=Listener, existence=Existence.many, permissions="create")
        self.audience_id = self.lender_book.bind(spell=Audience, existence=Existence.many, permissions="create")
        self.speaker_id = self.borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.lender = self.lender_book.conjure(dynamic=True, name=f"{frame_name}-lender")
        self.borrower = self.borrower_book.conjure(dynamic=True, name=f"{frame_name}-borrower")
        self.lender.link(self.borrower)
        english = self.lender_book.find_spell_by_spell_id(self.english_id)
        assert english is not None
        self.english: Spell = english
        self.index: SpellIndex = english.spell_index
        with self.borrower.transaction("link", conduits=[self.borrower, self.lender]):
            self.borrower.add_index_to_contract(index=self.index, conduit=self.lender, permissions="create")
        self.lender.meld(spell_id=self.listener_id)
        self.lender.meld(spell_id=self.audience_id)
        self.borrower.meld(spell_id=self.speaker_id)

    def stage(self, target: type) -> Spell:
        """
        Park `target` on the index as a version the notch can make active.

        Args:
            target (type): The class to stage.

        Returns:
            Spell: The parked version.
        """
        target_id = self.lender.bind_inactive(
            spell=target, spell_index=self.index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )
        parked = self.lender_book.find_spell_by_spell_id(target_id)
        assert parked is not None
        return parked

    def lineage_of(self, book: Spellbook, spell_id: str) -> str:
        """
        Return the lineage (SpellIndex id) of a spell a Book holds.

        Args:
            book (Spellbook): The Book holding the spell.
            spell_id (str): Its spell id.

        Returns:
            str: The spell's SpellIndex id.
        """
        spell = book.find_spell_by_spell_id(spell_id)
        assert spell is not None
        return spell.spell_index.id


class ErrorLines:
    """
    Keep every ERROR line one logger is given during a test.

    Contract:
        - `install(patch)` wraps `SafeLogger.error` for the test: a call on the watched logger records (message,
          method name) in `lines`; every call, recorded or not, then runs the original method unchanged.
        - The watched logger is borrowed; monkeypatch puts the method back after the test.
    """

    def __init__(self, logger: SafeLogger) -> None:
        """
        Watch `logger`.

        Args:
            logger (SafeLogger): The Book's logger.
        """
        self._logger = logger
        self.lines: List[Tuple[str, str]] = []

    def install(self, patch: pytest.MonkeyPatch) -> None:
        """
        Wrap `SafeLogger.error` for the duration of the test.

        Args:
            patch (pytest.MonkeyPatch): The test's monkeypatch.

        Returns:
            None.
        """
        original = SafeLogger.error
        watcher = self

        def error(logger: SafeLogger, msg: str, method_name: str, **kwargs: object) -> None:
            """Record a line of the watched logger, then log it as before."""
            if logger is watcher._logger:
                watcher.lines.append((msg, method_name))
            original(logger, msg, method_name, **kwargs)

        patch.setattr(SafeLogger, "error", error)


@pytest.fixture(autouse=True)
def reset_aether_for_incident_producers() -> Iterator[None]:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.

    Contract:
        - Resets before and after, so no frame, Book, incident or claim leaks between tests.

    Returns:
        Iterator[None]: The generator pytest drives (yields None).
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _book(frame_name: str) -> Spellbook:
    """
    Purpose:
        Return a Book on its own frame, settled dynamic with creation caching off, not yet conjured.

    Args:
        frame_name (str): The frame the Book lives on; each test uses its own.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        system_caching_enabled=False,
    )
    return book


def _conjured(frame_name: str) -> Tuple[Spellbook, Conduit]:
    """
    Purpose:
        Return a Book with Seed bound, conjured dynamic, and its root conduit.

    Args:
        frame_name (str): The frame the Book lives on.

    Returns:
        Tuple[Spellbook, Conduit]: The Book and its root conduit.
    """
    book = _book(frame_name)
    book.bind(spell=Seed, existence=Existence.many)
    return book, book.conjure(dynamic=True, name=f"{frame_name}-root")


def _window_id(book: Spellbook) -> str:
    """
    Purpose:
        Return the request id of this thread's bind window on `book`.

    Args:
        book (Spellbook): The Book whose window is open on this thread.

    Returns:
        str: The root bind session's request id.
    """
    session = book._get_required_transaction_mediator().get_session_for_identity(
        identity=book._transaction_identity,
        transaction_type=ChangeTransactionType.BIND,
    )
    assert session is not None, "no bind window is open on this thread"
    return session.request.request_id


def _incident_manager(book: Spellbook) -> IncidentManager:
    """
    Purpose:
        Return the IncidentManager of the Book's frame.

    Args:
        book (Spellbook): The Book.

    Returns:
        IncidentManager: The frame's IncidentManager.
    """
    return book._aetheric_frame.dev_ops_manager.incident_manager


def _records(book: Spellbook) -> Dict[str, IncidentRecord]:
    """
    Purpose:
        Return the Book's incident records, by lineage (SpellIndex id).

    Contract:
        - Every incident these tests open is keyed (at most one per Book and lineage), so each lineage maps to one
          record; the helper asserts it.

    Args:
        book (Spellbook): The Book whose incidents are read.

    Returns:
        Dict[str, IncidentRecord]: spell_index_id -> record.
    """
    records = _incident_manager(book).list_records(spellbook_id=book.id)
    by_lineage = {record.spell_index_id: record for record in records}
    assert len(by_lineage) == len(records), records
    return by_lineage


def _registered(book: Spellbook, target: type) -> Spell:
    """
    Purpose:
        Return the Spell `book` holds for `target`'s spell_id.

    Args:
        book (Spellbook): The Book.
        target (type): The class bound.

    Returns:
        Spell: The registered Spell.
    """
    spell = book.find_spell_by_spell_id(Bind.spell_id_inspector(target))
    assert spell is not None, f"{target.__name__} is not registered"
    return spell


def _notes(error: BaseException) -> List[str]:
    """
    Purpose:
        Return the notes added to an error, or an empty list.

    Args:
        error (BaseException): The error.

    Returns:
        List[str]: Its `__notes__`.
    """
    notes: Optional[List[str]] = error.__dict__.get("__notes__")
    return list(notes) if notes is not None else []


# ----------------------------------------------------------------------------------------------------------------
# The late bind (D1)
# ----------------------------------------------------------------------------------------------------------------

def test_a_broken_late_bind_raises_as_before_and_opens_spell_broken_with_its_window_id() -> None:
    """
    Purpose:
        A late bind whose spell is broken raises its SpellbookValidationError unchanged, and its window's end opens a
        `spell_broken` incident pinned to the Book, carrying the window's request id and the spell's root cause; the
        incident holds the Book's flag up.

    Contract:
        - The error's first line says the spell is bound but broken; it carries no note.
        - One incident: kind `spell_broken`, severity error, status open, the Book's id, the lineage, root_ids the
          broken version, conduit_ids the root conduit, change_id the window's request id, no found_by, the root cause
          `IncidentManager.root_cause_of(spell)` names (SELF_DEPENDENCY), no dependents; its summary names the spell
          and the ways out.
        - The lineage keeps an open reason in the Book and the Book's flag stays up.
        - The window's change record carries the same id.
        - Fails at 0.2.8334: no incident was opened.

    Returns:
        None.
    """
    book, root = _conjured("late-bind-broken")
    window_ids: List[str] = []

    with pytest.raises(SpellbookValidationError) as failure:
        with book.transaction("bind"):
            window_ids.append(_window_id(book))
            book.bind(spell=SelfDependent, existence=Existence.many)

    assert IncidentContract.BOUND_BROKEN in str(failure.value).splitlines()[0]
    assert _notes(failure.value) == []
    broken = _registered(book, SelfDependent)
    record = _records(book)[broken.spell_index.id]
    assert (record.kind, record.severity, record.status) == ("spell_broken", "error", "open")
    assert record.spellbook_id == book.id
    assert record.spell_index_id == broken.spell_index.id
    assert record.root_ids == (broken.spell_id,)
    assert record.conduit_ids == (root._id,)
    assert record.change_id == window_ids[0]
    assert record.found_by is None
    assert (record.root_cause_code, record.root_cause_details) == IncidentManager.root_cause_of(broken)
    assert record.root_cause_code == "SELF_DEPENDENCY"
    assert record.dependent_incident_ids == ()
    assert f"'SelfDependent' (spell_id {broken.spell_id})" in record.summary
    assert "validate_resolution()" in record.summary and "cleanup_spell" in record.summary
    risk_manager = book._aetheric_frame.dev_ops_manager.risk_manager
    assert risk_manager.lineage_has_open_reason(book.id, broken.spell_index.id) is True
    assert book._spellbook_validation_required is True
    change_records = [
        change for change in book._aetheric_frame.dev_ops_manager.change_control_manager.list_change_records()
        if change.change_id == window_ids[0]
    ]
    assert [change.change_type for change in change_records] == ["bind"]


def test_the_clean_late_binds_of_a_window_with_a_broken_one_open_validation_required() -> None:
    """
    Purpose:
        In a window that late-bound a passing and a broken spell, the broken one opens `spell_broken` and the passing
        one `validation_required`, both carrying the window's request id.

    Contract:
        - The window's exit raises SpellbookValidationError naming SelfDependent only.
        - GoodX's incident: kind `validation_required`, severity warning, open, change_id the window's id, no root
          cause; its summary says it passed its structural check and still owes its full check.

    Returns:
        None.
    """
    book, root = _conjured("late-bind-mixed")
    window_ids: List[str] = []

    with pytest.raises(SpellbookValidationError) as failure:
        with book.transaction("bind"):
            window_ids.append(_window_id(book))
            book.bind(spell=GoodX, existence=Existence.many)
            book.bind(spell=SelfDependent, existence=Existence.many)

    good = _registered(book, GoodX)
    broken = _registered(book, SelfDependent)
    assert [spell.spell_id for spell in failure.value.broken_spells] == [broken.spell_id]
    records = _records(book)
    assert set(records) == {good.spell_index.id, broken.spell_index.id}
    assert records[broken.spell_index.id].kind == "spell_broken"
    pending = records[good.spell_index.id]
    assert (pending.kind, pending.severity, pending.status) == ("validation_required", "warning", "open")
    assert pending.change_id == window_ids[0] == records[broken.spell_index.id].change_id
    assert pending.root_cause_code is None and pending.found_by is None
    assert pending.conduit_ids == (root._id,)
    assert "passed its structural check" in pending.summary and "full check" in pending.summary


def test_a_passing_late_bind_opens_only_validation_required_and_its_direct_meld_resolves_it() -> None:
    """
    Purpose:
        A late bind that passes opens `validation_required` - the version still owes its full check - and melder
        resolves it when the version's next direct meld runs that check.

    Contract:
        - The bind returns its spell id and opens exactly one incident, `validation_required`, with the window's id.
        - After `root.meld(GoodX)` the incident is resolved, `resolved_by` "validated".
        - Fails at 0.2.8334: no incident was opened.

    Returns:
        None.
    """
    book, root = _conjured("late-bind-passes")

    with book.transaction("bind"):
        window_id = _window_id(book)
        book.bind(spell=GoodX, existence=Existence.many)

    good = _registered(book, GoodX)
    records = _records(book)
    lineage = good.spell_index.id
    assert list(records) == [lineage]
    assert (records[lineage].kind, records[lineage].status) == ("validation_required", "open")
    assert records[lineage].change_id == window_id
    assert records[lineage].root_ids == (good.spell_id,)

    assert isinstance(root.meld(GoodX), GoodX)

    resolved = _records(book)[lineage]
    assert (resolved.status, resolved.resolved_by) == ("resolved", "validated")


def test_a_late_bound_spell_melded_fully_inside_its_window_has_its_incident_settled_at_once() -> None:
    """
    Purpose:
        The producers' post-open check: a spell the binding thread fully melded inside its window has nothing left to
        check when its window ends, so the `validation_required` incident the end opens is settled at once.

    Contract:
        - The incident exists, carries the window's id and is resolved, `resolved_by` "validated".
        - Fails at 0.2.8334: no incident was opened.

    Returns:
        None.
    """
    book, root = _conjured("late-bind-melded-in-window")

    with book.transaction("bind"):
        window_id = _window_id(book)
        book.bind(spell=GoodX, existence=Existence.many)
        assert isinstance(root.meld(GoodX), GoodX)

    good = _registered(book, GoodX)
    record = _records(book)[good.spell_index.id]
    assert (record.kind, record.change_id) == ("validation_required", window_id)
    assert (record.status, record.resolved_by) == ("resolved", "validated")


def test_a_late_bind_of_a_non_resolvable_version_opens_no_validation_required() -> None:
    """
    Purpose:
        Guard: a version bound resolvable=False owes no full check, so its passing late bind opens nothing.

    Returns:
        None.
    """
    book, _root = _conjured("late-bind-non-resolvable")

    book.bind(spell=GoodX, existence=Existence.many, resolvable=False)

    assert _records(book) == {}


def test_a_failed_incident_recording_becomes_a_note_on_the_broken_late_binds_error(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        A recording failure never replaces the producer's own error: the broken late bind still raises its
        SpellbookValidationError, which carries one note naming the spell and the failure.

    Contract:
        - The error is the late bind's (its first line says the spell is bound but broken).
        - Its notes are exactly one line: "The incident for 'SelfDependent' (spell_id <id>) could not be recorded:
          RuntimeError: incidents down".
        - The window still ends: no late-bind mark and no record remain.
        - Fails at 0.2.8334: no incident was attempted, so no note.

    Args:
        monkeypatch (pytest.MonkeyPatch): Makes `open_broken_spell_incident` raise.

    Returns:
        None.
    """
    book, _root = _conjured("late-bind-note")

    def refuse(manager: IncidentManager, **kwargs: object) -> str:
        """Refuse to record the incident."""
        raise RuntimeError("incidents down")

    monkeypatch.setattr(IncidentManager, "open_broken_spell_incident", refuse)
    with pytest.raises(SpellbookValidationError) as failure:
        book.bind(spell=SelfDependent, existence=Existence.many)

    broken = _registered(book, SelfDependent)
    assert IncidentContract.BOUND_BROKEN in str(failure.value).splitlines()[0]
    assert _notes(failure.value) == [
        f"The incident for 'SelfDependent' (spell_id {broken.spell_id}) could not be recorded: "
        "RuntimeError: incidents down"
    ]
    assert book._spell_system_states.late_bind_thread_ids == {}
    assert book._bind_windows == {}


def test_a_failed_incident_recording_is_logged_at_error_for_a_passing_late_bind(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        A producer that raises nothing logs a recording failure at ERROR through the Book's logger, and still returns
        what it returns.

    Contract:
        - The late bind of GoodX returns its spell id.
        - The Book's logger received one ERROR line from `_compile_committed_late_binds` naming GoodX and the failure.
        - Fails at 0.2.8334: no incident was attempted, so nothing was logged.

    Args:
        monkeypatch (pytest.MonkeyPatch): Makes `open_validation_required_incident` raise and records the logger.

    Returns:
        None.
    """
    book, _root = _conjured("late-bind-log")
    errors = ErrorLines(book._logger)
    errors.install(monkeypatch)

    def refuse(manager: IncidentManager, **kwargs: object) -> str:
        """Refuse to record the incident."""
        raise RuntimeError("incidents down")

    monkeypatch.setattr(IncidentManager, "open_validation_required_incident", refuse)

    assert book.bind(spell=GoodX, existence=Existence.many) == Bind.spell_id_inspector(GoodX)

    lines = [(msg, method) for msg, method in errors.lines if IncidentContract.NOT_RECORDED in msg]
    assert lines == [(
        f"The incident for 'GoodX' (spell_id {Bind.spell_id_inspector(GoodX)}) could not be recorded: "
        "RuntimeError: incidents down",
        "_compile_committed_late_binds",
    )]


# ----------------------------------------------------------------------------------------------------------------
# The notch (D2)
# ----------------------------------------------------------------------------------------------------------------

def test_a_broken_notch_returns_its_report_and_opens_its_root_and_the_dependents_it_marked() -> None:
    """
    Purpose:
        The owner's example through a notch: a notch to a broken version returns its report as before, and opens the
        version's `spell_broken` root in the lender's Book with the notch's change id and one
        `impacted_by_dependency` incident per dependent its marking reached, each pinned to its own Book (Evidence P4:
        Listener and Audience under the lender, Speaker under the borrower).

    Contract:
        - `_notch_spell` returns a SpellbookValidationError naming SelfMade; the notch stands (SelfMade is active).
        - The root: kind `spell_broken`, the lender's id, the index's lineage, root_ids SelfMade, change_id the one
          given, the root cause `root_cause_of` names; its summary is the notch's broken line plus the
          `validate_resolution()` clause.
        - Dependents: Listener and Audience in the lender's records, Speaker in the borrower's, each
          `impacted_by_dependency` pointing at the root, which lists all three.
        - Fails at 0.2.8334: `_notch_spell` took no change id and opened nothing.

    Returns:
        None.
    """
    world = NotchWorld("notch-broken")
    self_made = world.stage(SelfMade)

    check_error = world.lender_book._notch_spell(
        spell_index=world.index, spell=self_made, change_id=IncidentContract.NOTCH_CHANGE_ID,
    )

    assert isinstance(check_error, SpellbookValidationError)
    assert [spell.spell_id for spell in check_error.broken_spells] == [self_made.spell_id]
    assert world.index.selected_spell_id == self_made.spell_id
    lender_records = _records(world.lender_book)
    root = lender_records[world.index.id]
    assert (root.kind, root.status, root.spellbook_id) == ("spell_broken", "open", world.lender_book.id)
    assert root.root_ids == (self_made.spell_id,)
    assert root.change_id == IncidentContract.NOTCH_CHANGE_ID and root.found_by is None
    assert root.conduit_ids == (world.lender._id,)
    assert (root.root_cause_code, root.root_cause_details) == IncidentManager.root_cause_of(self_made)
    assert root.summary.startswith(Spellbook._notch_broken_line(self_made, world.english))
    assert "validate_resolution()" in root.summary
    listener = lender_records[world.lineage_of(world.lender_book, world.listener_id)]
    audience = lender_records[world.lineage_of(world.lender_book, world.audience_id)]
    speaker = _records(world.borrower_book)[world.lineage_of(world.borrower_book, world.speaker_id)]
    for dependent, book in ((listener, world.lender_book), (audience, world.lender_book),
                            (speaker, world.borrower_book)):
        assert dependent.kind == "impacted_by_dependency"
        assert dependent.spellbook_id == book.id
        assert dependent.root_incident_id == root.incident_id
        assert dependent.change_id == IncidentContract.NOTCH_CHANGE_ID
    assert set(root.dependent_incident_ids) == {listener.incident_id, audience.incident_id, speaker.incident_id}


def test_a_passing_notch_opens_validation_required_with_its_change_id() -> None:
    """
    Purpose:
        A notch to a sound version returns None and opens `validation_required` for the version it made active: it
        passed its structural check and still owes its full check.

    Contract:
        - One incident in the lender's Book: kind `validation_required`, open, the index's lineage, root_ids Spanish,
          change_id the one given; its summary says the version passed its structural check.
        - Fails at 0.2.8334.

    Returns:
        None.
    """
    world = NotchWorld("notch-passes")
    spanish = world.stage(Spanish)

    assert world.lender_book._notch_spell(
        spell_index=world.index, spell=spanish, change_id=IncidentContract.NOTCH_CHANGE_ID,
    ) is None

    records = _records(world.lender_book)
    assert list(records) == [world.index.id]
    record = records[world.index.id]
    assert (record.kind, record.status, record.spell_index_id) == ("validation_required", "open", world.index.id)
    assert record.change_id == IncidentContract.NOTCH_CHANGE_ID
    assert "passed its structural check" in record.summary
    assert _records(world.borrower_book) == {}


def test_a_notch_without_a_check_opens_validation_required_saying_no_check_ran() -> None:
    """
    Purpose:
        `validate=False` runs no check: the version is active, not found broken, and still owes its full check.

    Contract:
        - `validation_required` with the change id; its summary says no structural check ran.

    Returns:
        None.
    """
    world = NotchWorld("notch-unchecked")
    spanish = world.stage(Spanish)

    assert world.lender_book._notch_spell(
        spell_index=world.index, spell=spanish, validate=False, change_id=IncidentContract.NOTCH_CHANGE_ID,
    ) is None

    record = _records(world.lender_book)[world.index.id]
    assert (record.kind, record.change_id) == ("validation_required", IncidentContract.NOTCH_CHANGE_ID)
    assert "no structural check ran" in record.summary


def test_a_no_op_notch_and_a_reverted_notch_open_nothing() -> None:
    """
    Purpose:
        Guards: a notch to the version already active returns before anything moves, and a notch whose window
        aborts (its borrower fan-out fails) is undone; neither opens an incident.

    Contract:
        - The no-op returns None; the aborted notch raises the fan-out's error and English is active again.
        - Neither Book holds an incident.

    Returns:
        None.
    """
    world = NotchWorld("notch-no-op-and-revert")
    spanish = world.stage(Spanish)

    assert world.lender_book._notch_spell(
        spell_index=world.index, spell=world.english, change_id=IncidentContract.NOTCH_CHANGE_ID,
    ) is None

    def fail_fan_out() -> None:
        """The borrower fan-out, failing."""
        raise RuntimeError("fan-out failed")

    with pytest.raises(RuntimeError, match="fan-out failed"):
        world.lender_book._notch_spell(
            spell_index=world.index, spell=spanish, after_switch=fail_fan_out,
            change_id=IncidentContract.NOTCH_CHANGE_ID,
        )

    assert world.index.selected_spell_id == world.english_id
    assert _records(world.lender_book) == {}
    assert _records(world.borrower_book) == {}


@pytest.mark.parametrize(
    ("change_id", "error_type"),
    [(7, TypeError), (None, TypeError), ("", ValueError)],
    ids=["int", "none", "empty"],
)
def test_a_bad_change_id_is_refused_before_anything_moves(change_id: object, error_type: type) -> None:
    """
    Purpose:
        The notch's change id is required: a non-str id raises TypeError and an empty one ValueError, before the
        switch, so a bad id can never surface later as a recording failure.

    Contract:
        - The message names the argument as the NOTCH request id (an unexpected-keyword TypeError does not match).

    Args:
        change_id (object): The bad id.
        error_type (type): The error it must raise.

    Returns:
        None.
    """
    world = NotchWorld("notch-bad-change-id")
    spanish = world.stage(Spanish)
    notch_spell = world.lender_book._notch_spell

    with pytest.raises(error_type, match=r"change_id=\.\.\.\) takes the NOTCH request id"):
        notch_spell(spell_index=world.index, spell=spanish, change_id=change_id)

    assert world.index.selected_spell_id == world.english_id
    assert world.lender_book.find_spell_by_spell_id(spanish.spell_id) is spanish
    assert _records(world.lender_book) == {}


def test_a_passing_notch_keeps_both_verdicts_gated_until_its_direct_meld_resolves_its_incident() -> None:
    """
    Purpose:
        The notch keeps both of its verdict marks (settled choice 13): the version's spell-level and root-level
        verdicts stay gated, holding its `validation_required` incident open, until the version's next direct meld
        runs its full check; that meld publishes them and melder resolves the incident.

    Contract:
        - Right after the notch both verdicts of Spanish in the lender's root conduit are gated and the incident is
          open.
        - After `lender.meld(spell_id=spanish)` both are valid and the incident is resolved "validated".

    Returns:
        None.
    """
    world = NotchWorld("notch-direct-meld")
    spanish = world.stage(Spanish)
    world.lender_book._notch_spell(spell_index=world.index, spell=spanish, change_id=IncidentContract.NOTCH_CHANGE_ID)
    verdicts = world.lender_book._spell_system_states.get_conduit_resolution_state(world.lender._id)
    assert verdicts is not None
    assert verdicts.get_spell_validity(spanish.spell_id) is SpellValidity.gated
    assert verdicts.get_root_validity(spanish.spell_id) is SpellValidity.gated
    assert _records(world.lender_book)[world.index.id].status == "open"

    assert isinstance(world.lender.meld(spell_id=spanish.spell_id), Spanish)

    assert verdicts.get_spell_validity(spanish.spell_id) is SpellValidity.valid
    assert verdicts.get_root_validity(spanish.spell_id) is SpellValidity.valid
    record = _records(world.lender_book)[world.index.id]
    assert (record.status, record.resolved_by) == ("resolved", "validated")


def test_validate_resolution_passes_a_notched_non_root_and_resolves_its_incident() -> None:
    """
    Purpose:
        A check judges each marked class by itself, one that has consumers too, so it passes the notched version and
        resolves its `validation_required` incident (GitHub #531). Until then the check wrote root-level verdicts for
        the structural roots only, and left the version marked and its incident open (the owner's choice of
        2026-12-15).

    Contract:
        - After the notch and `lender.validate_resolution()`, Spanish's spell and root verdicts are valid and its
          incident is resolved as validated.

    Returns:
        None.
    """
    world = NotchWorld("notch-validate-resolution")
    spanish = world.stage(Spanish)
    world.lender_book._notch_spell(spell_index=world.index, spell=spanish, change_id=IncidentContract.NOTCH_CHANGE_ID)

    world.lender.validate_resolution()

    verdicts = world.lender_book._spell_system_states.get_conduit_resolution_state(world.lender._id)
    assert verdicts is not None
    assert verdicts.get_spell_validity(spanish.spell_id) is SpellValidity.valid
    assert verdicts.get_root_validity(spanish.spell_id) is SpellValidity.valid
    record = _records(world.lender_book)[world.index.id]
    assert (record.status, record.resolved_by) == ("resolved", "validated")


def test_a_failed_incident_recording_becomes_a_note_on_the_broken_notchs_report(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        A broken notch's recording failure is a note on the report the notch returns, which the Conduit raises after
        its commit; the report is otherwise unchanged.

    Contract:
        - The returned report names SelfMade and carries one note: "The incident for 'SelfMade' (spell_id <id>)
          could not be recorded: RuntimeError: incidents down".

    Args:
        monkeypatch (pytest.MonkeyPatch): Makes `open_broken_spell_incident` raise.

    Returns:
        None.
    """
    world = NotchWorld("notch-note")
    self_made = world.stage(SelfMade)

    def refuse(manager: IncidentManager, **kwargs: object) -> str:
        """Refuse to record the incident."""
        raise RuntimeError("incidents down")

    monkeypatch.setattr(IncidentManager, "open_broken_spell_incident", refuse)
    check_error = world.lender_book._notch_spell(
        spell_index=world.index, spell=self_made, change_id=IncidentContract.NOTCH_CHANGE_ID,
    )

    assert isinstance(check_error, SpellbookValidationError)
    assert [spell.spell_id for spell in check_error.broken_spells] == [self_made.spell_id]
    assert _notes(check_error) == [
        f"The incident for 'SelfMade' (spell_id {self_made.spell_id}) could not be recorded: "
        "RuntimeError: incidents down"
    ]


def test_a_failed_incident_recording_is_logged_at_error_for_a_passing_notch(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        A passing notch raises nothing, so its recording failure is logged at ERROR through the Book's logger, and the
        notch still returns None.

    Args:
        monkeypatch (pytest.MonkeyPatch): Makes `open_validation_required_incident` raise and records the logger.

    Returns:
        None.
    """
    world = NotchWorld("notch-log")
    spanish = world.stage(Spanish)
    errors = ErrorLines(world.lender_book._logger)
    errors.install(monkeypatch)

    def refuse(manager: IncidentManager, **kwargs: object) -> str:
        """Refuse to record the incident."""
        raise RuntimeError("incidents down")

    monkeypatch.setattr(IncidentManager, "open_validation_required_incident", refuse)

    assert world.lender_book._notch_spell(
        spell_index=world.index, spell=spanish, change_id=IncidentContract.NOTCH_CHANGE_ID,
    ) is None

    lines = [(msg, method) for msg, method in errors.lines if IncidentContract.NOT_RECORDED in msg]
    assert lines == [(
        f"The incident for 'Spanish' (spell_id {spanish.spell_id}) could not be recorded: "
        "RuntimeError: incidents down",
        "_notch_spell",
    )]
