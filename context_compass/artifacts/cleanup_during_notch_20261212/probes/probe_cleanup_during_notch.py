"""
Probe (GitHub #273, 2026-12-12): what a `cleanup_spell` of a notch's OUTGOING version leaves behind when it lands
while the incoming version's structural check runs - on the owning Book and on an index-linked borrower.

Not a test: it prints what it observes. src is read-only. The collision is forced deterministically by wrapping
`Spellbook._check_notched_version` for one call: inside it, a second thread ("agent B") runs
`Conduit.cleanup_spell` on the outgoing version to completion, then the real check runs.

Cases, one per process, run with the GIL off (`run_probe_cleanup_during_notch.py`):
- broken: the incoming version (SelfMade) fails its check (SELF_DEPENDENCY); no borrower.
- broken_borrower: the same, with a borrower Book that links and contracts the whole index.
- sound: the incoming version (French) passes its check; no borrower.
- sound_borrower: the same, with the borrower.

The world follows tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py: a dynamic
frame with caching off, English active on the lender's index (Greeter, 'greeter'), every version staged under
English's binding, and, when asked for, a borrower that links the lender and contracts the whole index, with a
consumer (`Speaker`) of it. Internal fields are read for the diagnosis only, and labelled as such in the output.
"""
import sys
import threading
from typing import Callable, Dict, List, Optional, Protocol, Set, Tuple

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract every version implements."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The version bound active; agent B cleans it up in the middle of the notch."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A sound version: its check passes."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class SelfMade:
    """A broken version: once active, its `Greeter` parameter resolves to itself (SELF_DEPENDENCY at Phase 4)."""

    def __init__(self, other: Greeter) -> None:
        """
        Keep the other instance.

        Args:
            other: Another Greeter; once SelfMade is active the only Greeter the lender resolves is SelfMade itself.
        """
        self.other = other

    def greet(self) -> str:
        """Return a greeting."""
        return "hi"


class Speaker:
    """The borrower Book's consumer of the lender's index."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower's contracted copy of the index makes active.
        """
        self.greeter = greeter


class Listener:
    """A second borrower consumer of the index, bound only after the lender has recovered (a fresh consumer)."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter the borrower resolves.

        Args:
            greeter: The version the borrower's contracted copy of the index makes active.
        """
        self.greeter = greeter


