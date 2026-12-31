"""
Component: a check that is running never meets a spell that another thread is retiring (GitHub #391; 0.2.8351).

A check runs at a bind after conjure, at the first meld of a spell and in `validate_resolution()`. It goes over a copy
of the Book's spells, so nobody can change the list under it. The spells in that copy are the live ones, though. Until
0.2.8350 `cleanup_spell` took its spell off every list and deleted the spell's fields at once. A check that had made its
copy a moment before then read a field that was gone, and a bind or a first meld that had nothing to do with the spell
failed. A check of the whole Book reads the lists several times, so a spell that left them in between made it fail too.
Now a cleanup lets a check of the whole Book end before it takes its spell off the lists, and the other checks before it
takes the spell apart.

The tests put the cleanup at exactly that moment: a Book's map stands in that tells when a walk has made its copy, and
another thread cleans up a spell that nobody uses there. They do so at each walk that the call makes, whichever those
are. The other tests hold one check where it is, and look at who waits and who doesn't.
"""
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Callable, Dict, ItemsView, Iterator, KeysView, List, Optional, Protocol, Tuple, TypeVar, ValuesView

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from melder.utilities.logger.safe_logger import SafeLogger
from melder.utilities.synchronization.running_checks import RunningChecks
from tests._codegen_system_support import create_enabled_nexus, reset_runtime_singletons

KeyT = TypeVar("KeyT")
ResultT = TypeVar("ResultT")


class Early:
    """Bound before conjure. It takes any name."""

    def __init__(self, **values: object) -> None:
        """
        Keep what it is given.

        Args:
            values: Whatever the meld overrides.
        """
        self.values = values


class Unused:
    """Bound after conjure. Nothing uses it, and it is the one that gets cleaned up."""


class UnusedNext:
    """The version that `Unused`'s index is notched to."""


class UnusedToo:
    """Bound after conjure. Nothing uses it, and it stays."""


class Late:
    """Bound after conjure, and under test there. It takes any name."""

    def __init__(self, **values: object) -> None:
        """
        Keep what it is given.

        Args:
            values: Whatever the meld overrides.
        """
        self.values = values


class EarlyChild(Early):
    """Its published record names `Early` as its base."""


class Missing:
    """Nobody binds it."""


class Needy:
    """Needs an input that nothing provides."""

    def __init__(self, missing: Missing) -> None:
        """
        Keep the input.

        Args:
            missing: What nothing provides.
        """
        self.missing = missing


class Greeter(Protocol):
    """What `Speaker` needs."""

    def greet(self) -> str:
        """Return a greeting."""
        ...


class English:
    """The Greeter that is there first."""

    def greet(self) -> str:
        """Return the greeting."""
        return "hello"


class EnglishTwo:
    """The version that `English`'s index is notched to."""

    def greet(self) -> str:
        """Return the greeting."""
        return "hello again"


class Speaker:
    """Needs a Greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter.

        Args:
            greeter: What the Book provides.
        """
        self.greeter = greeter


class Show:
    """Needs a Speaker."""

    def __init__(self, speaker: Speaker) -> None:
        """
        Keep the speaker.

        Args:
            speaker: What the Book provides.
        """
        self.speaker = speaker


def _on_another_thread(work: Callable[[], ResultT]) -> Future[ResultT]:
    """
    Run something on a thread of its own.

    Args:
        work: What to run.

    Returns:
        Future[ResultT]: Its result, or the error that it raised.
    """
    pool = ThreadPoolExecutor(max_workers=1)
    started = pool.submit(work)
    pool.shutdown(wait=False)
    return started


class _TellsWhenCopied(Dict[KeyT, Spell]):
    """
    One of a Book's maps, which tells when somebody has copied it.

    Contract:
        - `copy()`, `items()`, `values()` and `keys()` answer from a copy, and call `copied` once that copy is made.
          So a test can let another thread act between a walk's copy and its first read.
        - Everything else is the dict's own.
    """

    def __init__(self, source: Dict[KeyT, Spell], copied: Callable[[], None]) -> None:
        """
        Take over what `source` holds.

        Args:
            source: The Book's own map.
            copied: Called after each copy, on the thread that made it.
        """
        super().__init__(source)
        self._copied = copied

    def copy(self) -> Dict[KeyT, Spell]:
        """Return a plain copy, and tell."""
        taken = dict(dict.items(self))
        self._copied()
        return taken

    def items(self) -> ItemsView[KeyT, Spell]:
        """Return the items of a copy, and tell."""
        return self.copy().items()

    def values(self) -> ValuesView[Spell]:
        """Return the values of a copy, and tell."""
        return self.copy().values()

    def keys(self) -> KeysView[KeyT]:
        """Return the keys of a copy, and tell."""
        return self.copy().keys()


