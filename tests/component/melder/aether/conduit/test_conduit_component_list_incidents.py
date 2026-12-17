"""
Component tests: `Conduit._list_incidents(status)` over a real frame's IncidentManager (patch
incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section A; Settled Choice 1; story #372,
melder 0.2.8335). Until ticket #380 (patch devops_room_commands_2026_12_17, melder 0.2.8338) it was the public
`Conduit.list_incidents(*, status=None)`; it is now the read behind the `devops_list_incidents` room command.

WHY THIS EXISTS. Agents read melder's incidents through a Nexus room's `devops_list_incidents` command, which reads the
conduit it names: the records of the incidents pinned to that conduit's Book - open, then acknowledged, then
suppressed, then resolved, in opening order within each - as frozen values a later change cannot reach. A lesser
conduit lists its root's Book; another Book's conduit lists only its own; an automatic frame has none.

THE WORLD. One dynamic frame, caching off, with two Books: Book A binds Alpha, Beta, Gamma, Delta and Epsilon (no
dependencies) and Book B binds Other; both are conjured. The incidents are opened through the frame's own
IncidentManager as a producer would (`open_validation_required_incident`, pinned to each lineage's owner Book), and
labelled and resolved through it: this file tests the read, not the producers.
"""
from collections.abc import Iterator
from dataclasses import FrozenInstanceError
from typing import Dict

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook


class Alpha:
    """A spell of Book A."""


class Beta:
    """A spell of Book A."""


class Gamma:
    """A spell of Book A."""


class Delta:
    """A spell of Book A."""


class Epsilon:
    """A spell of Book A."""


class Other:
    """A spell of Book B."""


