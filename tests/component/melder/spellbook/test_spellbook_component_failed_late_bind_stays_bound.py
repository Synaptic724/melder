"""
Component tests: a late bind whose compile fails stays bound and broken, and the call that bound it says so.

WHY THIS EXISTS. Story #362 (STORY-2026-12-09-late_bind_compile_after_commit, GitHub #362, under epic #209, where it
closes C6), the owner's decisions of 2026-12-09, patch late_bind_compile_after_commit_2026_12_09. Until 0.2.8327 a late
bind - a bind after its Book is conjured - ran its Phases 1-4 inside its bind window's commit, and a refused commit
undid the window (#330, 0.2.8316): every spell it bound left every registry. Now the bind window registers and commits,
and the compile runs right after, in the same call; a compile that fails undoes nothing. The spell stays registered and
broken, the call raises SpellbookValidationError whose first line says so, and the agent fixes the cause or
`cleanup_spell`s the spell and binds it again. The late-bind marks stay on until the compile has run, so another
thread's meld that reaches the spell is refused until then, exactly as before.

These are failing-first pins written on 0.2.8327, before the change: every test that names the new behaviour fails
there at its first assertion of it; the guards (a passing late bind, the marks during the compile, an in-window abort)
pass on both. The refusal trigger is HIDDEN_PROVIDER: `ServiceBuilder` is bound after conjure only under the spellframe
"spectrum", so the class lookup of `BrokenX(service_builder: ServiceBuilder)` reaches no provider bound bare; a second
trigger is SELF_DEPENDENCY. Each test runs in a fresh Aether with its own dynamic frame and creation caching off and
asserts through public calls; a thread a test starts is joined inside the test with a bound, and the test asserts that
it finished.
"""
import threading
from collections.abc import Iterator
from typing import Callable, ClassVar, List, Optional, Sequence

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class ServiceBuilder:
    """
    The provider `BrokenX` asks for by class.

    Contract:
        - Bound after conjure only under the spellframe "spectrum", a class lookup reaches no provider bound bare, so
          a late bind of BrokenX fails its compile with HIDDEN_PROVIDER.
        - Bound bare, it satisfies BrokenX.
    """


class BrokenX:
    """A late-bound spell whose compile fails (HIDDEN_PROVIDER) while ServiceBuilder is bound only under a frame."""

    def __init__(self, service_builder: ServiceBuilder) -> None:
        """
        Keep the injected provider.

        Args:
            service_builder (ServiceBuilder): The provider, injected by class lookup.
        """
        self.service_builder = service_builder


class GoodX:
    """A late-bound spell with no dependencies: its own structural phases always pass."""


class SelfDependent:
    """A late-bound spell whose constructor takes its own class: its compile fails with SELF_DEPENDENCY."""

    def __init__(self, other: "SelfDependent") -> None:
        """
        Keep the injected instance of its own class (never built: the compile refuses the spell).

        Args:
            other (SelfDependent): An instance of this class.
        """
        self.other = other


class NeedsBrokenX:
    """A consumer bound before conjure that asks for BrokenX by class, which the world binds late and broken."""

    def __init__(self, broken: BrokenX) -> None:
        """
        Keep the injected BrokenX.

        Args:
            broken (BrokenX): The provider, injected by class lookup.
        """
        self.broken = broken


class WindowAbort(Exception):
    """The error a window body raises to abort its own bind window (an in-window abort)."""


class LateBindContract:
    """
    The texts and the bound these tests rely on, kept on one class rather than at module scope.

    Contract:
        - BOUND_BROKEN: the words the first line of a failed late bind's error uses after the change.
        - REPORT_FIRST_LINE: the validation report's first line for BrokenX alone, which follows the first line.
        - HIDDEN_PROVIDER, SELF_DEPENDENCY: the failure codes as the report shows them.
        - LATE_BOUND_REFUSAL: the words of the meld gate's refusal of a spell another thread is late-binding.
        - JOIN_TIMEOUT_SECONDS: how long a test waits for a thread it started - a bound against a hang, not a timing
          check.
    """

    BOUND_BROKEN: ClassVar[str] = "is bound but broken"
    REPORT_FIRST_LINE: ClassVar[str] = "Spellbook validation failed. Broken spells: BrokenX."
    HIDDEN_PROVIDER: ClassVar[str] = "[HIDDEN_PROVIDER]"
    SELF_DEPENDENCY: ClassVar[str] = "[SELF_DEPENDENCY]"
    LATE_BOUND_REFUSAL: ClassVar[str] = "is being late-bound by another thread"
    JOIN_TIMEOUT_SECONDS: ClassVar[float] = 30.0


