"""
Unit tests for `RunningChecks`: whom a cleanup waits for, whom it doesn't, and for how long (GitHub #391; 0.2.8351).
"""
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Callable, Iterator, Set, TypeVar

import pytest

from melder.utilities.synchronization.running_checks import RunningChecks

ResultT = TypeVar("ResultT")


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


class _Check:
    """One check on a thread of its own, which runs until it is told to end."""

    def __init__(self, checks: RunningChecks, *, whole_book: bool = False, inside: bool = False) -> None:
        """
        Start it, and come back once it is registered.

        Args:
            checks: Where it registers.
            whole_book: True for a check of the whole Book.
            inside: True to run a second check inside it, which has ended by the time this returns.
        """
        self._checks = checks
        self._whole_book = whole_book
        self._inside = inside
        self._runs = threading.Event()
        self._may_end = threading.Event()
        self._check = _on_another_thread(self._run)
        assert self._runs.wait(10)

    def _run(self) -> None:
        """Register, and stay until the end is allowed."""
        with self._checks.registered(whole_book=self._whole_book):
            if self._inside:
                with self._checks.registered():
                    pass
            self._runs.set()
            assert self._may_end.wait(30), "nobody let the check end"

    def end(self) -> None:
        """Let it end, and wait until it has. An error of the check comes out here."""
        self._may_end.set()
        self._check.result(timeout=10)


class _Cleanup:
    """One wait on a thread of its own, as a cleanup does it."""

    def __init__(self, checks: RunningChecks, *, whole_book_only: bool = False) -> None:
        """
        Start waiting.

        Args:
            checks: Whose checks to wait for.
            whole_book_only: True to wait only for checks of the whole Book.
        """
        self._answer = _on_another_thread(
            lambda: checks.wait_for_earlier(until=RunningChecks.deadline(), whole_book_only=whole_book_only)
        )

    def waits(self) -> bool:
        """
        Tell whether it is still waiting, after it had the time to go on.

        Returns:
            bool: True while it waits.
        """
        wait([self._answer], timeout=0.05)
        return not self._answer.done()

    def answer(self) -> bool:
        """
        Return what the wait answered, once it has.

        Returns:
            bool: The answer.
        """
        return self._answer.result(timeout=10)


@pytest.fixture
def checks() -> Iterator[RunningChecks]:
    """
    One frame's count, cleaned up after the test.

    Yields:
        RunningChecks: The count, with no check running.
    """
    count = RunningChecks()
    yield count
    count.cleanup()


def test_without_a_check_a_cleanup_goes_on_at_once(checks: RunningChecks) -> None:
    """Nobody is there to wait for."""
    assert checks.wait_for_earlier(until=RunningChecks.deadline()) is True


def test_a_cleanup_waits_until_every_earlier_check_has_ended(checks: RunningChecks) -> None:
    """One of two has ended: that isn't enough."""
    first, second = _Check(checks), _Check(checks)
    cleanup = _Cleanup(checks)

    assert cleanup.waits()
    second.end()
    assert cleanup.waits()
    first.end()

    assert cleanup.answer() is True


def test_a_cleanup_doesnt_wait_for_a_check_that_begins_later(checks: RunningChecks) -> None:
    """There is a check running at every moment, and the cleanup goes on all the same once the earlier one has ended."""
    earlier = _Check(checks)
    cleanup = _Cleanup(checks)
    assert cleanup.waits()
    later = _Check(checks)

    earlier.end()

    assert cleanup.answer() is True
    later.end()


def test_before_the_lists_a_cleanup_waits_for_a_check_of_the_whole_book_only(checks: RunningChecks) -> None:
    """The check of one spell doesn't mind when another spell leaves the lists."""
    of_one_spell, of_the_book = _Check(checks), _Check(checks, whole_book=True)
    cleanup = _Cleanup(checks, whole_book_only=True)

    assert cleanup.waits()
    of_the_book.end()

    assert cleanup.answer() is True
    of_one_spell.end()