def _book(frame_name: str, system_state: str) -> Spellbook:
    """
    Args:
        frame_name: The frame.
        system_state: "dynamic" or "automatic".

    Returns:
        Spellbook: A Book on the frame, caching off, not yet conjured.
    """
    book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
    book.configure_aether_frame(
        system_state=system_state, disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    return book


class TwoBooks:
    """
    Book A and Book B on one dynamic frame, conjured, with one `validation_required` incident per spell of A opened in
    the order Alpha, Beta, Gamma, Delta, and one for Other in B.

    Contract:
        - `incident_ids` maps a class name to its incident's id; `lineage(book, name)` gives a lineage id.
        - Beta's incident is acknowledged, Gamma's suppressed, Delta's resolved "validated"; Alpha's stays open, and
          Epsilon's is opened last, open.
    """

    def __init__(self) -> None:
        """Build both Books, conjure them and record the incidents."""
        self.book_a = _book("list-incidents", "dynamic")
        self.book_b = Spellbook(
            aetheric_frame="list-incidents", configuration=SpellbookConfiguration("list-incidents").with_defaults(),
        )
        self.ids: Dict[str, str] = {
            cls.__name__: self.book_a.bind(spell=cls, existence=Existence.many)
            for cls in (Alpha, Beta, Gamma, Delta, Epsilon)
        }
        self.ids["Other"] = self.book_b.bind(spell=Other, existence=Existence.many)
        self.root_a: Conduit = self.book_a.conjure(dynamic=True, name="list-incidents-a")
        self.root_b: Conduit = self.book_b.conjure(dynamic=True, name="list-incidents-b")
        self.incidents: IncidentManager = self.book_a._aetheric_frame.dev_ops_manager.incident_manager
        self.incident_ids: Dict[str, str] = {}
        for name in ("Alpha", "Beta", "Gamma", "Delta"):
            self._open(self.book_a, name)
        self._open(self.book_b, "Other")
        self.incidents.get_incident(self.incident_ids["Beta"]).acknowledge()
        self.incidents.get_incident(self.incident_ids["Gamma"]).suppress()
        self.incidents.on_lineage_settled(
            self.book_a._id, self.lineage(self.book_a, "Delta"), RiskManager.LINEAGE_SETTLED_VALIDATED,
        )
        self._open(self.book_a, "Epsilon")

    def lineage(self, book: Spellbook, name: str) -> str:
        """
        Returns:
            str: The SpellIndex id of the named spell in `book`.
        """
        return book.find_spell_by_spell_id(self.ids[name]).spell_index.id

    def _open(self, book: Spellbook, name: str) -> None:
        """Open the named spell's `validation_required` incident on `book`, as a notch would."""
        self.incident_ids[name] = self.incidents.open_validation_required_incident(
            spellbook_id=book._id, spell_index_id=self.lineage(book, name), spell_id=self.ids[name],
            spell_name=name, summary=f"{name} owes its full check", change_id=f"tx-{name.lower()}",
            conduit_ids=(book._conduit._id,),
        )

    def cleanup(self) -> None:
        """Clean both roots."""
        self.root_b.cleanup()
        self.root_a.cleanup()


@pytest.fixture(autouse=True)
def reset_aether_for_list_incidents() -> Iterator[None]:
    """
    Give each test a clean Aether singleton and frame registry, before and after.

    Returns:
        Iterator[None]: The generator pytest drives.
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


@pytest.fixture()
def books() -> Iterator[TwoBooks]:
    """
    Yields:
        TwoBooks: The two Books and their incidents; cleaned after.
    """
    built = TwoBooks()
    yield built
    built.cleanup()


def test_a_books_conduit_lists_its_incidents_open_first_in_opening_order(books: TwoBooks) -> None:
    """
    Book A's root lists its five incidents: the open ones (Alpha, then Epsilon), then acknowledged (Beta),
    suppressed (Gamma), resolved (Delta); Book B's incident is not among them.
    """
    records = books.root_a._list_incidents(None)

    assert [record.incident_id for record in records] == [
        books.incident_ids[name] for name in ("Alpha", "Epsilon", "Beta", "Gamma", "Delta")
    ]
    assert [record.status for record in records] == ["open", "open", "acknowledged", "suppressed", "resolved"]
    assert {record.spellbook_id for record in records} == {books.book_a._id}
    assert records[-1].resolved_by == RiskManager.LINEAGE_SETTLED_VALIDATED


def test_another_books_conduit_lists_only_its_own_incident(books: TwoBooks) -> None:
    """Book B's root sees Other's incident and none of Book A's."""
    assert [record.incident_id for record in books.root_b._list_incidents(None)] == [books.incident_ids["Other"]]


def test_a_lesser_conduit_lists_its_roots_book(books: TwoBooks) -> None:
    """A lesser conduit of Book A's root lists exactly what the root lists."""
    lesser = books.root_a.create_lesser_conduit(name="list-incidents-lesser")

    assert lesser._list_incidents(None) == books.root_a._list_incidents(None)


def test_each_status_member_filters_alone(books: TwoBooks) -> None:
    """
    `IncidentStatus.open` returns the two open records - exactly the open ones of the unfiltered list, in its order -
    and each other status filters alone. (A status given as its str value is taken as the member by the room's DevOps
    system before the conduit is read: tests/unit/melder/aether/test_rift_devops_system.py, and through a real room in
    tests/component/melder/aether/test_rift_devops_commands_component.py.)
    """
    open_records = books.root_a._list_incidents(IncidentStatus.open)

    assert open_records == tuple(
        record for record in books.root_a._list_incidents(None) if record.status == IncidentStatus.open
    )
    assert [record.incident_id for record in open_records] == [
        books.incident_ids["Alpha"], books.incident_ids["Epsilon"],
    ]
    assert [record.incident_id for record in books.root_a._list_incidents(IncidentStatus.suppressed)] == [
        books.incident_ids["Gamma"],
    ]
    assert [record.incident_id for record in books.root_a._list_incidents(IncidentStatus.resolved)] == [
        books.incident_ids["Delta"],
    ]


def test_records_are_frozen_and_detached(books: TwoBooks) -> None:
    """
    A record refuses assignment, and a later change to its incident - a label here - does not reach a record already
    returned; the next read shows it.
    """
    [alpha, *_rest] = books.root_a._list_incidents(None)

    with pytest.raises(FrozenInstanceError):
        alpha.status = "resolved"
    books.incidents.get_incident(alpha.incident_id).acknowledge()

    assert alpha.status == "open"
    latest = [record for record in books.root_a._list_incidents(None) if record.incident_id == alpha.incident_id]
    assert [record.status for record in latest] == ["acknowledged"]


def test_an_automatic_frame_lists_nothing() -> None:
    """An automatic frame records no incident (Invariant 7): its conduit's list is empty."""
    book = _book("list-incidents-automatic", "automatic")
    book.bind(spell=Alpha, existence=Existence.many)
    root = book.conjure(name="list-incidents-automatic-root")
    try:
        assert root._list_incidents(None) == ()
    finally:
        root.cleanup()
