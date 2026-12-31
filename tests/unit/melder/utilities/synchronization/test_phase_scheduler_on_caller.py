"""
Unit: a PhaseScheduler run on the calling thread, and ending the worker pool between runs (GitHub #622).

A run with `on_caller=True` has the outcomes of a pooled run (results, fail-fast, the errors' types) without a
single worker thread; `release_workers()` ends a pool that later pooled runs start again.
"""

import threading
import time
from typing import List, Set

import pytest

from melder.utilities.custom_exceptions.operation_cancelled_error import OperationCancelledError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.custom_exceptions.phase_scheduler_error import PhaseSchedulerError
from melder.utilities.custom_exceptions.phase_timeout_error import PhaseTimeoutError
from melder.utilities.synchronization.phase_scheduler import PhaseScheduler
from melder.utilities.synchronization.unit_of_work import UnitOfWork


def _scheduler(workers: int = 3, timeout_ms: int = 10000) -> PhaseScheduler:
    """
    Build one explicit-lane scheduler.

    Args:
        workers: Pool size for its pooled runs.
        timeout_ms: Barrier budget of each phase.

    Returns:
        PhaseScheduler: A scheduler with no pool started yet.
    """
    return PhaseScheduler(
        spellbook=None, configuration=None, worker_count=workers, barrier_timeout_ms=timeout_ms,
    )


def _pool_threads() -> Set[threading.Thread]:
    """
    Return every scheduler worker thread alive in this process.

    Returns:
        Set[threading.Thread]: The live threads named as phase workers.
    """
    return {thread for thread in threading.enumerate() if thread.name.startswith("MelderPhaseWorker-")}


def _units(scheduler: PhaseScheduler, funcs: List[object]) -> List[UnitOfWork]:
    """
    Wrap callables as units of the scheduler's current run.

    Args:
        scheduler: The scheduler that runs them.
        funcs: Zero-argument callables, in order.

    Returns:
        List[UnitOfWork]: One unit per callable.
    """
    return [scheduler.create_unit_of_work(func) for func in funcs]


def test_a_run_on_the_caller_runs_every_unit_there_and_starts_no_worker() -> None:
    """
    Every unit of every phase runs on the thread that asked, and no pool is started.

    Returns:
        None.
    """
    scheduler = _scheduler()
    before = _pool_threads()
    threads: List[int] = []
    try:
        scheduler.register_phase("one", lambda: _units(scheduler, [lambda: threads.append(threading.get_ident())] * 4))
        scheduler.register_phase("two", lambda: _units(scheduler, [lambda: threads.append(threading.get_ident())] * 2))

        scheduler.run_all_phases(on_caller=True)

        assert threads == [threading.get_ident()] * 6
        assert _pool_threads() - before == set()
    finally:
        scheduler.cleanup()


def test_a_run_on_the_caller_returns_what_a_pooled_run_returns() -> None:
    """
    The results mapping and each unit's result are the ones a pooled run gives.

    Returns:
        None.
    """
    scheduler = _scheduler()
    try:
        answers = []
        for on_caller in (False, True):
            scheduler.register_phase("sum", lambda: _units(scheduler, [lambda: 1 + 1, lambda: 2 + 2]))
            scheduler.register_phase("name", lambda: _units(scheduler, [lambda: "done"]))
            results = scheduler.run_all_phases(on_caller=on_caller)
            answers.append({name: [unit.result() for unit in units] for name, units in results.items()})

        assert answers[0] == answers[1] == {"sum": [2, 4], "name": ["done"]}
    finally:
        scheduler.cleanup()


def test_a_failing_unit_on_the_caller_stops_the_run_and_cancels_what_follows() -> None:
    """
    Fail-fast: the units after a failing one don't run, record a cancellation, and the next phase never starts.

    Returns:
        None.
    """
    scheduler = _scheduler()
    ran: List[str] = []
    built: List[List[UnitOfWork]] = []

    def boom() -> None:
        raise ValueError("boom")

    def first_phase() -> List[UnitOfWork]:
        built.append(_units(scheduler, [lambda: ran.append("a"), boom, lambda: ran.append("c")]))
        return built[0]

    try:
        scheduler.register_phase("first", first_phase)
        scheduler.register_phase("second", lambda: _units(scheduler, [lambda: ran.append("second")]))

        with pytest.raises(PhaseExecutionError) as raised:
            scheduler.run_all_phases(on_caller=True)

        assert ran == ["a"]
        assert "first" in str(raised.value) and "boom" in str(raised.value)
        assert isinstance(built[0][2].exception(), OperationCancelledError)
    finally:
        scheduler.cleanup()


def test_a_unit_handed_over_already_failed_raises_on_the_caller_too() -> None:
    """
    A unit that arrives with a recorded failure fails its phase, as after a pooled barrier.

    Returns:
        None.
    """
    scheduler = _scheduler()
    try:
        failed = UnitOfWork(lambda: None)
        failed.set_exception(KeyError("missing"))
        scheduler.register_phase("p", lambda: [failed])

        with pytest.raises(PhaseExecutionError):
            scheduler.run_all_phases(on_caller=True)
    finally:
        scheduler.cleanup()


