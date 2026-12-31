"""
Shared helpers for tests in which melds, changes and ending conduits meet on several threads (wave 2 of #497).

Every wait has a limit, and `Threads` hands on what a thread raised. So a test that would hang fails instead, and an
error in a thread doesn't get lost.
"""
import sys
import threading
import time
from types import TracebackType
from typing import Any, Callable, ClassVar, Dict, List, Optional, Type

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook


def reset_aether() -> None:
    """Make a fresh Aether and rebind it on Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def make_class(name: str, **values: Any) -> type:
    """
    Make a class of its own for one test.

    Args:
        name: Its name, which is also what a meld by name asks for.
        **values: Its attributes. Two classes that differ in one of them are two versions of the same spell.

    Returns:
        type: The new class.
    """
    return type(name, (), {"__module__": __name__, "__qualname__": name, **values})


def new_book(frame: str, disposal: Optional[List[str]] = None) -> Spellbook:
    """
    Make an empty Book in a frame.

    Args:
        frame: The frame's name.
        disposal: The names of the methods that end an object, if the test needs one.

    Returns:
        Spellbook: The Book, not conjured yet.
    """
    configuration = SpellbookConfiguration(frame)
    if disposal is not None:
        configuration = configuration.with_disposal_method_names(disposal)
    return Spellbook(aetheric_frame=frame, configuration=configuration.with_defaults())


class TwoVersions:
    """
    A dynamic root whose Book has one spell, `Dep`, in two versions, and `Other`, which never changes.

    Contract:
        - Version 1 is active, and version 2 is parked. `notch()` makes version 2 active.
        - Everything can be read by other Books that link to it.
    """

    def __init__(self, frame: str, existence: str = "unique") -> None:
        """
        Bind, conjure, and park the second version.

        Args:
            frame: The frame's name.
            existence: How long an object of `Dep` lives.
        """
        self.frame: str = frame
        self.book: Spellbook = new_book(frame)
        self.first: str = self.book.bind(
            spell=make_class("Dep", version=1), existence=existence, permissions="create"
        )
        self.book.bind(spell=make_class("Other"), existence="unique", permissions="create")
        self.root: Conduit = self.book.conjure(dynamic=True, name="root")
        self.index: SpellIndex = self.root.get_spell_by_spell_id(self.first).spell_index
        self.second: str = self.root.bind_inactive(
            spell=make_class("Dep", version=2), spell_index=self.index, existence=existence, permissions="create"
        )

    def notch(self, **options: Any) -> None:
        """
        Make version 2 the active one.

        Args:
            **options: Handed on to `notch_spell`.
        """
        self.root.notch_spell(spell_index=self.index, spell_id=self.second, **options)

    def borrower(self, name: str) -> Conduit:
        """
        Conjure another root in the same frame, which borrows the whole index.

        Args:
            name: The new root's name.

        Returns:
            Conduit: The borrower.
        """
        borrower = new_book(self.frame).conjure(dynamic=True, name=name)
        borrower.link(self.root)
        borrower.add_index_to_contract(index=self.index, conduit=self.root, permissions="create")
        return borrower


class Threads:
    """
    Threads of one test that have to end with it.

    Contract:
        - `start(job)` runs a job on a thread of its own, and `join()` waits until all of them have ended.
        - What a job raised is in `errors`, under its name. `join()` raises the first one, unless the test has taken it
          out with `take_error()`.
        - As a context manager, it joins at the end of the block.
    """

    LIMIT_SECONDS: ClassVar[float] = 20.0

    def __init__(self) -> None:
        """Start with no thread."""
        self._threads: List[threading.Thread] = []
        self.errors: Dict[str, BaseException] = {}

    def __enter__(self) -> Threads:
        """Return the threads."""
        return self

    def __exit__(
            self,
            exc_type: Optional[Type[BaseException]],
            exc_value: Optional[BaseException],
            traceback: Optional[TracebackType],
    ) -> None:
        """
        Wait for the threads, but let an error of the block go first.

        Args:
            exc_type: The type of the block's error, if it raised one.
            exc_value: That error.
            traceback: Where it was raised.
        """
        if exc_type is None:
            self.join()

    def start(self, job: Callable[[], object], name: str = "thread") -> threading.Thread:
        """
        Run a job on a thread of its own.

        Args:
            job: What to run.
            name: The thread's name, under which its error is kept.

        Returns:
            threading.Thread: The started thread.
        """

        def _run() -> None:
            """Run the job, and keep what it raises."""
            try:
                job()
            except BaseException as error:
                self.errors[name] = error

        thread = threading.Thread(target=_run, name=name, daemon=True)
        self._threads.append(thread)
        thread.start()
        return thread

    def take_error(self, name: str) -> Optional[BaseException]:
        """
        Return what a thread raised, and don't count it as a failure any more.

        Args:
            name: The thread's name.

        Returns:
            Optional[BaseException]: Its error, or None.
        """
        return self.errors.pop(name, None)

    def join(self) -> None:
        """
        Wait until every thread has ended, and raise the first error that is left.

        Raises:
            AssertionError: When a thread is still running after `LIMIT_SECONDS`.
            BaseException: What a thread raised.
        """
        until = time.monotonic() + self.LIMIT_SECONDS
        for thread in self._threads:
            thread.join(max(0.0, until - time.monotonic()))
        hanging = [thread.name for thread in self._threads if thread.is_alive()]
        assert not hanging, f"still running after {self.LIMIT_SECONDS} s: {hanging}"
        for error in self.errors.values():
            raise error


def wait_until(happened: Callable[[], bool], what: str, limit: float = 10.0) -> None:
    """
    Wait until something has happened.

    Args:
        happened: Tells whether it has.
        what: What it is, for the message.
        limit: The longest wait, in seconds.

    Raises:
        AssertionError: When it hasn't happened in time.
    """
    until = time.monotonic() + limit
    while not happened():
        assert time.monotonic() < until, f"never happened: {what}"
        time.sleep(0.001)


def ends_at(
        monkeypatch: pytest.MonkeyPatch,
        kind: type,
        method: str,
        caller: str,
        ending: Conduit,
        about: Optional[object] = None,
) -> List[str]:
    """
    Let a root end on a thread of its own at the moment in which `caller` calls `method`, and hold that call meanwhile.

    Contract:
        - Happens once, at the first such call. The call goes on when the root has ended.
        - An error of the ending root's thread is raised here, and so is one that never ends.

    Args:
        monkeypatch: Puts the real method back after the test.
        kind: The class that has the method.
        method: The method's name.
        caller: The name of the function that has to be the one that calls it.
        ending: The root that ends.
        about: When it's given, only a call that has this object among its arguments counts.

    Returns:
        List[str]: Gets the root's name once it has ended. Empty when the moment never came.
    """
    original = getattr(kind, method)
    ended: List[str] = []

    def held(*arguments: Any, **options: Any) -> Any:
        """The real method. Before the call that counts, the other root ends."""
        counts = about is None or any(argument is about for argument in arguments)
        if not ended and counts and sys._getframe(1).f_code.co_name == caller:
            ended.append(str(ending.name))
            with Threads() as threads:
                threads.start(ending.cleanup)
        return original(*arguments, **options)

    monkeypatch.setattr(kind, method, held)
    return ended