class MeldOnAnotherThread:
    """
    Run one `Conduit.meld` on a thread of its own and keep its outcome for the test's assertions.

    Contract:
        - `run_and_join()` starts the thread and joins it within `LateBindContract.JOIN_TIMEOUT_SECONDS`; it returns
          whether the thread finished, and every caller asserts that it did.
        - Records the object the meld built in `built`, or the meld refusal it raised in `error` - MeldExecutionError
          or SpellbookValidationError, the refusals these tests expect. Any other error escapes the thread, pytest
          reports it as an unhandled thread exception, and both fields stay None.
        - Owns only its thread; the conduit and the target are borrowed.

    Threading:
        `built` and `error` are written by the worker thread before it ends and read only after `run_and_join`
        returned True, so the join orders the write before the read. The thread is a daemon only so that a hang,
        which the test then reports, can never keep the interpreter alive.
    """

    def __init__(self, root: Conduit, target: type) -> None:
        """
        Prepare the thread without starting it.

        Args:
            root (Conduit): The conduit to meld through (borrowed).
            target (type): The class to meld.
        """
        self._root = root
        self._target = target
        self.built: Optional[object] = None
        self.error: Optional[RuntimeError] = None
        self._thread = threading.Thread(target=self._meld, name=f"meld-{target.__name__}", daemon=True)

    def _meld(self) -> None:
        """
        The thread body: meld the target once and record the result or the expected refusal.

        Returns:
            None.
        """
        try:
            self.built = self._root.meld(self._target)
        except (MeldExecutionError, SpellbookValidationError) as error:
            self.error = error

    def run_and_join(self) -> bool:
        """
        Start the thread and wait for it within the bound.

        Returns:
            bool: True when the thread finished within `LateBindContract.JOIN_TIMEOUT_SECONDS`.
        """
        self._thread.start()
        self._thread.join(timeout=LateBindContract.JOIN_TIMEOUT_SECONDS)
        return not self._thread.is_alive()

    def describe(self) -> str:
        """
        Name the outcome for an assertion message.

        Returns:
            str: "built <Type>", "raises <ErrorType>: <first line of its text>" or "no outcome recorded".
        """
        if self.error is not None:
            lines = str(self.error).splitlines()
            return f"raises {type(self.error).__name__}: {lines[0] if lines else ''}"
        if self.built is not None:
            return f"built {type(self.built).__name__}"
        return "no outcome recorded"


@pytest.fixture(autouse=True)
def reset_aether_for_failed_late_bind() -> Iterator[None]:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.

    Contract:
        - Resets before and after, so no frame, Book, pool or claim leaks between tests.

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


def _conjure_with_hidden_provider(book: Spellbook, name: str) -> Conduit:
    """
    Purpose:
        Conjure `book` dynamic, then bind ServiceBuilder late only under the spellframe "spectrum": the world in which
        a late bind of BrokenX fails its compile with HIDDEN_PROVIDER.

    Args:
        book (Spellbook): A Book from `_book`, holding what the test binds before conjure.
        name (str): The root conduit's name.

    Returns:
        Conduit: The root conduit.
    """
    root = book.conjure(dynamic=True, name=name)
    book.bind(spell=ServiceBuilder, existence=Existence.many, spellframe="spectrum", binding_name="ServiceBuilder")
    return root


def _first_line(error: BaseException) -> str:
    """
    Purpose:
        Return the first line of an error's message.

    Args:
        error (BaseException): The error.

    Returns:
        str: Its message's first line, or "" for an empty message.
    """
    lines = str(error).splitlines()
    return lines[0] if lines else ""