def test_the_calling_threads_own_checks_dont_count(checks: RunningChecks) -> None:
    """A cleanup from inside a check would wait for itself until the deadline."""
    with checks.registered(whole_book=True), checks.registered():
        assert checks.wait_for_earlier(until=RunningChecks.deadline()) is True


def test_a_check_inside_another_one_ends_alone(checks: RunningChecks) -> None:
    """The inner one has ended, and the outer one still counts."""
    outer = _Check(checks, inside=True)
    cleanup = _Cleanup(checks)

    assert cleanup.waits()
    outer.end()

    assert cleanup.answer() is True


def test_a_check_that_raises_has_ended_too(checks: RunningChecks) -> None:
    """Its error goes on unchanged, and nobody waits for it any more."""

    def failing_check() -> None:
        """Fail inside a check."""
        with checks.registered():
            raise KeyError("a spell is missing")

    with pytest.raises(KeyError, match="a spell is missing"):
        _on_another_thread(failing_check).result(timeout=10)

    assert checks.wait_for_earlier(until=time.monotonic()) is True


def test_the_wait_ends_at_its_deadline(checks: RunningChecks) -> None:
    """A check that hangs doesn't keep a cleanup for ever, and the answer says that it is still running."""
    hanging = _Check(checks)

    assert checks.wait_for_earlier(until=time.monotonic() + 0.05) is False
    assert checks.wait_for_earlier(until=time.monotonic() - 1) is False

    hanging.end()
    assert checks.wait_for_earlier(until=time.monotonic() - 1) is True


def test_a_cleanup_may_wait_ten_seconds() -> None:
    """The owner's number of 2026-12-28 (GitHub #391)."""
    assert RunningChecks.deadline() - time.monotonic() == pytest.approx(10, abs=0.5)


def test_when_the_frame_ends_a_waiting_cleanup_goes_on_and_a_late_check_ends_quietly() -> None:
    """A check can outlive its frame, because a root's teardown doesn't wait for ever for the melds inside it."""
    count = RunningChecks()
    check = _Check(count)
    cleanup = _Cleanup(count)
    assert cleanup.waits()

    count.cleanup()

    assert cleanup.answer() is True
    check.end()


def test_after_its_cleanup_it_refuses_checks_and_waits() -> None:
    """A second cleanup does nothing. Whoever comes later hears that the frame is gone."""
    count = RunningChecks()
    count.cleanup()
    count.cleanup()

    with pytest.raises(RuntimeError, match="cleaned"):
        with count.registered():
            pass
    with pytest.raises(RuntimeError, match="cleaned"):
        count.wait_for_earlier(until=RunningChecks.deadline())


def test_with_many_threads_no_wait_ends_before_an_earlier_check(checks: RunningChecks) -> None:
    """Six threads check and two clean up, all the time. Whatever ran before a wait has ended when the wait returns."""
    running: Set[int] = set()
    ended: Set[int] = set()
    start = threading.Barrier(8, timeout=10)

    def check(worker: int) -> None:
        """Run short checks, one after the other."""
        start.wait()
        for turn in range(300):
            name = worker * 1000 + turn
            with checks.registered(whole_book=turn % 7 == 0):
                running.add(name)
                time.sleep(0)
                ended.add(name)

    def clean_up() -> int:
        """Wait again and again, and count the earlier checks that were still running afterwards."""
        start.wait()
        missed = 0
        for _ in range(300):
            earlier = running.copy()
            assert checks.wait_for_earlier(until=RunningChecks.deadline())
            missed += len(earlier - ended.copy())
        return missed

    with ThreadPoolExecutor(max_workers=8) as pool:
        checking = [pool.submit(check, worker) for worker in range(6)]
        cleaning = [pool.submit(clean_up) for _ in range(2)]
        assert [work.result(timeout=60) for work in cleaning] == [0, 0]
        for work in checking:
            work.result(timeout=60)
