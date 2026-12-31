"""
Component: a root that ends beside the roots that it is linked with (wave 2 of #497; #415, 0.2.8357).

Until 0.2.8356, the end of a root ended its links without the lock of the other side, and took its spells apart while a
borrower's check could still be reading them. So `cleanup_spell` or a bind of another root failed, although nothing was
wrong there. Now each link ends under the locks of both sides, and the end of a root lets earlier checks end first,
within the one second that it gives to running melds already.

Each test forces the order.
"""
import logging
import threading
import time
from typing import Callable, Dict, Hashable, ItemsView, Iterator, List, ValuesView

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.spellbook.spell import Spell
from melder.utilities.helpers.init_helpers import InitHelpers
from tests._threads_beside_changes_support import Threads, make_class, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class _TellsAfterTheFirst(Dict[str, Contract]):
    """
    A ward's contracts, which tell when a walk over their values has got the first one.

    Contract:
        - `values()` walks the live dict, and calls `reached` between the first contract and the second.
        - Everything else is the dict's own.
    """

    def __init__(self, source: Dict[str, Contract], reached: Callable[[], None]) -> None:
        """
        Take over what `source` holds.

        Args:
            source: The ward's own contracts.
            reached: Called on the walking thread, once a walk has got its first contract.
        """
        super().__init__(source)
        self._reached = reached

    def values(self) -> Iterator[Contract]:
        """Return a walk over the live values that tells after the first one."""
        return self._walk()

    def _walk(self) -> Iterator[Contract]:
        """
        Go through the live values.

        Yields:
            Contract: Each contract.
        """
        walk = iter(dict.values(self))
        for number, contract in enumerate(walk):
            if number == 1:
                self._reached()
            yield contract


class _TellsWhenCopied(Dict[Hashable, Spell]):
    """
    One of a Book's maps, which tells when somebody has copied it.

    Contract:
        - `copy()`, `items()` and `values()` answer from a copy, and call `copied` once that copy is made.
        - Everything else is the dict's own.
    """

    def __init__(self, source: Dict[Hashable, Spell], copied: Callable[[], None]) -> None:
        """
        Take over what `source` holds.

        Args:
            source: The Book's own map.
            copied: Called after each copy, on the thread that made it.
        """
        super().__init__(source)
        self._copied = copied

    def copy(self) -> Dict[Hashable, Spell]:
        """Return a plain copy, and tell."""
        taken = dict(dict.items(self))
        self._copied()
        return taken

    def items(self) -> ItemsView[Hashable, Spell]:
        """Return the items of a copy, and tell."""
        return self.copy().items()

    def values(self) -> ValuesView[Spell]:
        """Return the values of a copy, and tell."""
        return self.copy().values()


def test_cleanup_spell_works_while_a_linked_root_ends() -> None:
    """The root ends in the middle of the walk that takes the spell out of every contract."""
    book = new_book("cleanup-beside-an-end")
    gone = book.bind(spell=make_class("Gone"), existence="unique", permissions="create")
    lender = book.conjure(dynamic=True, name="lender")
    borrowers = [new_book("cleanup-beside-an-end").conjure(dynamic=True, name=f"b{number}") for number in range(3)]
    for borrower in borrowers:
        borrower.link(lender)
    threads = Threads()
    started: List[threading.Thread] = []

    def _let_one_end() -> None:
        """Let the last borrower end, once, and give it time to get as far as it can."""
        if not started:
            started.append(threads.start(borrowers[-1].cleanup, "ends"))
            started[0].join(0.3)

    ward = lender._conduit_ward
    ward._contracts = _TellsAfterTheFirst(ward._contracts, _let_one_end)
    lender.cleanup_spell(spell_id=gone)
    threads.join()

    assert started, "the walk has to have been interrupted, or this shows nothing"
    assert borrowers[-1].cleaned
    with pytest.raises(KeyError):
        lender.meld("Gone")
    assert {contract._get_peer(ward)._conduit for contract in dict.values(ward._contracts)} == set(borrowers[:-1])


def _lender_ends_at(moment: int, call: str) -> bool:
    """
    Let a lender's root end at one moment of a borrower's bind or check.

    Args:
        moment: After which copy of the borrower's maps, counted from 0, the lender ends.
        call: `bind` or `check`.

    Returns:
        bool: True when the lender ended there. False when the call made fewer copies than that.

    Raises:
        Exception: What the borrower's call raised.
    """
    frame = f"lender-ends-{call}-{moment}"
    threads = Threads()
    started: List[threading.Thread] = []
    copies: List[None] = []
    armed: List[bool] = []

    def _copied() -> None:
        """Count the copies of the borrower's call, and let the lender end at the right one."""
        if not armed or threading.current_thread() in started:
            return
        copies.append(None)
        if len(copies) - 1 == moment:
            started.append(threads.start(lender.cleanup, "ends"))
            started[0].join(0.2)

    lender_book = new_book(frame)
    lent = [
        lender_book.bind(
            spell=make_class(f"Lent{number}", frame=frame), existence="unique", permissions="create"
        )
        for number in range(3)
    ]
    lender = lender_book.conjure(dynamic=True, name="lender")
    book = new_book(frame)
    book.get_configuration().set_property("phase_scheduler_workers_per_spellbook", 1)
    book._spell_id_pool = _TellsWhenCopied(book._spell_id_pool, _copied)
    book._spells = _TellsWhenCopied(book._spells, _copied)
    book._contracted_spells_by_id = _TellsWhenCopied(book._contracted_spells_by_id, _copied)
    borrower = book.conjure(dynamic=True, name="borrower")
    borrower.link(lender)
    for spell_id in lent:
        borrower.add_spell_to_contract(spell_id=spell_id, conduit=lender)
    armed.append(True)
    try:
        if call == "bind":
            borrower.bind(spell=make_class("Late", frame=frame), existence="unique")
        else:
            borrower.validate_resolution()
    finally:
        armed.clear()
        threads.join()
    return bool(started)


