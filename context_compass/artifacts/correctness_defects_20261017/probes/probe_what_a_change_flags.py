"""
Probe: what melder flags for a recheck, and which incidents it opens, when a provider changes.

Each world is one dynamic Book with caching off. A provider changes in one of four ways - a notch, a bind into a list, a
cleanup_spell of a provider in use, a cleanup_spell of one of two competing providers - and for its direct user and the
spell built on that user the probe prints the lineage's validity, then the Book's validation flag and the incidents an
agent would list. After a cleanup it melds both consumers and prints the same again.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`.
"""
import platform
from typing import Dict, Protocol, Tuple

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """What the direct users need."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """A Greeter."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class EnglishTwo:
    """A second version of English's index."""

    def greet(self) -> str:
        """Return the second English greeting."""
        return "hello again"


class Spanish:
    """Another Greeter."""

    def greet(self) -> str:
        """Return the Spanish greeting."""
        return "hola"


class Speaker:
    """Needs one Greeter."""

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


class Choir:
    """Takes every Greeter."""

    def __init__(self, greeters: list[Greeter]) -> None:
        """
        Keep the greeters it is built with.

        Args:
            greeters: Every Greeter the Book resolves.
        """
        self.greeters = greeters


class Stage:
    """Needs a Choir."""

    def __init__(self, choir: Choir) -> None:
        """
        Keep the choir it is built with.

        Args:
            choir: The Choir the Book resolves.
        """
        self.choir = choir


class World:
    """One dynamic Book with caching off, on fresh singletons, conjured."""

    def __init__(self, frame: str, order: Tuple[type, ...]) -> None:
        """
        Build and conjure the world.

        Args:
            frame: The frame's name.
            order: The classes bound before conjure, in order.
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
            self.ids[spell.__name__] = self.book.bind(spell=spell, existence=Existence.many, **self.address_of(spell))
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")

    @staticmethod
    def address_of(spell: type) -> Dict[str, object]:
        """
        Return the bind arguments that place a class.

        Args:
            spell: The class.

        Returns:
            Dict[str, object]: A provider's frame and name under Greeter; empty for a consumer.
        """
        if spell in (English, Spanish):
            return {"spellframe": Greeter, "binding_name": spell.__name__.lower()}
        return {}

    def late_bind(self, spell: type) -> str:
        """
        Bind a class after conjure.

        Args:
            spell: The class.

        Returns:
            str: "bound", or the error's type; a refused late bind stays bound and broken.
        """
        try:
            self.ids[spell.__name__] = self.root.bind(spell=spell, existence=Existence.many, **self.address_of(spell))
            return "bound"
        except Exception as error:
            [held] = [one for one in self.book._spells_by_id.values() if one.spell_name == spell.__name__]
            self.ids[spell.__name__] = held.spell_id
            return type(error).__name__

    def meld(self, name: str) -> str:
        """
        Meld one consumer.

        Args:
            name: The consumer's class name.

        Returns:
            str: "builds", or the error's type.
        """
        try:
            self.root.meld(spell_id=self.ids[name])
            return "builds"
        except Exception as error:
            return type(error).__name__

    def show(self, label: str, consumers: Tuple[str, str]) -> None:
        """
        Print what melder records now.

        Args:
            label: What just happened.
            consumers: The provider's direct user, then the spell built on it.
        """
        validity = ", ".join(
            f"{name} {self.book._spells_by_id[self.ids[name]].system_state.validity.name}" for name in consumers
        )
        lineages = {spell.spell_index.id: spell.spell_name for spell in self.book._spells_by_id.values()}
        incidents = [
            f"{lineages.get(one.spell_index_id, 'a removed spell')}: {one.kind} {one.status}"
            for one in self.root._list_incidents(None)
        ]
        flag = self.book._spellbook_validation_required
        print(f"    {label:<34} {validity:<30} Book flag {flag!s:<5} incidents {incidents}")


def main() -> None:
    """Run the four changes."""
    print(f"melder {__version__}  Python {platform.python_version()}")

    print("NOTCH - the provider's index moves to another version")
    world = World("flags_notch", (English, Speaker, Show))
    world.meld("Show")
    index = world.book._spells_by_id[world.ids["English"]].spell_index
    staged = world.root.bind_inactive(
        spell=EnglishTwo, spell_index=index, spellframe=Greeter, binding_name="english", existence=Existence.many,
    )
    world.root.notch_spell(spell_index=index, spell_id=staged)
    world.show("after the notch", ("Speaker", "Show"))
    world.root.cleanup()

    print("BIND - a provider joins a list")
    world = World("flags_bind", (English, Choir, Stage))
    world.meld("Choir")
    world.meld("Stage")
    world.late_bind(Spanish)
    world.show("after the bind", ("Choir", "Stage"))
    world.root.cleanup()

    print("CLEANUP - of the only provider, in use")
    world = World("flags_cleanup_in_use", (English, Speaker, Show))
    world.meld("Speaker")
    world.meld("Show")
    world.root.cleanup_spell(spell_id=world.ids["English"])
    world.show("after the cleanup", ("Speaker", "Show"))
    for name in ("Speaker", "Show"):
        answer = world.meld(name)
        world.show(f"meld({name}): {answer}", ("Speaker", "Show"))
    world.root.cleanup()

    print("CLEANUP - of one of two competing providers")
    world = World("flags_cleanup_competing", (English, Spanish))
    print(f"    late bind of Speaker: {world.late_bind(Speaker)}")
    world.late_bind(Show)
    world.show("before the cleanup", ("Speaker", "Show"))
    world.root.cleanup_spell(spell_id=world.ids["Spanish"])
    world.show("after the cleanup", ("Speaker", "Show"))
    world.root.cleanup()


if __name__ == "__main__":
    main()
