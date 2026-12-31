"""
Component: a conduit that ends for good ends the spell spaces that other threads hold (wave 2 of #497; #474, 0.2.8357).

Until 0.2.8356 the end of a conduit knew only the spaces of its own thread and those made by `create_spellspace()`. The
objects in the others were closed when their thread left the block, long after the conduit, and a meld in between
failed with an internal AttributeError.

What the owner decided on 2026-12-29: a conduit that ends for good closes the spell spaces that other threads hold, and
a later use raises. Those of a child that goes back to its pool end when their thread leaves them.
"""
import threading
from typing import Any, Callable, ClassVar, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.spell_space.spell_space import SpellSpace
from melder.utilities.custom_exceptions.spell_space_scope_error import SpellSpaceScopeError
from tests._threads_beside_changes_support import Threads, new_book, reset_aether, wait_until


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    PerSpace.closed.clear()
    PerSpace.on_dispose = staticmethod(lambda: None)
    yield
    reset_aether()


class PerSpace:
    """
    One object for each space.

    Contract:
        - `closed` holds every object that was closed, once for each time.
        - `on_dispose` is what a test wants to happen while one is being closed.
    """

    closed: ClassVar[List[PerSpace]] = []
    on_dispose: ClassVar[Callable[[], None]] = staticmethod(lambda: None)

    def dispose(self) -> None:
        """Note that this object was closed."""
        type(self).closed.append(self)
        type(self).on_dispose()


class Plain:
    """A new object at each meld, with nothing to close."""


class Request:
    """
    A thread that works in a spell space of a conduit, step by step.

    Contract:
        - Opens the space and melds `PerSpace` in it, and then waits for `go_on()`.
        - Then runs `then(space)`, if there is one, and leaves the block.
    """

    def __init__(self, conduit: Conduit, threads: Threads, name: str = "request") -> None:
        """
        Open the space on a thread of its own, and wait until it's in use.

        Args:
            conduit: The conduit whose space it is.
            threads: The test's threads.
            name: The thread's name.
        """
        self._conduit = conduit
        self._opened, self._go_on = threading.Event(), threading.Event()
        self.then: Callable[[SpellSpace], object] = lambda space: None
        self.space: SpellSpace
        self.melded: PerSpace
        self.thread: threading.Thread = threads.start(self._run, name)
        assert self._opened.wait(10)

    def _run(self) -> None:
        """Work in the space."""
        with self._conduit.enter_spellspace() as space:
            self.space = space
            self.melded = space.meld("PerSpace")
            self._opened.set()
            assert self._go_on.wait(10)
            self.then(space)

    def go_on(self) -> None:
        """Let the thread do its step and leave the space, and wait for that."""
        self._go_on.set()
        self.thread.join(10)
        assert not self.thread.is_alive()


def _root(frame: str, dynamic: bool = True) -> Conduit:
    """
    Conjure a root that knows `PerSpace` and `Plain`.

    Args:
        frame: The frame's name.
        dynamic: Whether its world can change while it runs.

    Returns:
        Conduit: The root.
    """
    book = new_book(frame, disposal=["dispose"])
    book.bind(spell=PerSpace, existence="unique_per_spell_space", permissions="create")
    book.bind(spell=Plain, existence="many", permissions="create")
    return book.conjure(dynamic=dynamic, name="root")


@pytest.mark.parametrize("dynamic", [True, False])
def test_the_objects_of_another_threads_space_are_closed_when_the_conduit_has_ended(dynamic: bool) -> None:
    """They're closed when `cleanup()` returns, once, and the thread leaves its block without an error."""
    root = _root("closed-in-time", dynamic)
    with Threads() as threads:
        requests = [Request(root, threads, f"request-{number}") for number in range(3)]
        root.cleanup()
        assert set(PerSpace.closed) == {request.melded for request in requests}
        for request in requests:
            request.go_on()

    assert len(PerSpace.closed) == 3, "each is closed once"
    assert all(request.space.cleaned for request in requests)


