"""
Component tests: `validate_resolution()` beside melds and binds of the same Book breaks neither.

The validate_resolution bundle (GitHub #531 and #533). Until #531 the check rebuilt every class while it held none, so
it collided with whatever ran beside it. Each test forces one ticket's interleaving, seen on 0.2.8393, rather than
hoping for it:

    - #392: a check that lands while a meld builds a class's context leaves every later meld of the class waiting.
    - #502: a check and a first meld each wait for what the other holds, until the check's barrier gives up.
    - #503: a late bind's compile and a check over the same new class fail each other.

    - a check while a class is being late-bound passes over it, and over what waits for it.
    - #503: a cleanup, which takes no transaction, retires a class between the check picking and holding it.
    - #596: a lender's shutdown outlasts its wait for the check and ends a lent class that the check is on.

A last test runs checks, melds, late binds and link changes on four threads at once, without forcing an order.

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
from melder.aether.conduit.meld.meld import Meld
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_1 import CompilerPhase1
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_2 import CompilerPhase2
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_3 import CompilerPhase3
from melder.aether.spellbook.spell_compiler.spell_compiler_artifact import SpellCompilerArtifact
from melder.aether.spellbook.bind_window import BindWindow
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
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


class Lent:
    """A class that a lender's root lends."""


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
        RuntimeError: When `observed` is not `expected` - never AssertionError, so it reads apart from a broken contract.
    """
    if observed != expected:
        raise RuntimeError(f"precondition failed - {what}: expected {expected!r}, got {observed!r}")


@pytest.mark.parametrize("posture", ["dynamic", "automatic"])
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


def _new_class(name: str) -> type:
    """
    Return a class of its own that takes nothing, so every late bind brings a new one.

    Args:
        name: The class's name.

    Returns:
        type: The class.
    """
    return type(name, (), {"__module__": __name__})


def test_503_a_class_cleaned_up_after_a_check_picked_it_does_not_fail_the_check(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A cleanup that began before the check takes a class the check has picked but doesn't hold yet. The cleanup waits
    for the check before it releases the class's creation gate, and the check passes over the class.
    """
    book = _book("beside-cleanup")
    book.bind(spell=Early, existence=Existence.many)
    root = book.conjure(dynamic=True, name="beside-cleanup")
    late_id = root.bind(spell=Late, existence=Existence.many, permissions="create")
    first_wait_done = threading.Event()
    class_picked = threading.Event()
    cleanup_waits = threading.Event()
    real_wait = Spellbook._wait_for_running_checks
    real_refresh = Meld._refresh_stale_dependencies
    errors: List[BaseException] = []

    def wait(own_book: Spellbook, spell_id: str, *, until: float, whole_book_only: bool = False) -> None:
        """Hold the cleanup after its first wait until the check has picked the class; note its second wait."""
        if not whole_book_only:
            cleanup_waits.set()
        real_wait(own_book, spell_id, until=until, whole_book_only=whole_book_only)
        if whole_book_only:
            first_wait_done.set()
            class_picked.wait(10)

    def refresh(meld: Meld, spell: Spell) -> None:
        """Hold the check between picking Late and holding it, until the cleanup waits for it."""
        if spell.spell is Late and threading.current_thread().name == "checker":
            class_picked.set()
            cleanup_waits.wait(10)
        real_refresh(meld, spell)

    def check() -> None:
        """Run the check and keep what it raises."""
        try:
            root.validate_resolution()
        except BaseException as error:
            errors.append(error)

    monkeypatch.setattr(Spellbook, "_wait_for_running_checks", wait)
    monkeypatch.setattr(Meld, "_refresh_stale_dependencies", refresh)
    cleaner = threading.Thread(target=root.cleanup_spell, kwargs={"spell_id": late_id}, name="cleaner", daemon=True)
    cleaner.start()
    assert first_wait_done.wait(10), "the cleanup never passed its first wait"
    checker = threading.Thread(target=check, name="checker", daemon=True)
    checker.start()
    checker.join(30)
    cleaner.join(30)

    assert not checker.is_alive() and not cleaner.is_alive(), "the check and the cleanup never finished"
    assert class_picked.is_set(), "the check never picked the class"
    assert errors == []
    with pytest.raises(ValueError, match="not found"):
        root.get_spell_by_spell_id(late_id, "beside-cleanup")


