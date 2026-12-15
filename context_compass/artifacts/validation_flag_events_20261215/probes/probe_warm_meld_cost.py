"""
Probe (read-only; run with -X gil=0): the cost of a warm dynamic meld, by spell id and by class, with the Book's
validation flag down (the warm door) and up (the checked lane), for story #372's acceptance criterion: a warm meld
costs no more than before. Run the same file against 0.2.8334 (PYTHONPATH=<worktree at HEAD>/src) and 0.2.8335.

Each figure is the median over REPEATS runs of the mean ns per meld over ITERATIONS melds; no profiler.
"""
import statistics
import sys
import time
from typing import Callable, List, Protocol

import melder
from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook


class Greeter(Protocol):
    """The provider's contract."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The provider."""

    def greet(self) -> str:
        """Return hello."""
        return "hello"


class Mid:
    """The melded spell: one dependency."""

    def __init__(self, greeter: Greeter) -> None:
        """Keep the greeter."""
        self.greeter = greeter


class SelfDependent:
    """A late-bound spell that is broken: it keeps the Book's flag up."""

    def __init__(self, other: "SelfDependent") -> None:
        """Never built."""
        self.other = other


class Settings:
    """The probe's sizes, kept on a class."""

    ITERATIONS = 200_000
    REPEATS = 9


def measure(call: Callable[[], object]) -> float:
    """Return the median over REPEATS of the mean ns per call over ITERATIONS calls."""
    samples: List[float] = []
    for _ in range(Settings.REPEATS):
        start = time.perf_counter_ns()
        for _ in range(Settings.ITERATIONS):
            call()
        samples.append((time.perf_counter_ns() - start) / Settings.ITERATIONS)
    return statistics.median(samples)


def main() -> None:
    """Build the world, measure flag down, raise the flag with a broken late bind, measure flag up."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    frame = "probe-warm-meld"
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many)
    mid_id = book.bind(spell=Mid, existence=Existence.many)
    root = book.conjure(dynamic=True, name="probe-warm-meld-root")
    root.meld(spell_id=mid_id)
    root.meld(Mid)
    print(f"melder {melder.__version__} from {melder.__file__}; GIL enabled: {sys._is_gil_enabled()}")
    print(f"flag before: {book._spellbook_validation_required}")
    print(f"flag down  by id    : {measure(lambda: root.meld(spell_id=mid_id)):8.1f} ns")
    print(f"flag down  by class : {measure(lambda: root.meld(Mid)):8.1f} ns")
    try:
        book.bind(spell=SelfDependent, existence=Existence.many)
    except Exception as error:  # probe: the broken late bind raises its report; the flag stays up
        print(f"broken late bind raised {type(error).__name__}")
    print(f"flag after the broken late bind: {book._spellbook_validation_required}")
    print(f"flag up    by id    : {measure(lambda: root.meld(spell_id=mid_id)):8.1f} ns")
    print(f"flag up    by class : {measure(lambda: root.meld(Mid)):8.1f} ns")
    root.cleanup()


main()
