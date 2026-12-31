import threading
import time
from typing import Callable

import pytest

from melder.utilities.synchronization.creation_gate import CreationGate


def test_creation_gate_initial_state_enabled() -> None:
    """
    Purpose:
        Verify default CreationGate starts open and unclosed.
    Contract:
        - enabled=True by default.
        - gate is not terminally closed.
        - ticket deque starts empty.
    """
    gate = CreationGate()
    assert gate.enabled is True
    assert gate.is_closed() is False
    assert gate.has_active_tickets() is False
    assert gate.active_ticket_count() == 0


def test_creation_gate_initial_state_disabled() -> None:
    """
    Purpose:
        Verify disabled initialization starts closed-for-entry but not terminally closed.
    Contract:
        - enabled=False when constructed disabled.
        - gate remains non-terminal.
    """
    gate = CreationGate(enabled=False)
    assert gate.enabled is False
    assert gate.is_closed() is False
    assert gate.has_active_tickets() is False


def test_creation_gate_register_unregister_tickets() -> None:
    """
    Purpose:
        Verify ticket accounting increments/decrements correctly.
    """
    gate = CreationGate()
    gate.register_ticket()
    gate.register_ticket()
    assert gate.active_ticket_count() == 2
    gate.unregister_ticket()
    assert gate.active_ticket_count() == 1
    gate.unregister_ticket()
    assert gate.active_ticket_count() == 0


def test_creation_gate_unregister_without_ticket_raises() -> None:
    """
    Purpose:
        Ensure ticket pairing errors are surfaced as IndexError.
    """
    gate = CreationGate()
    with pytest.raises(IndexError):
        gate.unregister_ticket()


def test_creation_gate_has_active_tickets_false_when_empty() -> None:
    """
    Purpose:
        Verify has_active_tickets reflects empty state.
    """
    gate = CreationGate()
    assert gate.has_active_tickets() is False


def test_creation_gate_wait_returns_immediately_when_enabled() -> None:
    """
    Purpose:
        Validate wait fast-path when gate is already enabled.
    """
    gate = CreationGate(enabled=True)
    started = time.perf_counter()
    gate.wait()
    elapsed = time.perf_counter() - started
    assert elapsed < 0.05


def test_creation_gate_wait_blocks_until_open() -> None:
    """
    Purpose:
        Verify disabled gate blocks waiters until open() is called.
    """
    gate = CreationGate(enabled=False)
    waiter_started = threading.Event()
    waiter_released = threading.Event()

    def _waiter() -> None:
        waiter_started.set()
        gate.wait()
        waiter_released.set()

    worker = threading.Thread(target=_waiter, daemon=True)
    worker.start()
    assert waiter_started.wait(timeout=1.0) is True
    assert waiter_released.wait(timeout=0.05) is False
    gate.open()
    assert waiter_released.wait(timeout=1.0) is True
    worker.join(timeout=1.0)


def test_creation_gate_close_disables_and_open_reenables() -> None:
    """
    Purpose:
        Verify close/open transitions enabled flag.
    """
    gate = CreationGate()
    gate.close()
    assert gate.enabled is False
    gate.open()
    assert gate.enabled is True


def test_creation_gate_cleanup_sets_closed_and_unblocks_waiters() -> None:
    """
    Purpose:
        Verify cleanup terminally closes and releases waiters.
    """
    gate = CreationGate(enabled=False)
    waiter_released = threading.Event()

    def _waiter() -> None:
        gate.wait()
        waiter_released.set()

    worker = threading.Thread(target=_waiter, daemon=True)
    worker.start()
    assert waiter_released.wait(timeout=0.05) is False
    gate.cleanup()
    assert waiter_released.wait(timeout=1.0) is True
    worker.join(timeout=1.0)
    assert gate._cleaned is True
    assert not hasattr(gate, "_event")
    assert not hasattr(gate, "_tickets")


def test_creation_gate_cleanup_idempotent() -> None:
    """
    Purpose:
        Verify repeated cleanup calls are safe.
    """
    gate = CreationGate()
    gate.register_ticket()
    gate.cleanup()
    gate.cleanup()
    assert gate.cleaned is True


def test_creation_gate_cleanup_returns_when_marked_clean_inside_lock() -> None:
    """
    Purpose:
        Cover defensive cleanup branch where cleaned flips true after lock entry.
    """
    gate = CreationGate()

    class _LockThatFlipsCleaned:
        def __enter__(self) -> "_LockThatFlipsCleaned":
            gate._cleaned = True
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

    gate._lock = _LockThatFlipsCleaned()
    gate.cleanup()
    assert gate._cleaned is True
    assert gate._closed is False


