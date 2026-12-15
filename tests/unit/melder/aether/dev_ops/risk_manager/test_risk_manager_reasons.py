"""Unit coverage for RiskManager's reasons, gate and lineage-settled announcement (#372, 0.2.8335).

Each conduit bucket holds four kinds of open reason - structural, spell-level resolution, root-level resolution and
late-bind window. The Book's validation flag is computed from them under the manager's lock at every change, and the
manager announces to its listeners when a lineage has nothing left to check in a Book (`validated`) or left the Book
or the frame (`removed`). These tests run the manager against a real SpellSystemStates registry, so lineage folding,
verdict retirement and the non-resolvable exclusion are the registry's own; each Book is a double that records every
flag write and whether the manager's lock was held for it.
"""

import threading
import time
from collections.abc import Iterator
from typing import Any, Callable, Dict, List, Optional, Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import SpellSystemState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.spellbook.bind.spell_index import SpellIndex

Announcement = Tuple[Optional[str], str, str]


class _SpellDouble:
    """
    Spell double carrying what RiskManager reads from a Spell.

    Purpose:
        A real SpellIndex (lineage id and selected version id), the version id the Spell was bound as, and the
        lineage's state read from the registry, as `Spell.system_state` reads it.
    """

    def __init__(self, spell_index: SpellIndex, states: SpellSystemStates) -> None:
        """Bind the index, its current version id and the registry the state is read from."""
        self._cleaned: bool = False
        self.spell_index: SpellIndex = spell_index
        self.spell_id: str = spell_index.selected_spell_id
        self._states: SpellSystemStates = states

    @property
    def system_state(self) -> Optional[SpellSystemState]:
        """The lineage's registered state, or None when it has none."""
        return self._states.get_by_index_id(self.spell_index.id)


class _BookDouble:
    """
    Spellbook double: its public id, the maps `register_conduit` seeds from, and every flag write.

    Purpose:
        Record each `_set_spellbook_validation_required` call, and - once `manager` is set - whether the calling
        thread held the manager's lock for it, so a test can assert the flag, how often it was written and that every
        write happened inside the lock hold of the change that called for it.
    """

    def __init__(self, book_id: str) -> None:
        """Start with no spells, no recorded writes and no manager to probe."""
        self.id: str = book_id
        self._spells: Dict[SpellIndex, _SpellDouble] = {}
        self._contracted_spells: Dict[str, Dict[SpellIndex, _SpellDouble]] = {}
        self.flag_writes: List[bool] = []
        self.writes_under_lock: List[bool] = []
        self.manager: Optional[RiskManager] = None

    def _set_spellbook_validation_required(self, required: bool) -> None:
        """Record one write of the Book's validation flag and whether the manager's lock was held."""
        self.flag_writes.append(required)
        if self.manager is not None:
            self.writes_under_lock.append(self.manager._lock._is_owned())

    @property
    def validation_required(self) -> Optional[bool]:
        """The last value written, or None before any write."""
        return self.flag_writes[-1] if self.flag_writes else None


class _BlockingBookDouble(_BookDouble):
    """
    Book double whose next flag write, once armed, blocks until the test releases it.

    Purpose:
        Prove that two writes for one Book are serialized: the first write holds the manager's lock while it is
        blocked, so a second change cannot write until the first returns. `stored` is the value the Book ends with,
        stored when a write returns, as the real setter stores it.
    """

    def __init__(self, book_id: str) -> None:
        """Start unarmed, with nothing stored."""
        super().__init__(book_id)
        self.stored: Optional[bool] = None
        self.armed: bool = False
        self.entered: threading.Event = threading.Event()
        self.release: threading.Event = threading.Event()

    def _set_spellbook_validation_required(self, required: bool) -> None:
        """Record the write on entry; when armed, signal entry and wait for the release before storing."""
        super()._set_spellbook_validation_required(required)
        if self.armed:
            self.armed = False
            self.entered.set()
            assert self.release.wait(timeout=10), "the test never released the blocked write"
        self.stored = required