class CollisionProbe:
    """
    One case of the probe: builds the world, forces the collision, prints what follows, tears the world down.

    Contract:
        - Prints one line per observation, prefixed by the step it belongs to.
        - Never asserts: an unexpected result is printed, not raised, so every step of a case runs.
        - Restores `Spellbook._check_notched_version` before anything else runs after the notch.
    """

    def __init__(self, case: str) -> None:
        """
        Build the world for `case`.

        Args:
            case: One of broken, broken_borrower, sound, sound_borrower.

        Raises:
            ValueError: For an unknown case.
        """
        if case not in ("broken", "broken_borrower", "sound", "sound_borrower"):
            raise ValueError(f"unknown case {case!r}")
        self.case: str = case
        self.with_borrower: bool = case.endswith("_borrower")
        self.incoming_class: type = SelfMade if case.startswith("broken") else French
        self.names: Dict[str, str] = {}
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        frame = f"probe_{case}"
        self.book: Spellbook = Spellbook(
            aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults()
        )
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.borrower_book: Optional[Spellbook] = None
        if self.with_borrower:
            self.borrower_book = Spellbook(
                aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults()
            )
        self.english_id: str = self.book.bind(
            spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )
        self.names[self.english_id] = "English"
        self.speaker_id: Optional[str] = None
        if self.borrower_book is not None:
            self.speaker_id = self.borrower_book.bind(spell=Speaker, existence=Existence.many, permissions="create")
        self.lender: Conduit = self.book.conjure(dynamic=True, name="lender")
        self.index = self.book.find_spell_by_spell_id(self.english_id).spell_index
        self.borrower: Optional[Conduit] = None
        if self.borrower_book is not None:
            self.borrower = self.borrower_book.conjure(dynamic=True, name="borrower")
            self.lender.link(self.borrower)
            with self.borrower.transaction("link", conduits=[self.borrower, self.lender]):
                self.borrower.add_index_to_contract(index=self.index, conduit=self.lender, permissions="create")
        self.incoming_id: str = self.stage(self.incoming_class)

    def stage(self, spell: type) -> str:
        """
        Stage `spell` on the lender's index under English's binding.

        Args:
            spell: The class to stage.

        Returns:
            str: The staged version's spell_id.
        """
        spell_id = self.lender.bind_inactive(
            spell=spell, spell_index=self.index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )
        self.names[spell_id] = spell.__name__
        return spell_id

    def name(self, spell_id: Optional[str]) -> str:
        """
        The class name staged under `spell_id`, for readable output.

        Args:
            spell_id: A version's spell_id, or None.

        Returns:
            str: Its class name, the id itself when unknown, or "None".
        """
        if spell_id is None:
            return "None"
        return self.names.get(spell_id, spell_id)

    @staticmethod
    def describe_error(error: BaseException) -> str:
        """
        One line per error: its type and the first two lines of its message.

        Args:
            error: The raised exception.

        Returns:
            str: "Type: line1 | line2".
        """
        lines = [line.strip() for line in str(error).splitlines() if line.strip()]
        text = " | ".join(line[:420] for line in lines[:2])
        cause = f" (cause: {type(error.__cause__).__name__})" if error.__cause__ is not None else ""
        return f"{type(error).__name__}: {text}{cause}"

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
        print(f"  {label}: OK -> {type(result).__name__}")

    def observe(self, step: str) -> None:
        """
        Print the lender's index, its lineage state and, with a borrower, the borrower's copies (internal reads).

        Args:
            step: The step the observation follows.
        """
        print(f"[{step}] (internal reads)")
        print(f"  index selects: {self.name(self.index.selected_spell_id)}")
        print(f"  index members: {sorted(self.name(i) for i in self.index.spells_in_index())}")
        active = sorted(self.name(i) for i in self.book._spells_by_id if i in self.names)
        parked = sorted(self.name(i) for i in self.book._inactive_spells if i in self.names)
        print(f"  lender Book active: {active}  parked: {parked}")
        state = self.book._spell_system_states.get_by_index_id(self.index.id)
        if state is None:
            print("  lineage state: none")
        else:
            flags = sorted(flag.name for flag in state.flags)
            print(
                f"  lineage validity: {state.validity.name}  change_reason: {state.change_reason}"
                f"  current: {self.name(state.current_spell_id)}  flags: {flags}"
            )
        print(f"  Book validation flag: {self.book._spellbook_validation_required}")
        if self.borrower_book is not None:
            borrowed_active, borrowed_parked = self.borrower_copies()
            print(f"  borrower copies active: {borrowed_active}  parked: {borrowed_parked}")

    def borrower_copies(self) -> Tuple[List[str], List[str]]:
        """
        The borrower's active and parked copies of the lender's versions (internal reads).

        Returns:
            Tuple[List[str], List[str]]: Class names of the active copies, then of the parked ones.
        """
        assert self.borrower_book is not None
        active: Set[str] = set(self.borrower_book._contracted_spells_by_id.get(self.lender._id, {}))
        parked: Set[str] = set(self.borrower_book._inactive_contracted_spells.get(self.lender._id, {}))
        return sorted(self.name(i) for i in active), sorted(self.name(i) for i in parked)

    def melds(self, step: str) -> None:
        """
        Meld the index on the lender (by address, by spell_index_id, by the incoming version's spell_id) and, with a
        borrower, the borrower's consumer.

        Args:
            step: The step the melds follow.
        """
        print(f"[{step}] melds")
        self.attempt("lender meld by address", lambda: self.lender.meld(spellframe=Greeter, binding_name="greeter"))
        self.attempt("lender meld by address again", lambda: self.lender.meld(spellframe=Greeter, binding_name="greeter"))
        self.attempt("lender meld by spell_index_id", lambda: self.lender.meld(spell_index_id=self.index.id))
        self.attempt(
            f"lender meld by spell_id ({self.name(self.incoming_id)})",
            lambda: self.lender.meld(spell_id=self.incoming_id),
        )
        if self.borrower is not None:
            borrower = self.borrower
            speaker_id = self.speaker_id
            self.attempt(
                "borrower consumer meld (Speaker)",
                lambda: type(borrower.meld(spell_id=speaker_id).greeter),
            )
            self.attempt(
                "borrower consumer meld again",
                lambda: type(borrower.meld(spell_id=speaker_id).greeter),
            )

    def notch_with_collision(self) -> None:
        """
        Notch the lender's index to the incoming version while agent B cleans up English inside the check.
        """
        english: Spell = self.book.find_spell_by_spell_id(self.english_id)
        original: Callable[[Spellbook, Spell], None] = Spellbook._check_notched_version
        record: Dict[str, object] = {"fired": False, "cleanup": "not run", "alive": None}
        book = self.book
        lender = self.lender
        incoming_id = self.incoming_id

        def run_cleanup() -> None:
            """Agent B: clean up English, the notch's outgoing version, now parked."""
            try:
                lender.cleanup_spell(spell=english)
            except Exception as error:  # probe: record whatever the cleanup raises
                record["cleanup"] = f"RAISES {self.describe_error(error)}"
                return
            record["cleanup"] = "completed"

        def check_with_cleanup(spellbook: Spellbook, spell: Spell) -> None:
            """Run agent B's cleanup to completion inside the notch's check, once, then the real check."""
            if not record["fired"] and spellbook is book and spell.spell_id == incoming_id:
                record["fired"] = True
                worker = threading.Thread(target=run_cleanup, name="agent_b_cleanup", daemon=True)
                worker.start()
                worker.join(timeout=60.0)
                record["alive"] = worker.is_alive()
            original(spellbook, spell)

        Spellbook._check_notched_version = check_with_cleanup
        try:
            print(f"[notch] lender.notch_spell -> {self.name(incoming_id)} with agent B cleaning up English inside it")
            self.attempt("notch_spell", lambda: self.lender.notch_spell(spell_index=self.index, spell_id=incoming_id))
        finally:
            Spellbook._check_notched_version = original
        print(f"  collision forced: {record['fired']}  agent B cleanup: {record['cleanup']}"
              f"  B still running after 60 s: {record['alive']}")
        print(f"  English cleaned (internal): {english._cleaned}")

    def recover(self) -> None:
        """
        An agent's recovery after the broken case: stage French, notch to it, then notch back to SelfMade.
        """
        french_id = self.stage(French)
        print("[recovery] stage French, notch to it")
        self.attempt("notch_spell -> French", lambda: self.lender.notch_spell(spell_index=self.index, spell_id=french_id))
        self.observe("after notch to French")
        self.melds("after notch to French")
        if self.borrower is not None:
            self.borrower_after_recovery()
        selfmade = self.book.find_spell_by_spell_id(self.incoming_id)
        print(f"  SelfMade keeps a Phase-4 result while parked (internal): {selfmade.validation_result_phase4 is not None}")
        print("[recovery] notch back to SelfMade")
        self.attempt(
            "notch_spell -> SelfMade",
            lambda: self.lender.notch_spell(spell_index=self.index, spell_id=self.incoming_id),
        )
        self.observe("after notch back to SelfMade")
        self.melds("after notch back to SelfMade")

    def borrower_after_recovery(self) -> None:
        """
        With the lender recovered to French: does a consumer bound now resolve French (LIVE against FRESH), and does
        an agent's remedy - clean up the stuck Speaker and bind it again - bring it back?
        """
        assert self.borrower is not None and self.borrower_book is not None
        borrower = self.borrower
        print("[borrower after recovery] a fresh consumer (Listener) bound now")
        listener_id = borrower.bind(spell=Listener, existence=Existence.many, permissions="create")
        self.attempt("borrower fresh consumer meld (Listener)", lambda: type(borrower.meld(spell_id=listener_id).greeter))
        print("[borrower after recovery] agent remedy: clean up the stuck Speaker and bind it again")
        speaker = self.borrower_book.find_spell_by_spell_id(self.speaker_id)
        self.attempt("borrower cleanup_spell(Speaker)", lambda: borrower.cleanup_spell(spell=speaker))
        rebound: Dict[str, str] = {}

        def rebind() -> str:
            """Bind Speaker again and keep its spell_id."""
            rebound["id"] = borrower.bind(spell=Speaker, existence=Existence.many, permissions="create")
            return rebound["id"]

        self.attempt("borrower bind(Speaker) again", rebind)
        if "id" in rebound:
            print(f"  rebound Speaker keeps its spell_id: {rebound['id'] == self.speaker_id}")
            self.attempt(
                "borrower rebound consumer meld (Speaker)",
                lambda: type(borrower.meld(spell_id=rebound["id"]).greeter),
            )

    def teardown(self) -> None:
        """Tear the roots down, printing anything a teardown raises."""
        if self.borrower is not None:
            self.attempt("borrower root teardown", self.borrower.cleanup)
        self.attempt("lender root teardown", self.lender.cleanup)

    def run(self) -> None:
        """Run the case end to end."""
        print(f"=== case {self.case}: incoming {self.incoming_class.__name__}, borrower {self.with_borrower}")
        print(f"GIL enabled: {sys._is_gil_enabled()}  Python {sys.version.split()[0]}")
        self.melds("before the notch")
        self.observe("before the notch")
        self.notch_with_collision()
        self.observe("after the collision")
        self.melds("after the collision")
        self.observe("after the melds")
        if self.case.startswith("broken"):
            self.recover()
        print("[teardown]")
        self.teardown()


if __name__ == "__main__":
    CollisionProbe(sys.argv[1]).run()