@pytest.mark.parametrize(
    "method_name,args",
    [
        ("wait", ()),
        ("register_ticket", ()),
        ("unregister_ticket", ()),
        ("has_active_tickets", ()),
        ("active_ticket_count", ()),
    ],
)
def test_creation_gate_methods_raise_after_cleanup(
    method_name: str,
    args: tuple[object, ...],
) -> None:
    """
    Purpose:
        Ensure guarded methods reject calls after cleanup.
    """
    gate = CreationGate()
    gate.cleanup()
    method: Callable[..., object] = getattr(gate, method_name)
    with pytest.raises(AttributeError):
        method(*args)


@pytest.mark.parametrize("method_name", ["open", "close", "close_and_drain", "close_and_wait_until_free"])
def test_opening_or_closing_a_gate_that_has_ended_says_that_it_has_ended(method_name: str) -> None:
    """
    Purpose:
        A change may have read the gate a moment before it ended. It has to hear that, and not meet a missing field
        (0.2.8357, GitHub #479).
    """
    gate = CreationGate()
    gate.cleanup()
    method: Callable[[], object] = getattr(gate, method_name)
    with pytest.raises(RuntimeError, match="has already been cleaned"):
        method()


def test_creation_gate_close_and_wait_until_free_blocks_until_drain() -> None:
    """
    Purpose:
        Verify close_and_wait_until_free waits for in-flight tickets.
    """
    gate = CreationGate()
    registered = threading.Event()
    release = threading.Event()
    close_done = threading.Event()

    def _ticket_worker() -> None:
        gate.register_ticket()
        registered.set()
        release.wait(timeout=2.0)
        gate.unregister_ticket()

    def _close_worker() -> None:
        gate.close_and_wait_until_free(timeout=2.0, interval=0.01)
        close_done.set()

    ticket_thread = threading.Thread(target=_ticket_worker, daemon=True)
    close_thread = threading.Thread(target=_close_worker, daemon=True)
    ticket_thread.start()
    assert registered.wait(timeout=1.0) is True
    close_thread.start()
    assert close_done.wait(timeout=0.05) is False
    release.set()
    assert close_done.wait(timeout=1.0) is True
    ticket_thread.join(timeout=1.0)
    close_thread.join(timeout=1.0)


def test_creation_gate_close_and_wait_until_free_timeout_raises() -> None:
    """
    Purpose:
        Verify timeout path raises when tickets do not drain.
    """
    gate = CreationGate()
    gate.register_ticket()
    with pytest.raises(RuntimeError, match="Timeout waiting for creation tickets to drain"):
        gate.close_and_wait_until_free(timeout=0.05, interval=0.01)
    gate.unregister_ticket()


def test_creation_gate_close_and_wait_until_free_sets_closed_and_disabled() -> None:
    """
    Purpose:
        Verify terminal close semantics set closed=True and enabled=False.
    """
    gate = CreationGate()
    gate.close_and_wait_until_free(timeout=0.1, interval=0.01)
    assert gate.is_closed() is True
    assert gate.enabled is False


def test_creation_gate_wait_returns_after_close_and_wait_signals_event() -> None:
    """
    Purpose:
        Verify waiters are released when close_and_wait signals event.
    """
    gate = CreationGate(enabled=False)
    released = threading.Event()

    def _waiter() -> None:
        gate.wait()
        released.set()

    worker = threading.Thread(target=_waiter, daemon=True)
    worker.start()
    assert released.wait(timeout=0.05) is False
    gate.close_and_wait_until_free(timeout=0.1, interval=0.01)
    assert released.wait(timeout=1.0) is True
    worker.join(timeout=1.0)


def test_creation_gate_is_closed_after_cleanup() -> None:
    """
    Purpose:
        Verify cleanup marks terminal closure.
    """
    gate = CreationGate()
    assert gate.is_closed() is False
    gate.cleanup()
    assert gate.is_closed() is True


def test_creation_gate_is_closed_after_close_and_wait() -> None:
    """
    Purpose:
        Verify close_and_wait marks terminal closure.
    """
    gate = CreationGate()
    assert gate.is_closed() is False
    gate.close_and_wait_until_free(timeout=0.1, interval=0.01)
    assert gate.is_closed() is True


def test_creation_gate_active_ticket_count_multiple_rounds() -> None:
    """
    Purpose:
        Verify ticket count remains correct over repeated round-trips.
    """
    gate = CreationGate()
    for _ in range(3):
        gate.register_ticket()
        gate.register_ticket()
        assert gate.active_ticket_count() == 2
        gate.unregister_ticket()
        gate.unregister_ticket()
        assert gate.active_ticket_count() == 0


