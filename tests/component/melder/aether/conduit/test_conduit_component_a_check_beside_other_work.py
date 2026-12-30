"""
Component tests: `validate_resolution()` beside melds and binds of the same Book breaks neither.

The validate_resolution bundle (GitHub #531 and #533). Today the check rebuilds every class while it holds none, so it
collides with whatever runs beside it. Each test forces one ticket's interleaving, seen on 0.2.8393, rather than hoping
for it, and is a strict xfail until the repair lands:

    - #392: a check that lands while a meld builds a class's context leaves every later meld of the class waiting.
    - #502: a check and a first meld each wait for what the other holds, until the check's barrier gives up.
    - #503: a late bind's compile and a check over the same new class fail each other.

The forced order holds one step with an event and lets it go after a bounded wait, so code that keeps the two apart
passes with no step left held. The steps held are melder's own: the context builder, the phases' `run` methods and the
Spellbook's one-class resolution pass. Threads are daemons, because a failing run leaves a meld waiting for good.
"""

import threading
from collections.abc import Iterator
from typing import Callable, Dict, List, Optional, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.creation_context import creation_context_factory
from melder.aether.conduit.meld.creation_context.creation_context import CreationContext
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_1 import CompilerPhase1
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_2 import CompilerPhase2
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_3 import CompilerPhase3
from melder.aether.spellbook.spell_compiler.spell_compiler_artifact import SpellCompilerArtifact
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization.cancellation_event_signal import CancellationEvent


class Greeter:
    """What Show's Speaker needs."""


class Speaker:
    """What Show needs."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter's class name.

        Args:
            greeter: The greeter.
        """
        self.got = type(greeter).__name__


class Show:
    """The class whose context the check replaces while a meld builds it."""

    def __init__(self, speaker: Speaker) -> None:
        """
        Keep what the speaker was built with.

        Args:
            speaker: The speaker.
        """
        self.got = speaker.got


class Early:
    """Bound before conjure."""


class Late:
    """Bound after conjure, so its first meld checks it in full."""


class HeldBuild:
    """Stands in for melder's context builder and holds the first build of one spell until told to go on."""

    def __init__(self, spell_id: str, builder: type) -> None:
        """
        Args:
            spell_id: The spell whose first build is held.
            builder: Melder's builder, which does the work (borrowed).
        """
        self._spell_id = spell_id
        self._builder = builder
        self._held = False
        self.built = threading.Event()
        self.go_on = threading.Event()
        self._cleaned = False

    def cleanup(self) -> None:
        """Let go of the builder and release a held build. Safe to call twice."""
        if self._cleaned:
            return
        self.go_on.set()
        del self._builder
        self._cleaned = True

    def build(self, spell: Spell, **options: object) -> CreationContext:
        """
        Build as melder does, then hold the first build of the watched spell until `go_on`.

        Args:
            spell: The spell melder builds for.
            options: The builder's other arguments.

        Returns:
            CreationContext: What melder's builder built.
        """
        context = self._builder.build(spell, **options)
        if spell.spell_id == self._spell_id and not self._held:
            self._held = True
            self.built.set()
            self.go_on.wait(20)
        return context


def _reset_aether() -> None:
    """Install a fresh Aether singleton for Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether and reset it again afterwards."""
    _reset_aether()
    yield
    _reset_aether()


def _book(frame: str, posture: str = "dynamic", barrier_milliseconds: Optional[int] = None) -> Spellbook:
    """
    Return a Book on `frame`, not conjured, with creation caching off.

    Args:
        frame: The frame name; each test uses its own.
        posture: "dynamic" or "automatic".
        barrier_milliseconds: How long a check's phase run waits before it gives up; melder's default when None.

    Returns:
        Spellbook: The Book.
    """
    configuration: Optional[SpellbookConfiguration] = None
    if barrier_milliseconds is not None:
        configuration = SpellbookConfiguration(aether_frame=frame)
        configuration.with_defaults()
        configuration.set_property("phase_scheduler_barrier_timeout_milliseconds", barrier_milliseconds)
    book = Spellbook(aetheric_frame=frame, configuration=configuration)
    book.configure_aether_frame(system_state=posture, system_caching_enabled=False,
                                disposal=None, disposal_method_names=None)
    return book


