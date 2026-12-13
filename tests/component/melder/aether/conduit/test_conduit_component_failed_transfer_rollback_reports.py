"""
Component: an ownership transfer whose rollback cannot undo everything says what it left behind (C11 of GitHub #209;
the owner's go of 2026-12-12; 0.2.8332).

Until 0.2.8332 a failed transfer dropped every failure of its own undo steps: `TransferOfOwnership._rollback` caught
and skipped each one, and `_rollback_inactive_members` stopped at the first parked version it could not move back and
said nothing. The caller saw only the transfer's original error, the incident only its text, and nothing was logged,
so a parked version left in the target Book went unnoticed until the target's teardown cleaned the index the source
still used (measured by the C11 probe on 0.2.8330 and 0.2.8331). Now every undo step still runs, but a failure is
kept: the error the transfer re-raises carries a note naming the steps that failed and the versions left behind, one
ERROR line says the same, and the transfer's incident lists them - critical when a version stayed behind, with the
repair for a parked one.

The worlds: one dynamic frame with caching off; the owner's index holds A (active) and three parked versions B, C and
D, all at one address; the target Book is empty. Every transfer here is made to fail right after the parked members
moved (`TransferOfOwnership._move_creations` raises). The partial cases also make the spell-id registry refuse to move
the second parked member back inside `_rollback_inactive_members`; which member that is depends on the index's member
order, so the tests find it rather than name it.
"""
from functools import wraps
from typing import Dict, Iterator, List, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident import Incident
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import IncidentSeverity
from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.logger.safe_logger import SafeLogger


class Service(Protocol):
    """The contract the four versions implement."""

    def tag(self) -> str:
        """Return the version's tag."""
        ...


class VersionA:
    """The active version."""

    def tag(self) -> str:
        """Return A."""
        return "A"


class VersionB:
    """A parked version."""

    def tag(self) -> str:
        """Return B."""
        return "B"


class VersionC:
    """A parked version."""

    def tag(self) -> str:
        """Return C."""
        return "C"


class VersionD:
    """A parked version."""

    def tag(self) -> str:
        """Return D."""
        return "D"


class World:
    """One frame's owner root (A active, B, C and D parked in one index) and an empty target root."""

    def __init__(self, frame: str) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; its first Book sets it dynamic with caching off.
        """
        self.frame = frame
        self.owner_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.owner_book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.target_book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        id_a = self.owner_book.bind(
            spell=VersionA, spellframe=Service, binding_name="svc", existence=Existence.many, permissions="create",
        )
        self.owner = self.owner_book.conjure(dynamic=True, name="owner")
        self.target = self.target_book.conjure(dynamic=True, name="target")
        self.index = self.owner_book.find_spell_by_spell_id(id_a).spell_index
        self.ids: Dict[str, str] = {"A": id_a}
        for label, cls in (("B", VersionB), ("C", VersionC), ("D", VersionD)):
            self.ids[label] = self.owner.bind_inactive(
                spell=cls, spell_index=self.index, spellframe=Service, binding_name="svc", existence=Existence.many,
                permissions="create",
            )

    def held_by_target(self) -> List[str]:
        """
        Return the labels of the versions whose spell_id the target Book owns.

        Returns:
            List[str]: The labels, in label order.
        """
        return [label for label, spell_id in self.ids.items() if spell_id in self.target_book._spell_ids]

    def failed_transfer(self) -> RuntimeError:
        """
        Run the transfer of the owner's index to the target, which the fixtures make fail, and return its error.

        Returns:
            RuntimeError: The error the transfer raised.
        """
        with pytest.raises(RuntimeError, match="forced: the creations move fails") as raised:
            self.owner.transfer_spell_ownership(spell=self.ids["A"], target_conduit=self.target)
        return raised.value

    def incident(self) -> Incident:
        """
        Return the frame's one `ownership_transfer_failed` incident.

        Returns:
            Incident: The incident the failed transfer recorded.
        """
        incidents = Aether()._get_incident_manager(self.frame).list_incidents(kind="ownership_transfer_failed")
        assert len(incidents) == 1
        return incidents[0]


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture
def failing_transfer(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every transfer fail right after its parked members moved."""

    def _fail(self: TransferOfOwnership, spell_obj: Spell) -> None:
        raise RuntimeError("forced: the creations move fails after the parked members moved")

    monkeypatch.setattr(TransferOfOwnership, "_move_creations", _fail)


@pytest.fixture
def second_move_back_refused(monkeypatch: pytest.MonkeyPatch, failing_transfer: None) -> None:
    """Inside `_rollback_inactive_members`, make the spell-id registry refuse to move the second member back."""
    original_rollback = TransferOfOwnership._rollback_inactive_members
    original_move = SpellIdRegistry.move
    moves_back: List[int] = []

    # `wraps` keeps the original's qualified name, which the rollback report names the step by.
    @wraps(original_rollback)
    def _tracking_rollback(self: TransferOfOwnership, moved: list, src_book: Spellbook, tgt_book: Spellbook) -> None:
        moves_back.append(0)
        try:
            original_rollback(self, moved, src_book, tgt_book)
        finally:
            moves_back.clear()

    def _refusing_move(self: SpellIdRegistry, spell_id: str, holder: Spellbook, new_holder: Spellbook) -> None:
        if moves_back:
            moves_back[0] += 1
            if moves_back[0] == 2:
                raise RuntimeError("forced: the registry refuses to move the second parked member back")
        original_move(self, spell_id, holder, new_holder)

    monkeypatch.setattr(TransferOfOwnership, "_rollback_inactive_members", _tracking_rollback)
    monkeypatch.setattr(SpellIdRegistry, "move", _refusing_move)


