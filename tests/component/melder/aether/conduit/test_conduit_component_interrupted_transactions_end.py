"""
Component: a change that an interrupt leaves has ended, like one that any error leaves (wave 2 of #497; #483, 0.2.8357).

An interrupt, such as the KeyboardInterrupt of a Ctrl+C, isn't an `Exception`. Until 0.2.8356 it left the transaction
open: the next bind joined a window that nobody would close, every other thread's change waited 30 seconds and was
refused, and after a Ctrl+C in the wait of a notch, the creation gates stayed closed for good.
"""
import time
from typing import Any, Callable, Dict, Iterator, List, Tuple

import pytest

from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_session import (
    TransactionSession,
)
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization import creation_gate, creation_gate_controller
from tests._threads_beside_changes_support import Threads, TwoVersions, make_class, new_book, reset_aether

Change = Callable[[], object]


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def _interrupt(*arguments: Any, **values: Any) -> None:
    """
    Raise what a Ctrl+C raises, in place of a step.

    Args:
        *arguments: What the step would have got.
        **values: What the step would have got by name.
    """
    raise KeyboardInterrupt("forced")


def _works_on_another_thread(change: Change) -> None:
    """
    Make a change on a thread that knows nothing of the interrupted one, and see that it isn't kept waiting.

    Args:
        change: The change.

    Raises:
        BaseException: What the change raised.
    """
    started = time.monotonic()
    with Threads() as threads:
        threads.start(change, "another thread's change")
    assert time.monotonic() - started < 10, "until 0.2.8356 it waited 30 seconds and was refused"


def test_an_interrupted_bind_window_ends_and_the_next_bind_opens_one_of_its_own() -> None:
    """The interrupt goes on, what was bound stays bound, and other threads can meld it."""
    book = new_book("bind-window")
    root = book.conjure(dynamic=True, name="root")
    with pytest.raises(KeyboardInterrupt):
        with book.transaction("bind"):
            late = book.bind(spell=make_class("Late"), existence="unique")
            raise KeyboardInterrupt()

    assert not book._binding_transaction_is_active()
    _works_on_another_thread(lambda: root.meld(spell_id=late))
    book.bind(spell=make_class("Next"), existence="unique")
    assert not book._binding_transaction_is_active(), "the next bind has opened and closed its own window"
    _works_on_another_thread(lambda: root.meld("Next"))


def test_an_interrupted_transaction_of_a_conduit_ends() -> None:
    """Another thread can link the same conduits at once."""
    first = new_book("link-window").conjure(dynamic=True, name="first")
    second = new_book("link-window").conjure(dynamic=True, name="second")
    with pytest.raises(KeyboardInterrupt):
        with first.transaction("link", conduits=[first, second]):
            raise KeyboardInterrupt()

    _works_on_another_thread(lambda: first.link(second))


def _direct_calls(world: TwoVersions) -> Dict[str, Tuple[type, str, Change]]:
    """
    Return the direct calls of a conduit that run in a transaction of their own.

    Args:
        world: The world that they change.

    Returns:
        Dict[str, Tuple[type, str, Change]]: For each call, the class and the name of the step inside it, and the call.
    """
    root = world.root
    borrower = new_book(world.frame).conjure(dynamic=True, name="borrower")
    borrower.link(root)
    lent = root.bind(spell=make_class("Lent"), existence="unique", permissions="create")
    # A third version, split off into an index of its own, so that it can be added again.
    split_off = root.bind_inactive(
        spell=make_class("Dep", version=3), spell_index=world.index, existence="unique", permissions="create"
    )
    root.remove_from_spell_index(spell_id=split_off, source_index=world.index)
    spell_values = {"spell_id": lent, "conduit": root}
    index_values = {"index": world.index, "conduit": root}
    return {
        "notch_spell": (Spellbook, "_notch_spell", world.notch),
        "add_to_spell_index": (
            Spellbook, "_add_to_spell_index",
            lambda: root.add_to_spell_index(spell_id=split_off, target_index=world.index),
        ),
        "remove_from_spell_index": (
            Spellbook, "_remove_from_spell_index",
            lambda: root.remove_from_spell_index(spell_id=world.second, source_index=world.index),
        ),
        "add_spell_to_contract": (
            ConduitWard, "_add_spell_to_contract", lambda: borrower.add_spell_to_contract(**spell_values),
        ),
        "add_index_to_contract": (
            ConduitWard, "_add_index_to_contract", lambda: borrower.add_index_to_contract(**index_values),
        ),
    }


