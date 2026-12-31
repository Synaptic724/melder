"""
Component tests: in a dynamic frame, `cleanup_spell` opens a `validation_required` incident for each class that takes
the removed one (GitHub #387), in a real frame.

WHY THIS EXISTS. A notch or a late bind opened an incident for what it made active; a cleanup opened none, so an agent
listing incidents saw nothing until something tripped over what was broken.

THE WORLD. One dynamic Book, caching off: English is the only Greeter, Speaker takes a Greeter, Show takes Speaker.
All are bound before conjure and Show is melded once.
"""
from collections.abc import Iterator
from typing import Dict, List, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_manager import IncidentManager
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError


class Greeter(Protocol):
    """What Speaker needs."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The only Greeter."""

    def greet(self) -> str:
        """
        Returns:
            str: "hello".
        """
        return "hello"


class Speaker:
    """Takes a Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: Its Greeter.
        """
        self.greeter = greeter


class Show:
    """Takes Speaker."""

    def __init__(self, speaker: Speaker) -> None:
        """
        Args:
            speaker: Its Speaker.
        """
        self.speaker = speaker


class Mine:
    """A borrower's own class that takes a Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: Its Greeter.
        """
        self.greeter = greeter


class Echo:
    """Takes a Greeter too, late-bound."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Args:
            greeter: Its Greeter.
        """
        self.greeter = greeter


class CleanupWorld:
    """
    The Book of these tests, conjured with Show melded once.

    Contract:
        - `ids` maps each class name to its spell id; `lineage(name)` its SpellIndex id.
        - `records_of(name)` reads the root conduit's records of one lineage, resolved ones too.
    """

    def __init__(self, frame_name: str) -> None:
        """
        Args:
            frame_name: The frame of this test.
        """
        book = Spellbook(aetheric_frame=frame_name)
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.book = book
        self.ids: Dict[str, str] = {
            "English": book.bind(spell=English, spellframe=Greeter, existence=Existence.many, permissions="create"),
            "Speaker": book.bind(spell=Speaker, existence=Existence.many, permissions="create"),
            "Show": book.bind(spell=Show, existence=Existence.many, permissions="create"),
        }
        self.root: Conduit = book.conjure(dynamic=True, name=f"{frame_name}-root")
        self.root.meld(Show)
        self.lineages = {name: book.find_spell_by_spell_id(sid).spell_index.id for name, sid in self.ids.items()}

    def records_of(self, name: str) -> List[IncidentRecord]:
        """
        Returns:
            List[IncidentRecord]: The root conduit's records of the named class's lineage.
        """
        return [record for record in self.root._list_incidents(None) if record.spell_index_id == self.lineages[name]]


@pytest.fixture(autouse=True)
def reset_aether_for_cleanup_incidents() -> Iterator[None]:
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
def world(request: pytest.FixtureRequest) -> Iterator[CleanupWorld]:
    """
    The world on a frame named after the test; its root conduit is cleaned after.

    Yields:
        CleanupWorld: The world.
    """
    built = CleanupWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def test_cleaning_a_class_opens_an_incident_for_each_class_that_takes_it(world: CleanupWorld) -> None:
    """Speaker takes English and is listed, naming it; Show, built on Speaker, isn't."""
    world.root.cleanup_spell(spell_id=world.ids["English"])

    [record] = world.records_of("Speaker")
    assert (record.kind, record.status, record.found_by) == ("validation_required", "open", None)
    assert record.summary == (
        f"'Speaker' (spell_id {world.ids['Speaker']}) takes 'English' (spell_id {world.ids['English']}), which "
        "cleanup_spell removed; it still owes its full check without it, which its next direct meld or "
        "devops_validate_pending in a Nexus capability or codegen room runs."
    )
    [change] = [entry for entry in world.book._aetheric_frame.dev_ops_manager.change_control_manager
                .list_change_records() if entry.change_type == "cleanup_spell"]
    assert record.change_id == change.change_id
    assert record.conduit_ids == (world.root._id,)
    assert world.records_of("Show") == []