def _named(spell_name: str, spell_id: str) -> str:
    """
    Purpose:
        Return how the first line of a failed late bind's error names one spell.

    Args:
        spell_name (str): The spell's name.
        spell_id (str): Its spell_id.

    Returns:
        str: "'<Name>' (spell_id <id>)".
    """
    return f"'{spell_name}' (spell_id {spell_id})"


def _broken_ids(error: SpellbookValidationError) -> List[str]:
    """
    Purpose:
        Return the spell_ids of the spells a SpellbookValidationError names, from its public `broken_spells`.

    Args:
        error (SpellbookValidationError): The error.

    Returns:
        List[str]: The spell_ids, in the order the error holds the spells.
    """
    return [spell.spell_id for spell in error.broken_spells]


def _meld_outcome(root: Conduit, target: type) -> str:
    """
    Purpose:
        Meld `target` on this thread and name the outcome, so an assertion on it shows what happened instead.

    Contract:
        - Catches only the meld refusals these tests expect: MeldExecutionError and SpellbookValidationError. Anything
          else propagates.

    Args:
        root (Conduit): The conduit to meld through.
        target (type): The class to meld.

    Returns:
        str: "built <Type>" or "raises <ErrorType>".
    """
    try:
        built = root.meld(target)
    except (MeldExecutionError, SpellbookValidationError) as error:
        return f"raises {type(error).__name__}"
    return f"built {type(built).__name__}"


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


def test_late_bind_whose_compile_fails_stays_registered_and_its_bind_says_it_is_bound_but_broken() -> None:
    """
    Purpose:
        A late bind whose compile fails is not undone: BrokenX stays registered, and `bind` raises
        SpellbookValidationError whose first line says it is bound but broken, followed by the validation report.

    Contract:
        - The error's first line names "'BrokenX' (spell_id <id>)" and says it is bound but broken; the report's first
          line follows; HIDDEN_PROVIDER is in the text; `broken_spells` holds BrokenX alone.
        - BrokenX stays registered: `find_spell_by_spell_id` and `registered_spell_id` answer its spell_id.
        - A meld of BrokenX raises SpellbookValidationError (HIDDEN_PROVIDER).
        - On 0.2.8327 the bind was undone: BrokenX left every registry and the first line was the report's.

    Returns:
        None.
    """
    book = _book("stays-bound")
    root = _conjure_with_hidden_provider(book, "stays-bound-root")
    broken_id = Bind.spell_id_inspector(BrokenX)

    with pytest.raises(SpellbookValidationError) as failure:
        book.bind(spell=BrokenX, existence=Existence.many)

    assert _registered(book, BrokenX) is not None, "the failed late bind was undone: BrokenX left the Book"
    assert book.registered_spell_id(BrokenX) == broken_id
    first = _first_line(failure.value)
    assert _named("BrokenX", broken_id) in first and LateBindContract.BOUND_BROKEN in first, first
    assert str(failure.value).splitlines()[1] == LateBindContract.REPORT_FIRST_LINE
    assert LateBindContract.HIDDEN_PROVIDER in str(failure.value)
    assert _broken_ids(failure.value) == [broken_id]
    with pytest.raises(SpellbookValidationError) as meld_failure:
        root.meld(BrokenX)
    assert LateBindContract.HIDDEN_PROVIDER in str(meld_failure.value)


def test_retry_of_a_broken_late_bind_collides_and_ensure_bound_answers_it_found() -> None:
    """
    Purpose:
        The broken spell holds its spell_id until it is cleaned up: binding the same object again is refused as a
        collision, and `ensure_bound` answers it found.

    Contract:
        - After the failed late bind, a second `bind` of BrokenX raises SpellIdCollisionError carrying BrokenX's
          spell_id.
        - `ensure_bound(spell=BrokenX, ...)` returns (BrokenX's spell_id, False) and binds nothing.
        - On 0.2.8327 the failed bind was undone, so the retry failed its compile again (SpellbookValidationError).

    Returns:
        None.
    """
    book = _book("retry-collides")
    _conjure_with_hidden_provider(book, "retry-collides-root")
    broken_id = Bind.spell_id_inspector(BrokenX)
    with pytest.raises(SpellbookValidationError):
        book.bind(spell=BrokenX, existence=Existence.many)

    with pytest.raises(SpellIdCollisionError) as collision:
        book.bind(spell=BrokenX, existence=Existence.many)

    assert collision.value.spell_id == broken_id
    assert book.ensure_bound(spell=BrokenX, existence=Existence.many) == (broken_id, False)