def _borrower_of_lent(frame: str) -> Tuple[Conduit, Conduit]:
    """
    Return a lender's root and a borrower that took its Lent and never melded it, so the borrower owes it a check.

    Args:
        frame: The frame of both Books; each test uses its own.

    Returns:
        Tuple[Conduit, Conduit]: The lender's root and the borrower's.
    """
    lender_book = _book(frame)
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender = lender_book.conjure(dynamic=True, name=f"{frame}-lender")
    borrower_book = Spellbook(aetheric_frame=frame)
    borrower_book.bind(spell=Early, existence=Existence.many)
    borrower = borrower_book.conjure(dynamic=True, name=f"{frame}-borrower")
    lender.link(borrower)
    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")
    # The loan was judged when it arrived (GitHub #592); forget that, so the borrower still owes it a check.
    borrower.get_resolution_state().forget_spell(lent_id)
    return lender, borrower


def _check_beside_a_shutdown(borrower: Conduit, lender: Conduit, at_class: threading.Event,
                             lender_gone: threading.Event) -> List[BaseException]:
    """
    Run the borrower's check on a thread named "checker", shut the lender down once `at_class` is set, then let the
    check go on.

    Args:
        borrower: The borrower's root.
        lender: The lender's root.
        at_class: Set by the test's hook when the check is on Lent.
        lender_gone: The event the hook waits for; set after the lender's shutdown.

    Returns:
        List[BaseException]: What the check raised.
    """
    errors: List[BaseException] = []

    def check() -> None:
        """Run the borrower's check and keep what it raises."""
        try:
            borrower.validate_resolution()
        except BaseException as error:
            errors.append(error)

    checker = threading.Thread(target=check, name="checker", daemon=True)
    checker.start()
    assert at_class.wait(10), "the check never reached Lent"
    lender.cleanup()
    lender_gone.set()
    checker.join(20)
    assert not checker.is_alive(), "the check never finished"
    return errors


