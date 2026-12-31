"""
Component: while a notch checks the version it made active, a meld on another thread waits for the notch, then builds
a sound version or raises a broken one's report (C15 of GitHub #209; the owner's direction of 2026-12-13; 0.2.8334).

A notch's structural check of a version never compiled runs inside its window, right after the switch: the window
freezes the creation gates of the conduits it seals, so a meld issued on another thread while the check runs waits for
the notch to end - it never compiles the version at the same time as the check, and never builds from it before the
check has run. That holds since 0.2.8262 and C15 keeps it; only a failed check's outcome changes: the notch stands, the
call raises once the notch has committed, and the waiting meld meets the broken version's report. On 0.2.8333 the
broken case fails: the notch was refused, so the waiting meld found the version parked.

The world: one dynamic frame with caching off; English (a Greeter) bound before conjure and active; French (sound) and
SelfMade (broken once active: its Greeter parameter resolves to itself) staged after conjure, never compiled.
"""
import threading
from typing import Callable, Dict, Iterator, List, Protocol

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Greeter(Protocol):
    """The contract every version implements."""

    def greet(self) -> str:
        """Return the greeting."""
        ...


class English:
    """The version bound active."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


class French:
    """A sound version staged after conjure."""

    def greet(self) -> str:
        """Return the French greeting."""
        return "bonjour"


class SelfMade:
    """A version broken once active: its Greeter parameter resolves to itself (SELF_DEPENDENCY)."""

    def __init__(self, other: Greeter) -> None:
        """
        Keep the other greeter.

        Args:
            other: The Greeter the index makes active - SelfMade itself once it is active.
        """
        self.other = other

    def greet(self) -> str:
        """Never reached: no meld builds SelfMade."""
        return "self"


class World:
    """A dynamic lender root with English active and French and SelfMade staged after conjure."""

    def __init__(self, frame: str) -> None:
        """
        Build the world in `frame`.

        Args:
            frame: The frame's name; the Book sets it dynamic with caching off.
        """
        self.book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.english_id = self.book.bind(
            spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many, permissions="create",
        )
        self.lender = self.book.conjure(dynamic=True, name="lender")
        self.index = self.book.find_spell_by_spell_id(self.english_id).spell_index
        self.french_id = self.stage(French)
        self.selfmade_id = self.stage(SelfMade)

    def stage(self, spell: type) -> str:
        """
        Stage `spell` on English's index, at English's binding.

        Args:
            spell: The class to stage.

        Returns:
            str: The staged version's spell_id.
        """
        return self.lender.bind_inactive(
            spell=spell, spell_index=self.index, spellframe=Greeter, binding_name="greeter",
            existence=Existence.many, permissions="create",
        )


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


def _hold_the_check(monkeypatch: pytest.MonkeyPatch, spell_id: str, checking: threading.Event,
                    release: threading.Event) -> None:
    """
    Hold the notch's structural check of `spell_id` open until `release` is set, then run the real phases.

    Args:
        monkeypatch: The test's patcher; the stand-in is undone after the test.
        spell_id: The version whose check is held.
        checking: Set once the check of that version has started.
        release: Waited on before the real phases run.
    """
    original = Spellbook._run_post_conjure_structural_phases

    def _held(self: Spellbook, spells: List[Spell]) -> None:
        """Signal the check of the version, wait for the test, then run the real phases."""
        if any(spell.spell_id == spell_id for spell in spells):
            checking.set()
            assert release.wait(10), "the test never released the check"
        original(self, spells)

    monkeypatch.setattr(Spellbook, "_run_post_conjure_structural_phases", _held)


def _record(outcomes: Dict[str, object], key: str, call: Callable[[], object]) -> None:
    """
    Run `call` and keep what it returned, or the error it raised, under `key`.

    Args:
        outcomes: Where the outcome is kept.
        key: The outcome's name.
        call: The call to run.
    """
    try:
        outcomes[key] = call()
    except Exception as error:  # the tests assert which outcome it was
        outcomes[key] = error


def _notch_while_a_meld_waits(world: World, spell_id: str, monkeypatch: pytest.MonkeyPatch) -> Dict[str, object]:
    """
    Notch to `spell_id` on one thread, meld it on another while the notch's check is held open, and check the meld
    was still waiting half a second later; then let the check run and collect both outcomes.

    Args:
        world: The handles.
        spell_id: The version to notch to and meld.
        monkeypatch: The test's patcher.

    Returns:
        Dict[str, object]: "notch" - what `notch_spell` returned or raised; "meld" - what the meld returned (the
        greeting) or raised; "waited" - whether the meld was still waiting while the check was held.
    """
    checking = threading.Event()
    release = threading.Event()
    _hold_the_check(monkeypatch, spell_id, checking, release)
    outcomes: Dict[str, object] = {}
    notcher = threading.Thread(
        target=_record,
        args=(outcomes, "notch", lambda: world.lender.notch_spell(spell_index=world.index, spell_id=spell_id)),
        daemon=True,
    )
    melder = threading.Thread(
        target=_record,
        args=(outcomes, "meld", lambda: world.lender.meld(spell_id=spell_id).greet()),
        daemon=True,
    )
    notcher.start()
    try:
        assert checking.wait(10), "the notch never reached its check"
        melder.start()
        melder.join(0.5)
        outcomes["waited"] = melder.is_alive()
    finally:
        release.set()
        notcher.join(10)
        if melder.ident is not None:
            melder.join(10)
    return outcomes


def test_a_meld_issued_during_the_check_waits_for_the_notch_then_builds_the_sound_version(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Guard (unchanged since 0.2.8262): a meld of French issued on another thread while the notch checks French waits
    for the notch, then builds French.

    Contract:
        - The meld is still waiting half a second after it was issued, while the check is held.
        - The notch returns French; the waiting meld then builds it ("bonjour").
    """
    world = World("notch_check_holds_sound")
    try:
        outcomes = _notch_while_a_meld_waits(world, world.french_id, monkeypatch)

        assert outcomes["waited"] is True
        notched = outcomes["notch"]
        assert isinstance(notched, Spell) and notched.spell_id == world.french_id
        assert outcomes["meld"] == "bonjour"
    finally:
        world.lender.cleanup()


def test_a_meld_issued_during_the_check_of_a_broken_version_waits_then_raises_its_report(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression (C15): a meld of SelfMade issued on another thread while the notch checks SelfMade waits for the notch,
    which stands; the meld then raises SelfMade's report. On 0.2.8333 the notch was refused, so the meld found SelfMade
    parked.

    Contract:
        - The meld is still waiting half a second after it was issued, while the check is held.
        - The notch raises SpellbookValidationError saying SelfMade stays active and broken; the index selects it.
        - The waiting meld raises SpellbookValidationError naming SelfMade.
    """
    world = World("notch_check_holds_broken")
    try:
        outcomes = _notch_while_a_meld_waits(world, world.selfmade_id, monkeypatch)

        assert outcomes["waited"] is True
        notched = outcomes["notch"]
        assert isinstance(notched, SpellbookValidationError), notched
        assert "stays active and broken" in str(notched).splitlines()[0]
        assert world.index.selected_spell_id == world.selfmade_id
        melded = outcomes["meld"]
        assert isinstance(melded, SpellbookValidationError), melded
        assert "Broken spells: SelfMade" in str(melded)
    finally:
        world.lender.cleanup()
