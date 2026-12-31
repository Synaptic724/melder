"""
Component: a lender's `cleanup_spell` beside a borrow of the version (GitHub #627).

A borrow writes the loan on the link and then gives the borrower its copy, and nothing ordered a cleanup against the
two. A cleanup between them found a loan with no copy, raised, and the borrow left a copy that no loan recorded; a
cleanup before them left the borrow to fail on the cleaned spell. A borrow counts as a read of its lender's spells now,
which a cleanup waits for, and a borrow that starts after the cleanup treats the version as gone.
"""
import threading
from collections.abc import Callable, Iterator
from typing import Any, List, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spell import Spell
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Wheel:
    """A part that a Car is built with."""


class Car:
    """Takes a Wheel, so a borrow of a Car brings the Wheel with it."""

    def __init__(self, wheel: Wheel) -> None:
        """Keep the wheel."""
        self.wheel = wheel


class Scene:
    """A lender of `Thing`, with a parked second version when asked, and a root linked to it."""

    def __init__(self, frame: str, *, parked: bool) -> None:
        """
        Make the two roots and link them.

        Args:
            frame: The world's frame name.
            parked: True to bind a second version onto the index, not active, and clean that one; False to clean the
                only version.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender", {"spell": self.world.make("Thing", version=1), "existence": "unique", "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.lender)
        self.index: SpellIndex = self.lender.get_spell_by_spell_id(spell_id_of(self.lender, "Thing")).spell_index
        self.victim: str = spell_id_of(self.lender, "Thing")
        if parked:
            self.victim = self.next_version()

    def next_version(self) -> str:
        """Bind a second version onto the shared index, not active, and return its spell_id."""
        return self.lender.bind_inactive(
            spell=self.world.make("Thing", version=2), spell_index=self.index, existence="unique",
            permissions="create",
        )

    def borrow(self, how: str) -> None:
        """
        Borrow from the lender.

        Args:
            how: "an index", the victim "by id", or "all" of the lender's indexes.
        """
        if how == "an index":
            self.borrower.add_index_to_contract(index=self.index, conduit=self.lender)
        elif how == "by id":
            self.borrower.add_spell_to_contract(spell_id=self.victim, conduit=self.lender)
        else:
            self.borrower.borrow_all_indexes(conduit=self.lender)

    def clean(self) -> None:
        """Clean the victim up."""
        self.lender.cleanup_spell(spell_id=self.victim)

    def assert_nothing_of_the_victim_is_left(self) -> None:
        """The borrower holds no copy of it, and the lender no version to clean."""
        assert self.borrower.find_contracted_spell(self.victim) is None
        with pytest.raises(ValueError):
            self.clean()


def clean_when_the_borrow_reaches(
        monkeypatch: pytest.MonkeyPatch, step: str, version_of: Callable[[Spell], bool], clean: Callable[[str], None],
        threads: Threads,
) -> List[str]:
    """
    Start a cleanup on another thread when a borrow reaches `step` with the version, and give it a second to end.

    Args:
        monkeypatch: Puts the step back after the test.
        step: The name of the ward method at which the cleanup starts.
        version_of: Tells whether a spell among the step's arguments is the one to clean.
        clean: Cleans the version of a spell_id.
        threads: Runs the cleanup, and raises what it raised when the test ends.

    Returns:
        List[str]: The spell_id that was cleaned, once the borrow has reached the step.
    """
    original = getattr(ConduitWard, step)
    reached: List[str] = []

    def at_the_step(*arguments: Any, **options: Any) -> Any:
        """Start the cleanup before the first call that carries the version."""
        found = [argument for argument in arguments if isinstance(argument, Spell) and version_of(argument)]
        if found and not reached:
            reached.append(found[0].spell_id)
            threads.start(lambda: clean(reached[0]), "cleanup").join(1.0)
        return original(*arguments, **options)

    monkeypatch.setattr(ConduitWard, step, at_the_step)
    return reached


DURING = [
    ("an index", "_contract_member_spell", True),
    ("an index", "_give_copy", True),
    ("by id", "_give_copy", True),
    ("all", "_give_copy", True),
    ("an index", "_contract_member_spell", False),
    ("by id", "_give_copy", False),
]


class TestACleanupThatStartsDuringABorrowWaitsForIt:
    """The borrow completes, and then the cleanup takes back every loan of the version, this one too."""

    @pytest.mark.parametrize(
        "how, step, parked", DURING,
        ids=[f"{how}-{step}-{'parked' if parked else 'only'}" for how, step, parked in DURING],
    )
    def test_neither_fails_and_the_borrower_keeps_nothing_of_the_version(
            self, how: str, step: str, parked: bool, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A cleanup that starts between any two steps of the borrow takes back what the borrow lent."""
        scene = Scene(f"during-{how.replace(' ', '-')}-{step}-{parked}", parked=parked)

        with Threads() as threads:
            reached = clean_when_the_borrow_reaches(
                monkeypatch, step, lambda spell: spell.spell_id == scene.victim, lambda _: scene.clean(), threads,
            )
            scene.borrow(how)

        assert reached == [scene.victim]
        scene.assert_nothing_of_the_victim_is_left()
        if parked and how != "by id":
            assert scene.borrower.meld("Thing").version == 1

    def test_a_cleanup_of_a_part_that_a_borrow_brings_waits_too(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A borrow by id brings the parts the class is built with; a cleanup of one waits for it."""
        world = World("during-a-part")
        lender = world.root(
            "lender", {"spell": Wheel, "existence": "unique", "permissions": "create"},
            {"spell": Car, "existence": "unique", "permissions": "create"},
        )
        borrower = world.root("borrower")
        borrower.link(lender)
        wheel = spell_id_of(lender, "Wheel")

        with Threads() as threads:
            reached = clean_when_the_borrow_reaches(
                monkeypatch, "_give_copy", lambda spell: spell.spell_id == wheel,
                lambda spell_id: lender.cleanup_spell(spell_id=spell_id), threads,
            )
            borrower.add_spell_to_contract(spell_id=spell_id_of(lender, "Car"), conduit=lender)

        assert reached == [wheel]
        assert borrower.find_contracted_spell(wheel) is None

    def test_a_cleanup_of_a_version_being_handed_over_waits_for_the_hand_over(
            self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A new version of a borrowed index is lent inside its bind; a cleanup of it waits."""
        scene = Scene("during-a-hand-over", parked=False)
        scene.borrow("an index")

        with Threads() as threads:
            reached = clean_when_the_borrow_reaches(
                monkeypatch, "_give_copy", lambda spell: spell.spell_id != scene.victim,
                lambda spell_id: scene.lender.cleanup_spell(spell_id=spell_id), threads,
            )
            new = scene.next_version()

        assert reached == [new]
        assert scene.borrower.find_contracted_spell(new) is None
        assert scene.borrower.meld("Thing").version == 1


def borrow_while_the_cleanup_is_disposing(
        monkeypatch: pytest.MonkeyPatch, scene: Scene, how: str, check: Callable[[], None],
) -> Optional[RuntimeError]:
    """
    Borrow after the lender's cleanup has taken back its loans, before it takes the version off the lists.

    Args:
        monkeypatch: Puts the take-back back after the test.
        scene: The lender and borrower.
        how: What to borrow, as for `Scene.borrow`.
        check: Run after the borrow, while the cleanup still waits.

    Returns:
        Optional[RuntimeError]: What the borrow raised, after the cleanup has ended; None when it went through.
    """
    take_back = ConduitWard._emit_spell_disposed
    taken_back = threading.Event()
    go_on = threading.Event()

    def pause_after(ward: ConduitWard, spell_id: str) -> None:
        """Take the loans back, then wait."""
        take_back(ward, spell_id)
        taken_back.set()
        assert go_on.wait(10)

    monkeypatch.setattr(ConduitWard, "_emit_spell_disposed", pause_after)
    refused: Optional[RuntimeError] = None
    with Threads() as threads:
        threads.start(scene.clean, "cleanup")
        assert taken_back.wait(10)
        try:
            scene.borrow(how)
            check()
        except RuntimeError as error:
            refused = error
        finally:
            go_on.set()
    return refused


class TestABorrowThatStartsWhileTheVersionIsCleanedUp:
    """The version counts as gone, so no loan of it is made after the cleanup took them back."""

    @pytest.mark.parametrize("how", ["an index", "all"])
    def test_a_parked_version_is_left_out(self, how: str, monkeypatch: pytest.MonkeyPatch) -> None:
        """The borrow succeeds without it."""
        scene = Scene(f"after-{how.replace(' ', '-')}", parked=True)

        def holds_none_of_it() -> None:
            """The borrower has no copy of the version, during the cleanup already."""
            assert scene.borrower.find_contracted_spell(scene.victim) is None

        refused = borrow_while_the_cleanup_is_disposing(monkeypatch, scene, how, holds_none_of_it)

        assert refused is None
        scene.assert_nothing_of_the_victim_is_left()
        assert scene.borrower.meld("Thing").version == 1

    def test_a_borrow_by_id_is_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Asked for by name, a version that is being cleaned up is an error, as one that is gone."""
        scene = Scene("after-by-id", parked=True)

        refused = borrow_while_the_cleanup_is_disposing(monkeypatch, scene, "by id", lambda: None)

        assert "being cleaned up" in str(refused)
        scene.assert_nothing_of_the_victim_is_left()

    def test_an_index_whose_only_version_goes_is_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """An index with nothing left to lend is refused, as one that was cleaned first."""
        scene = Scene("after-only", parked=False)

        refused = borrow_while_the_cleanup_is_disposing(monkeypatch, scene, "an index", lambda: None)

        assert "not an active owned index" in str(refused)
        scene.assert_nothing_of_the_victim_is_left()


class TestCleanupsBesideBorrowsOnTwoThreads:
    """Many rounds of both at once leave no error and no copy of a cleaned version."""

    def test_new_versions_cleaned_while_the_index_is_borrowed_and_returned(self) -> None:
        """Forty versions are bound and cleaned while the borrower takes the index and gives it back."""
        scene = Scene("churn", parked=False)
        cleaned: List[str] = []

        def bind_and_clean() -> None:
            """Add a version to the index and clean it up again, forty times."""
            for number in range(2, 42):
                version = scene.lender.bind_inactive(
                    spell=scene.world.make("Thing", version=number), spell_index=scene.index, existence="unique",
                    permissions="create",
                )
                scene.lender.cleanup_spell(spell_id=version)
                cleaned.append(version)

        def borrow_and_return() -> None:
            """Take the index and give it back, forty times."""
            for _ in range(40):
                scene.borrow("an index")
                scene.borrower.remove_index_from_contract(index_id=scene.index.id, conduit=scene.lender)

        with Threads() as threads:
            threads.start(bind_and_clean, "cleaner")
            threads.start(borrow_and_return, "borrower")

        assert len(cleaned) == 40
        assert all(scene.borrower.find_contracted_spell(version) is None for version in cleaned)
