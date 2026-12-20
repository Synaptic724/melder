"""
Probe (evidence only, not a test): a collection racing cleanup() on a WeakConcurrentList and a WeakConcurrentSet.

Forced interleaving, one container at a time, auto_prune on:
  1. Thread B (the collector) owns the only strong reference to a member and drops it, so the member is freed on B and
     its node's weakref callback runs there: the container's collect callback passes its `_cleaned` check and then
     calls acquire() on the lock, which the gate holds back.
  2. Thread A runs cleanup(). When cleanup's locked block ends (the lock released), the gate lets B take the lock -
     B takes the lock object AFTER cleanup's locked block - and A waits until B holds it.
  3. A finishes cleanup(), which deletes `_lock`. Only then does the gate let B carry on.
  4. B's collect callback sees the container cleaned, returns, and must release the lock it holds.
Afterwards the main thread tries the real lock: free means the callback released it; held means it never will be
(the lock's owner, thread B, has exited).
"""
import threading
from types import TracebackType
from typing import Any, Callable, Optional, Type

from melder.utilities.data_structures.weak_data_structures.weak_concurrent_list import WeakConcurrentList
from melder.utilities.data_structures.weak_data_structures.weak_concurrent_set import WeakConcurrentSet

WAIT_SECONDS = 5.0


class Member:
    """A weak-referenceable member."""


class GatedLock:
    """A real RLock behind a gate that orders the collector's direct acquire() against cleanup's `with` block."""

    def __init__(self) -> None:
        self.inner = threading.RLock()
        self.armed = False
        self.collector_ident: Optional[int] = None
        self.collector_waiting = threading.Event()
        self.cleanup_block_done = threading.Event()
        self.collector_acquired = threading.Event()
        self.lock_deleted = threading.Event()

    def __enter__(self) -> bool:
        return self.inner.acquire()

    def __exit__(
            self,
            exc_type: Optional[Type[BaseException]],
            exc: Optional[BaseException],
            tb: Optional[TracebackType],
    ) -> None:
        self.inner.release()
        if self.armed and threading.get_ident() != self.collector_ident:
            # cleanup()'s locked block just ended: let the collector take the lock, and wait until it holds it.
            self.cleanup_block_done.set()
            self.collector_acquired.wait(WAIT_SECONDS)

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        if self.armed and threading.get_ident() == self.collector_ident:
            self.collector_waiting.set()
            self.cleanup_block_done.wait(WAIT_SECONDS)
            got = self.inner.acquire()
            self.collector_acquired.set()
            # Hold the collector here until cleanup() has deleted `_lock`.
            self.lock_deleted.wait(WAIT_SECONDS)
            return got
        return self.inner.acquire(blocking, timeout)

    def release(self) -> None:
        self.inner.release()


def race(name: str, container: Any, insert: Callable[[Member], None], cleanup: Callable[[], None]) -> None:
    gate = GatedLock()
    container._lock = gate
    member_added = threading.Event()
    drop_member = threading.Event()

    def collector() -> None:
        gate.collector_ident = threading.get_ident()
        member = Member()  # owned by B, so dropping B's only reference frees it at once, on B
        insert(member)
        member_added.set()
        drop_member.wait(WAIT_SECONDS)
        del member

    def cleaner() -> None:
        cleanup()
        gate.lock_deleted.set()

    b = threading.Thread(target=collector, name=f"{name}-collector")
    b.start()
    member_added.wait(WAIT_SECONDS)
    gate.armed = True
    drop_member.set()
    if not gate.collector_waiting.wait(WAIT_SECONDS):
        print(f"{name}: the collection did not reach the collect callback's acquire on thread B; probe inconclusive")
        gate.cleanup_block_done.set()
        gate.lock_deleted.set()
        b.join(WAIT_SECONDS)
        return
    a = threading.Thread(target=cleaner, name=f"{name}-cleanup")
    a.start()
    a.join(WAIT_SECONDS * 3)
    b.join(WAIT_SECONDS * 3)
    free = gate.inner.acquire(timeout=1.0)
    if free:
        gate.inner.release()
    print(
        f"{name}: collector took the lock after cleanup's block={gate.collector_acquired.is_set()}, "
        f"_lock deleted before it carried on={gate.lock_deleted.is_set()}, threads finished="
        f"{not a.is_alive() and not b.is_alive()} -> lock {'RELEASED' if free else 'LEFT HELD'}"
    )


weak_list: WeakConcurrentList[Member] = WeakConcurrentList(auto_prune=True)
race("WeakConcurrentList", weak_list, weak_list.append, weak_list.cleanup)

weak_set: WeakConcurrentSet[Member] = WeakConcurrentSet(auto_prune=True)
race("WeakConcurrentSet", weak_set, weak_set.add, weak_set.cleanup)