@pytest.mark.parametrize("call", [
    "notch_spell", "add_to_spell_index", "remove_from_spell_index", "add_spell_to_contract", "add_index_to_contract",
])
def test_an_interrupted_direct_call_ends_its_transaction(call: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The interrupt goes on, and another thread makes the same change at once."""
    world = TwoVersions("direct-calls")
    owner, step, change = _direct_calls(world)[call]
    with monkeypatch.context() as patched:
        patched.setattr(owner, step, _interrupt)
        with pytest.raises(KeyboardInterrupt, match="forced"):
            change()

    assert world.root._creation_gate.enabled
    _works_on_another_thread(change)


def test_an_interrupted_removal_of_an_index_from_a_contract_ends_its_transaction(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The index is still lent, and another thread can take it out at once."""
    world = TwoVersions("remove-index")
    borrower = world.borrower("borrower")

    def _remove() -> None:
        """Take the index out of the contract."""
        borrower.remove_index_from_contract(index_id=world.index.id, conduit=world.root)

    with monkeypatch.context() as patched:
        patched.setattr(ConduitWard, "_remove_index_from_contract", _interrupt)
        with pytest.raises(KeyboardInterrupt, match="forced"):
            _remove()

    assert borrower.meld("Dep").version == 1
    _works_on_another_thread(_remove)


def test_an_interrupt_after_the_switch_undoes_the_notch(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first version is active again, for the root and for the borrower that had followed already."""
    world = TwoVersions("after-the-switch")
    borrower = world.borrower("borrower")
    move = ConduitWard._emit_index_notch
    moves: List[str] = []

    def _move_and_interrupt(self: ConduitWard, *arguments: Any) -> None:
        """Let the borrowers follow, and interrupt the notch the first time."""
        move(self, *arguments)
        moves.append("moved")
        if len(moves) == 1:
            raise KeyboardInterrupt("forced")

    monkeypatch.setattr(ConduitWard, "_emit_index_notch", _move_and_interrupt)
    with pytest.raises(KeyboardInterrupt, match="forced"):
        world.notch()

    assert world.index.selected_spell_id == world.first
    assert [conduit.meld("Dep").version for conduit in (world.root, borrower)] == [1, 1]
    _works_on_another_thread(world.notch)
    assert [conduit.meld("Dep").version for conduit in (world.root, borrower)] == [2, 2]


def test_an_interrupt_while_a_notch_waits_for_a_running_meld_opens_the_gates_again(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """That wait is where a Ctrl+C is most likely to come. Every gate is open again, and nothing is claimed."""
    world = TwoVersions("while-it-waits")
    borrower = world.borrower("borrower")

    class _Clock:
        """The clock of the gates, whose sleep is the moment of the interrupt."""

        monotonic = staticmethod(time.monotonic)
        sleep = staticmethod(_interrupt)

    borrower._creation_gate.admit_ticket()
    with monkeypatch.context() as patched:
        patched.setattr(creation_gate, "time", _Clock)
        patched.setattr(creation_gate_controller, "time", _Clock)
        with pytest.raises(KeyboardInterrupt, match="forced"):
            world.notch()
    borrower._creation_gate.unregister_ticket()

    assert [conduit._creation_gate.enabled for conduit in (world.root, borrower)] == [True, True]
    assert [conduit.meld("Dep").version for conduit in (world.root, borrower)] == [1, 1]
    _works_on_another_thread(world.notch)


def test_an_interrupted_commit_gives_its_claims_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """The interrupt comes while the change commits. The next change isn't kept waiting for its claims."""
    world = TwoVersions("while-it-commits")
    with monkeypatch.context() as patched:
        patched.setattr(TransactionSession, "run_commit_pipeline", _interrupt)
        with pytest.raises(KeyboardInterrupt, match="forced"):
            world.notch()

    assert world.root._creation_gate.enabled
    _works_on_another_thread(
        lambda: world.root.notch_spell(spell_index=world.index, spell_id=world.first)
    )
    assert world.root.meld("Dep").version == 1


def test_an_ordinary_error_still_ends_a_transaction_and_goes_on() -> None:
    """What was right before stays right."""
    book = new_book("ordinary-error")
    root: Conduit = book.conjure(dynamic=True, name="root")
    with pytest.raises(ValueError, match="mine"):
        with root.transaction("bind"):
            raise ValueError("mine")
    assert not book._binding_transaction_is_active()