def test_creation_gate_register_ticket_after_terminal_close_still_counts() -> None:
    """
    Purpose:
        Document that ticket registration itself does not enforce gate entry policy.
    """
    gate = CreationGate()
    gate.close_and_wait_until_free(timeout=0.1, interval=0.01)
    gate.register_ticket()
    assert gate.active_ticket_count() == 1
    gate.unregister_ticket()


def test_creation_gate_cleanup_clears_existing_tickets() -> None:
    """
    Purpose:
        Verify cleanup drops in-flight ticket bookkeeping.
    """
    gate = CreationGate()
    gate.register_ticket()
    gate.register_ticket()
    assert gate.active_ticket_count() == 2
    gate.cleanup()
    assert not hasattr(gate, "_tickets")
    with pytest.raises(AttributeError):
        gate.has_active_tickets()


def test_creation_gate_close_keeps_non_terminal_state() -> None:
    """
    Purpose:
        Verify non-terminal close does not set closed flag.
    """
    gate = CreationGate()
    gate.close()
    assert gate.enabled is False
    assert gate.is_closed() is False


def test_creation_gate_close_and_drain_parks_without_terminal_closure() -> None:
    """
    Purpose:
        Verify the park-mode freeze (close_and_drain) disables entry, returns
        immediately with zero tickets, and never sets the terminal flag.
    Contract:
        - enabled=False after the call (new callers would park in wait()).
        - is_closed() stays False (non-terminal - the freeze is reversible).
    """
    gate = CreationGate()
    gate.close_and_drain(timeout=0.5, interval=0.01)
    assert gate.enabled is False
    assert gate.is_closed() is False
    assert gate.has_active_tickets() is False


def test_creation_gate_close_and_drain_waits_for_ticket_exit() -> None:
    """
    Purpose:
        Verify the freeze blocks until in-flight tickets drain (the meld
        holds its ticket across its whole executor - validators included).
    Contract:
        - close_and_drain returns only after the last ticket unregisters.
    """
    gate = CreationGate()
    gate.register_ticket()
    released = threading.Event()

    def _finish_inflight_work() -> None:
        time.sleep(0.05)
        gate.unregister_ticket()
        released.set()

    worker = threading.Thread(target=_finish_inflight_work)
    worker.start()
    gate.close_and_drain(timeout=5.0, interval=0.01)
    worker.join(timeout=5.0)
    assert released.is_set()
    assert gate.active_ticket_count() == 0
    assert gate.is_closed() is False


def test_creation_gate_close_and_drain_times_out_when_ticket_never_exits() -> None:
    """
    Purpose:
        Verify a stuck in-flight ticket bounds the freeze with a loud error
        (the self-deadlock refusal: e.g. a notch issued from inside a meld
        hook on its own lineage).
    Contract:
        - RuntimeError raises at the timeout; the gate stays frozen-parked
          (non-terminal) for the caller's reopen path to recover.
    """
    gate = CreationGate()
    gate.register_ticket()
    with pytest.raises(RuntimeError, match="close_and_drain"):
        gate.close_and_drain(timeout=0.05, interval=0.01)
    assert gate.enabled is False
    assert gate.is_closed() is False
    gate.unregister_ticket()


def test_creation_gate_admit_ticket_holds_ticket_on_open_gate() -> None:
    """
    Purpose:
        Verify ticket-first admission on an open gate: the caller returns
        holding exactly one visible ticket (the drain-race fix's happy
        path).
    Contract:
        - admit_ticket() returns with active_ticket_count == 1.
        - unregister_ticket() pairs back to zero.
    """
    gate = CreationGate()
    gate.admit_ticket()
    assert gate.active_ticket_count() == 1
    gate.unregister_ticket()
    assert gate.active_ticket_count() == 0


def test_creation_gate_admit_ticket_refuses_terminal_close_without_leak() -> None:
    """
    Purpose:
        Verify terminal refusal leaves NO ticket behind: the transient
        visibility ticket is popped before the raise, so failed
        admissions never extend a shutdown drain.
    Contract:
        - admit_ticket() on a terminally closed gate raises RuntimeError.
        - active_ticket_count stays zero afterwards.
    """
    gate = CreationGate()
    gate.close_and_wait_until_free(timeout=0.1, interval=0.01)
    with pytest.raises(RuntimeError, match="CreationGate is closed"):
        gate.admit_ticket()
    assert gate.active_ticket_count() == 0