def test_broken_late_bind_cleaned_up_binds_again_once_its_cause_is_fixed() -> None:
    """
    Purpose:
        The way out the error names: `cleanup_spell` the broken spell, fix the cause, bind it again.

    Contract:
        - The broken BrokenX is registered; `cleanup_spell` removes it.
        - With the framed ServiceBuilder disposed and ServiceBuilder bound bare, a bind of BrokenX returns its
          spell_id and a meld builds BrokenX with its ServiceBuilder.
        - On 0.2.8327 BrokenX was not registered after its failed bind, so there was nothing to clean up.

    Returns:
        None.
    """
    book = _book("cleanup-rebind")
    root = _conjure_with_hidden_provider(book, "cleanup-rebind-root")
    broken_id = Bind.spell_id_inspector(BrokenX)
    with pytest.raises(SpellbookValidationError):
        book.bind(spell=BrokenX, existence=Existence.many)

    broken = _registered(book, BrokenX)
    assert broken is not None, "the failed late bind was undone: BrokenX left the Book"
    root.cleanup_spell(spell=broken)
    framed = _registered(book, ServiceBuilder)
    assert framed is not None
    root.cleanup_spell(spell=framed)
    book.bind(spell=ServiceBuilder, existence=Existence.many)

    assert book.bind(spell=BrokenX, existence=Existence.many) == broken_id
    built = root.meld(BrokenX)
    assert isinstance(built, BrokenX)
    assert isinstance(built.service_builder, ServiceBuilder)


def test_self_dependent_late_bind_stays_registered_and_broken() -> None:
    """
    Purpose:
        A second failure kind: a late bind refused for SELF_DEPENDENCY stays registered and broken too.

    Contract:
        - `bind` raises SpellbookValidationError whose first line says SelfDependent is bound but broken, with
          SELF_DEPENDENCY in the report; SelfDependent stays registered and its meld raises SpellbookValidationError.
        - On 0.2.8327 the bind was undone.

    Returns:
        None.
    """
    book = _book("self-dependent")
    root = book.conjure(dynamic=True, name="self-dependent-root")

    with pytest.raises(SpellbookValidationError) as failure:
        book.bind(spell=SelfDependent, existence=Existence.many)

    assert _registered(book, SelfDependent) is not None, "the failed late bind was undone"
    assert LateBindContract.BOUND_BROKEN in _first_line(failure.value)
    assert LateBindContract.SELF_DEPENDENCY in str(failure.value)
    assert _meld_outcome(root, SelfDependent) == "raises SpellbookValidationError"


def test_bind_block_with_one_broken_spell_keeps_both_bound_and_its_exit_names_the_broken_one() -> None:
    """
    Purpose:
        In a `with book.transaction("bind")` block the window commits whole and the compile after it judges each spell:
        the good one is bound and melds, the broken one is bound and broken, and the block's exit names only it.

    Contract:
        - Binding GoodX then BrokenX in one block raises SpellbookValidationError at the block's exit, its first line
          naming BrokenX as bound but broken and `broken_spells` holding BrokenX alone.
        - Both stay registered; GoodX melds; BrokenX's meld raises SpellbookValidationError.
        - On 0.2.8327 the window was undone whole: neither spell stayed.

    Returns:
        None.
    """
    book = _book("bind-block")
    root = _conjure_with_hidden_provider(book, "bind-block-root")
    broken_id = Bind.spell_id_inspector(BrokenX)

    with pytest.raises(SpellbookValidationError) as failure:
        with book.transaction("bind"):
            book.bind(spell=GoodX, existence=Existence.many)
            book.bind(spell=BrokenX, existence=Existence.many)

    assert _registered(book, GoodX) is not None, "the window was undone: GoodX left the Book"
    assert _registered(book, BrokenX) is not None, "the window was undone: BrokenX left the Book"
    assert _named("BrokenX", broken_id) in _first_line(failure.value)
    assert "GoodX" not in _first_line(failure.value)
    assert _broken_ids(failure.value) == [broken_id]
    assert _meld_outcome(root, GoodX) == "built GoodX"
    assert _meld_outcome(root, BrokenX) == "raises SpellbookValidationError"


