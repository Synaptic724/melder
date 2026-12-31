"""
Probe: what `Conduit.validate_resolution()` does while another thread checks or melds in the same Book.

Show needs Speaker, Speaker needs a Greeter, and English provides it. The Book is dynamic, caching is off, and the
phase barrier is set to 1 second (60 by default) so that a stuck phase shows quickly.

Part 1: one thread calls it over and over. The control.
Part 2: two threads call it at the same time.
Part 3: one thread calls it while another melds Show.
Each part runs for a few seconds and prints how many calls passed, how long the slowest took, the most frequent errors
by type and first words, and where a thread that never came back is waiting. A part whose threads all came back ends
with one check and one meld on a quiet Book.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`. About 15 seconds.
"""
import platform
import sys
import threading
import time
import traceback
from typing import Callable, Dict, List, Protocol, Tuple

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


class English:
    """The one Greeter."""

    def greet(self) -> str:
        """Return the English greeting."""
        return "hello"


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
    """One conjured dynamic Book on fresh singletons, with a 1 second phase barrier."""

    def __init__(self, frame: str) -> None:
        """
        Build the world.

        Args:
            frame: The frame's name.
        """
        AetherUtilitySystem._reset_singleton_for_tests()
        Nexus._reset_singleton_for_tests()
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        self.book = Spellbook(aetheric_frame=frame)
        self.book.get_configuration().set_property("phase_scheduler_barrier_timeout_milliseconds", 1000)
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        self.book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many)
        self.book.bind(spell=Speaker, existence=Existence.many)
        self.show_id = self.book.bind(spell=Show, existence=Existence.many)
        self.root = self.book.conjure(dynamic=True, name=f"{frame}-root")

    def check(self) -> None:
        """Run the whole-Book check."""
        self.root.validate_resolution()

    def meld(self) -> None:
        """Meld Show."""
        self.root.meld(spell_id=self.show_id)


class Worker(threading.Thread):
    """Repeats one call until a deadline and records how it went."""

    def __init__(self, name: str, call: Callable[[], None], deadline: float) -> None:
        """
        Prepare the worker.

        Args:
            name: What it repeats, for the report.
            call: The call to repeat.
            deadline: `time.perf_counter()` value after which it stops.
        """
        super().__init__(daemon=True)
        self.label = name
        self.call = call
        self.deadline = deadline
        self.passed = 0
        self.slowest = 0.0
        self.errors: Dict[str, int] = {}

    def run(self) -> None:
        """Repeat the call, timing each and counting the errors by type and first words."""
        while time.perf_counter() < self.deadline:
            start = time.perf_counter()
            try:
                self.call()
                self.passed += 1
            except Exception as error:
                text = f"{type(error).__name__}: {str(error).strip().splitlines()[0]}"
                text = text.replace(" Resolution pipeline aborted.", "")[:118]
                self.errors[text] = self.errors.get(text, 0) + 1
            self.slowest = max(self.slowest, time.perf_counter() - start)

    def waiting_in(self) -> str:
        """
        Say where a thread that never came back is waiting.

        Returns:
            str: The innermost melder calls of its stack, outermost first.
        """
        stack = traceback.extract_stack(sys._current_frames()[self.ident])
        calls = [f"{frame.name}" for frame in stack if "melder" in frame.filename and "probes" not in frame.filename]
        return " -> ".join(calls[-4:])


def part(title: str, frame: str, plan: List[str], seconds: float) -> None:
    """
    Run one part and print its outcome.

    Args:
        title: The part's heading.
        frame: The frame's name.
        plan: What each thread repeats: "check" or "meld".
        seconds: How long the threads repeat it.
    """
    print(title)
    world = World(frame)
    calls: Dict[str, Callable[[], None]] = {"check": world.check, "meld": world.meld}
    deadline = time.perf_counter() + seconds
    workers = [Worker(name, calls[name], deadline) for name in plan]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=max(0.0, deadline - time.perf_counter()) + 5.0)
    for worker in workers:
        failed = sum(worker.errors.values())
        print(f"  {worker.label:<5} passed {worker.passed}, failed {failed}, slowest {worker.slowest:.2f} s")
        rows: List[Tuple[str, int]] = sorted(worker.errors.items(), key=lambda row: -row[1])
        for text, count in rows[:4]:
            print(f"        {count:>4} x {text}")
        if worker.is_alive():
            print(f"        STUCK: 5 s after the part ended it still waits in {worker.waiting_in()}")
    if any(worker.is_alive() for worker in workers):
        return
    world.check()
    world.meld()
    print("  afterwards, on a quiet Book: the check passes and Show melds")
    world.root.cleanup()


def main() -> None:
    """Run the three parts."""
    print(f"melder {__version__}  Python {platform.python_version()}")
    part("PART 1 - one thread checks", "one_checker", ["check"], 2)
    part("PART 2 - two threads check at the same time", "two_checkers", ["check", "check"], 2)
    part("PART 3 - one thread checks while another melds Show", "checker_and_melder", ["check", "meld"], 5)


if __name__ == "__main__":
    main()