class _TellsWhenAsked(RunningChecks):
    """
    The frame's count of running checks, which also tells when a cleanup asks whether it has to wait.

    Contract:
        - `asked` is set, and the deadline kept, before each wait.
        - `after_the_first_wait` runs on the cleanup's thread, once that wait is over and no list has changed yet.
    """

    __slots__ = RunningChecks.__slots__ + ["asked", "deadlines", "after_the_first_wait"]

    def __init__(self) -> None:
        """Start with no check running, and nobody asking."""
        super().__init__()
        self.asked = threading.Event()
        self.deadlines: List[float] = []
        self.after_the_first_wait: Callable[[], None] = lambda: None

    def wait_for_earlier(self, *, until: float, whole_book_only: bool = False) -> bool:
        """
        Tell, and then do what the frame's own count does.

        Args:
            until: The moment at which to stop waiting.
            whole_book_only: True to wait only for checks of the whole Book.

        Returns:
            bool: False when a check was still running at `until`.
        """
        self.deadlines.append(until)
        self.asked.set()
        ended = super().wait_for_earlier(until=until, whole_book_only=whole_book_only)
        if len(self.deadlines) == 1:
            self.after_the_first_wait()
        return ended


class _World:
    """
    One dynamic frame with caching off: a root with spells that nobody uses, and a scope below it.

    Contract:
        - `watch(...)` counts the walks over the Book's spells from then on, and acts at the one with the given number:
          another thread cleans up `Unused`, or the walk is held there until `let_go()`.
        - The checks run on one worker, so the same call makes the same walks in the same order every time.
    """

    def __init__(self, *, published: bool = False) -> None:
        """
        Put the telling maps in place before anything keeps a reference to the Book's own, then bind and conjure.

        Args:
            published: True to have the frame's spells published to Nexus.
        """
        self.walks = 0
        self.cleanup: Optional[Future[None]] = None
        self.meanwhile: Callable[[], None] = self.clean_up_unused
        self._cleaner: Optional[int] = None
        self.held = threading.Event()
        self._goes_on = threading.Event()
        self._watching = False
        self._strike_at: Optional[int] = None
        self._hold_at: Optional[int] = None
        self.book = self.new_book()
        self.checks = _TellsWhenAsked()
        self.book._aetheric_frame._running_checks = self.checks
        self.book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
            ai_native=published, rift_enabled=published,
        )
        self.early_id = self.book.bind(spell=Early, existence=Existence.many)
        self.root = self.book.conjure(name="checks-root")
        self.scope = self.root.create_lesser_conduit(name="scope")
        self.unused_id = self.root.bind(
            spell=Unused, spellframe="unused", binding_name="one", existence=Existence.many,
        )
        self.unused_too_id = self.root.bind(spell=UnusedToo, existence=Existence.many)

    def new_book(self) -> Spellbook:
        """
        Return a new Spellbook of the frame whose maps tell this world when they are copied.

        Returns:
            Spellbook: The Book, with nothing bound yet.
        """
        book = Spellbook(aetheric_frame="checks")
        book.get_configuration().set_property("phase_scheduler_workers_per_spellbook", 1)
        book._spell_id_pool = _TellsWhenCopied(book._spell_id_pool, self._on_copy)
        book._spells = _TellsWhenCopied(book._spells, self._on_copy)
        return book

    def watch(self, *, strike_at: Optional[int] = None, hold_at: Optional[int] = None) -> None:
        """
        Count walks from now on, and act at one of them.

        Args:
            strike_at: The number of the walk, from 0 on, at which another thread runs `meanwhile`.
            hold_at: The number of the walk at which its thread stops until `let_go()`.
        """
        self.checks.asked.clear()
        self._watching = True
        self._strike_at = strike_at
        self._hold_at = hold_at

    def stop_watching(self) -> None:
        """Let the walks go by again."""
        self._watching = False

    def let_go(self) -> None:
        """Let a held walk go on."""
        self._goes_on.set()

    def _on_copy(self) -> None:
        """A walk has made its copy: count it, and act when it is the one."""
        if not self._watching or threading.get_ident() == self._cleaner:
            return
        number = self.walks
        self.walks += 1
        if number == self._strike_at:
            self.start_cleanup()
        if number == self._hold_at:
            self.held.set()
            assert self._goes_on.wait(30), "nobody let the held walk go on"

    def start_cleanup(self) -> None:
        """
        Run `meanwhile` on another thread, and come back once it is done or is held back.

        A cleanup that nothing holds back is over a fraction of a millisecond after it has asked, so it gets 50 of them.
        """
        self.cleanup = _on_another_thread(self._run_meanwhile)
        limit = time.monotonic() + 5
        while not self.cleanup.done() and not self.checks.asked.is_set() and time.monotonic() < limit:
            time.sleep(0.0005)
        wait([self.cleanup], timeout=0.05)

    def _run_meanwhile(self) -> None:
        """Run `meanwhile`, and remember the thread, whose own walks don't count."""
        self._cleaner = threading.get_ident()
        self.meanwhile()

    def cleanup_waits(self) -> bool:
        """
        Tell whether the cleanup is held back, after it had the time to go on.

        Returns:
            bool: True while it is.
        """
        assert self.cleanup is not None, "the cleanup was never started"
        wait([self.cleanup], timeout=0.05)
        return not self.cleanup.done()

    def clean_up_unused(self) -> None:
        """Clean up `Unused`."""
        self.root.cleanup_spell(spell_id=self.unused_id)

    def stage_next_version(self) -> str:
        """
        Stage `UnusedNext` on `Unused`'s index.

        Returns:
            str: The staged version's spell_id.
        """
        index = self.root.get_spell_by_spell_id(self.unused_id, "checks").spell_index
        return self.root.bind_inactive(
            spell=UnusedNext, spell_index=index, spellframe="unused", binding_name="one", existence=Existence.many,
        )

    def assert_cleaned_up(self) -> None:
        """The cleanup has ended by itself, without an error, and its spell is gone."""
        assert self.cleanup is not None, "the cleanup was never started"
        self.cleanup.result(timeout=20)
        assert self.book.find_spell_by_spell_id(self.unused_id) is None