@pytest.fixture
def error_lines(monkeypatch: pytest.MonkeyPatch) -> List[Tuple[str, str]]:
    """Record every SafeLogger ERROR line, (message, method name), while still logging it."""
    records: List[Tuple[str, str]] = []
    original_error = SafeLogger.error

    def _recording_error(self: SafeLogger, msg: str, method_name: str, **kwargs: object) -> None:
        records.append((msg, method_name))
        original_error(self, msg, method_name, **kwargs)

    monkeypatch.setattr(SafeLogger, "error", _recording_error)
    return records


def test_a_rollback_that_cannot_move_one_parked_version_back_moves_every_other_one_back(
        second_move_back_refused: None,
) -> None:
    """
    Regression (C11 of #209): the rollback of the parked members stopped at the first one it could not move back.

    Contract:
        - Exactly one parked version - the one whose move back the registry refused - stays in the target Book.
        - The other two parked versions and A are back in the owner's Book.
    """
    world = World("rollback_moves_every_other_member_back")

    world.failed_transfer()

    left = world.held_by_target()
    assert len(left) == 1 and left[0] in ("B", "C", "D")
    back = [label for label in ("B", "C", "D") if label not in left]
    assert all(world.ids[label] in world.owner_book._inactive_spells for label in back)
    assert world.ids["A"] in world.owner_book._spells_by_id


def test_the_error_of_a_transfer_whose_rollback_was_incomplete_names_what_it_left_behind(
        second_move_back_refused: None,
) -> None:
    """
    Regression (C11 of #209): the caller saw only the transfer's original error.

    Contract:
        - The error raised is the original one, and it carries a note naming the parked version left in the target
          Book and the undo step that failed.
    """
    world = World("error_names_what_rollback_left")

    error = world.failed_transfer()

    left = world.held_by_target()
    notes = error.__notes__
    assert len(notes) == 1
    assert world.ids[left[0]] in notes[0]
    assert "_rollback_inactive_members" in notes[0]
    assert "cleanup_spell(spell_id=" in notes[0]


def test_a_transfer_whose_rollback_was_incomplete_records_a_critical_incident_with_the_repair(
        second_move_back_refused: None,
) -> None:
    """
    Regression (C11 of #209): the incident said only what the transfer's error said.

    Contract:
        - The `ownership_transfer_failed` incident is critical and its summary says the rollback was incomplete.
        - Its details list the undo step that failed, the version left behind (parked) and the repair for it.
    """
    world = World("incident_names_failure_version_repair")

    world.failed_transfer()

    left = world.held_by_target()
    incident = world.incident()
    assert incident.severity is IncidentSeverity.critical
    assert "rollback incomplete" in incident.summary
    assert incident.details["left_in_target"] == [{"spell_id": world.ids[left[0]], "state": "parked"}]
    failures = incident.details["rollback_failures"]
    assert len(failures) == 1 and "_rollback_inactive_members" in failures[0]
    repair = incident.details["repair"]
    assert "cleanup_spell(spell_id=" in repair and world.ids[left[0]] in repair and world.target._id in repair


def test_a_transfer_whose_rollback_was_incomplete_logs_one_error_line_naming_the_version(
        second_move_back_refused: None, error_lines: List[Tuple[str, str]],
) -> None:
    """
    Regression (C11 of #209): nothing was logged.

    Contract:
        - One ERROR line from the transfer says its rollback was incomplete and names the version left behind.
    """
    world = World("rollback_logs_one_error_line")

    world.failed_transfer()

    left = world.held_by_target()
    lines = [message for message, _method in error_lines if "rollback was incomplete" in message]
    assert len(lines) == 1
    assert world.ids[left[0]] in lines[0]


def test_the_repair_the_incident_names_keeps_the_owners_index_alive(second_move_back_refused: None) -> None:
    """
    The repair the note and the incident name works as named: the target retires, by the spell_id the incident lists,
    the parked version it was left; then its teardown leaves the owner's index alone and the owner melds on (the C11
    probe's repaired case, pinned; by spell_id since the owner's go of 2026-12-13).

    Contract:
        - After the target's `cleanup_spell(spell_id=...)` of each version `left_in_target` lists and the target's
          teardown, the owner's index is not cleaned and the owner melds its active version.
    """
    world = World("repair_keeps_owner_index_alive")
    world.failed_transfer()
    left_in_target = world.incident().details["left_in_target"]
    assert left_in_target

    for entry in left_in_target:
        world.target.cleanup_spell(spell_id=entry["spell_id"])
    world.target.cleanup()

    assert world.index.cleaned is False
    assert isinstance(world.owner.meld(spell_index_id=world.index.id), VersionA)
    world.owner.cleanup()


def test_a_failed_transfer_whose_rollback_completes_reports_nothing_new(
        failing_transfer: None, error_lines: List[Tuple[str, str]],
) -> None:
    """
    A rollback that undoes everything adds nothing to what a failed transfer always said.

    Contract:
        - Every version is back in the owner's Book; the error carries no note; no rollback ERROR line is logged.
        - The incident keeps severity error and its two new detail lists are empty, with no repair.
    """
    world = World("complete_rollback_reports_nothing_new")

    error = world.failed_transfer()

    assert world.held_by_target() == []
    assert "__notes__" not in error.__dict__
    assert [message for message, _method in error_lines if "rollback was incomplete" in message] == []
    incident = world.incident()
    assert incident.severity is IncidentSeverity.error
    assert incident.details["rollback_failures"] == []
    assert incident.details["left_in_target"] == []
    assert "repair" not in incident.details
