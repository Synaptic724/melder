"""
Component tests: each bind window of a Spellbook keeps its own record, its own flag reason and its own late-bind marks.

WHY THIS EXISTS. Story #372, patch incidents_and_change_records_2026_12_15 (melder 0.2.8335), closing C16 of GitHub
#209. Until 0.2.8334 a late-bind window kept its state in three Book-level lists, which every window's start reset and
every window's end read, and it pinned the Book's validation flag up while they were not empty. Two windows on one Book
never overlap, but they meet in the gap between the first window's session end and its last step (the compile of its
late binds and the clearing of their marks): a second thread's window started there emptied the first one's lists, so
the first window's late bind was never compiled by its own call and its mark was never cleared - every other thread's
meld of that spell was refused "is being late-bound by another thread" until it was disposed (probe
context_compass/artifacts/correctness_defects_20261017/probes/probe_c16_bind_window_mark.py, run
probe_c16_bind_window_mark_0_2_8334_gil0.txt). An untyped `end_transaction()` skipped the window's end altogether
(Evidence P3 of the patch's component_patch_spellbook_core.md). Now each window keeps a record under its request id,
holds the flag through a RiskManager reason owned by that id, and clears only its own marks; an untyped end of a bind
window ends it as `end_transaction("bind")` does.

Each test runs in a fresh Aether with its own dynamic frame and creation caching off. A thread a test starts is joined
inside the test with a bound, and the test asserts that it finished. Private reads (`_bind_windows`, the RiskManager's
open windows, the Book's flag) are the post-conditions the patch states for the window's lifecycle.
"""
import threading
from collections.abc import Iterator
from typing import Callable, ClassVar, Dict, List, Optional, Set

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Seed:
    """A spell bound before conjure, so each Book has something to conjure."""


class Alpha:
    """The first window's late bind."""


class Beta:
    """The second window's late bind."""


class Gamma:
    """A later late bind, which raises the Book's validation flag again."""


class SelfDependent:
    """A late-bound spell whose compile fails (SELF_DEPENDENCY): its constructor takes its own class."""

    def __init__(self, other: "SelfDependent") -> None:
        """
        Keep the injected instance (never built: the compile finds the spell broken).

        Args:
            other (SelfDependent): An instance of this class.
        """
        self.other = other


class WindowAbort(Exception):
    """The error a window body raises to abort its own bind window."""


class WindowContract:
    """
    The texts and the bound these tests rely on, kept on one class rather than at module scope.

    Contract:
        - BOUND_BROKEN: the words of the first line of a failed late bind's error.
        - LATE_BOUND_REFUSAL: the words of the meld gate's refusal of a spell another thread is late-binding.
        - JOIN_TIMEOUT_SECONDS: how long a test waits for a thread it started - a bound against a hang, not a timing
          check.
    """

    BOUND_BROKEN: ClassVar[str] = "is bound but broken"
    LATE_BOUND_REFUSAL: ClassVar[str] = "is being late-bound by another thread"
    JOIN_TIMEOUT_SECONDS: ClassVar[float] = 30.0


class ThreadRun:
    """
    Run one callable on a thread of its own and keep what it returned, or the refusal it raised.

    Contract:
        - `start()` starts the thread; `join()` waits within `WindowContract.JOIN_TIMEOUT_SECONDS` and returns whether
          it finished, which every caller asserts.
        - Records the return value in `result`, or in `error` a refusal these tests expect - MeldExecutionError or
          SpellbookValidationError. Any other error escapes the thread, pytest reports it as an unhandled thread
          exception, and both fields stay None, which the callers' assertions on `result` then fail on.
        - Owns only its thread; the callable is borrowed.

    Threading:
        `result` and `error` are written by the worker before it ends and read only after `join()` returned True, so
        the join orders the write before the read. The thread is a daemon only so that a hang, which the test then
        reports, can never keep the interpreter alive.
    """

    def __init__(self, call: Callable[[], object], name: str) -> None:
        """
        Prepare the thread without starting it.

        Args:
            call (Callable[[], object]): The work to run.
            name (str): The thread's name.
        """
        self._call = call
        self.result: Optional[object] = None
        self.error: Optional[RuntimeError] = None
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)

    def _run(self) -> None:
        """
        The thread body: run the call and record its result or the expected refusal.

        Returns:
            None.
        """
        try:
            self.result = self._call()
        except (MeldExecutionError, SpellbookValidationError) as error:
            self.error = error

    def start(self) -> None:
        """
        Start the thread.

        Returns:
            None.
        """
        self._thread.start()

    def join(self) -> bool:
        """
        Wait for the thread within the bound.

        Returns:
            bool: True when the thread finished.
        """
        self._thread.join(timeout=WindowContract.JOIN_TIMEOUT_SECONDS)
        return not self._thread.is_alive()


