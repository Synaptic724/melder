"""
Probe C14 of the correctness-defects epic (GitHub #209), re-checked on 0.2.8335: does a borrower's consumer refused with
"nothing registered provides it" wake when the lender's notch makes the borrower's parked copy active again?

C14 was recorded through a cleanup_spell landing inside a failing notch, a path C15 (0.2.8334) removed. This probe takes
the version-grant path instead, with no collision: the borrower is granted one version of the lender's index
(`add_spell_to_contract`), the lender notches away from it - the borrower's copy parks and its consumer is refused for
lack of a provider - and then notches back, which reactivates the parked copy through `Conduit._activate_borrowed_spell`
and `Spellbook._reactivate_contracted_spell`. By reading, that path marks only the copy's SpellContract consumers
(rule 2), while `Spellbook._add_contracted_spell` also announces the copy's frame key to consumers waiting under it.

Not a test: it prints what it observes. src is read-only. Run from the repository root with the GIL off:
    .venv_new/Scripts/python.exe -X gil=0 \
        context_compass/artifacts/correctness_defects_20261017/probes/probe_c14_version_grant_reactivation.py \
        "$(pwd -W)"
"""
import sys

sys.path.insert(0, sys.argv[1] + "/src")

from typing import Callable, Dict, List, Protocol, Set, Tuple

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract every version implements."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The version granted to the borrower."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A sound version the borrower was not granted."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class Speaker:
    """The borrower's consumer of the granted version, bound before conjure."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower holds active.
        """
        self.greeter = greeter


class Listener:
    """A second borrower consumer, bound only after the notch back (a fresh consumer)."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower holds active.
        """
        self.greeter = greeter


class GrantProbe:
    """
    Builds the world, runs the two notches, prints each observation, tears the world down.

    Contract:
        - Prints one line per observation; never asserts, so every step runs.
        - Internal fields are read for the diagnosis only and labelled as such.
    """

    def __init__(self) -> None:
        """Build a dynamic frame with a lender index (English active, French parked) and a borrower granted English."""
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        frame = "probe_c14_grant"
        self.names: Dict[str, str] = {}
        self.book: Spellbook = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults()
        )
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.borrower_book: Spellbook = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults()
        )
        self.english_id: str = self.book.bind(
            spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )
        self.names[self.english_id] = "English"
        self.speaker_id: str = self.borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.lender: Conduit = self.book.conjure(dynamic=True, name="lender")
        self.index = self.book.find_spell_by_spell_id(self.english_id).spell_index
        self.french_id: str = self.lender.bind_inactive(
            spell=French, spell_index=self.index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )
        self.names[self.french_id] = "French"
        self.borrower: Conduit = self.borrower_book.conjure(dynamic=True, name="borrower")
        self.lender.link(self.borrower)
        english = self.book.find_spell_by_spell_id(self.english_id)
        with self.borrower.transaction("link", conduits=[self.borrower, self.lender]):
            self.borrower.add_spell_to_contract(spell=english, conduit=self.lender, permissions="create")

    @staticmethod
    def describe_error(error: BaseException) -> str:
        """
        One line per error: its type and the first line of its message.

        Args:
            error: The raised exception.

        Returns:
            str: "Type: first line".
        """
        lines = [line.strip() for line in str(error).splitlines() if line.strip()]
        return f"{type(error).__name__}: {lines[0][:300] if lines else ''}"

    def attempt(self, label: str, action: Callable[[], object]) -> None:
        """
        Run `action` and print what it returned or raised.

        Args:
            label: What the action is, for the output line.
            action: The call to make.
        """
        try:
            result = action()
        except Exception as error:  # probe: record whatever the call raises
            print(f"  {label}: RAISES {self.describe_error(error)}")
            return
        print(f"  {label}: OK -> {result}")

    def borrower_copies(self) -> Tuple[List[str], List[str]]:
        """
        The borrower's active and parked copies of the lender's versions (internal reads).

        Returns:
            Tuple[List[str], List[str]]: Class names of the active copies, then of the parked ones.
        """
        active: Set[str] = set(self.borrower_book._contracted_spells_by_id.get(self.lender._id, {}))
        parked: Set[str] = set(self.borrower_book._inactive_contracted_spells.get(self.lender._id, {}))
        return sorted(self.names.get(i, i) for i in active), sorted(self.names.get(i, i) for i in parked)

    def observe(self, step: str) -> None:
        """
        Print the index's active version and the borrower's copies, then meld the borrower's consumer twice.

        Args:
            step: The step the observation follows.
        """
        active, parked = self.borrower_copies()
        print(f"[{step}] index selects: {self.names.get(self.index.selected_spell_id)}; "
              f"borrower copies active: {active} parked: {parked} (internal)")
        borrower = self.borrower
        speaker_id = self.speaker_id
        self.attempt("borrower consumer meld (Speaker)",
                     lambda: type(borrower.meld(spell_id=speaker_id).greeter).__name__)
        self.attempt("borrower consumer meld again",
                     lambda: type(borrower.meld(spell_id=speaker_id).greeter).__name__)

    def run(self) -> None:
        """Run the grant case end to end."""
        print(f"melder {__version__}  Python {sys.version.split()[0]}  GIL enabled: {sys._is_gil_enabled()}")
        self.observe("granted English")
        print("[notch] lender -> French (the borrower holds no French; its English copy parks)")
        self.attempt("notch_spell -> French",
                     lambda: type(self.lender.notch_spell(spell_index=self.index, spell_id=self.french_id)).__name__)
        self.observe("after notch to French")
        print("[notch] lender -> English again (the borrower's parked English copy is reactivated)")
        self.attempt("notch_spell -> English",
                     lambda: type(self.lender.notch_spell(spell_index=self.index, spell_id=self.english_id)).__name__)
        self.observe("after notch back to English")
        borrower = self.borrower
        listener_id = borrower.bind(spell=Listener, existence=Existence.many, permissions="create")
        self.attempt("borrower fresh consumer meld (Listener)",
                     lambda: type(borrower.meld(spell_id=listener_id).greeter).__name__)
        print("[teardown]")
        self.attempt("borrower root teardown", lambda: type(self.borrower.cleanup()).__name__)
        self.attempt("lender root teardown", lambda: type(self.lender.cleanup()).__name__)


if __name__ == "__main__":
    GrantProbe().run()