def test_spell_the_binding_thread_compiled_broken_in_its_window_is_reported_and_stays_bound() -> None:
    """
    Purpose:
        A spell the binding thread melded inside its own window - which compiled it, broken - is reported by the
        window's end like a spell the compile after the commit finds broken, and stays bound.

    Contract:
        - Inside the block, the binding thread's meld of BrokenX raises SpellbookValidationError (it compiles it).
        - The block's exit raises SpellbookValidationError whose first line says BrokenX is bound but broken.
        - BrokenX stays registered.
        - On 0.2.8327 the commit refused the window and undid it.

    Returns:
        None.
    """
    book = _book("compiled-in-window")
    root = _conjure_with_hidden_provider(book, "compiled-in-window-root")
    inside: List[str] = []

    with pytest.raises(SpellbookValidationError) as failure:
        with book.transaction("bind"):
            book.bind(spell=BrokenX, existence=Existence.many)
            inside.append(_meld_outcome(root, BrokenX))

    assert inside == ["raises SpellbookValidationError"]
    assert _registered(book, BrokenX) is not None, "the window was undone: BrokenX left the Book"
    assert LateBindContract.BOUND_BROKEN in _first_line(failure.value)


def test_another_threads_meld_is_refused_while_the_compile_runs_and_meets_the_verdict_after_it() -> None:
    """
    Purpose:
        The late-bind marks stay on until the compile after the commit has run: another thread's meld of a late-bound
        spell is refused during the compile, and after it meets the verdict - built when the spell passed, the
        validation error when it is broken.

    Contract:
        - A wrapper around the Book's structural-phase runner melds GoodX on another thread before the phases run; that
          meld raises MeldExecutionError "... is being late-bound by another thread ...". This is a guard: it holds on
          0.2.8327, whose commit ran the same runner with the marks on.
        - After `bind` returns, another thread's meld of GoodX builds it.
        - After BrokenX's failed bind, another thread's meld of BrokenX raises SpellbookValidationError, not the
          late-bind refusal (its marks are off); on 0.2.8327 BrokenX was undone and the meld found no spell.

    Returns:
        None.
    """
    book = _book("marks-hold")
    root = _conjure_with_hidden_provider(book, "marks-hold-root")
    during: List[str] = []
    real_runner: Callable[[Spellbook, Sequence[Spell]], None] = Spellbook._run_post_conjure_structural_phases

    def _runner_that_melds_first(self: Spellbook, spells: Sequence[Spell]) -> None:
        """Meld GoodX on another thread while the marks are on, then run the real phases."""
        if any(spell.spell_name == "GoodX" for spell in spells) and not during:
            other = MeldOnAnotherThread(root, GoodX)
            assert other.run_and_join(), "the other thread's meld did not finish"
            during.append(other.describe())
        real_runner(self, spells)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Spellbook, "_run_post_conjure_structural_phases", _runner_that_melds_first)
        book.bind(spell=GoodX, existence=Existence.many)

    assert len(during) == 1 and LateBindContract.LATE_BOUND_REFUSAL in during[0], during
    after_good = MeldOnAnotherThread(root, GoodX)
    assert after_good.run_and_join(), "the other thread's meld did not finish"
    assert after_good.describe() == "built GoodX"

    with pytest.raises(SpellbookValidationError):
        book.bind(spell=BrokenX, existence=Existence.many)
    after_broken = MeldOnAnotherThread(root, BrokenX)
    assert after_broken.run_and_join(), "the other thread's meld did not finish"
    assert isinstance(after_broken.error, SpellbookValidationError), after_broken.describe()