@pytest.mark.parametrize("dynamic", [True, False])
@pytest.mark.parametrize("use", [
    lambda space: space.meld("PerSpace"),
    lambda space: space.meld(spell=Plain),
    lambda space: space.meld(spell_id="0" * 64),
    lambda space: space.meld(spell_index_id="unknown"),
    lambda space: space.purge("PerSpace"),
], ids=["by name", "by class", "by id", "by index id", "purge"])
def test_a_later_use_of_the_space_says_that_it_has_ended(use: Callable[[SpellSpace], object], dynamic: bool) -> None:
    """Whatever the thread asks for, it hears that the space has ended and why, and not an internal error."""
    root = _root("later-use", dynamic)
    heard: List[str] = []

    def _use(space: SpellSpace) -> None:
        """Use the space after its conduit has ended."""
        with pytest.raises(SpellSpaceScopeError) as refusal:
            use(space)
        heard.append(str(refusal.value))

    with Threads() as threads:
        request = Request(root, threads)
        request.then = _use
        root.cleanup()
        request.go_on()

    assert len(heard) == 1 and "has ended, because the conduit that it belongs to was cleaned up" in heard[0]


def test_nested_spaces_of_another_thread_all_end() -> None:
    """The inner and the outer space are both closed, and both blocks can be left."""
    root = _root("nested")
    opened, go_on = threading.Event(), threading.Event()
    melded: List[Any] = []

    def _nested() -> None:
        """Open two spaces, one in the other."""
        with root.enter_spellspace() as outer:
            melded.append(outer.meld("PerSpace"))
            with root.enter_spellspace() as inner:
                melded.append(inner.meld("PerSpace"))
                opened.set()
                assert go_on.wait(10)

    with Threads() as threads:
        threads.start(_nested)
        assert opened.wait(10)
        root.cleanup()
        assert set(PerSpace.closed) == set(melded)
        go_on.set()

    assert len(PerSpace.closed) == 2


def test_the_spaces_of_the_ending_thread_and_the_manual_ones_end_as_before() -> None:
    """The conduit ends its own thread's space and one made by `create_spellspace()`, each once."""
    root = _root("own-and-manual")
    manual = root.create_spellspace()
    objects = {manual.meld("PerSpace")}
    with root.enter_spellspace() as space:
        objects.add(space.meld("PerSpace"))
        root.cleanup()
        assert set(PerSpace.closed) == objects

    assert len(PerSpace.closed) == 2
    assert manual.cleaned


def test_a_scope_that_ends_for_good_ends_them_and_its_root_goes_on() -> None:
    """A child that is torn down for good ends its spaces. The spaces of the root are left alone."""
    root = _root("scope-for-good")
    scope = root.create_lesser_conduit(name="scope")
    with Threads() as threads:
        in_scope, in_root = Request(scope, threads, "scope"), Request(root, threads, "root")
        in_root.then = lambda space: space.meld("Plain")
        scope.permanent_cleanup()
        assert PerSpace.closed == [in_scope.melded]
        in_scope.go_on()
        in_root.go_on()

    assert PerSpace.closed == [in_scope.melded, in_root.melded]


def test_a_scope_that_goes_back_to_its_pool_leaves_them_to_their_thread() -> None:
    """Its objects are closed when the thread leaves the block, and until then the space still melds."""
    root = _root("scope-to-its-pool")
    scope = root.create_lesser_conduit()
    with Threads() as threads:
        request = Request(scope, threads)
        request.then = lambda space: space.meld("Plain")
        scope.cleanup()
        assert PerSpace.closed == []
        request.go_on()

    assert PerSpace.closed == [request.melded]


def test_a_thread_that_leaves_its_space_while_the_conduit_closes_it_closes_nothing_twice() -> None:
    """The conduit is in the middle of closing the object when the thread leaves. The thread waits, and finishes."""
    root = _root("leaves-meanwhile")
    closing, go_on = threading.Event(), threading.Event()

    def _hold() -> None:
        """Hold the conduit while it closes the object."""
        closing.set()
        assert go_on.wait(10)

    with Threads() as threads:
        request = Request(root, threads)
        PerSpace.on_dispose = staticmethod(_hold)
        end = threads.start(root.cleanup, "end")
        assert closing.wait(10)
        request._go_on.set()
        request.thread.join(0.1)
        go_on.set()
        end.join(10)
        request.thread.join(10)

    assert PerSpace.closed == [request.melded]
    assert request.space.cleaned and root.cleaned


