"""Contract tests for CreationContextRebuild, the rare-path rebuild window (2026-09-26; a whole Book since 0.2.8347)."""
import time
from threading import Event, RLock, Thread
from types import SimpleNamespace, TracebackType
from typing import Any, Optional, Self

import pytest

from melder.aether.conduit.meld.creation_context.creation_context_rebuild import (
    CreationContextRebuild,
)
from melder.utilities.synchronization.counter_switch import CounterSwitch
from melder.utilities.synchronization.creation_gate import CreationGate


class _FactoryStub:
    """Factory stub that publishes a context the way the real leader does."""

    def __init__(self) -> None:
        self.calls: list[Any] = []

    def get_or_build_for_spell(self, spell: Any) -> Any:
        """Publish a fresh context and open the switch."""
        self.calls.append(spell)
        spell._creation_context = SimpleNamespace(built_for=spell.spell_id)
        spell._creation_context_switch.advance(2 - spell._creation_context_switch.state)
        return spell._creation_context


class _SpellStub:
    """Spell stub carrying the fields the rebuild window reads and writes."""

    def __init__(
            self,
            index_id: str,
            *,
            gate: Optional[CreationGate] = None,
            plan_present: bool = True,
            context: Any = None,
    ) -> None:
        self.spell_id = f"spell-{index_id}"
        self.spell_name = f"Spell{index_id.upper()}"
        self.spell_index = SimpleNamespace(id=index_id)
        self._creation_gate = gate if gate is not None else CreationGate()
        self._creation_context = context
        self._creation_context_failure: Optional[BaseException] = RuntimeError("stale failure")
        self._creation_context_switch = CounterSwitch(state=2 if context is not None else 0)
        self._creation_context_factory = _FactoryStub()
        self.is_existing_creation = False
        self._compiler_artifact = SimpleNamespace(
            _spell_codegen_creation=object() if plan_present else None,
        )
        self.resolution_required = False
        self.resolution_complete = True

    def dispose(self) -> None:
        """End the gate, then delete the fields, in the order a disposal does (`Spell.cleanup` deletes them)."""
        self._creation_gate.cleanup()
        del self._creation_gate
        del self.spell_index