@pytest.mark.parametrize("closing", ["check", "meld", "validate pending"])
def test_the_classes_next_passing_check_resolves_the_incident(world: CleanupWorld, closing: str) -> None:
    """A check passes a class that now lacks only an input, so its incident resolves; a plain meld still raises."""
    world.root.cleanup_spell(spell_id=world.ids["English"])

    if closing == "check":
        world.root.validate_resolution()
    elif closing == "validate pending":
        # What devops_validate_pending runs: Speaker's owed check passes, and it is the only one owed.
        assert world.root._validate_pending(None) == (world.ids["Speaker"],)
    else:
        with pytest.raises(UnresolvedInputError):
            world.root.meld(Speaker)

    [record] = world.records_of("Speaker")
    assert record.status == "resolved"


def test_cleaning_a_class_nothing_takes_opens_nothing(world: CleanupWorld) -> None:
    """Show has no takers."""
    before = world.root._list_incidents(None)

    world.root.cleanup_spell(spell_id=world.ids["Show"])

    assert world.root._list_incidents(None) == before


def test_cleaning_a_parked_version_opens_nothing(world: CleanupWorld) -> None:
    """Nothing is built with a parked version."""
    class Parked:
        """A version of English's index that was never made active."""

        def greet(self) -> str:
            """
            Returns:
                str: "hi".
            """
            return "hi"

    english = world.book.find_spell_by_spell_id(world.ids["English"])
    parked_id = world.root.bind_inactive(spell=Parked, spell_index=english.spell_index, spellframe=Greeter,
                                         existence=Existence.many, permissions="create")
    before = world.root._list_incidents(None)

    world.root.cleanup_spell(spell_id=parked_id)

    assert world.root._list_incidents(None) == before


def test_a_lenders_cleanup_opens_an_incident_for_the_borrowers_class(world: CleanupWorld) -> None:
    """A borrower's class that takes the lent one is listed by the borrower."""
    borrowing = Spellbook(aetheric_frame=world.book._aetheric_frame_name)
    mine_id = borrowing.bind(spell=Mine, existence=Existence.unique_per_conduit, permissions="create")
    borrower = borrowing.conjure(dynamic=True, name="borrower")
    world.root.link(borrower)
    borrower.add_spell_to_contract(spell_id=world.ids["English"], conduit=world.root)
    borrower.meld(Mine)
    mine = borrowing.find_spell_by_spell_id(mine_id)

    world.root.cleanup_spell(spell_id=world.ids["English"])

    [record] = [item for item in borrower._list_incidents(None) if item.spell_index_id == mine.spell_index.id]
    assert (record.kind, record.spellbook_id) == ("validation_required", borrowing._id)
    assert f"'English' (spell_id {world.ids['English']})" in record.summary
    borrower.cleanup()


def test_a_class_whose_incident_cant_be_recorded_doesnt_stop_the_next(world: CleanupWorld,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """Recording is best-effort: Speaker's failure is logged, the cleanup returns and Echo is still listed."""
    echo_id = world.root.bind(spell=Echo, existence=Existence.many, permissions="create")
    real = IncidentManager.open_validation_required_incident

    def failing(manager: IncidentManager, **kwargs: object) -> str:
        """Refuse Speaker's incident only."""
        if kwargs["spell_name"] == "Speaker":
            raise RuntimeError("no room for Speaker")
        return real(manager, **kwargs)

    monkeypatch.setattr(IncidentManager, "open_validation_required_incident", failing)

    world.root.cleanup_spell(spell_id=world.ids["English"])

    assert world.records_of("Speaker") == []
    echo = world.book.find_spell_by_spell_id(echo_id)
    [record] = [item for item in world.root._list_incidents(None) if item.spell_index_id == echo.spell_index.id]
    assert record.kind == "validation_required"
    assert f"'English' (spell_id {world.ids['English']})" in record.summary