@pytest.mark.parametrize("call", ["bind", "check"])
def test_a_borrowers_call_works_at_whatever_moment_its_lender_ends(call: str) -> None:
    """The lender's end waits until the check has ended that has already copied the lent spells."""
    moment = 0
    while _lender_ends_at(moment, call):
        moment += 1
    assert moment > 0, "the lender has to have ended at least once in the middle of the call"


def test_linked_roots_that_end_at_the_same_moment_both_end(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both have read their links before either ends one. Each needs both locks, and neither holds its own meanwhile."""
    first = new_book("both-end").conjure(dynamic=True, name="first")
    second = new_book("both-end").conjure(dynamic=True, name="second")
    first.link(second)
    both_have_read = threading.Barrier(2, timeout=10)
    find = ConduitWard._remove_contract
    met: List[bool] = []

    def _meet(self: ConduitWard, target_conduit: Conduit) -> bool:
        """Say that this side has come to end the link."""
        met.append(True)
        return find(self, target_conduit)

    read = ConduitWard._sever_all_linked_conduits

    def _read_together(self: ConduitWard) -> object:
        """Let both sides begin at the same moment."""
        if self._contracts:
            both_have_read.wait()
        return read(self)

    monkeypatch.setattr(ConduitWard, "_remove_contract", _meet)
    monkeypatch.setattr(ConduitWard, "_sever_all_linked_conduits", _read_together)
    with Threads() as threads:
        threads.start(first.cleanup, "first")
        threads.start(second.cleanup, "second")

    assert first.cleaned and second.cleaned
    assert met == [True], "the link ends once"


def test_the_end_of_a_root_gives_a_check_and_a_meld_that_hang_one_second_together() -> None:
    """The limit is the one that melds had already. The check gets what the meld has left of it."""
    book = new_book("one-second")
    let_go = threading.Event()
    inside = threading.Event()

    class Slow:
        """Its constructor waits for the test."""

        def __init__(self) -> None:
            """Say that it runs, and wait."""
            inside.set()
            let_go.wait(10)

    book.bind(spell=Slow, existence="many")
    root = book.conjure(dynamic=True, name="root")
    checks = root._aetheric_frame._running_checks
    checking = threading.Event()

    def _check() -> None:
        """Count as a check until the test ends it."""
        with checks.registered():
            checking.set()
            let_go.wait(10)

    threads = Threads()
    threads.start(_check, "check")
    threads.start(lambda: root.meld("Slow"), "meld")
    assert inside.wait(10) and checking.wait(10)

    started = time.monotonic()
    root.cleanup()
    took = time.monotonic() - started
    let_go.set()
    threads.take_error("meld")  # a meld that outstays the end of its root fails when it leaves, as before
    for thread in threads._threads:
        thread.join(10)

    assert 0.9 < took < 1.8


def test_a_check_that_outstays_the_end_of_a_root_is_logged() -> None:
    """The end goes on after its second, and says so."""
    texts: List[str] = []

    class _Lines(logging.Handler):
        """Keeps the text of every record."""

        def emit(self, record: logging.LogRecord) -> None:
            """
            Keep one record's text.

            Args:
                record: The logged record.
            """
            texts.append(record.getMessage())

    logger = logging.getLogger("melder-check-outstays")
    handler = _Lines()
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    root = new_book("outstays").conjure(dynamic=True, name="root")
    root._logger = InitHelpers.resolve_safe_logger(logger)
    checks = root._aetheric_frame._running_checks
    checking, let_go = threading.Event(), threading.Event()

    def _check() -> None:
        """Count as a check until the test ends it."""
        with checks.registered():
            checking.set()
            let_go.wait(10)

    with Threads() as threads:
        threads.start(_check)
        assert checking.wait(10)
        root.cleanup()
        let_go.set()
    logger.removeHandler(handler)

    assert root.cleaned
    assert any("with a check still running" in text for text in texts)


def test_a_root_that_ends_inside_its_own_threads_check_does_not_wait_for_it() -> None:
    """A thread can't wait for itself, so its own check doesn't count."""
    root = new_book("own-check").conjure(dynamic=True, name="root")
    with root._aetheric_frame._running_checks.registered():
        started = time.monotonic()
        root.cleanup()
        assert time.monotonic() - started < 0.9


def test_a_root_still_ends_when_its_frame_has_ended_its_count_of_checks() -> None:
    """When the frame is cleaned up itself, nothing is left to wait for."""
    root = new_book("frame-first").conjure(dynamic=True, name="root")
    root._aetheric_frame._running_checks.cleanup()
    root.cleanup()
    assert root.cleaned


def test_a_failing_wait_for_checks_does_not_stop_the_end_of_a_root(monkeypatch: pytest.MonkeyPatch) -> None:
    """The step is best effort, like the others of a teardown."""
    root = new_book("wait-fails").conjure(dynamic=True, name="root")
    book = root._spellbook

    def _fail(*, until: float) -> bool:
        """Fail in place of the wait."""
        raise RuntimeError("forced: the wait fails")

    checks = root._aetheric_frame._running_checks

    class _Failing:
        """A count of checks whose wait fails."""

        cleaned = False
        wait_for_earlier = staticmethod(_fail)
        cleanup = staticmethod(checks.cleanup)

    monkeypatch.setattr(root._aetheric_frame, "_running_checks", _Failing())
    root.cleanup()
    assert root.cleaned and book.cleaned
