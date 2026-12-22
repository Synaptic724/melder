"""
Probe: a check of the whole Spellbook that lands while a meld is building a spell freezes every later meld of it.

Show needs Speaker, Speaker needs a Greeter, and English provides it. Caching is off. The order is forced with one
pause and otherwise uses public calls only:

1. Thread A melds Show for the first time, so it builds Show's CreationContext. It is paused right after the build,
   before melder publishes the result.
2. Another thread runs `Conduit.validate_resolution()` to its end.
3. A goes on.
4. Thread B melds Show.
5. `validate_resolution()` runs once more.
6. Show is melded again.

It runs once in a dynamic frame and once in an automatic one, and prints what each step gave. Every wait has a limit.

Run from the repository root with the project interpreter: `python -X gil=0 <this file>`. About 10 seconds.
"""
import os
import platform
import sys
import threading
from typing import Any, Callable, List, Optional, Protocol

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.creation_context import creation_context_factory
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


class Call(threading.Thread):
    """Runs one call on its own thread and says how it ended."""

    def __init__(self, call: Callable[[], Any]) -> None:
        """
        Start the call.

        Args:
            call: What to run.
        """
        super().__init__(daemon=True)
        self._call = call
        self._answer: Optional[str] = None
        self.start()

    def run(self) -> None:
        """Run the call and keep its result's type, or the error."""
        try:
            self._answer = f"returned {type(self._call()).__name__}"
        except Exception as error:
            self._answer = f"raised {type(error).__name__}: {str(error)[:100]}"

    def answer(self, seconds: float) -> str:
        """
        Wait for the call.

        Args:
            seconds: How long to wait.

        Returns:
            str: How the call ended, or that it is still waiting.
        """
        self.join(seconds)
        return self._answer if self._answer is not None else f"STILL WAITING after {seconds:.0f} s"


class PausedBuilder:
    """Pauses the first context build of one spell between the build and its publication."""

    def __init__(self, spell_id: str) -> None:
        """
        Put the pause in place of the factory's builder.

        Args:
            spell_id: The spell whose first build is paused.
        """
        self._spell_id = spell_id
        self._builder = creation_context_factory.CreationContextBuilder
        self._used: List[bool] = []
        self.built = threading.Event()
        self.go_on = threading.Event()
        creation_context_factory.CreationContextBuilder = self

    def build(self, spell: Any, **options: Any) -> Any:
        """
        Build as melder does, then hold the first build of the watched spell until `go_on`.

        Args:
            spell: The spell melder is building for.
            options: The builder's other arguments.

        Returns:
            Any: The built CreationContext.
        """
        context = self._builder.build(spell, **options)
        if spell.spell_id == self._spell_id and not self._used:
            self._used.append(True)
            self.built.set()
            self.go_on.wait(20)
        return context

    def restore(self) -> None:
        """Put melder's builder back."""
        creation_context_factory.CreationContextBuilder = self._builder


def scenario(dynamic: bool) -> None:
    """
    Run the forced order in one fresh frame and print each step.

    Args:
        dynamic: Whether the frame is dynamic or automatic.
    """
    name = "dynamic" if dynamic else "automatic"
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    book = Spellbook(aetheric_frame=f"freeze_{name}")
    book.configure_aether_frame(
        system_state=name, disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many)
    book.bind(spell=Speaker, existence=Existence.many)
    show_id = book.bind(spell=Show, existence=Existence.many)
    root = book.conjure(dynamic=dynamic, name=f"{name}-root")
    print(f"AN {name.upper()} FRAME" if name == "automatic" else f"A {name.upper()} FRAME")

    def meld() -> Any:
        """Meld Show."""
        return root.meld(spell_id=show_id)

    paused = PausedBuilder(show_id)
    try:
        first = Call(meld)
        print("  1. A melds Show and is paused before it publishes:", paused.built.wait(10))
        print("  2. validate_resolution() on another thread:", Call(root.validate_resolution).answer(10))
        paused.go_on.set()
        print("  3. A goes on:", first.answer(5))
    finally:
        paused.restore()
    second = Call(meld)
    print("  4. B melds Show:", second.answer(3))
    print("  5. validate_resolution() once more:", Call(root.validate_resolution).answer(10))
    print("     B then:", second.answer(3))
    print("  6. Show again:", Call(meld).answer(3))


if __name__ == "__main__":
    print(f"melder {__version__}  Python {platform.python_version()}", flush=True)
    scenario(dynamic=True)
    scenario(dynamic=False)
    sys.stdout.flush()
    os._exit(0)
