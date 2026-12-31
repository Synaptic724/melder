"""
Component tests: a change that fails right after it takes its claims gives them back (GitHub #564).

Before, such a change kept them: every later change of the same Book, and every link to it, waited the claim limit and
failed, until the process restarted.
"""
import threading
from collections.abc import Iterator
from typing import Callable, Type

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.embargo_manager.embargo_manager import (
    ChangeControlEmbargoManager,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.orchestrator.orchestrator import (
    ChangeControlOrchestrator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_mediator import (
    TransactionMediator,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.conduit.conduit import Conduit
from tests._threads_beside_changes_support import Threads, new_book, reset_aether


class Seed:
    """Bound before the root is conjured."""


class First:
    """The bind that fails."""


class Second:
    """An ordinary bind afterwards."""


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def root(name: str, *binds: type) -> Conduit:
    """
    Conjure a dynamic root of one frame, where a change gives up on a claim after half a second.

    Args:
        name: The root's name.
        *binds: The classes its Book binds, one for the whole program each.

    Returns:
        Conduit: The root.
    """
    book = new_book("failed_start")
    for thing in binds:
        book.bind(spell=thing, existence="unique", permissions="create")
    conduit = book.conjure(dynamic=True, name=name)
    conduit._get_required_transaction_mediator().configure(max_transaction_wait_time_in_seconds=0.5)
    return conduit


def fail_once(
        monkeypatch: pytest.MonkeyPatch, kind: type, method: str, error: Type[BaseException],
        after: bool = False,
) -> None:
    """
    Make the next call of one method fail, before it runs or after it.

    Args:
        monkeypatch: Puts the real method back after the test.
        kind: The class that has the method.
        method: The method's name.
        error: What to raise, once.
        after: Whether the real method runs first, so that what it did stands when the error arrives.
    """
    original: Callable[..., object] = getattr(kind, method)
    failed = threading.Event()

    def failing(*arguments: object, **options: object) -> object:
        """Fail the first call, then behave as the real method."""
        if failed.is_set():
            return original(*arguments, **options)
        failed.set()
        if after:
            original(*arguments, **options)
        raise error("made to fail")

    monkeypatch.setattr(kind, method, failing)


@pytest.mark.parametrize(
    ("kind", "method", "error", "after"),
    [
        (ChangeControlEmbargoManager, "try_acquire", KeyboardInterrupt, True),
        (ChangeControlOrchestrator, "_stage_request", RuntimeError, False),
        (TransactionSession, "__init__", RuntimeError, False),
        (TransactionMediator, "_register_transaction_session_locked", KeyboardInterrupt, False),
        (TransactionMediator, "_register_transaction_session_locked", KeyboardInterrupt, True),
    ],
    ids=[
        "an interrupt once the claims are taken",
        "staging fails",
        "the session fails",
        "an interrupt before the session is registered",
        "an interrupt after it is registered",
    ],
)
def test_a_change_that_fails_while_it_starts_leaves_the_next_one_free(
        monkeypatch: pytest.MonkeyPatch, kind: type, method: str, error: Type[BaseException], after: bool,
) -> None:
    """The same error reaches the caller, and the next changes of the Book run at once (GitHub #564)."""
    first, other = root("first", Seed), root("other")
    fail_once(monkeypatch, kind, method, error, after)

    with pytest.raises(error, match="made to fail"):
        first.bind(spell=First, existence="unique", permissions="create")

    first.bind(spell=Second, existence="unique", permissions="create")
    first.bind(spell=First, existence="unique", permissions="create")
    other.link(first)
    assert type(first.meld(Seed)) is Seed


def test_a_raising_audit_logger_leaves_the_next_change_free() -> None:
    """An audit logger runs after the claims are taken; when it raises, they are given back (GitHub #564)."""
    first, other = root("first", Seed), root("other")
    manager = first._aetheric_frame.dev_ops_manager.change_control_manager
    logged: list[str] = []

    def audit(request: object) -> None:
        """Raise for the first change only."""
        logged.append(str(request))
        if len(logged) == 1:
            raise ValueError("audit store is down")

    manager.set_audit_logger(audit)

    with pytest.raises(ValueError, match="audit store is down"):
        first.bind(spell=First, existence="unique", permissions="create")

    first.bind(spell=Second, existence="unique", permissions="create")
    other.link(first)
    assert len(logged) > 1


def test_a_start_that_gives_up_takes_nothing_from_the_change_that_holds() -> None:
    """A timed-out start leaves the holder's claims alone, and the next change runs once the holder ends."""
    first, other = root("first", Seed), root("other")
    held, release = threading.Event(), threading.Event()

    def hold() -> None:
        """Keep a link change of both roots open."""
        with first.transaction("link", conduits=[first, other]):
            held.set()
            assert release.wait(10)

    with Threads() as threads:
        threads.start(hold, "the holder")
        assert held.wait(10)
        try:
            with pytest.raises(RuntimeError, match="Timed out waiting for blocked scopes"):
                first.bind(spell=First, existence="unique", permissions="create")
            with pytest.raises(RuntimeError, match="Timed out waiting for blocked scopes"):
                first.bind(spell=Second, existence="unique", permissions="create")
        finally:
            release.set()

    first.bind(spell=First, existence="unique", permissions="create")
