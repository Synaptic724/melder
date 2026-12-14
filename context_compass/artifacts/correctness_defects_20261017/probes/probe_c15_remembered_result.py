"""
Probe (C15 of #209): a version's remembered check result goes out of date in either direction between two notches,
and `Conduit.validate_resolution()` re-checks every active version afresh.

World: one dynamic frame, caching off. The lender Book binds English (Greeter, 'greeter') and two Clock providers,
UtcClock and LocalClock. TimedGreeter (needs one Clock) is staged after conjure: with two Clocks it is broken
(AMBIGUOUS_PROVIDER). Steps: notch to TimedGreeter (broken), notch back to English, dispose LocalClock (the cause is
gone), notch to TimedGreeter again, `validate_resolution()`, bind LocalClock again (the cause is back), and
`validate_resolution()` again. Prints what each step returned or raised and what TimedGreeter remembers between them.
Before the `validate` parameter (the working tree of 2026-12-14, never released) a notch trusted a remembered result,
so step 4 ran no check (#209, FACT and DECISION notes of 2026-12-14); on 0.2.8334 every notch checks fresh, so step 4
checks TimedGreeter again and it passes.
"""
from typing import Any, Callable, Protocol

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Greeter(Protocol):
    """The contract."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class Clock(Protocol):
    """What TimedGreeter needs."""

    def now(self) -> str:
        """Return the time."""
        ...


class English:
    """The sound version."""

    def greet(self) -> str:
        """Return hello."""
        return "hello"


class UtcClock:
    """One Clock."""

    def now(self) -> str:
        """Return UTC time."""
        return "12:00 UTC"


class LocalClock:
    """A second Clock: with both bound, TimedGreeter's clock is ambiguous."""

    def now(self) -> str:
        """Return local time."""
        return "06:00 local"


class TimedGreeter:
    """Needs one Clock."""

    def __init__(self, clock: Clock) -> None:
        """Keep the clock."""
        self.clock = clock

    def greet(self) -> str:
        """Greet with the time."""
        return "hello at " + self.clock.now()


def _reset() -> None:
    """Fresh singletons."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _step(label: str, call: Callable[[], Any]) -> None:
    """Run one step and print what it returned or raised."""
    try:
        result = call()
        print(f"{label}: returned {result!r}"[:200])
    except Exception as error:
        print(f"{label}: RAISED {type(error).__name__} | {str(error).splitlines()[0][:150]}")


def main() -> None:
    """Run the steps."""
    _reset()
    frame = "probe_c15_remembered_result"
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    english_id = book.bind(spell=English, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                           permissions="create")
    book.bind(spell=UtcClock, spellframe=Clock, binding_name="utc", existence=Existence.many, permissions="create")
    local_id = book.bind(spell=LocalClock, spellframe=Clock, binding_name="local", existence=Existence.many,
                         permissions="create")
    lender = book.conjure(dynamic=True, name="lender")
    index = book.find_spell_by_spell_id(english_id).spell_index
    timed_id = lender.bind_inactive(spell=TimedGreeter, spell_index=index, spellframe=Greeter,
                                    binding_name="greeter", existence=Existence.many, permissions="create")
    try:
        _step("1 notch to TimedGreeter (two Clocks)",
              lambda: lender.notch_spell(spell_index=index, spell_id=timed_id).spell_name)
        _step("2 notch back to English", lambda: lender.notch_spell(spell_index=index, spell_id=english_id).spell_name)
        _step("3 dispose LocalClock (the cause is gone)",
              lambda: lender.cleanup_spell(spell=book.find_spell_by_spell_id(local_id)))
        timed = book.find_spell_by_spell_id(timed_id)
        print(f"   TimedGreeter remembers: checked={timed.validation_result_phase4 is not None}, "
              f"broken={timed.is_broken}")
        _step("4 notch to TimedGreeter again (one Clock now)",
              lambda: lender.notch_spell(spell_index=index, spell_id=timed_id).spell_name)
        _step("5 validate_resolution() (one Clock, TimedGreeter remembers broken)",
              lambda: type(lender.validate_resolution()).__name__)
        print(f"   TimedGreeter after validate_resolution: broken={timed.is_broken}")
        _step("6 bind LocalClock again (two Clocks, TimedGreeter remembers sound)",
              lambda: book.bind(spell=LocalClock, spellframe=Clock, binding_name="local", existence=Existence.many,
                                permissions="create")[:12])
        print(f"   TimedGreeter remembers: broken={timed.is_broken}")
        _step("7 validate_resolution() (two Clocks again)", lambda: type(lender.validate_resolution()).__name__)
        print(f"   TimedGreeter after validate_resolution: broken={timed.is_broken}")
    finally:
        lender.cleanup()
        _reset()


main()
