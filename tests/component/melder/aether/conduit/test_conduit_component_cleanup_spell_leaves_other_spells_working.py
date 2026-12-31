"""
Component: cleaning up one spell leaves every other spell of its Book working (GitHub #384; the owner's rule of
2026-12-22: a spell owns its own parts, and a Spellbook owns its spells; 0.2.8346).

Until 0.2.8346 a whole-Book resolution run - conjure's, or `validate_resolution()`'s - left what it builds for the Book
on spells: the map of every root's blueprint on the first-bound spell, and one system index on every spell. A spell's
cleanup cleaned both as its own. After the first-bound spell was cleaned up, a meld that had to recompile raised
"RootResolutionBlueprint has already been cleaned."; when it was the only provider that was cleaned up, the next meld
then ran the old plan and built the removed class. The run owns both now and ends them itself.

The world: one dynamic frame with caching off. Show needs Speaker, Speaker needs a Greeter, English provides it, and
nothing uses Unused.
"""
from typing import Dict, Iterator, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError


class Greeter(Protocol):
    """What Speaker needs."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class Unused:
    """Nothing uses it and it uses nothing."""


class English:
    """The one Greeter bound before conjure."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class EnglishTwo:
    """The version English's index is notched to."""

    def greet(self) -> str:
        """Return the second English greeting."""
        return "hello again"


class Speaker:
    """Needs a Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The Greeter the Book resolves.
        """
        self.greeter = greeter


class Show:
    """Needs a Speaker."""

    def __init__(self, speaker: Speaker) -> None:
        """
        Keep the speaker it is built with.

        Args:
            speaker: The Speaker the Book resolves.
        """
        self.speaker = speaker


class ShowWorld:
    """One conjured dynamic Book, its classes bound in a given order, with Show melded once."""

    def __init__(self, frame: str, order: Tuple[type, ...]) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; the Book sets it dynamic with caching off.
            order: The classes, in the order they are bound.
        """
        self.book = Spellbook(aetheric_frame=frame)
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.ids: Dict[str, str] = {}
        for spell in order:
            if spell is English:
                self.ids["English"] = self.book.bind(
                    spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many,
                )
            else:
                self.ids[spell.__name__] = self.book.bind(spell=spell, existence=Existence.many)
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")
        assert isinstance(self.greeter_of_a_new_show(), English)

    def greeter_of_a_new_show(self) -> object:
        """
        Meld Show.

        Returns:
            object: The Greeter at the end of the new Show's chain.
        """
        return self.root.meld(spell_id=self.ids["Show"]).speaker.greeter

    def notch_english(self) -> None:
        """Stage EnglishTwo on English's index and make it active."""
        index = self.root.get_spell_by_spell_id(self.ids["English"]).spell_index
        staged = self.root.bind_inactive(
            spell=EnglishTwo, spell_index=index, spellframe=Greeter, binding_name="english", existence=Existence.many,
        )
        self.root.notch_spell(spell_index=index, spell_id=staged)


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


@pytest.mark.parametrize(
    ("order", "revalidated"),
    [
        pytest.param((Unused, English, Speaker, Show), False, id="bound-first"),
        pytest.param((Unused, English, Speaker, Show), True, id="bound-first-revalidated"),
        pytest.param((English, Speaker, Show, Unused), False, id="bound-last"),
    ],
)
def test_melds_follow_a_notch_after_a_spell_nothing_uses_is_cleaned_up(
        order: Tuple[type, ...], revalidated: bool,
) -> None:
    """
    Regression (#384): with Unused bound first and cleaned up, every meld of Show after a notch raised RuntimeError
    "RootResolutionBlueprint has already been cleaned."

    Contract:
        - Cleaning up a spell nothing uses changes nothing for the others, whatever the bind order, and whether the
          last whole-Book run was conjure's or `validate_resolution()`'s.
        - After English's index is notched, each meld of Show builds the version the notch made active.
    """
    world = ShowWorld("notch_after_an_unused_cleanup", order)
    if revalidated:
        world.root.validate_resolution()

    world.root.cleanup_spell(spell_id=world.ids["Unused"])
    world.notch_english()

    built = [type(world.greeter_of_a_new_show()) for _ in range(3)]
    assert built == [EnglishTwo, EnglishTwo, EnglishTwo]
    world.root.cleanup()


def test_melds_name_the_missing_input_after_the_only_provider_is_cleaned_up() -> None:
    """
    Regression (#384): after English, the first-bound spell and the only provider, was cleaned up, the first meld of
    Show raised "RootResolutionBlueprint has already been cleaned." and the second built a new English, a class that
    was no longer bound.

    Contract:
        - Every meld of Show raises UnresolvedInputError naming the input nothing provides, the answer the same meld
          gives once `validate_resolution()` has rechecked the Book.
    """
    world = ShowWorld("melds_after_the_only_provider_leaves", (English, Speaker, Show))
    world.root.cleanup_spell(spell_id=world.ids["English"])

    answers = []
    for _ in range(3):
        with pytest.raises(UnresolvedInputError) as refused:
            world.greeter_of_a_new_show()
        answers.append(str(refused.value))

    world.root.validate_resolution()
    with pytest.raises(UnresolvedInputError) as rechecked:
        world.greeter_of_a_new_show()
    assert answers == [str(rechecked.value)] * 3
    assert "greeter" in answers[0]
    world.root.cleanup()


def test_a_flagged_spell_rebuilds_its_plan_after_another_spell_is_cleaned_up() -> None:
    """
    Regression (#384): after any spell's cleanup, a spell that owed only its plan (`Spell.invalidate_spell`) raised
    "SpellSystemIndex has already been cleaned." at every meld, because the plan lane took its scope from the index
    the whole Book shared.

    Contract:
        - The plan lane rebuilds the flagged spell, whichever spell was cleaned up before it.
    """
    world = ShowWorld("plan_lane_after_a_cleanup", (English, Speaker, Show, Unused))
    world.root.cleanup_spell(spell_id=world.ids["Unused"])

    world.root.get_spell_by_spell_id(world.ids["Show"]).invalidate_spell()

    assert [type(world.greeter_of_a_new_show()) for _ in range(2)] == [English, English]
    world.root.cleanup()