class _Heard:
    """Lineage-settled listener recording every announcement in order."""

    def __init__(self) -> None:
        """Start with no announcements."""
        self.calls: List[Announcement] = []

    def __call__(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Record one announcement."""
        self.calls.append((spellbook_id, lineage_id, outcome))


class _RecordingLogger:
    """Logger double standing in for the manager's SafeLogger: records error calls and its own cleanup."""

    def __init__(self, manager: RiskManager) -> None:
        """Start with no errors; keep the manager so cleanup can record whether its lock was already gone."""
        self.errors: List[Tuple[str, str, object]] = []
        self.cleaned: bool = False
        self.lock_gone_at_cleanup: Optional[bool] = None
        self._manager: RiskManager = manager

    def error(self, msg: str, method_name: str, *, exc_info: object = True, **_: object) -> None:
        """Record one error-level event."""
        self.errors.append((msg, method_name, exc_info))

    def cleanup(self) -> None:
        """Record the teardown and whether the manager had already deleted its lock (logger last)."""
        self.cleaned = True
        self.lock_gone_at_cleanup = not hasattr(self._manager, "_lock")


@pytest.fixture
def information_registry() -> Iterator[DevopsInformationRegistry]:
    """A live DevOps information registry, cleaned after the test."""
    registry = DevopsInformationRegistry("risk-reasons-frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def states(information_registry: DevopsInformationRegistry) -> Iterator[SpellSystemStates]:
    """A SpellSystemStates registry over a mocked frame, cleaned after the test."""
    frame = MagicMock()
    frame.name = "risk-reasons-frame"
    registry = SpellSystemStates(frame, information_registry)
    yield registry
    if not registry._cleaned:
        registry.cleanup()


@pytest.fixture
def manager(
        states: SpellSystemStates,
        information_registry: DevopsInformationRegistry,
) -> Iterator[RiskManager]:
    """A RiskManager wired into the registry the way DevOpsManager wires it, cleaned after the test unless cleaned."""
    risk_manager = RiskManager(states, information_registry)
    states.set_risk_manager(risk_manager)
    yield risk_manager
    if not states._cleaned:
        states.set_risk_manager(None)
    if not risk_manager._cleaned:
        risk_manager.cleanup()


@pytest.fixture
def heard(manager: RiskManager) -> _Heard:
    """A recording listener registered on the manager."""
    listener = _Heard()
    manager.add_lineage_settled_listener(listener)
    return listener


def _bind(states: SpellSystemStates, book: _BookDouble, version_id: str, *, resolvable: bool = True) -> _SpellDouble:
    """Register a lineage as bind does (`register_index` with the capability) and put its spell in the Book."""
    index = SpellIndex(version_id)
    states.register_index(index, book.id, resolvable=resolvable)
    spell = _SpellDouble(index, states)
    book._spells[index] = spell
    return spell


def _lend(borrower: _BookDouble, spell: _SpellDouble) -> None:
    """Make the spell visible to the borrower Book through a contract, as a borrower's conjure sees it."""
    borrower._contracted_spells.setdefault("lender-conduit", {})[spell.spell_index] = spell


def _conjure(manager: RiskManager, book: _BookDouble, conduit_id: str) -> None:
    """Register a conduit for the Book, as conjure does, with the Book probing the manager's lock from now on."""
    book.manager = manager
    manager.register_conduit(conduit_id, book)


def _validate_structure(states: SpellSystemStates, spell: _SpellDouble) -> None:
    """Publish a structural `valid` for the spell's lineage, as a passing Phase 4 does."""
    state = states.get_by_index_id(spell.spell_index.id)
    assert state is not None
    state.clear_dirty(time.time())


def _clean(states: SpellSystemStates, conduit_id: str, spell: _SpellDouble) -> None:
    """Leave the lineage with nothing to check in the conduit: a structural and a spell-level `valid`."""
    _validate_structure(states, spell)
    states.set_conduit_spell_validity(conduit_id, spell.spell_id, SpellValidity.valid)


def _clean_book(
        states: SpellSystemStates,
        manager: RiskManager,
        book_id: str = "book-a",
        version_id: str = "alpha-v1",
) -> Tuple[_BookDouble, _SpellDouble]:
    """A Book with one lineage, conjured as conduit `c1`, with nothing left to check: its flag is down."""
    book = _BookDouble(book_id)
    spell = _bind(states, book, version_id)
    _conjure(manager, book, "c1")
    _clean(states, "c1", spell)
    assert book.validation_required is False
    return book, spell


# ----------------------------------------------------------------------------------------------------------------
# The two resolution levels
# ----------------------------------------------------------------------------------------------------------------

def test_a_spell_level_valid_leaves_the_root_level_reason_of_the_lineage_open(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """Spell-level and root-level verdicts no longer share a key: only the root-level valid lowers the flag."""
    book, spell = _clean_book(states, manager)
    lineage = spell.spell_index.id

    states.set_conduit_spell_validity("c1", spell.spell_id, SpellValidity.gated)
    states.set_conduit_root_validity("c1", spell.spell_id, SpellValidity.gated)
    states.set_conduit_spell_validity("c1", spell.spell_id, SpellValidity.valid)

    assert book.validation_required is True
    assert manager.lineage_has_open_reason("book-a", lineage) is True

    states.set_conduit_root_validity("c1", spell.spell_id, SpellValidity.valid)

    assert book.validation_required is False
    assert manager.lineage_has_open_reason("book-a", lineage) is False


def test_registration_and_retirement_open_no_root_level_reason(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """Seeding and a retirement reopen the spell level only, so a spell-level valid lowers the flag each time."""
    book, spell = _clean_book(states, manager)

    # A registration of the same version id retires its verdicts in every conduit and gates its structure.
    states.register_index(spell.spell_index, book.id, resolvable=True)
    assert book.validation_required is True

    _clean(states, "c1", spell)

    assert book.validation_required is False


def test_the_non_resolvable_exclusion_applies_at_the_root_level_but_never_to_a_spell_key(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A gated root-level verdict of a definition holds no flag; one the manager cannot fold onto a lineage does."""
    book = _BookDouble("book-a")
    definition = _bind(states, book, "definition-v1", resolvable=False)
    _conjure(manager, book, "c1")
    assert book.validation_required is False

    states.set_conduit_root_validity("c1", definition.spell_id, SpellValidity.gated)
    assert book.validation_required is False

    manager.on_root_resolution_validity_change("c1", "unregistered-v1", SpellValidity.gated)
    assert book.validation_required is True


# ----------------------------------------------------------------------------------------------------------------
# Late-bind window reasons
# ----------------------------------------------------------------------------------------------------------------

def test_an_open_window_holds_the_flag_until_its_own_close(states: SpellSystemStates, manager: RiskManager) -> None:
    """Window A raises the flag; window B opened and closed leaves it; A's close lowers it."""
    book, _ = _clean_book(states, manager)

    manager.open_window_reason("c1", "tx-a")
    assert book.validation_required is True

    manager.open_window_reason("c1", "tx-b")
    manager.close_window_reason("c1", "tx-b")
    assert book.validation_required is True

    manager.close_window_reason("c1", "tx-a")
    assert book.validation_required is False


def test_window_open_and_close_are_idempotent(states: SpellSystemStates, manager: RiskManager) -> None:
    """A second open of one id needs one close; closing a closed or never-opened window changes nothing."""
    book, _ = _clean_book(states, manager)

    manager.open_window_reason("c1", "tx-a")
    manager.open_window_reason("c1", "tx-a")
    manager.close_window_reason("c1", "tx-a")
    assert book.validation_required is False

    manager.close_window_reason("c1", "tx-a")
    manager.close_window_reason("c1", "tx-never-opened")
    assert book.validation_required is False


def test_an_open_window_survives_a_re_registration_of_its_conduit(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """`register_conduit` carries the replaced bucket's open windows into the new one."""
    book, _ = _clean_book(states, manager)
    manager.open_window_reason("c1", "tx-a")

    manager.register_conduit("c1", book)
    assert book.validation_required is True

    manager.close_window_reason("c1", "tx-a")
    assert book.validation_required is False


def test_an_open_window_leaves_with_unregister_conduit(states: SpellSystemStates, manager: RiskManager) -> None:
    """The window's reason goes with its bucket at teardown; a later registration starts without it."""
    book, _ = _clean_book(states, manager)
    manager.open_window_reason("c1", "tx-a")

    manager.unregister_conduit("c1")
    manager.register_conduit("c1", book)

    assert book.validation_required is False


def test_a_window_reason_is_never_excluded_by_the_non_resolvable_set(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A Book holding only a definition has its flag down, and an open window still raises it."""
    book = _BookDouble("book-a")
    _bind(states, book, "definition-v1", resolvable=False)
    _conjure(manager, book, "c1")
    assert book.validation_required is False

    manager.open_window_reason("c1", "tx-a")
    assert book.validation_required is True

    manager.close_window_reason("c1", "tx-a")
    assert book.validation_required is False


@pytest.mark.parametrize("method_name", ["open_window_reason", "close_window_reason"])
@pytest.mark.parametrize(
    ("conduit_id", "window_id", "error"),
    [
        (None, "tx-a", TypeError),
        (7, "tx-a", TypeError),
        ("", "tx-a", ValueError),
        ("   ", "tx-a", ValueError),
        ("c1", None, TypeError),
        ("c1", b"tx-a", TypeError),
        ("c1", "", ValueError),
        ("c1", "\t", ValueError),
    ],
)
def test_window_calls_refuse_a_bad_id_and_write_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
        method_name: str,
        conduit_id: Any,
        window_id: Any,
        error: type,
) -> None:
    """A non-str id raises TypeError, an empty or blank one ValueError, before anything is written."""
    book, _ = _clean_book(states, manager)
    writes_before = len(book.flag_writes)

    with pytest.raises(error):
        getattr(manager, method_name)(conduit_id, window_id)

    assert len(book.flag_writes) == writes_before


def test_a_window_call_for_a_conduit_with_no_bucket_changes_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """Before conjure or after teardown a window has no bucket to land in: no write, no error."""
    book, _ = _clean_book(states, manager)
    writes_before = len(book.flag_writes)

    manager.open_window_reason("c-unknown", "tx-a")
    manager.close_window_reason("c-unknown", "tx-a")

    assert len(book.flag_writes) == writes_before


# ----------------------------------------------------------------------------------------------------------------
# `spell:<id>` keys
# ----------------------------------------------------------------------------------------------------------------

def test_unregister_spell_drops_the_spell_keys_of_its_version_at_both_levels(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """Verdicts the manager could not fold onto a lineage are dropped with the Spell that carried the version."""
    book, spell = _clean_book(states, manager)
    manager.on_resolution_validity_change("c1", "alpha-v0", SpellValidity.invalid)
    manager.on_root_resolution_validity_change("c1", "alpha-v0", SpellValidity.invalid)
    assert book.validation_required is True

    old_version = _SpellDouble(spell.spell_index, states)
    old_version.spell_id = "alpha-v0"
    manager.unregister_spell("c1", old_version)

    assert book.validation_required is False


def test_a_registration_drops_the_spell_keys_of_its_selected_version_at_both_levels(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A verdict published before the version was registered stops counting once `register_spell` tracks it."""
    book = _BookDouble("book-a")
    _conjure(manager, book, "c1")
    manager.on_resolution_validity_change("c1", "beta-v1", SpellValidity.invalid)
    manager.on_root_resolution_validity_change("c1", "beta-v1", SpellValidity.invalid)
    assert book.validation_required is True

    spell = _bind(states, book, "beta-v1")
    manager.register_spell("c1", spell)
    _clean(states, "c1", spell)

    assert book.validation_required is False


# ----------------------------------------------------------------------------------------------------------------
# The flag is written under the lock, serialized per Book
# ----------------------------------------------------------------------------------------------------------------

def test_every_flag_write_happens_under_the_manager_lock(states: SpellSystemStates, manager: RiskManager) -> None:
    """Each kind of change writes the Book's flag inside its own lock hold."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    manager.register_spell("c1", spell)
    _clean(states, "c1", spell)
    states.set_conduit_root_validity("c1", spell.spell_id, SpellValidity.gated)
    states.set_conduit_root_validity("c1", spell.spell_id, SpellValidity.valid)
    states.forget_spell_resolution_verdicts(spell.spell_id)
    manager.open_window_reason("c1", "tx-a")
    manager.close_window_reason("c1", "tx-a")
    manager.unregister_spell("c1", spell)

    assert len(book.writes_under_lock) == len(book.flag_writes) >= 10
    assert all(book.writes_under_lock)


def test_two_writes_for_one_book_are_serialized_and_the_last_matches_the_final_reasons(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A write blocked in the Book's setter keeps a second change from writing until it returns (GIL off)."""
    book = _BlockingBookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    _clean(states, "c1", spell)
    lineage = spell.spell_index.id
    writes_before = len(book.flag_writes)

    second_started = threading.Event()

    def second_change() -> None:
        """Signal the start, then publish the structural valid that closes the reason the first change opened."""
        second_started.set()
        manager.on_structural_validity_change(lineage, SpellValidity.valid)

    book.armed = True
    first = threading.Thread(target=manager.on_structural_validity_change, args=(lineage, SpellValidity.invalid))
    second = threading.Thread(target=second_change)
    first.start()
    try:
        assert book.entered.wait(timeout=10)
        second.start()
        assert second_started.wait(timeout=10)
        time.sleep(0.2)
        # The first write still holds the lock: the second change has not written.
        assert book.flag_writes[writes_before:] == [True]
    finally:
        book.release.set()
        first.join(timeout=10)
        if second.ident is not None:
            second.join(timeout=10)

    assert not first.is_alive() and not second.is_alive()
    assert book.flag_writes[writes_before:] == [True, False]
    assert book.stored is False
    assert manager.lineage_has_open_reason("book-a", lineage) is False


# ----------------------------------------------------------------------------------------------------------------
# The lineage-settled announcement
# ----------------------------------------------------------------------------------------------------------------

def test_validated_is_announced_once_when_the_last_reason_of_a_lineage_closes(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """The structural valid leaves the spell-level reason open; the spell-level valid settles the lineage."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    lineage = spell.spell_index.id

    _validate_structure(states, spell)
    assert heard.calls == []
    assert manager.lineage_has_open_reason("book-a", lineage) is True

    states.set_conduit_spell_validity("c1", spell.spell_id, SpellValidity.valid)

    assert heard.calls == [("book-a", lineage, RiskManager.LINEAGE_SETTLED_VALIDATED)]
    assert manager.lineage_has_open_reason("book-a", lineage) is False


def test_the_announcement_outcomes_are_the_fixed_names() -> None:
    """The two outcomes a listener receives are the published constants."""
    assert RiskManager.LINEAGE_SETTLED_VALIDATED == "validated"
    assert RiskManager.LINEAGE_SETTLED_REMOVED == "removed"


def test_a_book_with_two_buckets_is_announced_only_when_the_last_bucket_closes_the_lineage(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """The per-Book test: one bucket's valid leaves the lineage open in the Book while the other still holds it."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    manager.register_conduit("c2", book)
    lineage = spell.spell_index.id
    _validate_structure(states, spell)

    states.set_conduit_spell_validity("c1", spell.spell_id, SpellValidity.valid)
    assert heard.calls == []
    assert manager.lineage_has_open_reason("book-a", lineage) is True

    states.set_conduit_spell_validity("c2", spell.spell_id, SpellValidity.valid)
    assert heard.calls == [("book-a", lineage, RiskManager.LINEAGE_SETTLED_VALIDATED)]


def test_a_valid_event_for_a_lineage_never_open_announces_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """Closing a reason that is not open is no transition: nothing is announced."""
    _, spell = _clean_book(states, manager)
    heard.calls.clear()
    lineage = spell.spell_index.id

    manager.on_structural_validity_change(lineage, SpellValidity.valid)
    manager.on_resolution_validity_change("c1", spell.spell_id, SpellValidity.valid)
    manager.on_root_resolution_validity_change("c1", spell.spell_id, SpellValidity.valid)

    assert heard.calls == []


def test_a_lineage_open_only_through_spell_keys_or_windows_is_never_announced(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """`spell:<id>` keys and window reasons are no lineage reasons: their close announces nothing."""
    _clean_book(states, manager)
    heard.calls.clear()

    manager.on_resolution_validity_change("c1", "ghost-v1", SpellValidity.invalid)
    manager.on_resolution_validity_change("c1", "ghost-v1", SpellValidity.valid)
    manager.on_root_resolution_validity_change("c1", "ghost-v1", SpellValidity.invalid)
    manager.on_root_resolution_validity_change("c1", "ghost-v1", SpellValidity.valid)
    manager.open_window_reason("c1", "tx-a")
    manager.close_window_reason("c1", "tx-a")

    assert heard.calls == []


def test_unregister_spell_that_leaves_the_book_announces_removed_not_validated(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """The lineage leaves the only bucket of its Book that tracked it: `removed` with the Book, once."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    lineage = spell.spell_index.id
    assert manager.lineage_has_open_reason("book-a", lineage) is True

    manager.unregister_spell("c1", spell)
    manager.unregister_spell("c1", spell)

    assert heard.calls == [("book-a", lineage, RiskManager.LINEAGE_SETTLED_REMOVED)]
    assert manager.lineage_has_open_reason("book-a", lineage) is False


def test_unregister_spell_with_another_bucket_of_the_book_tracking_the_lineage_runs_the_validated_test(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """The lineage stays in the Book through c2, clean there: dropping c1's open reasons settles it."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    manager.register_conduit("c2", book)
    lineage = spell.spell_index.id
    _validate_structure(states, spell)
    states.set_conduit_spell_validity("c2", spell.spell_id, SpellValidity.valid)
    assert heard.calls == []

    manager.unregister_spell("c1", spell)

    assert heard.calls == [("book-a", lineage, RiskManager.LINEAGE_SETTLED_VALIDATED)]


def test_a_re_registration_announces_the_lineages_it_settled(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """Verdicts that turned valid unannounced are found by the re-seeding, which compares the old bucket."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    lineage = spell.spell_index.id
    states.set_risk_manager(None)
    _clean(states, "c1", spell)
    states.set_risk_manager(manager)
    assert book.validation_required is True
    assert heard.calls == []

    manager.register_conduit("c1", book)

    assert heard.calls == [("book-a", lineage, RiskManager.LINEAGE_SETTLED_VALIDATED)]
    assert book.validation_required is False


def test_unregister_conduit_announces_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """The Book's teardown drops its reasons silently; its lineages leave the frame through `removed`."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")

    manager.unregister_conduit("c1")

    assert heard.calls == []
    assert manager.lineage_has_open_reason("book-a", spell.spell_index.id) is False


def test_cleaned_announces_removed_with_no_book_whether_or_not_a_bucket_tracks_the_lineage(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """A lineage leaving the frame is announced `(None, L, removed)`, tracked or not."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    lineage = spell.spell_index.id

    states.unregister_index(spell.spell_index)
    assert heard.calls == [(None, lineage, RiskManager.LINEAGE_SETTLED_REMOVED)]

    manager.on_structural_validity_change("untracked-lineage", SpellValidity.CLEANED)
    assert heard.calls[-1] == (None, "untracked-lineage", RiskManager.LINEAGE_SETTLED_REMOVED)


def test_lineage_has_open_reason_counts_raw_reasons_without_the_non_resolvable_exclusion(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A definition's open reasons are excluded from the flag, not from the settled test."""
    book = _BookDouble("book-a")
    definition = _bind(states, book, "definition-v1", resolvable=False)
    _conjure(manager, book, "c1")

    assert book.validation_required is False
    assert manager.lineage_has_open_reason("book-a", definition.spell_index.id) is True


def test_lineage_has_open_reason_is_false_for_an_unknown_book_or_lineage(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """The predicate reads only the named Book's buckets."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")

    assert manager.lineage_has_open_reason("book-other", spell.spell_index.id) is False
    assert manager.lineage_has_open_reason("book-a", "lineage-unknown") is False


@pytest.mark.parametrize(
    ("spellbook_id", "lineage_id", "error"),
    [
        (None, "lineage", TypeError),
        (3, "lineage", TypeError),
        ("", "lineage", ValueError),
        (" ", "lineage", ValueError),
        ("book-a", None, TypeError),
        ("book-a", "", ValueError),
    ],
)
def test_lineage_has_open_reason_refuses_a_bad_id(
        manager: RiskManager,
        spellbook_id: Any,
        lineage_id: Any,
        error: type,
) -> None:
    """A non-str id raises TypeError, an empty or blank one ValueError."""
    with pytest.raises(error):
        manager.lineage_has_open_reason(spellbook_id, lineage_id)


# ----------------------------------------------------------------------------------------------------------------
# Listeners
# ----------------------------------------------------------------------------------------------------------------

def test_listeners_run_with_the_manager_lock_released(states: SpellSystemStates, manager: RiskManager) -> None:
    """A listener can call back into the manager from another thread: the announcing thread holds no lock."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")
    _validate_structure(states, spell)
    seen: Dict[str, bool] = {}

    def listener(spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Probe the lock, then open a window from another thread and wait for it."""
        seen["lock_held"] = manager._lock._is_owned()
        worker = threading.Thread(target=manager.open_window_reason, args=("c1", "tx-from-listener"))
        worker.start()
        worker.join(timeout=5)
        seen["joined"] = not worker.is_alive()

    manager.add_lineage_settled_listener(listener)
    states.set_conduit_spell_validity("c1", spell.spell_id, SpellValidity.valid)

    assert seen == {"lock_held": False, "joined": True}
    assert book.validation_required is True


def test_a_raising_listener_is_logged_at_error_and_the_next_listener_still_runs(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A listener's error never reaches the publisher or the flag; it is logged with its traceback."""
    original_logger = manager._logger
    recorder = _RecordingLogger(manager)
    manager._logger = recorder
    original_logger.cleanup()

    def failing(spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Fail on every announcement."""
        raise RuntimeError("listener boom")

    later = _Heard()
    manager.add_lineage_settled_listener(failing)
    manager.add_lineage_settled_listener(later)
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")

    _clean(states, "c1", spell)

    assert later.calls == [("book-a", spell.spell_index.id, RiskManager.LINEAGE_SETTLED_VALIDATED)]
    assert len(recorder.errors) == 1
    message, method_name, exc_info = recorder.errors[0]
    assert method_name == "_announce"
    assert exc_info is True
    assert spell.spell_index.id in message
    assert book.validation_required is False


def test_a_listener_added_twice_is_registered_once(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """A second add of the same listener is a no-op."""
    manager.add_lineage_settled_listener(heard)
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    _conjure(manager, book, "c1")

    _clean(states, "c1", spell)

    assert len(heard.calls) == 1


def test_a_non_callable_listener_is_refused(manager: RiskManager) -> None:
    """Only callables can listen."""
    with pytest.raises(TypeError):
        manager.add_lineage_settled_listener("not-callable")


# ----------------------------------------------------------------------------------------------------------------
# Verdict retirement
# ----------------------------------------------------------------------------------------------------------------

def test_a_retirement_raises_the_flag_of_every_book_whose_conduit_tracks_the_lineage_and_announces_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
        heard: _Heard,
) -> None:
    """Owner and borrower both return to waiting for a check when the lineage's verdicts are retired."""
    owner = _BookDouble("owner-book")
    borrower = _BookDouble("borrower-book")
    spell = _bind(states, owner, "alpha-v1")
    _lend(borrower, spell)
    _conjure(manager, owner, "c-owner")
    _conjure(manager, borrower, "c-borrower")
    _validate_structure(states, spell)
    states.set_conduit_spell_validity("c-owner", spell.spell_id, SpellValidity.valid)
    states.set_conduit_spell_validity("c-borrower", spell.spell_id, SpellValidity.valid)
    assert (owner.validation_required, borrower.validation_required) == (False, False)
    heard.calls.clear()

    assert states.forget_spell_resolution_verdicts(spell.spell_id) == 2

    assert (owner.validation_required, borrower.validation_required) == (True, True)
    assert heard.calls == []


def test_a_retirement_for_a_lineage_no_conduit_tracks_changes_nothing(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """No bucket tracks the lineage: nothing is written."""
    book, _ = _clean_book(states, manager)
    writes_before = len(book.flag_writes)

    manager.on_resolution_verdicts_retired("lineage-unknown")
    manager.on_resolution_verdicts_retired("")

    assert len(book.flag_writes) == writes_before


# ----------------------------------------------------------------------------------------------------------------
# Errors propagate
# ----------------------------------------------------------------------------------------------------------------

class _ExplodingSpellMap(dict):
    """A contracted-spell map whose read fails, standing in for a Book map that cannot be read."""

    def values(self) -> Any:
        """Fail the read."""
        raise RuntimeError("contracted map unavailable")


def test_a_seeding_error_propagates_leaves_no_bucket_and_writes_the_flag_true(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """A partial bucket is removed and the Book left on the safe value, under the lock."""
    book = _BookDouble("book-a")
    spell = _bind(states, book, "alpha-v1")
    book._contracted_spells = _ExplodingSpellMap()
    book.manager = manager

    with pytest.raises(RuntimeError, match="contracted map unavailable"):
        manager.register_conduit("c1", book)

    assert book.flag_writes == [True]
    assert book.writes_under_lock == [True]
    assert manager.lineage_has_open_reason("book-a", spell.spell_index.id) is False
    manager.open_window_reason("c1", "tx-a")
    assert book.flag_writes == [True]


class _BrokenSelectionIndex:
    """SpellIndex double whose selected-version read fails."""

    id: str = "lineage-broken"

    @property
    def selected_spell_id(self) -> str:
        """Fail the read."""
        raise RuntimeError("selected id unreadable")


def test_a_failed_selected_id_read_propagates_from_register_spell(
        states: SpellSystemStates,
        manager: RiskManager,
) -> None:
    """The registration no longer swallows the read of the version it registers."""
    book = _BookDouble("book-a")
    _conjure(manager, book, "c1")
    spell = _SpellDouble(SpellIndex("carrier-v1"), states)
    spell.spell_index = _BrokenSelectionIndex()

    with pytest.raises(RuntimeError, match="selected id unreadable"):
        manager.register_spell("c1", spell)


# ----------------------------------------------------------------------------------------------------------------
# Lifecycle
# ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "call",
    [
        lambda m: m.register_conduit("c1", _BookDouble("book-after-cleanup")),
        lambda m: m.unregister_conduit("c1"),
        lambda m: m.register_spell("c1", MagicMock()),
        lambda m: m.unregister_spell("c1", MagicMock()),
        lambda m: m.on_structural_validity_change("lineage", SpellValidity.valid),
        lambda m: m.on_resolution_validity_change("c1", "spell", SpellValidity.valid),
        lambda m: m.on_root_resolution_validity_change("c1", "spell", SpellValidity.valid),
        lambda m: m.on_resolution_verdicts_retired("lineage"),
        lambda m: m.open_window_reason("c1", "tx-a"),
        lambda m: m.close_window_reason("c1", "tx-a"),
        lambda m: m.lineage_has_open_reason("book-a", "lineage"),
        lambda m: m.add_lineage_settled_listener(_Heard()),
        lambda m: m.devops_information_registry,
    ],
    ids=[
        "register_conduit", "unregister_conduit", "register_spell", "unregister_spell",
        "on_structural_validity_change", "on_resolution_validity_change", "on_root_resolution_validity_change",
        "on_resolution_verdicts_retired", "open_window_reason", "close_window_reason", "lineage_has_open_reason",
        "add_lineage_settled_listener", "devops_information_registry",
    ],
)
def test_every_public_method_raises_after_cleanup(
        states: SpellSystemStates,
        manager: RiskManager,
        call: Callable[[RiskManager], object],
) -> None:
    """A cleaned manager refuses every public call through `check_cleaned()`."""
    states.set_risk_manager(None)
    manager.cleanup()

    with pytest.raises(RuntimeError, match="has already been cleaned"):
        call(manager)


def test_cleanup_is_idempotent_and_tears_the_logger_down_last(manager: RiskManager) -> None:
    """The logger is cleaned after the lock is gone and then deleted; a second cleanup is a no-op."""
    original_logger = manager._logger
    recorder = _RecordingLogger(manager)
    manager._logger = recorder
    original_logger.cleanup()

    manager.cleanup()
    manager.cleanup()

    assert recorder.cleaned is True
    assert recorder.lock_gone_at_cleanup is True
    assert not hasattr(manager, "_logger")
    assert not hasattr(manager, "_lineage_settled_listeners")