def _on_thread(action: Callable[[], object], name: str = "beside") -> Tuple[threading.Thread, List[str]]:
    """
    Start `action` on a daemon thread.

    Args:
        action: What to run.
        name: The thread's name.

    Returns:
        Tuple[threading.Thread, List[str]]: The thread, and a list that gets "passed" or "raised <Type>: <message>"
        once it ends. It stays empty while the thread waits.
    """
    outcome: List[str] = []

    def run() -> None:
        """
        Run the action and record how it ended.

        Melder's errors are RuntimeErrors. A meld left waiting wakes when the test's Aether is reset and fails on a
        cleaned object with AttributeError, which is recorded too.
        """
        try:
            action()
        except (RuntimeError, AttributeError) as error:
            outcome.append(f"raised {type(error).__name__}: {str(error)[:200]}")
            return
        outcome.append("passed")

    thread = threading.Thread(target=run, daemon=True, name=name)
    thread.start()
    return thread, outcome


def _given(observed: object, expected: object, what: str) -> None:
    """
    Check a precondition of the forced order.

    Args:
        observed: What the run gave.
        expected: What it must give for the forced order to mean anything.
        what: The precondition, for the message.

    Raises:
        RuntimeError: When `observed` is not `expected` - never AssertionError, so a strict xfail cannot absorb it.
    """
    if observed != expected:
        raise RuntimeError(f"precondition failed - {what}: expected {expected!r}, got {observed!r}")


@pytest.mark.parametrize("posture", ["dynamic", "automatic"])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #392: the check resets the class's build switch while a meld builds it")
def test_392_a_later_meld_returns_after_a_check_lands_while_a_meld_builds(
        posture: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A meld is held between building Show's context and publishing it; a check runs; every meld still returns."""
    book = _book(f"beside-392-{posture}", posture)
    book.bind(spell=Greeter, existence=Existence.many)
    book.bind(spell=Speaker, existence=Existence.many)
    show = book.bind(spell=Show, existence=Existence.many)
    root = book.conjure(dynamic=posture == "dynamic", name=f"beside-392-{posture}")
    held = HeldBuild(show, creation_context_factory.CreationContextBuilder)
    monkeypatch.setattr(creation_context_factory, "CreationContextBuilder", held)

    def meld_show() -> None:
        """Meld Show by its spell_id."""
        root.meld(spell_id=show)

    first = _on_thread(meld_show)
    _given(held.built.wait(10), True, "the first meld reached the build of Show")
    check = _on_thread(root.validate_resolution)
    check[0].join(0.5)
    held.go_on.set()
    first[0].join(5)
    check[0].join(5)
    later = _on_thread(meld_show)
    later[0].join(5)
    held.cleanup()

    assert (first[1], check[1], later[1]) == (["passed"], ["passed"], ["passed"]), (
        "the check replaced Show while a meld built it"
    )


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #502: the check and the first meld take the run lock and Late in opposite order")
def test_502_a_check_and_a_first_meld_both_finish(monkeypatch: pytest.MonkeyPatch) -> None:
    """A first meld of a late-bound class meets a check at that class's phase 3; both finish."""
    book = _book("beside-502", barrier_milliseconds=3000)
    book.bind(spell=Early, existence=Existence.many)
    root = book.conjure(dynamic=True, name="beside-502")
    late = root.bind(spell=Late, existence=Existence.many, permissions="create")
    check_at_phase_three = threading.Event()
    meld_holds_late = threading.Event()
    real_phase_three = CompilerPhase3.run
    real_target_pass = Spellbook._run_resolution_phases_for_target_spell

    def phase_three(self: CompilerPhase3, spell: Spell, artifact: SpellCompilerArtifact, spellbook: Spellbook,
                    spell_system_states: SpellSystemStates, cancel_event: Optional[CancellationEvent] = None,
                    resolution_pass_cache: Optional[Dict[str, object]] = None) -> None:
        """Hold the check before phase 3 reaches Late until the meld holds Late, or a second has passed."""
        if spell.spell_id == late and not check_at_phase_three.is_set():
            check_at_phase_three.set()
            meld_holds_late.wait(1)
        real_phase_three(self, spell, artifact, spellbook, spell_system_states, cancel_event, resolution_pass_cache)

    def target_pass(self: Spellbook, conduit_id: str, spell: Spell) -> object:
        """Say when the meld, holding Late, asks for its resolution pass."""
        if spell.spell_id == late:
            meld_holds_late.set()
        return real_target_pass(self, conduit_id, spell)

    monkeypatch.setattr(CompilerPhase3, "run", phase_three)
    monkeypatch.setattr(Spellbook, "_run_resolution_phases_for_target_spell", target_pass)

    def meld_late() -> None:
        """Meld Late for the first time."""
        root.meld(Late)

    check = _on_thread(root.validate_resolution)
    _given(check_at_phase_three.wait(10), True, "the check reached phase 3 for Late")
    meld = _on_thread(meld_late)
    check[0].join(5)
    meld[0].join(5)

    assert (check[1], meld[1]) == (["passed"], ["passed"]), "the check and the first meld wait for each other"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="GitHub #503: the check and the late bind's compile reset each other's phases of one class")