# A case: the call under test, and what has to work afterwards.
_Case = Tuple[Callable[[], object], Callable[[], object]]


def _bind(world: _World) -> _Case:
    """A bind after conjure."""
    return (
        lambda: world.root.bind(spell=Late, existence=Existence.many),
        lambda: world.scope.meld(Late, override={"marker": 1}),
    )


def _bind_beside_a_notch(world: _World) -> _Case:
    """A bind, while another thread notches an index to a new version and then cleans up the old one."""
    staged = world.stage_next_version()
    index = world.root.get_spell_by_spell_id(world.unused_id, "checks").spell_index

    def notch_and_clean_up() -> None:
        """Do what somebody does who has a better version."""
        world.root.notch_spell(spell_index=index, spell_id=staged)
        world.clean_up_unused()

    world.meanwhile = notch_and_clean_up
    return (
        lambda: world.root.bind(spell=Late, existence=Existence.many),
        lambda: (world.scope.meld(Late, override={"marker": 1}), world.scope.meld(spell_id=staged)),
    )


def _bind_in_a_borrowers_book(world: _World) -> _Case:
    """A bind in the Book of a borrower, while the lender cleans up what it lent."""
    book = world.new_book()
    book.bind(spell=EarlyChild, existence=Existence.many)
    borrower = book.conjure(name="borrower")
    borrower.link(world.root)
    borrower.add_spell_to_contract(
        spell=world.root.get_spell_by_spell_id(world.unused_id, "checks"), conduit=world.root, aetheric_frame="checks",
    )
    return (
        lambda: borrower.bind(spell=Late, existence=Existence.many),
        lambda: borrower.meld(Late, override={"marker": 1}),
    )


def _first_meld(world: _World) -> _Case:
    """The first meld of a spell that was bound after conjure, which runs its full check."""
    world.root.bind(spell=Late, existence=Existence.many)
    return (
        lambda: world.scope.meld(Late, override={"marker": 1}),
        lambda: world.scope.meld(Late, override={"marker": 2}),
    )


def _first_meld_after_a_conjure_from_the_cache(world: _World) -> _Case:
    """The first meld of a spell whose conjure came from the cache: only its plan is still owed."""
    spell = world.root.get_spell_by_spell_id(world.early_id, "checks")
    spell.resolution_complete = False
    spell.resolution_required = True
    return (
        lambda: world.scope.meld(Early, override={"marker": 1}),
        lambda: world.scope.meld(Early, override={"marker": 2}),
    )


