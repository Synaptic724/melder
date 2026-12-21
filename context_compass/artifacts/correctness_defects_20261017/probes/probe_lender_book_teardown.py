"""
Probe: what a borrower is told when the whole Spellbook it borrows from is torn down.

A lender Book binds two Greeters, English and Spanish, and lends both to a borrower Book, which has a Greeter of its
own, German. The borrower's Speaker needs one Greeter by name (a SpellMap to English), its Show needs Speaker, its
Choir takes every Greeter and its Stage needs Choir. Its Soloist needs any one Greeter, so it is refused while three
compete. The first four are melded once; then the lender's Greeters go away in one of two ways:
    one by one  - the lender's root cleans each up with `cleanup_spell`;
    whole Book  - the lender's root conduit is cleaned up, which tears its Book down.
For each the probe prints, on the borrower's side, how many borrowed copies are left, each consumer's validity, the
Book's validation flag, the incidents an agent would list, the frame's change records the departure added, and what
two melds of each consumer answer.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`.
"""
import platform
from typing import Protocol

from melder import SpellMap
from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """What the borrower's consumers need."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """A lent Greeter."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class Spanish:
    """A second lent Greeter."""

    def greet(self) -> str:
        """Return the Spanish greeting."""
        return "hola"


class German:
    """The borrower's own Greeter."""

    def greet(self) -> str:
        """Return the German greeting."""
        return "hallo"


class Soloist:
    """Needs any one Greeter, so competing ones break it."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The only Greeter the Book resolves.
        """
        self.greeter = greeter


class Speaker:
    """Needs English, by its address."""

    def __init__(self, greeter: Greeter = SpellMap(spellframe=Greeter, binding_name="english")) -> None:
        """
        Keep the greeter it is built with.

        Args:
            greeter: The borrowed English.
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


class LendingWorld:
    """A lender Book of two Greeters and a borrower Book of five consumers, linked, both Greeters lent."""

    CONSUMERS = ("Speaker", "Show", "Choir", "Stage", "Soloist")

    def __init__(self, frame: str) -> None:
        """
        Build the world on fresh singletons and meld each consumer once.

        Args:
            frame: The frame both Books share.
        """
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        lender_book = Spellbook(aetheric_frame=frame)
        lender_book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.lent = [
            lender_book.bind(
                spell=spell, spellframe=Greeter, binding_name=spell.__name__.lower(), existence=Existence.many,
                permissions="create",
            )
            for spell in (English, Spanish)
        ]
        self.book = Spellbook(aetheric_frame=frame)
        self.book.bind(spell=German, spellframe=Greeter, binding_name="german", existence=Existence.many)
        self.ids = {
            spell.__name__: self.book.bind(spell=spell, existence=Existence.many, permissions="create")
            for spell in (Speaker, Show, Choir, Stage)
        }
        self.lender = lender_book.conjure(dynamic=True, name="lender")
        self.borrower = self.book.conjure(dynamic=True, name="borrower")
        self.lender.link(self.borrower)
        with self.borrower.transaction("link", conduits=[self.borrower, self.lender]):
            for spell_id in self.lent:
                self.borrower.add_spell_to_contract(spell_id=spell_id, conduit=self.lender, permissions="create")
        self.borrower.validate_resolution()
        self.refusal = ""
        try:
            self.borrower.bind(spell=Soloist, existence=Existence.many, permissions="create")
        except SpellbookValidationError as error:
            # Refused, as meant: three Greeters compete. It stays bound and broken, and its id is read below.
            self.refusal = str(error)
        [soloist] = [held for held in self.book._spells_by_id.values() if held.spell_name == "Soloist"]
        self.ids["Soloist"] = soloist.spell_id

    def meld(self, name: str) -> str:
        """
        Meld one consumer in the borrower.

        Args:
            name: The consumer's class name.

        Returns:
            str: What it was built with, or the error's type and the start of its first line.
        """
        try:
            built = self.borrower.meld(spell_id=self.ids[name])
        except Exception as error:
            return f"{type(error).__name__}: {str(error).strip().splitlines()[0][:48]}"
        if name in ("Choir", "Stage"):
            choir = built if name == "Choir" else built.choir
            return str(sorted(type(greeter).__name__ for greeter in choir.greeters))
        return type((built.speaker if name == "Show" else built).greeter).__name__

    def show(self, label: str) -> None:
        """
        Print what the borrower's side records now.

        Args:
            label: What just happened.
        """
        copies = sum(len(copies) for copies in self.book._contracted_spells.values())
        validity = ", ".join(
            f"{name} {self.book._spells_by_id[self.ids[name]].system_state.validity.name}" for name in self.CONSUMERS
        )
        incidents = [f"{one.kind} {one.status}" for one in self.borrower._list_incidents(None)]
        print(f"  {label}: {copies} borrowed copies; {validity}")
        print(f"    Book flag {self.book._spellbook_validation_required}, incidents {incidents}")


def main() -> None:
    """Take the lent Greeters away one by one, then with their whole Book."""
    print(f"melder {__version__}  Python {platform.python_version()}")
    for how in ("one by one", "whole Book"):
        print(how.upper())
        world = LendingWorld(f"lender_{how.replace(' ', '_').lower()}")
        for name in world.CONSUMERS:
            world.meld(name)
        world.show("before")
        changes = world.book._aetheric_frame.dev_ops_manager.change_control_manager
        already = len(changes.list_change_records())
        if how == "one by one":
            for spell_id in world.lent:
                world.lender.cleanup_spell(spell_id=spell_id)
        else:
            world.lender.cleanup()
        world.show("after")
        added = [record.change_type for record in changes.list_change_records()[already:]]
        print(f"    change records added: {added}")
        for name in world.CONSUMERS:
            print(f"    meld({name}): {world.meld(name)} | again: {world.meld(name)}")
        world.show("in the end")
        world.borrower.cleanup()


if __name__ == "__main__":
    main()
