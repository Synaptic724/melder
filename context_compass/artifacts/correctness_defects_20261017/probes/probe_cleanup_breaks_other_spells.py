"""
Probe: cleaning up one spell breaks others in its Book.

Show needs Speaker, Speaker needs a Greeter, English provides it, and Unused is used by nothing and uses nothing.

Part 1: which spell's artifact keeps the map of every root's blueprint after conjure.
Part 2: Unused is cleaned up, English's index is then notched to EnglishTwo, and Show is melded three times - with
Unused bound first, bound last, and bound first but left alone.
Part 3: English, the only provider, is cleaned up, and Show is melded twice: what each meld answers, what it built, the
incidents and the Book's flag.
Each part ends with what `validate_resolution()` changes.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`.
"""
import platform
from typing import Dict, List, Protocol, Tuple

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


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
    """A second version of English's index."""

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


class World:
    """One dynamic Book with caching off, conjured, with Show melded once."""

    def __init__(self, frame: str, order: Tuple[type, ...]) -> None:
        """
        Build the world on fresh singletons.

        Args:
            frame: The frame's name.
            order: The classes, in the order they are bound.
        """
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        self.book = Spellbook(aetheric_frame=frame)
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.ids: Dict[str, str] = {}
        for spell in order:
            where = {"spellframe": Greeter, "binding_name": "english"} if spell is English else {}
            self.ids[spell.__name__] = self.book.bind(spell=spell, existence=Existence.many, **where)
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")
        self.root.meld(spell_id=self.ids["Show"])

    def notch_english(self) -> None:
        """Stage EnglishTwo on English's index and make it active."""
        index = self.book._spells_by_id[self.ids["English"]].spell_index
        staged = self.root.bind_inactive(
            spell=EnglishTwo, spell_index=index, spellframe=Greeter, binding_name="english", existence=Existence.many,
        )
        self.root.notch_spell(spell_index=index, spell_id=staged)

    def meld_show(self) -> str:
        """
        Meld Show.

        Returns:
            str: "builds a new <greeter class>", or the error's type and first line.
        """
        try:
            return "builds a new " + type(self.root.meld(spell_id=self.ids["Show"]).speaker.greeter).__name__
        except Exception as error:
            return f"{type(error).__name__}: {str(error).strip().splitlines()[0][:70]}"

    def record(self) -> str:
        """
        Read what melder records about the Book.

        Returns:
            str: The incidents' kinds and statuses, and the Book's validation flag.
        """
        incidents: List[str] = [f"{one.kind} {one.status}" for one in self.root._list_incidents(None)]
        return f"incidents {incidents}, Book flag {self.book._spellbook_validation_required}"


def part_one() -> None:
    """Print, for each spell, the roots whose blueprints its artifact keeps."""
    print("PART 1 - who keeps the blueprints after conjure")
    world = World("blueprint_map", (Unused, English, Speaker, Show))
    names = {spell_id: name for name, spell_id in world.ids.items()}
    for spell_id, spell in world.book._spells_by_id.items():
        kept = spell._compiler_artifact._entire_dag_blueprint_phase5
        roots = None if kept is None else sorted(names[root_id] for root_id in kept)
        print(f"  {names[spell_id]:<8} keeps the blueprints of {roots}")
    world.root.cleanup()


def part_two() -> None:
    """Clean up a spell nothing uses, then notch English, and meld Show."""
    print("PART 2 - a spell nothing uses is cleaned up, then English is notched to EnglishTwo")
    for label, order, clean in (
            ("Unused bound first, cleaned up", (Unused, English, Speaker, Show), True),
            ("Unused bound last, cleaned up", (English, Speaker, Show, Unused), True),
            ("Unused bound first, left alone", (Unused, English, Speaker, Show), False),
    ):
        world = World(f"unused_{label.replace(' ', '_').replace(',', '')}", order)
        if clean:
            world.root.cleanup_spell(spell_id=world.ids["Unused"])
        world.notch_english()
        print(f"  [{label}]")
        for attempt in (1, 2, 3):
            print(f"    meld {attempt} of Show: {world.meld_show()}")
        world.root.validate_resolution()
        print(f"    after validate_resolution(): {world.meld_show()}")
        world.root.cleanup()


def part_three() -> None:
    """Clean up the only provider and meld its consumer's consumer twice."""
    print("PART 3 - English, the only provider, is cleaned up")
    world = World("only_provider", (English, Speaker, Show))
    world.root.cleanup_spell(spell_id=world.ids["English"])
    bound = world.ids["English"] in world.book._spells_by_id
    print(f"    after the cleanup: English still bound {bound}; {world.record()}")
    for attempt in (1, 2):
        print(f"    meld {attempt} of Show: {world.meld_show()}; {world.record()}")
    world.root.validate_resolution()
    print(f"    after validate_resolution(): {world.meld_show()}")
    world.root.cleanup()


def main() -> None:
    """Run the three parts."""
    print(f"melder {__version__}  Python {platform.python_version()}")
    part_one()
    part_two()
    part_three()


if __name__ == "__main__":
    main()
