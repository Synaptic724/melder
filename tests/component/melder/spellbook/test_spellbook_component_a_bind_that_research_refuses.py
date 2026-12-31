"""
Component tests: when MutationResearch can't record a bind or a notch, the change is finished, and then the caller hears
of it (GitHub #402, melder 0.2.8367).

Until 0.2.8366, the refusal came in the middle. The Book had the new spell, but its frame, Nexus and every class that
waited for it never heard of it. After a notch, the borrowers were moved back to a version that the lender didn't have
active any more, so neither side could meld it.
"""
import re
from typing import Any, List, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.mutation_research.mutation_research import MutationResearch
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Recorded:
    """
    One world whose changes are recorded, and a way to make the record refuse them.

    Contract:
        - Research refuses every entry from `refuse()` until `mend()`: the next one has a parent that the record lost.
    """

    PARENT = "e" * 64

    def __init__(self, frame: str) -> None:
        """
        Make the world. Nothing is recorded yet.

        Args:
            frame: The world's name.
        """
        self.world: World = World(frame)
        self.research: MutationResearch = Aether().mutation_research

    def record(self) -> None:
        """Switch research on."""
        self.research.configure(self.research.create_configuration().with_defaults().activate())
        self.research.activate(hydrate_from_record=False)

    def refuse(self) -> None:
        """Stage a declared parent, and then restore a network that doesn't have it."""
        records = self.research.research_set()
        before = records.snapshot_network()
        self.research.record_world_entry(self.PARENT)
        self.research.stage_ancestry([self.PARENT])
        records.restore_network(before)

    def mend(self) -> None:
        """Take the cause away, as the error says."""
        self.research.clear_staged_ancestry()

    def knows(self, spell_id: str) -> bool:
        """
        Say whether research has a record of a spell.

        Args:
            spell_id: The spell's id.

        Returns:
            bool: True when it's declared.
        """
        return self.research.research_set().residence_of(spell_id) is not None


@pytest.fixture
def recorded(request: pytest.FixtureRequest) -> Recorded:
    """
    Make a world with the test's name, whose changes are recorded.

    Args:
        request: The test.

    Returns:
        Recorded: The world.
    """
    made = Recorded(request.node.name)
    made.record()
    return made


def test_a_bind_that_research_refuses_is_finished_and_then_raises(recorded: Recorded) -> None:
    """The spell can be melded and lent, and the error names it, the reason, and what to do."""
    root, other = recorded.world.root("root"), recorded.world.root("other")
    recorded.refuse()

    with pytest.raises(RuntimeError, match="'New' .* is bound, but MutationResearch has no record of it") as told:
        root.bind(spell=recorded.world.make("New"), existence="unique", permissions="create")

    spell_id = spell_id_of(root, "New")
    assert spell_id in str(told.value) and "record_world_entry" in str(told.value)
    assert isinstance(told.value.__cause__, ValueError)
    assert type(root.meld("New")).__name__ == "New"
    pull(other, root, "New")
    assert other.meld("New") is root.meld("New")

    assert not recorded.knows(spell_id)
    recorded.mend()
    assert recorded.research.record_world_entry(spell_id) is True
    assert recorded.knows(spell_id)


def test_a_class_that_waited_for_a_refused_bind_gets_it(recorded: Recorded) -> None:
    """The bind wakes who waited for the class, as every bind does."""

    class Needed:
        """What the other one waits for."""

    class Waiting:
        """Asks for a class that isn't bound yet."""

        def __init__(self, needed: Needed) -> None:
            """
            Keep it.

            Args:
                needed: What it waited for.
            """
            self.needed = needed

    root = recorded.world.root("root", {"spell": Waiting, "existence": "many"})
    recorded.refuse()

    with pytest.raises(RuntimeError, match="is bound, but"):
        root.bind(spell=Needed, existence="many")

    assert isinstance(root.meld("Waiting").needed, Needed)