def _meld_after_a_notch(world: _World) -> _Case:
    """A meld after a notch two steps below it: it checks its stale dependency again, and then the spell itself."""
    english_id = world.root.bind(
        spell=English, spellframe=Greeter, binding_name="english", existence=Existence.many,
    )
    world.root.bind(spell=Speaker, existence=Existence.many)
    world.root.bind(spell=Show, existence=Existence.many)
    assert isinstance(world.scope.meld(Show).speaker.greeter, English)
    index = world.root.get_spell_by_spell_id(english_id, "checks").spell_index
    staged = world.root.bind_inactive(
        spell=EnglishTwo, spell_index=index, spellframe=Greeter, binding_name="english", existence=Existence.many,
    )
    world.root.notch_spell(spell_index=index, spell_id=staged)

    def meld() -> None:
        """Build a Show with the new version."""
        assert isinstance(world.scope.meld(Show).speaker.greeter, EnglishTwo)

    return meld, meld


def _check_of_the_whole_book(world: _World) -> _Case:
    """A check of the whole Book, with a spell in it that is bound and not melded yet."""
    world.root.bind(spell=Late, existence=Existence.many)

    def check() -> None:
        """Run it, and look at what it found."""
        assert world.root.validate_resolution().list_diagnostics() == []

    return check, lambda: (world.scope.meld(Late, override={"marker": 1}), world.scope.meld(UnusedToo))


def _look_in_another_book(world: _World) -> _Case:
    """A root that looks for a class which another root's Book has bound."""
    book = world.new_book()
    book.bind(spell=EarlyChild, existence=Existence.many)
    other = book.conjure(name="other")

    def look() -> None:
        """Find it."""
        assert other.inspect_spell(UnusedToo, "checks") == world.unused_too_id

    return look, look


def _error_about_a_missing_input(world: _World) -> _Case:
    """A meld that lacks an input. Its error looks through the Book for spells that could have provided it."""
    world.root.bind(spell=Needy, existence=Existence.many)

    def meld() -> None:
        """The error names the input, and no other error takes its place."""
        try:
            world.scope.meld(Needy)
        except UnresolvedInputError as error:
            assert "missing" in str(error)
        else:
            raise AssertionError("nothing provides the input, and the meld went through")

    meld()
    return meld, meld


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def _failures_beside_each_walk(prepare: Callable[[_World], _Case], *, published: bool = False) -> List[str]:
    """
    Run a call once for each walk that it makes over the Book's spells, and strike at that walk.

    Args:
        prepare: Sets a world up, and returns the call and what has to work afterwards.
        published: True to have the frame's spells published to Nexus.

    Returns:
        List[str]: One line for each time that the call, or what has to work afterwards, failed.
    """

    def new_world() -> _World:
        """Start afresh."""
        reset_runtime_singletons()
        if published:
            create_enabled_nexus()
        return _World(published=published)

    world = new_world()
    call, _ = prepare(world)
    world.watch()
    call()
    walks = world.walks
    assert walks > 0, "the call made no walk, so there was nothing to test"

    failures: List[str] = []
    for number in range(walks):
        world = new_world()
        call, afterwards = prepare(world)
        world.watch(strike_at=number)
        for name, step in (("the call", call), ("afterwards", afterwards)):
            error = _on_another_thread(step).exception(timeout=60)
            if error is not None:
                failures.append(f"walk {number}, {name}: {type(error).__name__}: {error}"[:220])
            world.stop_watching()
        world.assert_cleaned_up()
    return failures


@pytest.mark.parametrize("prepare", [
    _bind,
    _bind_beside_a_notch,
    _bind_in_a_borrowers_book,
    _first_meld,
    _first_meld_after_a_conjure_from_the_cache,
    _meld_after_a_notch,
    _check_of_the_whole_book,
])
def test_a_cleanup_beside_a_check_disturbs_nobody(prepare: Callable[[_World], _Case]) -> None:
    """At each walk of a check, another thread retires a spell that nobody uses. The check and what follows succeed."""
    assert _failures_beside_each_walk(prepare) == []


@pytest.mark.parametrize("prepare", [_look_in_another_book, _error_about_a_missing_input])
def test_a_cleanup_beside_a_read_outside_a_check_disturbs_nobody(prepare: Callable[[_World], _Case]) -> None:
    """The reads outside a check go over a copy of the Book's spells as well, and get the same answer."""
    assert _failures_beside_each_walk(prepare) == []


def test_a_cleanup_beside_a_bind_that_nexus_publishes_disturbs_nobody() -> None:
    """In a published frame a bind also looks for the bases of its class, over a copy of the Book's spells."""
    assert _failures_beside_each_walk(_bind, published=True) == []