def test_a_cancel_during_a_run_on_the_caller_is_seen_between_units() -> None:
    """
    An external cancel stops the run before the next unit and raises PhaseSchedulerError.

    Returns:
        None.
    """
    scheduler = _scheduler()
    ran: List[str] = []
    try:
        scheduler.register_phase(
            "p", lambda: _units(scheduler, [lambda: ran.append("a") or scheduler.cancel(), lambda: ran.append("b")]),
        )

        with pytest.raises(PhaseSchedulerError, match="cancelled during execution"):
            scheduler.run_all_phases(on_caller=True)

        assert ran == ["a"]
    finally:
        scheduler.cleanup()


@pytest.mark.parametrize("slow_position", ["first", "last"])
def test_a_phase_on_the_caller_that_outlasts_its_budget_times_out(slow_position: str) -> None:
    """
    The budget is checked after each unit: a slow one times the phase out, the last one too, as a pooled barrier
    would; the units after it don't run.

    Args:
        slow_position: Where the slow unit stands.

    Returns:
        None.
    """
    scheduler = _scheduler(timeout_ms=20)
    ran: List[str] = []

    def slow() -> None:
        time.sleep(0.1)
        ran.append("slow")

    funcs = [slow, lambda: ran.append("after")] if slow_position == "first" else [lambda: ran.append("before"), slow]
    try:
        scheduler.register_phase("p", lambda: _units(scheduler, funcs))

        with pytest.raises(PhaseTimeoutError):
            scheduler.run_all_phases(on_caller=True)

        assert "after" not in ran
    finally:
        scheduler.cleanup()


def test_an_empty_phase_on_the_caller_starts_no_worker() -> None:
    """
    A phase without units is a trivial barrier on the caller too.

    Returns:
        None.
    """
    scheduler = _scheduler()
    before = _pool_threads()
    try:
        scheduler.register_phase("empty", lambda: [])

        assert scheduler.run_all_phases(on_caller=True) == {"empty": []}
        assert _pool_threads() - before == set()
    finally:
        scheduler.cleanup()


def test_the_scheduler_is_reusable_after_a_failed_run_on_the_caller() -> None:
    """
    Registrations are cleared and the next run, pooled or on the caller, works.

    Returns:
        None.
    """
    scheduler = _scheduler()

    def boom() -> None:
        raise ValueError("boom")

    try:
        scheduler.register_phase("p", lambda: _units(scheduler, [boom]))
        with pytest.raises(PhaseExecutionError):
            scheduler.run_all_phases(on_caller=True)

        for on_caller in (True, False):
            scheduler.register_phase("p", lambda: _units(scheduler, [lambda: 7]))
            assert scheduler.run_all_phases(on_caller=on_caller)["p"][0].result() == 7
    finally:
        scheduler.cleanup()


def test_release_workers_ends_the_pool_and_the_next_pooled_run_starts_a_new_one() -> None:
    """
    The released threads are gone, and a later pooled run works on new ones.

    Returns:
        None.
    """
    scheduler = _scheduler(workers=3)
    before = _pool_threads()
    try:
        scheduler.register_phase("p", lambda: _units(scheduler, [lambda: 1]))
        scheduler.run_all_phases()
        first = _pool_threads() - before
        assert len(first) == 3

        scheduler.release_workers()
        assert not any(thread.is_alive() for thread in first)

        scheduler.register_phase("p", lambda: _units(scheduler, [lambda: 2]))
        assert scheduler.run_all_phases()["p"][0].result() == 2
        second = _pool_threads() - before
        assert len(second) == 3 and not second & first
    finally:
        scheduler.cleanup()


def test_release_workers_does_nothing_without_a_pool_or_after_cleanup() -> None:
    """
    Releasing before any pooled run, twice in a row, or after cleanup is a no-op.

    Returns:
        None.
    """
    scheduler = _scheduler()
    before = _pool_threads()
    scheduler.release_workers()
    scheduler.worker_thread_idents()
    scheduler.release_workers()
    scheduler.release_workers()
    assert _pool_threads() - before == set()

    scheduler.cleanup()
    scheduler.release_workers()


def test_releasing_right_after_the_pool_starts_never_waits_for_a_lost_sentinel() -> None:
    """
    Each worker reads the queue it was started with, so a release straight after the start ends them all at once.

    Returns:
        None.
    """
    scheduler = _scheduler(workers=5)
    before = _pool_threads()
    started = time.monotonic()
    try:
        for _ in range(30):
            scheduler.worker_thread_idents()
            scheduler.release_workers()

        assert time.monotonic() - started < 5.0
        assert _pool_threads() - before == set()
    finally:
        scheduler.cleanup()


def test_a_straggler_of_a_timed_out_run_leaves_with_the_pool_it_belongs_to() -> None:
    """
    A unit still running when its pool is released takes the sentinel of its own queue when it ends, so the next
    pool keeps all its workers.

    Returns:
        None.
    """
    scheduler = _scheduler(workers=2, timeout_ms=50)
    finish = threading.Event()
    before = _pool_threads()
    try:
        scheduler.register_phase("stuck", lambda: _units(scheduler, [finish.wait]))
        with pytest.raises(PhaseTimeoutError):
            scheduler.run_all_phases()

        timer = threading.Timer(0.2, finish.set)
        timer.start()
        scheduler.release_workers()
        timer.join()

        scheduler.register_phase("next", lambda: _units(scheduler, [lambda: 3]))
        assert scheduler.run_all_phases()["next"][0].result() == 3
        time.sleep(0.1)
        assert len(_pool_threads() - before) == 2
    finally:
        finish.set()
        scheduler.cleanup()