def test_a_bind_before_conjure_that_research_refuses_stands(recorded: Recorded) -> None:
    """The Book can be conjured with it. Research records such a bind in a dynamic frame, so there's a root already."""
    recorded.world.root("first")
    book = new_book(recorded.world.frame)
    recorded.refuse()

    with pytest.raises(RuntimeError, match="'Early' .* is bound, but"):
        book.bind(spell=recorded.world.make("Early"), existence="many")
    recorded.mend()

    root = book.conjure(dynamic=True, name="root")
    assert type(root.meld("Early")).__name__ == "Early"


def test_a_staged_version_that_research_refuses_can_be_notched_to(recorded: Recorded) -> None:
    """`bind_inactive` parks the version, and raises after that."""
    make = recorded.world.make
    root = recorded.world.root("root", {"spell": make("Item", version=1), "existence": "many"})
    index = root.get_spell_by_spell_id(spell_id_of(root, "Item")).spell_index
    recorded.refuse()

    with pytest.raises(RuntimeError, match="'Item' .* is bound, but") as told:
        root.bind_inactive(spell=make("Item", version=2), spell_index=index, existence="many")
    recorded.mend()

    parked = re.search("spell_id ([0-9a-f]{64})", str(told.value)).group(1)
    assert root.meld("Item").version == 1
    root.notch_spell(spell_index=index, spell_id=parked)
    assert root.meld("Item").version == 2


def test_binds_of_every_root_go_on_while_research_refuses(recorded: Recorded) -> None:
    """Each one raises for itself, and each one stands. Once the cause is gone, nobody hears of it any more."""
    one, two = recorded.world.root("one"), recorded.world.root("two")
    recorded.refuse()

    for root, name in ((one, "First"), (one, "Second"), (two, "Third")):
        with pytest.raises(RuntimeError, match=f"'{name}' .* is bound, but"):
            root.bind(spell=recorded.world.make(name), existence="many")
        assert type(root.meld(name)).__name__ == name

    recorded.mend()
    two.bind(spell=recorded.world.make("Fourth"), existence="many")
    assert recorded.knows(spell_id_of(two, "Fourth"))


def test_a_window_records_what_it_can_and_names_all_the_others(recorded: Recorded) -> None:
    """The error comes once, at the end of the window, when all of its binds are done."""
    root = recorded.world.root("root")
    make = recorded.world.make

    with pytest.raises(RuntimeError) as told:
        with root.transaction("bind"):
            root.bind(spell=make("Before"), existence="many")
            recorded.refuse()
            root.bind(spell=make("LostOne"), existence="many")
            root.bind(spell=make("LostTwo"), existence="many")
            recorded.mend()
            root.bind(spell=make("After"), existence="many")

    lines = str(told.value).splitlines()
    assert [line.split("'")[1] for line in lines[:2]] == ["LostOne", "LostTwo"]
    assert len(lines) == 3 and lines[2].startswith("Nothing was undone.")
    names = ("Before", "LostOne", "LostTwo", "After")
    assert [recorded.knows(spell_id_of(root, name)) for name in names] == [True, False, False, True]
    assert [type(root.meld(name)).__name__ for name in names] == list(names)


def test_a_window_with_a_broken_spell_raises_its_report_with_a_note(recorded: Recorded) -> None:
    """Neither error hides the other."""
    make = recorded.world.make

    class Base(Protocol):
        """What two classes are."""

        frame: str

    class Asks:
        """Can't choose between two."""

        def __init__(self, base: Base) -> None:
            """
            Keep it.

            Args:
                base: One of the two.
            """
            self.base = base

    root = recorded.world.root("root")
    recorded.refuse()

    with pytest.raises(SpellbookValidationError) as told:
        with root.transaction("bind"):
            for name in ("one", "two"):
                root.bind(spell=make(name.title()), spellframe=Base, binding_name=name, existence="many")
            root.bind(spell=Asks, existence="many")

    notes = "\n".join(told.value.__notes__)
    for name in ("One", "Two", "Asks"):
        assert f"'{name}' " in notes
    assert "MutationResearch has no record of it" in notes