class _HeldBind:
    """A bind of `Late` on a thread of its own, which is held inside its check with its copy made."""

    def __init__(self, world: _World) -> None:
        """
        Start the bind, and come back once it is held.

        Args:
            world: The world to bind in.
        """
        self._world = world
        world.watch(hold_at=0)
        self._bind = _on_another_thread(lambda: world.root.bind(spell=Late, existence=Existence.many))
        assert world.held.wait(20), "the bind never got to its check"
        world.stop_watching()

    def finish(self) -> Optional[BaseException]:
        """
        Let the bind go on, and wait until it has ended.

        Returns:
            Optional[BaseException]: The error that it raised, or None.
        """
        self._world.let_go()
        return self._bind.exception(timeout=20)


def test_nobody_waits_for_a_cleanup_that_waits() -> None:
    """While a cleanup waits for one check, binds and melds go through, and a check of the Book takes its turn."""
    world = _World()
    warm = world.scope.meld(Early, override={"marker": 0})
    held = _HeldBind(world)
    world.start_cleanup()
    assert world.cleanup_waits(), "the cleanup didn't wait for the check"

    assert world.scope.meld(Early, override={"marker": 1}) is not warm
    assert isinstance(world.scope.meld(UnusedToo), UnusedToo)
    child_id = world.root.bind(spell=EarlyChild, existence=Existence.many)
    assert isinstance(world.scope.meld(spell_id=child_id), EarlyChild)
    # A check of the Book takes its turn after the late bind's check (GitHub #531), and doesn't wait for the cleanup.
    checking = _on_another_thread(world.root.validate_resolution)
    assert world.cleanup_waits(), "the cleanup went on before the check had ended"

    assert held.finish() is None
    assert checking.exception(timeout=20) is None
    world.assert_cleaned_up()


def test_a_check_that_begins_before_the_spell_leaves_the_lists_is_waited_for_too() -> None:
    """It wasn't running at the cleanup's first wait, and still has the spell in its copy."""
    world = _World()
    held: List[_HeldBind] = []
    world.checks.after_the_first_wait = lambda: held.append(_HeldBind(world))

    world.start_cleanup()
    assert world.held.wait(20), "the bind never got to its check"
    assert world.cleanup_waits(), "the cleanup took the spell apart beside the check"

    assert held[0].finish() is None
    world.assert_cleaned_up()


def test_staging_and_moving_a_version_dont_wait_for_a_running_check() -> None:
    """Only a cleanup waits: `bind_inactive` ends an index of its own on the way, and an index move can, too."""
    world = _World()
    held = _HeldBind(world)

    staged = world.stage_next_version()
    index = world.root.get_spell_by_spell_id(world.unused_id, "checks").spell_index
    world.root.remove_from_spell_index(spell_id=staged, source_index=index)
    world.root.add_to_spell_index(spell_id=staged, target_index=index)

    assert not world.checks.asked.is_set()
    assert held.finish() is None


def test_a_cleanup_goes_on_with_a_warning_when_a_check_never_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    """The wait has a limit. After it the spell is retired all the same, and the log says so. The check fails then."""
    monkeypatch.setattr(RunningChecks, "WAIT_SECONDS", 0.2)
    warnings: List[str] = []
    monkeypatch.setattr(SafeLogger, "warning", lambda _, message, *args, **kwargs: warnings.append(message))
    world = _World()
    held = _HeldBind(world)

    world.root.cleanup_spell(spell_id=world.unused_id)

    assert world.book.find_spell_by_spell_id(world.unused_id) is None
    assert [line for line in warnings if world.unused_id in line and "went ahead after 0.2 s" in line]
    assert held.finish() is not None, "the check went over a spell that was taken apart, and didn't notice"


def test_both_waits_of_a_cleanup_share_one_deadline() -> None:
    """A cleanup waits before the lists and before it takes the spell apart, and never longer than the limit."""
    world = _World()

    world.clean_up_unused()

    first, second = world.checks.deadlines
    assert first == second


def test_a_cleanup_from_inside_a_check_doesnt_wait_for_itself() -> None:
    """A hook can clean a spell up on the very thread that runs a check. It would wait for its own check for ever."""
    world = _World()

    with world.checks.registered(whole_book=True):
        world.clean_up_unused()

    assert world.book.find_spell_by_spell_id(world.unused_id) is None


def test_a_frame_ends_its_count_of_checks() -> None:
    """The frame owns the count, and cleans it up with itself."""
    world = _World()
    frame = Aether().find_frame("checks")
    assert frame is not None

    frame.cleanup()

    assert world.checks.cleaned