def test_596_a_lender_shutdown_that_outlasts_its_wait_does_not_fail_the_borrowers_check(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """The check is about to hold Lent when the lender's shutdown ends it; the check goes on with what is left."""
    lender, borrower = _borrower_of_lent("beside-596-held")
    monkeypatch.setattr(Conduit, "_TEARDOWN_DRAIN_SECONDS", 0.05)
    at_class = threading.Event()
    lender_gone = threading.Event()
    real_refresh = Meld._refresh_stale_dependencies

    def refresh(meld: Meld, spell: Spell) -> None:
        """Hold the check on Lent until the lender has shut down."""
        if spell.spell_name == "Lent" and threading.current_thread().name == "checker":
            at_class.set()
            lender_gone.wait(10)
        real_refresh(meld, spell)

    monkeypatch.setattr(Meld, "_refresh_stale_dependencies", refresh)

    assert _check_beside_a_shutdown(borrower, lender, at_class, lender_gone) == []


def test_596_a_lender_shutdown_while_the_check_chooses_its_classes_does_not_fail_it(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """The lender's shutdown ends Lent while the check is still reading which classes it owes."""
    lender, borrower = _borrower_of_lent("beside-596-choosing")
    monkeypatch.setattr(Conduit, "_TEARDOWN_DRAIN_SECONDS", 0.05)
    at_class = threading.Event()
    lender_gone = threading.Event()
    real_validity = Meld._get_resolution_validity

    def validity(meld: Meld, spell: Spell, resolution_state: object) -> object:
        """Hold the check's first read of Lent until the lender has shut down."""
        if (spell.spell_name == "Lent" and threading.current_thread().name == "checker"
                and not at_class.is_set()):
            at_class.set()
            lender_gone.wait(10)
        return real_validity(meld, spell, resolution_state)

    monkeypatch.setattr(Meld, "_get_resolution_validity", validity)

    assert _check_beside_a_shutdown(borrower, lender, at_class, lender_gone) == []


def test_531_checks_beside_melds_late_binds_and_link_changes_all_finish() -> None:
    """Twenty checks run beside melds, late binds and a link that comes and goes: nothing raises or waits for good."""
    lender = _book("beside-531-race")
    lent = lender.bind(spell=Early, existence=Existence.many)
    borrower = Spellbook(aetheric_frame="beside-531-race")
    borrower.bind(spell=Greeter, existence=Existence.many)
    borrower.bind(spell=Speaker, existence=Existence.many)
    borrower.bind(spell=Show, existence=Existence.many)
    lender_root = lender.conjure(name="beside-531-race-lender")
    root = borrower.conjure(name="beside-531-race-borrower")

    def checks() -> None:
        """Check the borrower's Book again and again."""
        for _ in range(20):
            root.validate_resolution()

    def melds() -> None:
        """Meld a class that takes two more, again and again."""
        for _ in range(200):
            root.meld(Show)

    def late_binds() -> None:
        """Bind new classes after conjure and meld each one."""
        for number in range(10):
            extra = _new_class(f"Extra{number}")
            root.bind(spell=extra, existence=Existence.many, permissions="create")
            root.meld(extra)

    def link_changes() -> None:
        """Link the lender, borrow a class and cut the link, again and again."""
        for _ in range(10):
            root.link(lender_root)
            root.add_spell_to_contract(spell_id=lent, conduit=lender_root)
            root.sever_link(lender_root)

    runs = [_on_thread(action, action.__name__) for action in (checks, melds, late_binds, link_changes)]
    for thread, _outcome in runs:
        thread.join(timeout=60)

    ends = {thread.name: outcome for thread, outcome in runs}
    assert ends == {name: ["passed"] for name in ends}, ends


class Arrival:
    """Bound after conjure, while Waiter waits for it."""


class Waiter:
    """Takes Arrival, which isn't bound yet when Waiter is."""

    def __init__(self, arrival: Arrival) -> None:
        """
        Keep the arrival's class name.

        Args:
            arrival: The class that is bound later.
        """
        self.got = type(arrival).__name__


def test_531_a_check_passes_over_a_class_that_is_still_being_late_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    """A check between a late bind's commit and its compile passes, and the class that waits is built afterwards."""
    book = _book("beside-531-open")
    book.bind(spell=Early, existence=Existence.many)
    root = book.conjure(name="beside-531-open")
    try:
        root.bind(spell=Waiter, existence=Existence.many, permissions="create")
    except SpellbookValidationError:
        pass
    committed = threading.Event()
    checked = threading.Event()
    real_compile = Spellbook._compile_committed_late_binds

    def compile_late(self: Spellbook, window: BindWindow) -> None:
        """Hold the bind of Arrival between its commit and its compile until the check has run."""
        if threading.current_thread().name == "binder":
            committed.set()
            checked.wait(5)
        real_compile(self, window)

    monkeypatch.setattr(Spellbook, "_compile_committed_late_binds", compile_late)
    binder, bound = _on_thread(lambda: root.bind(spell=Arrival, existence=Existence.many, permissions="create"),
                               "binder")
    _given(committed.wait(5), True, "the bind of Arrival reaches its compile")
    check, checked_outcome = _on_thread(root.validate_resolution, "checker")
    check.join(timeout=5)
    checked.set()
    binder.join(timeout=10)

    ends = (checked_outcome, bound)
    assert ends == (["passed"], ["passed"]), ends
    assert root.meld(Waiter).got == "Arrival"