def test_an_object_that_was_being_built_when_the_conduit_ended_is_closed_too() -> None:
    """A scope that ends for good doesn't wait for the meld. Its object is closed when the thread leaves the space."""
    building, go_on = threading.Event(), threading.Event()

    class SlowPerSpace(PerSpace):
        """Its constructor waits for the test."""

        def __init__(self) -> None:
            """Say that it runs, and wait."""
            building.set()
            assert go_on.wait(10)

    book = new_book("still-building", disposal=["dispose"])
    book.bind(spell=SlowPerSpace, existence="unique_per_spell_space")
    scope = book.conjure(dynamic=False, name="root").create_lesser_conduit(name="scope")

    def _build() -> None:
        """Meld the slow object in a space."""
        with scope.enter_spellspace() as space:
            space.meld("SlowPerSpace")

    with Threads() as threads:
        threads.start(_build)
        assert building.wait(10)
        scope.permanent_cleanup()
        assert PerSpace.closed == []
        go_on.set()

    assert len(PerSpace.closed) == 1


def _leaves(group: BaseException) -> List[BaseException]:
    """
    Return the errors at the ends of an exception group.

    Args:
        group: A group, or a single error.

    Returns:
        List[BaseException]: The errors in it that aren't groups.
    """
    if not isinstance(group, BaseExceptionGroup):
        return [group]
    return [leaf for inner in group.exceptions for leaf in _leaves(inner)]


def test_an_object_that_fails_to_close_is_reported_by_the_conduits_cleanup() -> None:
    """The error of another thread's space comes out of `cleanup()`, and everything has ended all the same."""
    root = _root("fails-to-close")

    def _fail() -> None:
        """Fail while the object is being closed."""
        raise ValueError("forced: can't close")

    with Threads() as threads:
        requests = [Request(root, threads, f"request-{number}") for number in range(2)]
        PerSpace.on_dispose = staticmethod(_fail)
        with pytest.raises(ExceptionGroup) as failures:
            root.cleanup()
        for request in requests:
            request.go_on()

    assert len(PerSpace.closed) == 2 and root.cleaned
    assert len(_leaves(failures.value)) == 2
    assert all("can't close" in str(error.__cause__) for error in _leaves(failures.value))


def test_a_space_that_cannot_be_ended_does_not_keep_the_conduit_from_ending(monkeypatch: pytest.MonkeyPatch) -> None:
    """The step is best effort: an error of Melder's own is logged, and the end of the conduit goes on."""
    root = _root("cannot-be-ended")
    ends = SpellSpace.end_with_conduit
    tried: List[SpellSpace] = []

    def _fail_once(self: SpellSpace) -> None:
        """Fail for the first space, and end the others."""
        tried.append(self)
        if len(tried) == 1:
            raise RuntimeError("forced: this space can't be ended")
        ends(self)

    monkeypatch.setattr(SpellSpace, "end_with_conduit", _fail_once)
    with Threads() as threads:
        requests = [Request(root, threads, f"request-{number}") for number in range(2)]
        root.cleanup()
        assert root.cleaned and len(PerSpace.closed) == 1
        for request in requests:
            request.go_on()

    assert len(tried) == 2


def test_ending_a_space_twice_closes_its_objects_once() -> None:
    """Its thread and its conduit can come to it at the same time, and the second one finds nothing to do."""
    root = _root("twice")
    with Threads() as threads:
        request = Request(root, threads)
        request.space.end_with_conduit()
        request.space.end_with_conduit()
        assert PerSpace.closed == [request.melded]
        request.go_on()

    request.space.end_with_conduit()
    assert PerSpace.closed == [request.melded]


def test_the_pool_remembers_a_space_only_until_it_is_destroyed() -> None:
    """A burst of spaces isn't remembered for good. What the pool keeps for the next use is all that stays."""
    root = _root("remembered")
    pool = root._spellspace_pool
    pool._baseline_idle = pool._max_idle = 2  # it keeps two, and destroys the rest when they come back
    with Threads() as threads:
        requests = [Request(root, threads, f"request-{number}") for number in range(5)]
        assert {request.space for request in requests} <= set(pool.spaces_in_use())
        for request in requests:
            request.go_on()
        wait_until(lambda: pool.spaces_in_use() == [], "every space is back")

    assert len(pool._made) == pool.idle_count == 2
    root.cleanup()
    assert pool.spaces_in_use() == [] and pool._made == set()