class _RecordingLock:
    """RLock stand-in recording the order of acquisitions across gates."""

    def __init__(self, name: str, log: list[str]) -> None:
        self._name = name
        self._log = log
        self._inner = RLock()

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        """Record then acquire."""
        self._log.append(self._name)
        return self._inner.acquire(blocking, timeout)

    def release(self) -> None:
        """Release the inner lock."""
        self._inner.release()

    def __enter__(self) -> Self:
        self._inner.acquire()
        return self

    def __exit__(
            self,
            exc_type: Optional[type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        _ = (exc_type, exc_value, traceback)
        self._inner.release()


def test_enter_waits_for_admitted_tickets_then_freezes_and_clears_failure() -> None:
    """Entering drains tickets already admitted, leaves the gate frozen and clears the old failure."""
    spell = _SpellStub("a")
    gate = spell._creation_gate
    gate.admit_ticket()
    entered = Event()
    leave = Event()
    errors: list[BaseException] = []

    def _produce() -> None:
        """Enter and leave the window on one worker thread, as producers do."""
        try:
            with CreationContextRebuild((spell,)):
                entered.set()
                if not leave.wait(timeout=5.0):
                    raise TimeoutError("test did not let the producer leave")
        except BaseException as error:
            errors.append(error)

    producer = Thread(target=_produce, name="producer")
    producer.start()
    try:
        # The admitted ticket keeps the producer draining; the gate is frozen.
        assert not entered.wait(timeout=0.2)
        assert gate.enabled is False
    finally:
        gate.unregister_ticket()
    assert entered.wait(timeout=5.0)
    assert spell._creation_context_failure is None
    assert gate.enabled is False
    leave.set()
    producer.join(timeout=5.0)
    assert not producer.is_alive()
    assert errors == []
    assert gate.enabled is True


def test_exit_publishes_context_from_present_plan_before_reopening() -> None:
    """A successful window publishes the rebuilt context, then reopens the gate."""
    spell = _SpellStub("a")
    with CreationContextRebuild((spell,)):
        assert spell._creation_gate.enabled is False
    assert spell._creation_context_factory.calls == [spell]
    assert spell._creation_context.built_for == "spell-a"
    assert spell._creation_context_switch.state == 2
    assert spell._creation_gate.enabled is True


def test_exit_leaves_spell_without_plan_unpublished_and_resolution_flags_alone() -> None:
    """No plan means no publication; resolution flags are not rewritten by the window."""
    spell = _SpellStub("a", plan_present=False)
    with CreationContextRebuild((spell,)):
        pass
    assert spell._creation_context_factory.calls == []
    assert spell._creation_context is None
    assert spell.resolution_required is False
    assert spell.resolution_complete is True


def test_exit_keeps_context_the_window_did_not_reset() -> None:
    """A spell still holding a context is not rebuilt."""
    existing = object()
    spell = _SpellStub("a", context=existing)
    with CreationContextRebuild((spell,)):
        pass
    assert spell._creation_context is existing
    assert spell._creation_context_factory.calls == []


def test_failure_inside_window_records_cause_resets_switch_and_reopens() -> None:
    """A producer failure is recorded on unpublished spells, the switch idles and the gate reopens."""
    spell = _SpellStub("a")
    spell._creation_context_switch.advance(1)
    error = RuntimeError("phase failed")
    with pytest.raises(RuntimeError, match="phase failed"):
        with CreationContextRebuild((spell,)):
            raise error
    assert spell._creation_context_failure is error
    assert spell._creation_context_switch.state == 0
    assert spell._creation_gate.enabled is True


def test_gate_frozen_before_the_window_stays_frozen_after_it() -> None:
    """The window restores the prior posture: a gate it found disabled is not reopened."""
    gate = CreationGate(enabled=False)
    spell = _SpellStub("a", gate=gate)
    with CreationContextRebuild((spell,)):
        pass
    assert gate.enabled is False


def test_gate_transition_locks_taken_in_index_order_and_released() -> None:
    """Overlapping producers serialize on gate locks taken in stable index-id order."""
    log: list[str] = []
    spell_b = _SpellStub("b")
    spell_a = _SpellStub("a")
    spell_b._creation_gate._lock = _RecordingLock("b", log)
    spell_a._creation_gate._lock = _RecordingLock("a", log)
    with CreationContextRebuild((spell_b, spell_a)):
        pass
    assert log[:2] == ["a", "b"]
    released: list[bool] = []

    def _probe() -> None:
        """Acquire both gate locks from another thread without blocking."""
        for spell in (spell_a, spell_b):
            got = spell._creation_gate._lock.acquire(blocking=False)
            released.append(got)
            if got:
                spell._creation_gate._lock.release()

    worker = Thread(target=_probe)
    worker.start()
    worker.join(timeout=5.0)
    assert released == [True, True]


def _free_from_another_thread(gate: CreationGate) -> bool:
    """
    Say whether a gate's lock can be taken by a thread that does not hold it.

    Args:
        gate: The gate to try.

    Returns:
        bool: Whether a non-blocking acquisition succeeded; the lock is released again.
    """
    acquired: list[bool] = []

    def _probe() -> None:
        """Try the lock once."""
        got = gate._lock.acquire(blocking=False)
        acquired.append(got)
        if got:
            gate._lock.release()

    worker = Thread(target=_probe)
    worker.start()
    worker.join(timeout=5.0)
    return acquired == [True]


def test_drain_failure_on_entry_unwinds_and_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    """A drain failure releases the gate lock, restores posture and raises, chained from the gate's own error."""
    spell = _SpellStub("a")
    gate = spell._creation_gate

    def _failing_drain(
            target: CreationGate,
            timeout: float = 30.0,
            interval: float = 0.1,
    ) -> None:
        """Simulate a drain timeout (patched on the class: CreationGate uses slots)."""
        _ = (target, timeout, interval)
        raise RuntimeError("drain timed out")

    monkeypatch.setattr(CreationGate, "close_and_drain", _failing_drain)
    with pytest.raises(RuntimeError) as raised:
        with CreationContextRebuild((spell,)):
            pytest.fail("window body must not run")
    assert "drain timed out" in str(raised.value.__cause__)
    assert gate.enabled is True
    assert _free_from_another_thread(gate)


def test_a_meld_that_stays_inside_is_named_and_every_gate_is_left_open() -> None:
    """
    A drain that runs out names the spells still being built, and only those, and gives every gate back (#392).
    """
    busy, idle = _SpellStub("a"), _SpellStub("b")
    busy._creation_gate.admit_ticket()

    with pytest.raises(RuntimeError, match="still building 'SpellA' after 0.05 s") as raised:
        with CreationContextRebuild((idle, busy), timeout_seconds=0.05):
            pytest.fail("window body must not run")

    assert "'SpellB'" not in str(raised.value)
    for spell in (busy, idle):
        assert spell._creation_gate.enabled is True
        assert _free_from_another_thread(spell._creation_gate)
        assert spell._creation_context_factory.calls == []


def test_the_drain_has_one_deadline_for_all_the_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    """Several gates wait no longer than one: what the first gate used is gone for the next (#392)."""
    allowed: list[float] = []

    def _slow_drain(
            target: CreationGate,
            timeout: float = 30.0,
            interval: float = 0.1,
    ) -> None:
        """Record the time this gate was given, and use 0.05 s of it."""
        _ = (target, interval)
        allowed.append(timeout)
        time.sleep(0.05)

    monkeypatch.setattr(CreationGate, "close_and_drain", _slow_drain)
    with CreationContextRebuild((_SpellStub("a"), _SpellStub("b"), _SpellStub("c")), timeout_seconds=0.08):
        pass

    assert allowed[0] <= 0.08
    assert allowed[1] <= 0.03
    assert allowed[2] == 0.0


def test_a_gate_another_window_holds_is_waited_for_no_longer_than_the_deadline() -> None:
    """A window stuck behind another one raises too, names the spell and holds nothing afterwards (#392)."""
    free, held = _SpellStub("a"), _SpellStub("b")
    errors: list[BaseException] = []

    def _open_window() -> None:
        """Open a window over both spells on another thread, as a check does."""
        try:
            with CreationContextRebuild((free, held), timeout_seconds=0.05):
                pass
        except BaseException as error:
            errors.append(error)

    with held._creation_gate._lock:
        window = Thread(target=_open_window)
        window.start()
        window.join(timeout=5.0)
        assert not window.is_alive()

    assert len(errors) == 1 and isinstance(errors[0], RuntimeError)
    assert "holds the creation gate of 'SpellB' after 0.05 s" in str(errors[0])
    for spell in (free, held):
        assert spell._creation_gate.enabled is True
        assert _free_from_another_thread(spell._creation_gate)
        assert spell._creation_context_factory.calls == []


def test_a_spell_disposed_before_the_window_opens_is_left_out() -> None:
    """A disposed spell has left its Book: the window neither gates nor publishes it (#392)."""
    gone, kept = _SpellStub("a"), _SpellStub("b")
    gone.dispose()
    with CreationContextRebuild((gone, kept)):
        assert kept._creation_gate.enabled is False
    assert gone._creation_context_factory.calls == []
    assert kept._creation_context_factory.calls == [kept]


def test_a_spell_disposed_while_the_window_waits_at_another_gate_is_left_out() -> None:
    """
    A disposal can finish while the window waits for another spell's gate. The window leaves that spell out instead of
    failing on the fields the disposal deleted (#392).
    """
    kept, gone = _SpellStub("a"), _SpellStub("b")
    errors: list[BaseException] = []

    def _open_window() -> None:
        """Open the window on its own thread; it waits for the first gate's lock."""
        try:
            with CreationContextRebuild((kept, gone)):
                pass
        except BaseException as error:
            errors.append(error)

    with kept._creation_gate._lock:
        window = Thread(target=_open_window)
        window.start()
        time.sleep(0.2)
        gone.dispose()
    window.join(timeout=5.0)

    assert not window.is_alive()
    assert errors == []
    assert gone._creation_context_factory.calls == []
    assert kept._creation_context_factory.calls == [kept]


def test_a_gate_that_ends_while_the_window_waits_for_it_is_let_go() -> None:
    """
    A disposal can end a gate while the window waits for its lock. The window lets that lock go, so nobody else waiting
    for it hangs, and opens over the rest (#392).
    """
    ending, kept = _SpellStub("a"), _SpellStub("b")
    gate = ending._creation_gate
    lock = gate._lock
    holding, entered, leave = Event(), Event(), Event()

    def _dispose() -> None:
        """Hold the gate's lock until the window waits for it, then end the gate as a disposal does."""
        with lock:
            holding.set()
            time.sleep(0.2)
            gate.cleanup()

    def _open_window() -> None:
        """Open the window on its own thread and keep it open until told."""
        with CreationContextRebuild((ending, kept)):
            entered.set()
            leave.wait(5.0)

    disposal = Thread(target=_dispose)
    disposal.start()
    assert holding.wait(5.0)
    window = Thread(target=_open_window)
    window.start()
    assert entered.wait(5.0)

    # The window is still open, and the ended gate's lock is free all the same.
    assert lock.acquire(timeout=1.0)
    lock.release()
    leave.set()
    for thread in (disposal, window):
        thread.join(timeout=5.0)
        assert not thread.is_alive()
    assert ending._creation_context_factory.calls == []
    assert kept._creation_context_factory.calls == [kept]