class HoldOnThread:
    """
    Hold one Spellbook method on one thread until released, then run it.

    Contract:
        - `install(patch)` replaces `Spellbook.<method_name>` for the test with a wrapper that, on the thread named by
          `thread_id`, sets `reached` and waits for `release` before calling `original`; on any other thread it calls
          `original` at once.
        - The wrapper takes the method's arguments as they come, so it fits any signature.
        - Releases are bounded by `WindowContract.JOIN_TIMEOUT_SECONDS`.

    Threading:
        `thread_id` is written by the held thread before it calls the Book and read by the wrapper on that thread.
    """

    def __init__(self, method_name: str, original: Callable[..., object]) -> None:
        """
        Prepare the hold.

        Args:
            method_name (str): The name of the Spellbook method to hold.
            original (Callable[..., object]): That method, as the class defines it.
        """
        self._method_name = method_name
        self._original = original
        self.thread_id: Optional[int] = None
        self.reached = threading.Event()
        self.release = threading.Event()

    def install(self, patch: pytest.MonkeyPatch) -> None:
        """
        Replace the method for the duration of the test.

        Args:
            patch (pytest.MonkeyPatch): The test's monkeypatch.

        Returns:
            None.
        """
        original = self._original
        hold = self

        def held(book: Spellbook, *args: object, **kwargs: object) -> object:
            """Hold the marked thread, then run the original method."""
            if threading.get_ident() == hold.thread_id and not hold.reached.is_set():
                hold.reached.set()
                hold.release.wait(WindowContract.JOIN_TIMEOUT_SECONDS)
            return original(book, *args, **kwargs)

        patch.setattr(Spellbook, self._method_name, held)