def test_503_a_late_bind_and_a_check_that_meet_both_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """A check reaches a new class's phase 3 while the bind that brought it compiles it; both pass."""
    book = _book("beside-503")
    book.bind(spell=Early, existence=Existence.many)
    root = book.conjure(dynamic=True, name="beside-503")
    compile_started = threading.Event()
    check_at_phase_three = threading.Event()
    compile_redone = threading.Event()
    check_done = threading.Event()
    real_phase_one = CompilerPhase1.run
    real_phase_two = CompilerPhase2.run
    real_phase_three = CompilerPhase3.run

    def phase_one(self: CompilerPhase1, spell: Spell, artifact: SpellCompilerArtifact,
                  cancel_event: Optional[CancellationEvent] = None) -> None:
        """Hold the bind's compile before it starts on Late until the check reaches Late's phase 3."""
        if spell.spell is Late and threading.current_thread().name == "binder" and not compile_started.is_set():
            compile_started.set()
            check_at_phase_three.wait(0.3)
        real_phase_one(self, spell, artifact, cancel_event)

    def phase_two(self: CompilerPhase2, spell: Spell, artifact: SpellCompilerArtifact,
                  cancel_event: Optional[CancellationEvent] = None) -> None:
        """Hold the bind's compile after its phase 1, which the check's phase 3 must not run into."""
        if spell.spell is Late and threading.current_thread().name == "binder" and not compile_redone.is_set():
            compile_redone.set()
            check_done.wait(0.5)
        real_phase_two(self, spell, artifact, cancel_event)

    def phase_three(self: CompilerPhase3, spell: Spell, artifact: SpellCompilerArtifact, spellbook: Spellbook,
                    spell_system_states: SpellSystemStates, cancel_event: Optional[CancellationEvent] = None,
                    resolution_pass_cache: Optional[Dict[str, object]] = None) -> None:
        """Hold the check before phase 3 reaches Late until the bind has run Late's phase 1 again."""
        if spell.spell is Late and threading.current_thread().name != "binder" and not check_at_phase_three.is_set():
            check_at_phase_three.set()
            compile_redone.wait(1)
        real_phase_three(self, spell, artifact, spellbook, spell_system_states, cancel_event, resolution_pass_cache)

    monkeypatch.setattr(CompilerPhase1, "run", phase_one)
    monkeypatch.setattr(CompilerPhase2, "run", phase_two)
    monkeypatch.setattr(CompilerPhase3, "run", phase_three)

    def bind_late() -> None:
        """Bind Late after conjure."""
        root.bind(spell=Late, existence=Existence.many, permissions="create")

    def meld_late() -> None:
        """Meld Late."""
        root.meld(Late)

    binder = _on_thread(bind_late, "binder")
    _given(compile_started.wait(10), True, "the bind reached the compile of Late")
    check = _on_thread(root.validate_resolution)
    check[0].join(5)
    check_done.set()
    binder[0].join(5)
    meld = _on_thread(meld_late)
    meld[0].join(5)

    assert (binder[1], check[1], meld[1]) == (["passed"], ["passed"], ["passed"]), (
        "the check and the bind's compile broke each other's work on Late"
    )