def test_a_window_that_was_aborted_raises_its_own_error(recorded: Recorded) -> None:
    """What the caller did wrong comes first. The log has the rest."""
    root = recorded.world.root("root")
    recorded.refuse()

    with pytest.raises(KeyError, match="the caller's own"):
        with root.transaction("bind"):
            root.bind(spell=recorded.world.make("New"), existence="many")
            raise KeyError("the caller's own")


class Lent:
    """
    A lender and a borrower of `Item`, by its index. Version 1 is active. Version 2 is parked, and has no record.
    """

    def __init__(self, name: str, **second: Any) -> None:
        """
        Make both, and switch research on after that.

        Args:
            name: The world's name.
            **second: What version 2 has, beside its number.
        """
        self.made: Recorded = Recorded(name)
        make = self.made.world.make
        self.lender: Conduit = self.made.world.root(
            "lender", {"spell": make("Item", version=1), "existence": "unique", "permissions": "create"}
        )
        self.borrower: Conduit = self.made.world.root("borrower")
        self.first: str = spell_id_of(self.lender, "Item")
        self.index = self.lender.get_spell_by_spell_id(self.first).spell_index
        self.borrower.link(self.lender)
        self.borrower.add_index_to_contract(index=self.index, conduit=self.lender, permissions="create")
        self.second: str = self.lender.bind_inactive(
            spell=make("Item", version=2, **second), spell_index=self.index, existence="unique", permissions="create"
        )
        self.made.record()

    def versions(self) -> List[int]:
        """
        Meld on both sides.

        Returns:
            List[int]: The version that each of them gets, the lender's first.
        """
        return [self.lender.meld("Item").version, self.borrower.meld("Item").version]


def test_a_notch_that_research_refuses_stands_on_both_sides() -> None:
    """The lender and its borrower meld the new version, and the error says how to record it afterward."""
    lent = Lent("notch")
    assert lent.versions() == [1, 1]
    lent.made.refuse()

    with pytest.raises(RuntimeError, match="is active now, here and for its borrowers, but") as told:
        lent.lender.notch_spell(spell_index=lent.index, spell_id=lent.second)

    assert lent.versions() == [2, 2]
    assert f"record_promotion('{lent.first}', '{lent.second}')" in str(told.value)
    lent.made.mend()
    lent.made.research.record_promotion(lent.first, lent.second)
    assert lent.made.knows(lent.second)


def test_the_next_notch_after_a_refused_one_works() -> None:
    """Nothing is left half done, so the lender can go back at once."""
    lent = Lent("notch-back")
    lent.made.refuse()
    with pytest.raises(RuntimeError, match="is active now"):
        lent.lender.notch_spell(spell_index=lent.index, spell_id=lent.second)
    lent.made.mend()

    lent.lender.notch_spell(spell_index=lent.index, spell_id=lent.first)

    assert lent.versions() == [1, 1]


def test_a_notch_to_a_broken_version_raises_its_report_with_a_note() -> None:
    """The version fails its own check, and research refuses it, too."""

    class Nobody(Protocol):
        """Two classes are one, so nobody can choose."""

        frame: str

    def __init__(self: object, base: Nobody) -> None:
        """
        Ask for something that two provide.

        Args:
            base: One of the two.
        """

    lent = Lent("notch-broken", __init__=__init__)
    for name in ("one", "two"):
        made = lent.made.world.make(name.title())
        lent.lender.bind(spell=made, spellframe=Nobody, binding_name=name, existence="many")
    lent.made.refuse()

    with pytest.raises(SpellbookValidationError) as told:
        lent.lender.notch_spell(spell_index=lent.index, spell_id=lent.second)

    assert any("MutationResearch has no record of the notch" in note for note in told.value.__notes__)