@pytest.fixture(autouse=True)
def reset_aether_for_bind_windows() -> Iterator[None]:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.

    Contract:
        - Resets before and after, so no frame, Book, claim or mark leaks between tests.

    Returns:
        Iterator[None]: The generator pytest drives (yields None).
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _book(frame_name: str) -> Spellbook:
    """
    Purpose:
        Return a Book on its own frame, settled dynamic with creation caching off, not yet conjured.

    Args:
        frame_name (str): The frame the Book lives on; each test uses its own.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        system_caching_enabled=False,
    )
    return book


def _conjured(frame_name: str) -> tuple[Spellbook, Conduit]:
    """
    Purpose:
        Return a Book with Seed bound, conjured dynamic, and its root conduit.

    Args:
        frame_name (str): The frame the Book lives on.

    Returns:
        tuple[Spellbook, Conduit]: The Book and its root conduit.
    """
    book = _book(frame_name)
    book.bind(spell=Seed, existence=Existence.many)
    return book, book.conjure(dynamic=True, name=f"{frame_name}-root")


def _marked(book: Spellbook) -> Set[str]:
    """
    Purpose:
        Return the spell ids whose late-bind mark is published in the Book's frame.

    Args:
        book (Spellbook): The Book.

    Returns:
        Set[str]: The marked spell ids.
    """
    return set(book._spell_system_states.late_bind_thread_ids)


def _window_id(book: Spellbook) -> str:
    """
    Purpose:
        Return the request id of this thread's bind window on `book` - the id its record, reason and incidents carry.

    Args:
        book (Spellbook): The Book whose window is open on this thread.

    Returns:
        str: The root bind session's request id.
    """
    session = book._get_required_transaction_mediator().get_session_for_identity(
        identity=book._transaction_identity,
        transaction_type=ChangeTransactionType.BIND,
    )
    assert session is not None, "no bind window is open on this thread"
    return session.request.request_id


def _risk_manager(book: Spellbook) -> RiskManager:
    """
    Purpose:
        Return the RiskManager of the Book's frame.

    Args:
        book (Spellbook): The Book.

    Returns:
        RiskManager: The frame's RiskManager.
    """
    return book._aetheric_frame.dev_ops_manager.risk_manager


def _open_windows(book: Spellbook, root: Conduit) -> Set[str]:
    """
    Purpose:
        Return the window reasons open on the root conduit's RiskManager bucket.

    Args:
        book (Spellbook): The Book.
        root (Conduit): Its root conduit.

    Returns:
        Set[str]: The open windows' request ids.
    """
    return set(_risk_manager(book)._conduit_states[root._id].open_windows)


def _registered(book: Spellbook, target: type) -> Optional[Spell]:
    """
    Purpose:
        Return the Spell `book` holds for `target`'s spell_id, or None.

    Args:
        book (Spellbook): The Book.
        target (type): The class bound.

    Returns:
        Optional[Spell]: The registered Spell, or None.
    """
    return book.find_spell_by_spell_id(Bind.spell_id_inspector(target))


def _meld_on_another_thread(root: Conduit, target: type) -> str:
    """
    Purpose:
        Meld `target` on a fresh thread and name the outcome.

    Args:
        root (Conduit): The conduit to meld through.
        target (type): The class to meld.

    Returns:
        str: "built <Type>", or "raises <ErrorType>: <first line>".
    """
    run = ThreadRun(lambda: root.meld(target), name=f"meld-{target.__name__}")
    run.start()
    assert run.join(), "the other thread's meld did not finish"
    if run.error is not None:
        lines = str(run.error).splitlines()
        return f"raises {type(run.error).__name__}: {lines[0] if lines else ''}"
    return f"built {type(run.result).__name__}"


def test_a_window_ending_while_another_compiles_leaves_no_late_bind_mark_behind(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        C16's sequence, the probe as a test: thread A's late bind is held in its post-commit compile; thread B
        late-binds on the same Book and finishes; A is released. Nothing of A is lost to B, so no mark outlives its
        window.

    Contract:
        - While A is held, after B: A's mark is published and B's is not.
        - After A: no late-bind mark is published and the Book holds no window record; Alpha melds on this thread
          and on a fresh thread.
        - After `validate_resolution()` the Book's flag is down - no window reason is left open.
        - After a later late bind (Gamma), Alpha still melds on a fresh thread.
        - Fails at 0.2.8334: after A, Alpha's mark is still published and every other thread's meld of Alpha is
          refused as being late-bound.

    Args:
        monkeypatch (pytest.MonkeyPatch): Installs the hold on the structural-phase runner.

    Returns:
        None.
    """
    book, root = _conjured("c16-window-mark")
    hold = HoldOnThread("_run_post_conjure_structural_phases", Spellbook._run_post_conjure_structural_phases)
    hold.install(monkeypatch)
    alpha_id = Bind.spell_id_inspector(Alpha)
    beta_id = Bind.spell_id_inspector(Beta)

    def bind_alpha() -> str:
        """Thread A: late-bind Alpha, held in its post-commit compile."""
        hold.thread_id = threading.get_ident()
        return book.bind(spell=Alpha, existence=Existence.many)

    thread_a = ThreadRun(bind_alpha, name="window-a")
    thread_a.start()
    try:
        assert hold.reached.wait(WindowContract.JOIN_TIMEOUT_SECONDS), "A never reached its post-commit compile"
        thread_b = ThreadRun(lambda: book.bind(spell=Beta, existence=Existence.many), name="window-b")
        thread_b.start()
        assert thread_b.join(), "B's late bind did not finish while A was held"
        assert thread_b.result == beta_id, thread_b.error
        assert _marked(book) == {alpha_id}, "after B: A's mark is published and B's is not"
    finally:
        hold.release.set()
    assert thread_a.join(), "A's late bind did not finish"
    assert thread_a.result == alpha_id, thread_a.error

    assert _marked(book) == set(), "a late-bind mark outlived its window"
    assert book._bind_windows == {}
    assert isinstance(root.meld(Alpha), Alpha)
    assert _meld_on_another_thread(root, Alpha) == "built Alpha"
    root.validate_resolution()
    assert book._spellbook_validation_required is False
    book.bind(spell=Gamma, existence=Existence.many)
    assert _meld_on_another_thread(root, Alpha) == "built Alpha"