def test_late_bind_whose_compile_passes_melds_as_before() -> None:
    """
    Purpose:
        Guard: a late bind whose compile passes returns its spell_id and melds, as before the change.

    Returns:
        None.
    """
    book = _book("passing-late-bind")
    root = _conjure_with_hidden_provider(book, "passing-late-bind-root")

    assert book.bind(spell=GoodX, existence=Existence.many) == Bind.spell_id_inspector(GoodX)
    assert _meld_outcome(root, GoodX) == "built GoodX"


def test_in_window_abort_keeps_its_spells_bound_and_compiles_nothing() -> None:
    """
    Purpose:
        Guard: a window whose body raises aborts; nothing is compiled or undone, its spells stay bound, and the body's
        error propagates unchanged.

    Contract:
        - The block raises WindowAbort, not SpellbookValidationError, although BrokenX would fail its compile.
        - Both GoodX and BrokenX stay registered; GoodX melds.

    Returns:
        None.
    """
    book = _book("in-window-abort")
    root = _conjure_with_hidden_provider(book, "in-window-abort-root")

    with pytest.raises(WindowAbort):
        with book.transaction("bind"):
            book.bind(spell=GoodX, existence=Existence.many)
            book.bind(spell=BrokenX, existence=Existence.many)
            raise WindowAbort("abort the window")

    assert _registered(book, GoodX) is not None
    assert _registered(book, BrokenX) is not None
    assert _meld_outcome(root, GoodX) == "built GoodX"


def test_consumer_of_a_broken_late_bound_spell_is_refused_and_never_built() -> None:
    """
    Purpose:
        Pin what a consumer meets when the spell it waited for arrives broken: its meld is refused with
        SpellbookValidationError, and nothing is built from the broken spell.

    Contract:
        - NeedsBrokenX is bound and conjured while no BrokenX exists (an unresolved input); BrokenX is then bound late
          and fails its compile.
        - A meld of NeedsBrokenX raises SpellbookValidationError (measured on 0.2.8328: "Spellbook validation
          failed. The dependency graph has errors."); on 0.2.8327 BrokenX was undone and the meld raised
          UnresolvedInputError.

    Returns:
        None.
    """
    book = _book("broken-consumer")
    book.bind(spell=NeedsBrokenX, existence=Existence.many)
    root = _conjure_with_hidden_provider(book, "broken-consumer-root")
    with pytest.raises(SpellbookValidationError):
        book.bind(spell=BrokenX, existence=Existence.many)

    assert _meld_outcome(root, NeedsBrokenX) == "raises SpellbookValidationError"


def test_broken_late_bind_melds_once_its_cause_is_fixed_without_binding_it_again() -> None:
    """
    Purpose:
        The other way out the error names: fix the cause, and the broken spell melds - no `cleanup_spell`, no rebind.

    Contract:
        - After BrokenX's failed late bind, the framed ServiceBuilder is disposed and ServiceBuilder is bound bare; the
          bare bind announces the address BrokenX's refused socket watches, so BrokenX's next meld checks it again.
        - That meld builds BrokenX with its ServiceBuilder, and BrokenX keeps its spell_id.
        - On 0.2.8327 BrokenX was undone, so there was nothing to meld.

    Returns:
        None.
    """
    book = _book("fix-the-cause")
    root = _conjure_with_hidden_provider(book, "fix-the-cause-root")
    with pytest.raises(SpellbookValidationError):
        book.bind(spell=BrokenX, existence=Existence.many)
    assert _registered(book, BrokenX) is not None, "the failed late bind was undone: BrokenX left the Book"

    framed = _registered(book, ServiceBuilder)
    assert framed is not None
    root.cleanup_spell(spell=framed)
    book.bind(spell=ServiceBuilder, existence=Existence.many)

    built = root.meld(BrokenX)
    assert isinstance(built, BrokenX)
    assert isinstance(built.service_builder, ServiceBuilder)
    assert book.registered_spell_id(BrokenX) == Bind.spell_id_inspector(BrokenX)
