import threading
import time
from contextlib import contextmanager
from typing import ClassVar, Dict, Iterator, Tuple

from melder.utilities.general_base.cleanable import Cleanable


class RunningChecks(Cleanable):
    """
    The checks that are running in one frame, so that a cleanup can wait for those that may still hold its spell.

    Purpose:
        A check goes over a copy of a Spellbook's spells. The copy keeps the loop safe, but the spells in it are the
        live ones. So `cleanup_spell` takes its spell off every list first, then waits here until the checks that were
        running by then have ended, and only then takes the spell apart. A check that begins later can't see the spell
        any more, so nobody has to wait for that one (GitHub #391, 0.2.8351).
        A check of the whole Book needs more: it reads the lists several times and compares what it found. When a spell
        leaves them in between, it takes the Book for broken. So a cleanup lets one that is running end before it takes
        its spell off the lists.

    Contract:
        - `registered()` counts the calling thread's check as running for as long as its block runs. It never waits for
          a cleanup.
        - `wait_for_earlier()` returns once every check that was registered before the call has ended, or every one of
          the whole Book when it is asked for those only. It doesn't wait for one that registers later, however many
          those are, nor for one of its own thread.
        - It waits until the given moment at most, and then answers False instead of waiting on. A cleanup takes one
          moment, `deadline()`, for both of its waits, so it never waits longer than `WAIT_SECONDS`.
        - A check, here, is everything that reads spells out of a copy without holding the Book's lock: a run of the
          compiler's phases, and the few reads outside one that do the same.

    Owned State:
        - `_ended`: the condition that a check notifies when it ends. Its lock guards the two fields below.
        - `_running`: the number of each check that is running, with the thread that runs it and whether it is one of
          the whole Book.
        - `_next_number`: the number that the next check gets. Every lower one belongs to a check that began earlier.

    Threading:
        Any thread may call either method at any time. The lock is held for a few steps, and never while a check or a
        cleanup works, so registering holds no check up. The numbers are what lets the wait end: under a steady stream
        of checks there may never be a moment without one, but the earlier ones always end. A thread that waits must
        hold no lock that a check takes.

    Lifecycle / Cleanup:
        One `AethericFrame` owns it, from the frame's birth to its cleanup. `cleanup()` lets a waiting thread go on. It
        keeps `_ended`, because a check can outlive its frame: a root's teardown waits one second for the melds inside
        it, and then goes on. Such a check meets the cleaned flag under the lock and ends without an error of its own.

    Registration:
        MELDER KERNEL - guarded. Each frame creates its own; a user has no reason to register one as a spell.

    Subsystem Context:
        A neighbour of the gates in `utilities/synchronization/`. A gate holds newcomers back until everybody inside has
        left. This one holds nobody back, and waits only for those who were there first.

    System Context:
        One for each frame and not for each Spellbook, because a borrower's check reads the spells that its lender lent
        it, and a link never leaves its frame.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The checks running in one frame. registered() counts the calling thread's check while its
        block runs; wait_for_earlier() waits, until a deadline, for the checks that began before it. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + ["_ended", "_running", "_next_number"]

    # The longest a cleanup waits for checks, all in all (the owner's decision of 2026-12-28, GitHub #391). It only
    # matters when a check hangs: one of a whole Book with 3,000 spells took about a second that day.
    WAIT_SECONDS: ClassVar[float] = 10.0

    def __init__(self) -> None:
        """
        Start with no check running.

        Returns:
            None.
        """
        super().__init__()
        self._ended: threading.Condition = threading.Condition()
        self._running: Dict[int, Tuple[int, bool]] = {}
        self._next_number: int = 0

    def cleanup(self) -> None:
        """
        End the count, and let a thread that still waits go on.

        Contract:
            - Idempotent, and double-checked under the lock.
            - Whoever waits in `wait_for_earlier()` is woken and gets True: nothing is left to wait for.
            - Keeps `_ended`, a documented post-cleanup field: a check that is still running takes its lock when it
              ends, and reads the cleaned flag under it.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._ended:
            if self._cleaned:
                return
            self._cleaned = True
            self._ended.notify_all()
            del self._running
            del self._next_number

    @staticmethod
    def deadline() -> float:
        """
        Return the moment until which a cleanup that begins now may wait.

        Returns:
            float: `WAIT_SECONDS` from now, on the clock of `time.monotonic()`.
        """
        return time.monotonic() + RunningChecks.WAIT_SECONDS

    @contextmanager
    def registered(self, *, whole_book: bool = False) -> Iterator[None]:
        """
        Count the calling thread's check as running while the block runs.

        Contract:
            - Enter it before the check makes its first copy, and after everything that the check has to wait for, such
              as a rebuild window or a claim. Otherwise a cleanup could wait for a check that waits for the cleanup's
              own thread.
            - The check ends with the block, also when the block raises. The error goes on unchanged.
            - A block inside another one on the same thread counts as a check of its own.

        Args:
            whole_book: True for a check of every spell in the Book, which no cleanup may take a spell from while it
                runs.

        Yields:
            None.

        Raises:
            RuntimeError: If the frame that owns this has been cleaned up.
        """
        with self._ended:
            self.check_cleaned()
            number = self._next_number
            self._next_number += 1
            self._running[number] = (threading.get_ident(), whole_book)
        try:
            yield
        finally:
            with self._ended:
                if not self._cleaned:
                    del self._running[number]
                    self._ended.notify_all()

    def wait_for_earlier(self, *, until: float, whole_book_only: bool = False) -> bool:
        """
        Wait until the checks that were registered before this call have ended.

        Contract:
            - A cleanup calls it twice. The first time, before it touches the lists, for the checks of the whole Book
              only. The second time, once the spell is off every list that a check copies and before the spell is taken
              apart, for all of them.
            - The calling thread's own checks don't count: it can't wait for itself.
            - The caller holds no lock that a check takes.

        Args:
            until: The moment at which to stop waiting (`deadline()`). One that has passed makes this a mere look.
            whole_book_only: True to wait only for checks of the whole Book.

        Returns:
            bool: True once those checks have ended, or when the frame was cleaned up meanwhile. False when one of them
            was still running at `until`.

        Raises:
            RuntimeError: If the frame that owns this had been cleaned up before the call.
        """
        with self._ended:
            self.check_cleaned()
            first_later = self._next_number
            return self._ended.wait_for(
                lambda: self._cleaned or not self._has_earlier(first_later, whole_book_only),
                timeout=max(0.0, until - time.monotonic()),
            )

    def _has_earlier(self, first_later: int, whole_book_only: bool) -> bool:
        """
        Tell whether another thread still runs a check with a lower number.

        Args:
            first_later: The first number that doesn't count.
            whole_book_only: True to look only at checks of the whole Book.

        Returns:
            bool: True while such a check is running.

        Threading:
            The caller holds the lock of `_ended`.
        """
        own_thread = threading.get_ident()
        return any(
            number < first_later and thread != own_thread and (whole_book or not whole_book_only)
            for number, (thread, whole_book) in self._running.items()
        )