def test_a_window_that_starts_before_another_pops_its_record_touches_none_of_it(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        The other interleaving of the gap: A's session has ended but its window's last step has not begun (its
        record is not popped yet) when B starts, binds and ends a window. B creates, compiles, clears and closes only
        its own.

    Contract:
        - B finishes while A is held; then A finishes. No mark is published, no record is left and no window reason
          is open on the root conduit.
        - Both late-bound spells have their Phase-4 result: each window compiled its own.
        - Fails at 0.2.8334: B's start emptied the Book lists, so A's end compiled nothing and left Alpha's mark.

    Args:
        monkeypatch (pytest.MonkeyPatch): Installs the hold on the window's last step.

    Returns:
        None.
    """
    book, root = _conjured("window-before-pop")
    hold = HoldOnThread("_finish_bind_window", Spellbook._finish_bind_window)
    hold.install(monkeypatch)

    def bind_alpha() -> str:
        """Thread A: late-bind Alpha, held between its session end and its window's last step."""
        hold.thread_id = threading.get_ident()
        return book.bind(spell=Alpha, existence=Existence.many)

    thread_a = ThreadRun(bind_alpha, name="window-a")
    thread_a.start()
    try:
        assert hold.reached.wait(WindowContract.JOIN_TIMEOUT_SECONDS), "A never reached its window's last step"
        thread_b = ThreadRun(lambda: book.bind(spell=Beta, existence=Existence.many), name="window-b")
        thread_b.start()
        assert thread_b.join(), "B's late bind did not finish while A was held"
        assert thread_b.result == Bind.spell_id_inspector(Beta), thread_b.error
    finally:
        hold.release.set()
    assert thread_a.join(), "A's late bind did not finish"
    assert thread_a.result == Bind.spell_id_inspector(Alpha), thread_a.error

    alpha = _registered(book, Alpha)
    beta = _registered(book, Beta)
    assert alpha is not None and beta is not None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()
    assert alpha.validation_result_phase4 is not None, "A's window did not compile its own late bind"
    assert beta.validation_result_phase4 is not None


def test_a_window_that_aborts_while_another_compiles_leaves_the_other_to_finish_its_own(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        The gap with an aborting second window: while A is held in its post-commit compile, B late-binds and aborts.
        B's end clears only B's mark and closes only B's reason; A then compiles and ends its own.

    Contract:
        - B's block raises WindowAbort on B's thread; while A is held only A's mark is published.
        - After A: Alpha has its Phase-4 result and Beta none (an aborted window compiles nothing); no mark, no record
          and no open window reason remain.

    Args:
        monkeypatch (pytest.MonkeyPatch): Installs the hold on the structural-phase runner.

    Returns:
        None.
    """
    book, root = _conjured("window-abort-in-gap")
    hold = HoldOnThread("_run_post_conjure_structural_phases", Spellbook._run_post_conjure_structural_phases)
    hold.install(monkeypatch)
    aborted: List[str] = []

    def bind_alpha() -> str:
        """Thread A: late-bind Alpha, held in its post-commit compile."""
        hold.thread_id = threading.get_ident()
        return book.bind(spell=Alpha, existence=Existence.many)

    def bind_beta_and_abort() -> None:
        """Thread B: late-bind Beta in a window whose body aborts."""
        try:
            with book.transaction("bind"):
                book.bind(spell=Beta, existence=Existence.many)
                raise WindowAbort("abort the window")
        except WindowAbort:
            aborted.append("B")

    thread_a = ThreadRun(bind_alpha, name="window-a")
    thread_a.start()
    try:
        assert hold.reached.wait(WindowContract.JOIN_TIMEOUT_SECONDS), "A never reached its post-commit compile"
        thread_b = ThreadRun(bind_beta_and_abort, name="window-b")
        thread_b.start()
        assert thread_b.join(), "B's window did not finish while A was held"
        assert aborted == ["B"]
        assert _marked(book) == {Bind.spell_id_inspector(Alpha)}
    finally:
        hold.release.set()
    assert thread_a.join(), "A's late bind did not finish"
    assert thread_a.result == Bind.spell_id_inspector(Alpha), thread_a.error

    alpha = _registered(book, Alpha)
    beta = _registered(book, Beta)
    assert alpha is not None and alpha.validation_result_phase4 is not None
    assert beta is not None and beta.validation_result_phase4 is None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()


def test_each_window_opens_its_incidents_with_its_own_request_id(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        The gap with a broken second window: while A is held in its post-commit compile, B late-binds a broken spell
        and ends; each window's compile opens its incidents with its own request id.

    Contract:
        - B's window exit raises SpellbookValidationError on B's thread; A's bind returns.
        - SelfDependent's `spell_broken` incident carries B's request id; Alpha's `validation_required` incident
          carries A's; no mark and no record remain.
        - Fails at 0.2.8334: no incident was opened.

    Args:
        monkeypatch (pytest.MonkeyPatch): Installs the hold on the structural-phase runner.

    Returns:
        None.
    """
    book, _root = _conjured("window-incident-ids")
    hold = HoldOnThread("_run_post_conjure_structural_phases", Spellbook._run_post_conjure_structural_phases)
    hold.install(monkeypatch)
    window_ids: Dict[str, str] = {}

    def bind_alpha() -> str:
        """Thread A: late-bind Alpha in its own window, held in its post-commit compile."""
        hold.thread_id = threading.get_ident()
        with book.transaction("bind"):
            window_ids["A"] = _window_id(book)
            spell_id = book.bind(spell=Alpha, existence=Existence.many)
        return spell_id

    def bind_broken() -> str:
        """Thread B: late-bind SelfDependent, which fails its compile, in its own window."""
        with book.transaction("bind"):
            window_ids["B"] = _window_id(book)
            spell_id = book.bind(spell=SelfDependent, existence=Existence.many)
        return spell_id

    thread_a = ThreadRun(bind_alpha, name="window-a")
    thread_a.start()
    try:
        assert hold.reached.wait(WindowContract.JOIN_TIMEOUT_SECONDS), "A never reached its post-commit compile"
        thread_b = ThreadRun(bind_broken, name="window-b")
        thread_b.start()
        assert thread_b.join(), "B's window did not finish while A was held"
        assert isinstance(thread_b.error, SpellbookValidationError), thread_b.result
    finally:
        hold.release.set()
    assert thread_a.join(), "A's late bind did not finish"
    assert thread_a.result == Bind.spell_id_inspector(Alpha), thread_a.error

    incident_manager = book._aetheric_frame.dev_ops_manager.incident_manager
    records = {record.root_ids[0]: record for record in incident_manager.list_records(spellbook_id=book.id)}
    alpha_record = records[Bind.spell_id_inspector(Alpha)]
    broken_record = records[Bind.spell_id_inspector(SelfDependent)]
    assert (alpha_record.kind, alpha_record.change_id) == ("validation_required", window_ids["A"])
    assert (broken_record.kind, broken_record.change_id) == ("spell_broken", window_ids["B"])
    assert window_ids["A"] != window_ids["B"]
    assert _marked(book) == set()
    assert book._bind_windows == {}


def test_a_window_whose_body_aborts_compiles_nothing_and_leaves_no_record_mark_or_reason() -> None:
    """
    Purpose:
        An in-window abort ends the window without a compile; its end still clears its marks, closes its reason and
        drops its record. Its spells stay bound (#362).

    Contract:
        - The block raises WindowAbort; Alpha stays registered with no Phase-4 result.
        - No mark, no record and no open window reason remain.

    Returns:
        None.
    """
    book, root = _conjured("window-abort")

    with pytest.raises(WindowAbort):
        with book.transaction("bind"):
            book.bind(spell=Alpha, existence=Existence.many)
            assert _open_windows(book, root) == {_window_id(book)}
            raise WindowAbort("abort the window")

    alpha = _registered(book, Alpha)
    assert alpha is not None
    assert alpha.validation_result_phase4 is None, "an aborted window compiled its late bind"
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()


def test_a_nested_bind_joins_its_window_one_record_one_reason_one_end() -> None:
    """
    Purpose:
        Binds inside an open bind window join its session, so they land in its record and its reason; the window ends
        once, at its outermost end.

    Contract:
        - Inside the block, after two late binds: one record, under the window's request id, holding both late binds
          in bind order; one open window reason, under the same id; both spells marked.
        - After the block: both compiled, no mark, no record, no open window reason.

    Returns:
        None.
    """
    book, root = _conjured("window-nested")
    alpha_id = Bind.spell_id_inspector(Alpha)
    beta_id = Bind.spell_id_inspector(Beta)

    with book.transaction("bind"):
        window_id = _window_id(book)
        book.bind(spell=Alpha, existence=Existence.many)
        book.bind(spell=Beta, existence=Existence.many)
        assert list(book._bind_windows) == [window_id]
        assert book._bind_windows[window_id].late_bind_spell_ids == (alpha_id, beta_id)
        assert _open_windows(book, root) == {window_id}
        assert _marked(book) == {alpha_id, beta_id}

    for target in (Alpha, Beta):
        spell = _registered(book, target)
        assert spell is not None and spell.validation_result_phase4 is not None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()


def test_a_window_before_conjure_opens_no_reason_and_leaves_no_record() -> None:
    """
    Purpose:
        A window before conjure late-binds nothing: it records nothing as late-bound, opens no reason and leaves no
        record once it ends.

    Contract:
        - Inside the window the record exists and holds no late-bound spell id; no mark is published.
        - After it, the Book holds no record; conjure then runs as before.

    Returns:
        None.
    """
    book = _book("window-before-conjure")

    with book.transaction("bind"):
        book.bind(spell=Alpha, existence=Existence.many)
        window_id = _window_id(book)
        assert list(book._bind_windows) == [window_id]
        assert book._bind_windows[window_id].late_bind_spell_ids == ()
        assert _marked(book) == set()

    assert book._bind_windows == {}
    root = book.conjure(dynamic=True, name="window-before-conjure-root")
    assert isinstance(root.meld(Alpha), Alpha)


def test_the_flag_setter_stores_the_risk_managers_value_with_no_pin() -> None:
    """
    Purpose:
        The Book's flag is a plain store the RiskManager writes: an open window holds the flag up through its reason,
        not through a pin in the setter.

    Contract:
        - Inside a window that late-bound Alpha, the setter stores False when given False.
        - The window's reason is open meanwhile, so the RiskManager's next write raises the flag again.
        - Fails at 0.2.8334: the setter ORed in the window's pin and stored True.

    Returns:
        None.
    """
    book, root = _conjured("flag-plain-store")

    with book.transaction("bind"):
        book.bind(spell=Alpha, existence=Existence.many)
        book._set_spellbook_validation_required(False)
        assert book._spellbook_validation_required is False
        _risk_manager(book).open_window_reason(root._id, _window_id(book))
        assert book._spellbook_validation_required is True


def test_an_untyped_end_of_a_late_bind_window_compiles_it_and_clears_everything() -> None:
    """
    Purpose:
        Evidence P3 as a test: `end_transaction()` with no type ends a late-bind window as `end_transaction("bind")`
        does.

    Contract:
        - The untyped end returns; no bind session is left on this thread.
        - Alpha has its Phase-4 result; no mark, no record and no open window reason remain.
        - Another thread's meld of Alpha builds it.
        - Fails at 0.2.8334: the session ended, but Alpha was never compiled, its mark stayed and another thread's
          meld was refused.

    Returns:
        None.
    """
    book, root = _conjured("untyped-end")

    book.begin_transaction("bind")
    book.bind(spell=Alpha, existence=Existence.many)
    book.end_transaction()

    mediator = book._get_required_transaction_mediator()
    assert mediator.get_session_for_identity(
        identity=book._transaction_identity, transaction_type=ChangeTransactionType.BIND,
    ) is None
    alpha = _registered(book, Alpha)
    assert alpha is not None and alpha.validation_result_phase4 is not None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()
    assert _meld_on_another_thread(root, Alpha) == "built Alpha"


def test_an_untyped_end_of_a_window_with_a_broken_late_bind_raises_its_validation_error() -> None:
    """
    Purpose:
        The untyped end runs the window's compile, so it raises SpellbookValidationError for a broken late bind, as
        the typed end does; the window still ends.

    Contract:
        - `end_transaction()` raises SpellbookValidationError whose first line says SelfDependent is bound but broken.
        - No mark, no record and no open window reason remain; SelfDependent stays registered.

    Returns:
        None.
    """
    book, root = _conjured("untyped-end-broken")

    book.begin_transaction("bind")
    book.bind(spell=SelfDependent, existence=Existence.many)
    with pytest.raises(SpellbookValidationError) as failure:
        book.end_transaction()

    assert WindowContract.BOUND_BROKEN in str(failure.value).splitlines()[0]
    assert _registered(book, SelfDependent) is not None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()


def test_an_untyped_end_whose_innermost_session_is_another_ends_that_one_as_before() -> None:
    """
    Purpose:
        The untyped end takes the bind branch only when the thread's innermost session is this Book's bind window;
        otherwise it ends the innermost request, as before, and the window open deeper in the stack is left to its own
        end.

    Contract:
        - A second Book opens its own bind window inside the first Book's window, on the same thread.
        - The first Book's untyped end ends the innermost session (the second Book's); the first Book's window stays
          open, with its record and Alpha's mark.
        - A second untyped end of the first Book then ends its window: Alpha compiled, no mark, no record.
        - Fails at 0.2.8334 at the second untyped end, which skipped the window's end and left Alpha's mark.

    Returns:
        None.
    """
    book, root = _conjured("untyped-end-innermost")
    other = Spellbook(
        aetheric_frame="untyped-end-innermost",
        configuration=SpellbookConfiguration("untyped-end-innermost").with_defaults(),
    )
    alpha_id = Bind.spell_id_inspector(Alpha)
    mediator = book._get_required_transaction_mediator()
    try:
        book.begin_transaction("bind")
        book.bind(spell=Alpha, existence=Existence.many)
        other.begin_transaction("bind")

        book.end_transaction()

        assert mediator.get_session_for_identity(
            identity=other._transaction_identity, transaction_type=ChangeTransactionType.BIND,
        ) is None
        window_id = _window_id(book)
        assert list(book._bind_windows) == [window_id]
        assert _marked(book) == {alpha_id}

        book.end_transaction()

        alpha = _registered(book, Alpha)
        assert alpha is not None and alpha.validation_result_phase4 is not None
        assert _marked(book) == set()
        assert book._bind_windows == {}
        assert _open_windows(book, root) == set()
    finally:
        other.cleanup()


def test_a_reason_that_fails_to_open_fails_the_late_bind_before_its_mark(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Purpose:
        The late bind opens its window's reason before it marks the spell and publishes it: when the open raises,
        the bind raises that error and the spell is neither marked nor published.

    Contract:
        - `bind` raises the RiskManager's error as it is.
        - Alpha is not registered and not marked; the window ended (no record, no open window reason).

    Args:
        monkeypatch (pytest.MonkeyPatch): Makes `open_window_reason` raise.

    Returns:
        None.
    """
    book, root = _conjured("reason-open-fails")

    def refuse(manager: RiskManager, conduit_id: str, window_id: str) -> None:
        """Refuse to open the reason."""
        raise RuntimeError("window reason refused")

    monkeypatch.setattr(RiskManager, "open_window_reason", refuse)
    with pytest.raises(RuntimeError, match="window reason refused"):
        book.bind(spell=Alpha, existence=Existence.many)

    assert _registered(book, Alpha) is None
    assert _marked(book) == set()
    assert book._bind_windows == {}
    assert _open_windows(book, root) == set()


def test_the_late_bind_opens_its_reason_before_its_mark_and_the_maps_and_its_end_closes_it(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Purpose:
        The order of a late bind on a recording RiskManager: the window's reason opens, then the lineage is registered
        with its mark, then the Book maps publish the spell; the window's end clears the mark, then closes the same
        reason.

    Contract:
        - The recorded steps are, in order: open(<window id>), mark, maps, clear marks, close(<window id>).
        - Both reason calls name the root conduit and the window's request id.

    Args:
        monkeypatch (pytest.MonkeyPatch): Wraps the recorded calls.

    Returns:
        None.
    """
    book, root = _conjured("late-bind-order")
    steps: List[str] = []
    window_ids: Dict[str, str] = {}
    real_open = RiskManager.open_window_reason
    real_close = RiskManager.close_window_reason
    states = book._spell_system_states
    real_register = type(states).register_index
    real_clear = type(states).clear_late_bind_marks
    real_publish = Spellbook._register_owned_spell_id

    def opening(manager: RiskManager, conduit_id: str, window_id: str) -> None:
        """Record the open, then run it."""
        assert conduit_id == root._id
        window_ids["open"] = window_id
        steps.append("open")
        real_open(manager, conduit_id, window_id)

    def closing(manager: RiskManager, conduit_id: str, window_id: str) -> None:
        """Record the close, then run it."""
        assert conduit_id == root._id
        window_ids["close"] = window_id
        steps.append("close")
        real_close(manager, conduit_id, window_id)

    def registering(registry: object, *args: object, **kwargs: object) -> object:
        """Record a marked registration, then run it."""
        if kwargs.get("late_bind_thread_id") is not None:
            steps.append("mark")
        return real_register(registry, *args, **kwargs)

    def clearing(registry: object, spell_ids: object) -> None:
        """Record the clearing of the window's marks, then run it."""
        steps.append("clear marks")
        real_clear(registry, spell_ids)

    def publishing(spellbook: Spellbook, spell_id: str, spell: Spell) -> None:
        """Record the Book maps' publication, then run it."""
        steps.append("maps")
        real_publish(spellbook, spell_id, spell)

    monkeypatch.setattr(RiskManager, "open_window_reason", opening)
    monkeypatch.setattr(RiskManager, "close_window_reason", closing)
    monkeypatch.setattr(type(states), "register_index", registering)
    monkeypatch.setattr(type(states), "clear_late_bind_marks", clearing)
    monkeypatch.setattr(Spellbook, "_register_owned_spell_id", publishing)

    book.bind(spell=Alpha, existence=Existence.many)

    assert steps == ["open", "mark", "maps", "clear marks", "close"], steps
    assert window_ids["open"] == window_ids["close"]


def test_another_threads_meld_is_refused_until_the_window_ends() -> None:
    """
    Purpose:
        Guard: the window's reason holds the flag up while the window is open, so another thread's meld of a
        late-bound spell takes the gate and meets the mark, as before the change.

    Contract:
        - Inside the window, after the late bind, the Book's flag is up and another thread's meld of Alpha raises
          MeldExecutionError "... is being late-bound by another thread ...".
        - After the window, another thread's meld of Alpha builds it.

    Returns:
        None.
    """
    book, root = _conjured("window-refuses-other-threads")
    inside: List[str] = []

    with book.transaction("bind"):
        book.bind(spell=Alpha, existence=Existence.many)
        assert book._spellbook_validation_required is True
        inside.append(_meld_on_another_thread(root, Alpha))

    assert len(inside) == 1 and WindowContract.LATE_BOUND_REFUSAL in inside[0], inside
    assert inside[0].startswith(f"raises {MeldExecutionError.__name__}")
    assert _meld_on_another_thread(root, Alpha) == "built Alpha"