def test_creation_gate_admit_ticket_parks_invisibly_through_a_freeze() -> None:
    """
    Purpose:
        Regression for the drain race (owner finding 2026-07-12): during
        a park-mode freeze, a pending admitter must hold NO ticket (so
        close_and_drain's zero-poll is truthful) and must admit with one
        visible ticket only after open().
    Contract:
        - close_and_drain returns while an admitter is parked (no ticket
          extends the drained window).
        - The parked admitter holds zero steady-state tickets.
        - open() admits it with exactly one ticket.
    """
    gate = CreationGate()
    gate.close_and_drain(timeout=0.5, interval=0.01)
    admitted = threading.Event()

    def _pending_meld() -> None:
        gate.admit_ticket()
        admitted.set()

    admitter = threading.Thread(target=_pending_meld)
    admitter.start()
    # The admitter parks: it must not become admitted and must not hold a
    # steady ticket while the freeze stands (transient blips are popped
    # before the park; steady-state must read zero).
    assert not admitted.wait(timeout=0.2)
    for _ in range(5):
        assert gate.active_ticket_count() == 0
        time.sleep(0.01)

    gate.open()
    assert admitted.wait(timeout=5.0)
    assert gate.active_ticket_count() == 1
    gate.unregister_ticket()
    admitter.join(timeout=5.0)
    assert not admitter.is_alive()


def test_creation_gate_open_resumes_parked_waiter_after_close_and_drain() -> None:
    """
    Purpose:
        Verify the full freeze round trip: a caller parked at wait() during
        the freeze resumes when open() fires (the notch strategy's on_end
        reopen), proving the freeze is fully reversible.
    Contract:
        - wait() blocks while frozen and returns after open().
        - The reopened gate admits normally (enabled=True, not closed).
    """
    gate = CreationGate()
    gate.close_and_drain(timeout=0.5, interval=0.01)
    resumed = threading.Event()

    def _parked_meld_entry() -> None:
        gate.wait()
        resumed.set()

    waiter = threading.Thread(target=_parked_meld_entry)
    waiter.start()
    assert not resumed.wait(timeout=0.1)
    gate.open()
    assert resumed.wait(timeout=5.0)
    waiter.join(timeout=5.0)
    assert gate.enabled is True
    assert gate.is_closed() is False


def test_close_terminally_refuses_new_admissions_without_waiting() -> None:
    """
    Purpose:
        Verify the terminal close a root teardown runs first (C10 of #209, 0.2.8331): it returns at once, even with
        work inside, and from then on every new caller is refused instead of waiting.
    Contract:
        - close_terminally() returns without waiting for the ticket already held.
        - The held ticket is still counted, so a later drain can wait it out.
        - admit_ticket() raises RuntimeError("CreationGate is closed.") and leaves no ticket behind.
    """
    gate = CreationGate()
    gate.admit_ticket()

    started = time.perf_counter()
    gate.close_terminally()
    elapsed = time.perf_counter() - started

    assert elapsed < 0.05
    assert gate.is_closed() is True
    assert gate.enabled is False
    assert gate.active_ticket_count() == 1
    with pytest.raises(RuntimeError, match="CreationGate is closed"):
        gate.admit_ticket()
    assert gate.active_ticket_count() == 1
    gate.unregister_ticket()
    assert gate.has_active_tickets() is False


def test_close_terminally_wakes_parked_admissions_with_the_refusal() -> None:
    """
    Purpose:
        Verify a caller parked at a frozen gate is woken by the terminal close and refused, not left parked.
    Contract:
        - A caller parked in admit_ticket() on a frozen gate raises RuntimeError("CreationGate is closed.") once
          close_terminally() runs, and holds no ticket.
    """
    gate = CreationGate()
    gate.close_and_drain(timeout=0.5, interval=0.01)
    outcome: list[BaseException] = []
    entering = threading.Event()

    def _parked_admission() -> None:
        entering.set()
        try:
            gate.admit_ticket()
        except RuntimeError as error:
            outcome.append(error)

    # Daemon: if the close never wakes it, the parked thread must not keep the interpreter alive.
    admitter = threading.Thread(target=_parked_admission, daemon=True)
    admitter.start()
    assert entering.wait(timeout=5.0)
    time.sleep(0.05)
    assert not outcome

    gate.close_terminally()

    admitter.join(timeout=5.0)
    assert not admitter.is_alive()
    assert len(outcome) == 1
    assert "CreationGate is closed" in str(outcome[0])
    assert gate.has_active_tickets() is False
