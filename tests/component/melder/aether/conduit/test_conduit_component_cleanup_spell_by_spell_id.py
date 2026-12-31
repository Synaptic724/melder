"""
Component: `Conduit.cleanup_spell` names the version to retire by its Spell object or by its spell_id, and refuses a
wrong argument before it reads or changes anything (the owner's go of 2026-12-13, with C11 of GitHub #209; 0.2.8332).

Until 0.2.8332 `cleanup_spell` took only `spell=`, typed `Any`: a spell_id string reached the Spellbook and failed
there with a bare AttributeError, although `notch_spell`, `add_to_spell_index` and `remove_from_spell_index` take
`spell_id=` (0.2.8249). A failed ownership transfer's incident lists the versions its rollback left behind by
spell_id, so its repair is now one call: `cleanup_spell(spell_id=...)` through the conduit that holds the version.
The version is resolved and refused exactly as the index moves resolve theirs - exactly one of `spell` and
`spell_id`; a spell_id that is not a str, or a str given as `spell`, is a TypeError; a spell_id this conduit's
Spellbook does not own is a ValueError - and every refusal leaves the version live.

The worlds: one dynamic frame with caching off. The owner Book's index holds English (active) and French (parked) at
one address; Solo is the only version of an index of its own; a second Book holds Stranger.
"""
from typing import Dict, Iterator, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract English and French implement."""

    def greet(self) -> str:
        """Return the greeting."""
        ...


class English:
    """The active version of the owner's greeter index."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """The parked version of the owner's greeter index."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class Solo:
    """The only version of an index of its own."""


class Stranger:
    """A version another Book owns."""


class World:
    """The owner root (English active and French parked in one index, Solo alone in another) and a stranger root."""

    def __init__(self, frame: str) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; its first Book sets it dynamic with caching off.
        """
        self.book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.stranger_book = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults(),
        )
        self.ids: Dict[str, str] = {
            "English": self.book.bind(
                spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                permissions="create",
            ),
            "Solo": self.book.bind(spell=Solo, existence=Existence.many, permissions="create"),
            "Stranger": self.stranger_book.bind(spell=Stranger, existence=Existence.many, permissions="create"),
        }
        self.root = self.book.conjure(dynamic=True, name="owner")
        self.stranger_root = self.stranger_book.conjure(dynamic=True, name="stranger")
        self.greeter_index: SpellIndex = self.book.find_spell_by_spell_id(self.ids["English"]).spell_index
        self.ids["French"] = self.root.bind_inactive(
            spell=French, spell_index=self.greeter_index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )

    def spell(self, label: str) -> Spell:
        """
        Return the live Spell of `label` from the Book that owns it.

        Args:
            label: One of English, French, Solo and Stranger.

        Returns:
            Spell: The owned version.
        """
        book = self.stranger_book if label == "Stranger" else self.book
        return book.find_spell_by_spell_id(self.ids[label])

    def cleanup(self) -> None:
        """Tear both roots down."""
        self.root.cleanup()
        self.stranger_root.cleanup()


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


def test_cleanup_spell_by_spell_id_retires_a_parked_version_and_keeps_its_index() -> None:
    """
    A parked version is retired by its spell_id as by its Spell object.

    Contract:
        - French leaves the Book and is cleaned; the index stays, with English active and melding.
    """
    world = World("cleanup_by_spell_id_parked")
    french = world.spell("French")

    world.root.cleanup_spell(spell_id=world.ids["French"])

    assert world.book.find_spell_by_spell_id(world.ids["French"]) is None
    assert french.cleaned is True
    assert world.greeter_index.cleaned is False
    assert world.root.meld(spell_index_id=world.greeter_index.id).greet() == "hello"
    world.cleanup()


def test_cleanup_spell_by_spell_id_retires_an_active_sole_version_with_its_index() -> None:
    """
    The only version of an index is retired by its spell_id, and its index ends with it.

    Contract:
        - Solo leaves the Book and is cleaned, and so is its index; the greeter index is untouched.
    """
    world = World("cleanup_by_spell_id_sole")
    solo = world.spell("Solo")
    solo_index = solo.spell_index

    world.root.cleanup_spell(spell_id=world.ids["Solo"])

    assert world.book.find_spell_by_spell_id(world.ids["Solo"]) is None
    assert solo.cleaned is True
    assert solo_index.cleaned is True
    assert world.greeter_index.cleaned is False
    world.cleanup()


def test_cleanup_spell_refuses_both_a_spell_and_a_spell_id() -> None:
    """
    Both forms at once are refused before anything is read.

    Contract:
        - ValueError naming the two arguments; French stays parked and live.
    """
    world = World("cleanup_refuses_both")

    with pytest.raises(ValueError, match="either `spell` or `spell_id`, not both"):
        world.root.cleanup_spell(spell=world.spell("French"), spell_id=world.ids["French"])

    assert world.spell("French").cleaned is False
    world.cleanup()


def test_cleanup_spell_refuses_a_call_that_names_no_spell() -> None:
    """
    A call with neither form is refused with the remedy.

    Contract:
        - ValueError naming both ways to name the version.
    """
    world = World("cleanup_refuses_neither")

    with pytest.raises(ValueError, match="cleanup_spell needs a spell: pass spell_id="):
        world.root.cleanup_spell()

    world.cleanup()


def test_cleanup_spell_refuses_a_spell_id_given_as_the_spell() -> None:
    """
    Regression: a spell_id string given as `spell` failed inside the Spellbook with a bare AttributeError.

    Contract:
        - TypeError naming `spell_id=` with the string given; French stays parked and live.
    """
    world = World("cleanup_refuses_str_spell")
    french_id = world.ids["French"]

    with pytest.raises(TypeError, match="takes a Spell object") as raised:
        world.root.cleanup_spell(spell=french_id)

    assert f"spell_id={french_id!r}" in str(raised.value)
    assert world.spell("French").cleaned is False
    world.cleanup()


def test_cleanup_spell_refuses_a_spell_id_that_is_not_a_string() -> None:
    """
    A spell_id of another type is refused before anything is read.

    Contract:
        - TypeError saying `spell_id` must be a string.
    """
    world = World("cleanup_refuses_non_str_spell_id")

    with pytest.raises(TypeError, match="`spell_id` must be a string"):
        world.root.cleanup_spell(spell_id=42)

    world.cleanup()


@pytest.mark.parametrize("whose", ["unknown", "another Book's"])
def test_cleanup_spell_refuses_a_spell_id_its_book_does_not_own(whose: str) -> None:
    """
    A spell_id this conduit's Spellbook does not own is refused with the remedy, and nothing changes.

    Contract:
        - ValueError naming the spell_id and the conduit to call through; the stranger's version stays live.
    """
    world = World("cleanup_refuses_foreign_" + whose.split()[0].replace("'", ""))
    spell_id = "0" * 64 if whose == "unknown" else world.ids["Stranger"]

    with pytest.raises(ValueError, match="is not owned by this conduit's Spellbook") as raised:
        world.root.cleanup_spell(spell_id=spell_id)

    assert repr(spell_id) in str(raised.value)
    assert world.spell("Stranger").cleaned is False
    world.cleanup()
