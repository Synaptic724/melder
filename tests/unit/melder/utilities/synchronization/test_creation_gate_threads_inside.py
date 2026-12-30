"""
Unit: a creation gate and a thread that is inside it already, and changes of several gates (wave 2 of #497; #473 and
#479, 0.2.8357).

A door notes its gate in a local variable named `entered_gate` once it was let in. A thread that would have to wait at
a closed gate looks through its own calls for that note. Found, it gets in again, because whoever has closed the gate
waits for it.
"""
import ast
import threading
import time
from pathlib import Path
from typing import Callable, Iterator, List, Optional

import pytest

import melder
from melder.utilities.synchronization.creation_gate import CreationGate
from melder.utilities.synchronization.creation_gate_controller import CreationGateController


class _Inside:
    """
    A door for the tests, with the note that the real ones make.

    Contract:
        - `run(gate, step)` takes a ticket, notes the gate, runs the step, and gives the ticket back.
    """

    @staticmethod
    def run(gate: CreationGate, step: Callable[[], object]) -> object:
        """
        Run a step inside a gate, as a door does.

        Args:
            gate: The gate.
            step: What to call while inside.

        Returns:
            object: What the step returned.
        """
        gate.admit_ticket()
        entered_gate = gate
        try:
            return step()
        finally:
            entered_gate.unregister_ticket()


def _gets_in(gate: CreationGate) -> bool:
    """
    Tell whether a thread that isn't inside gets into a gate right away.

    Args:
        gate: The gate.

    Returns:
        bool: True when it got in within a tenth of a second.
    """
    entered = threading.Event()

    def _enter() -> None:
        """Take a ticket and give it back."""
        gate.admit_ticket()
        entered.set()
        gate.unregister_ticket()

    threading.Thread(target=_enter, daemon=True).start()
    return entered.wait(0.1)


@pytest.fixture
def controller() -> Iterator[CreationGateController]:
    """Give a controller with two lineages: `root-1` with a scope, and `root-2`."""
    controller = CreationGateController()
    controller.create_conduit_gate("root-1")
    controller.create_conduit_gate("scope-1", root_conduit_id="root-1")
    controller.create_conduit_gate("root-2")
    yield controller
    controller.cleanup()


def test_a_thread_that_is_inside_gets_in_again_while_the_gate_is_closed() -> None:
    """It takes a second ticket of its own, and gives it back. Another thread waits."""
    gate = CreationGate()
    counts: List[int] = []
    outsider = threading.Thread(target=lambda: _Inside.run(gate, lambda: None), daemon=True)

    def _come_again() -> None:
        """Close the gate, as a change would, come to it once more, and let another thread wait at it."""
        gate.close()
        # Counted before the other thread starts: it takes a ticket of its own once the gate opens.
        _Inside.run(gate, lambda: counts.append(gate.active_ticket_count()))
        outsider.start()
        outsider.join(0.1)
        assert outsider.is_alive()

    _Inside.run(gate, _come_again)
    gate.open()
    outsider.join(10)
    assert not outsider.is_alive()
    assert counts == [2]
    assert gate.active_ticket_count() == 0


def test_the_note_does_not_outlive_the_call_that_made_it() -> None:
    """A thread that has left the gate isn't inside any more."""
    gate = CreationGate()
    assert _Inside.run(gate, gate.calling_thread_is_inside) is True
    assert gate.calling_thread_is_inside() is False
    assert CreationGate.entered_by_calling_thread() == []


def test_another_threads_ticket_does_not_let_this_thread_in() -> None:
    """Being inside is a matter of the thread, and not of the gate."""
    gate = CreationGate()
    answers: List[bool] = []

    def _ask_elsewhere() -> None:
        """Ask on a thread that isn't inside."""
        thread = threading.Thread(target=lambda: answers.append(gate.calling_thread_is_inside()))
        thread.start()
        thread.join(10)

    _Inside.run(gate, _ask_elsewhere)
    assert answers == [False]


def test_a_terminally_closed_gate_refuses_a_thread_that_is_inside() -> None:
    """At the end of a root, a meld that is still inside can't begin another one, as before."""
    gate = CreationGate()

    def _come_again() -> None:
        """Close the gate for good, without waiting for this thread, and come to it once more."""
        with pytest.raises(RuntimeError):
            gate.close_and_wait_until_free(timeout=0)
        with pytest.raises(RuntimeError, match="CreationGate is closed"):
            gate.admit_ticket()

    _Inside.run(gate, _come_again)
    assert gate.active_ticket_count() == 0


def test_the_gates_of_one_change_let_each_others_threads_in() -> None:
    """A ticket at one of them counts at the others, and a ticket at a gate of another change doesn't."""
    first, second, foreign = CreationGate(), CreationGate(), CreationGate()
    change = object()
    first.join_change(change)
    second.join_change(change)
    foreign.join_change(object())

    assert _Inside.run(first, second.calling_thread_is_inside) is True
    assert _Inside.run(foreign, second.calling_thread_is_inside) is False
    first.open()
    assert _Inside.run(first, second.calling_thread_is_inside) is False, "opening a gate takes the mark off"


def test_two_gates_that_no_change_has_closed_have_nothing_in_common() -> None:
    """Without a mark, only the gate itself counts."""
    first, second = CreationGate(), CreationGate()
    assert _Inside.run(first, second.calling_thread_is_inside) is False


def test_a_gate_that_has_ended_joins_a_change_with_nobody_inside() -> None:
    """The change has nothing to wait for there, and neither has it when the gate ends during the wait."""
    ended, ending = CreationGate(), CreationGate()
    ended.cleanup()
    assert not ended.join_change(object())
    ending.admit_ticket()
    tickets = ending.join_change(object())
    assert tickets
    ending.cleanup()
    assert not tickets


def test_a_thread_inside_a_gate_that_has_ended_meanwhile_can_still_be_asked() -> None:
    """The note leads to the ended gate, and that must not raise."""
    other = CreationGate()
    other.join_change(object())
    entered_gate = CreationGate()
    entered_gate.cleanup()

    assert other.calling_thread_is_inside() is False
    assert CreationGate.entered_by_calling_thread() == [entered_gate]


def test_a_change_is_refused_before_it_has_closed_anything(controller: CreationGateController) -> None:
    """The thread is inside the scope. The change of its lineage is refused, and one of another lineage isn't."""
    scope = controller.get_conduit_gate("scope-1")

    def _change() -> None:
        """Ask for both changes."""
        for ask in (controller.refuse_calling_thread_inside, controller.close_and_drain_conduit_lineages):
            with pytest.raises(RuntimeError, match="can't be made from inside a meld.*after the meld has returned"):
                ask(("root-2", "root-1"))
        controller.refuse_calling_thread_inside(("root-2", "", "unknown"))

    _Inside.run(scope, _change)
    assert all(controller.get_conduit_gate(name).enabled for name in ("root-1", "scope-1", "root-2"))
    controller.refuse_calling_thread_inside(("root-1",))


def test_a_change_lets_a_thread_inside_one_of_its_lineages_into_the_others(controller: CreationGateController) -> None:
    """The change waits for the thread, the thread comes to a gate of the other lineage, and both go through."""
    scope, other = controller.get_conduit_gate("scope-1"), controller.get_conduit_gate("root-2")
    went_through: List[str] = []

    def _go_on() -> None:
        """Wait for the change, and then come to the other lineage's gate."""
        until = time.monotonic() + 10
        while other.enabled:
            assert time.monotonic() < until
            time.sleep(0.001)
        _Inside.run(other, lambda: went_through.append("the thread"))

    inside = threading.Thread(target=_Inside.run, args=(scope, _go_on), daemon=True)
    inside.start()
    while not scope.has_active_tickets():
        time.sleep(0.001)
    controller.close_and_drain_conduit_lineages(("root-1", "root-2"), timeout=10)
    went_through.append("the change")
    inside.join(10)

    assert went_through == ["the thread", "the change"]


def test_a_change_waits_once_for_all_its_gates_and_then_fails(controller: CreationGateController) -> None:
    """One limit covers them all, however many are held. The gates stay closed until the change opens them again."""
    held = [controller.get_conduit_gate(name) for name in ("root-1", "scope-1", "root-2")]
    for gate in held:
        gate.admit_ticket()
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="Timeout waiting for creation tickets"):
        controller.close_and_drain_conduit_lineages(("root-1", "root-2"), timeout=0.2)
    assert 0.15 < time.monotonic() - started < 0.5
    assert not any(gate.enabled for gate in held)
    for gate in held:
        gate.unregister_ticket()


@pytest.mark.parametrize("step", ["close_and_drain_conduit_lineages", "open_conduit_lineage"])
def test_a_gate_that_ends_meanwhile_is_passed_over(
        step: str, controller: CreationGateController, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The change has read the gates when one of them ends. The others are closed, or opened, all the same."""
    ending, other = controller.get_conduit_gate("root-1"), controller.get_conduit_gate("scope-1")
    read = CreationGateController.get_conduit_lineage_gates

    def _read_and_end(self: CreationGateController, root_conduit_id: str) -> dict[str, CreationGate]:
        """Read the gates, and let the first one end."""
        gates = read(self, root_conduit_id)
        ending.cleanup()
        return gates

    if step == "open_conduit_lineage":
        controller.close_and_drain_conduit_lineages(("root-1",))
    monkeypatch.setattr(CreationGateController, "get_conduit_lineage_gates", _read_and_end)
    getattr(controller, step)("root-1" if step == "open_conduit_lineage" else ("root-1",))

    assert other.enabled is (step == "open_conduit_lineage")


def test_an_error_that_is_not_the_gates_end_goes_on(
        controller: CreationGateController, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a gate that has ended is passed over."""

    def _fail(self: CreationGate) -> None:
        """Fail in place of the open."""
        raise RuntimeError("forced: something else")

    monkeypatch.setattr(CreationGate, "open", _fail)
    with pytest.raises(RuntimeError, match="something else"):
        controller.open_conduit_lineage("root-1")


class _Doors(ast.NodeVisitor):
    """
    Finds the functions that take a ticket at a creation gate, and those of them that don't note it.

    Contract:
        - `doors` holds each function that calls `admit_ticket()` on a creation gate.
        - `without` holds each block that gives a ticket back in its `finally`, and has no
          `entered_gate = <that gate>` right before it.
    """

    def __init__(self, file: str) -> None:
        """
        Start with nothing found.

        Args:
            file: The file's name, for the messages.
        """
        self._file = file
        self.doors: List[str] = []
        self.without: List[str] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """
        Look at one function, and at those inside it.

        Args:
            node: The function.
        """
        if any(self._gate_of(call, "admit_ticket") for call in ast.walk(node)):
            self.doors.append(f"{self._file}:{node.name}")
        for block in ast.walk(node):
            for name in ("body", "orelse", "finalbody"):
                statements = block.__dict__.get(name)
                if isinstance(statements, list):
                    self._look_at(statements, node.name)
        self.generic_visit(node)

    def _look_at(self, statements: List[ast.stmt], function: str) -> None:
        """
        Look at the statements of one block, for a guarded ticket without a note before it.

        Args:
            statements: The block's statements.
            function: The function's name.
        """
        for before, statement in zip([None, *statements], statements):
            if not isinstance(statement, ast.Try):
                continue
            calls = [call for part in statement.finalbody for call in ast.walk(part)]
            gates = [self._gate_of(call, "unregister_ticket") for call in calls]
            gate = next((found for found in gates if found is not None), None)
            if gate is not None and (before is None or ast.unparse(before) != f"entered_gate = {gate}"):
                self.without.append(f"{self._file}:{statement.lineno} {function}")

    @staticmethod
    def _gate_of(node: ast.AST, verb: str) -> Optional[str]:
        """
        Return the gate on which a call takes or gives back a ticket.

        Args:
            node: Any node.
            verb: `admit_ticket` or `unregister_ticket`.

        Returns:
            Optional[str]: The gate, as it's written there, or None for every other node.
        """
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == verb:
            gate = ast.unparse(node.func.value)
            return gate if gate.endswith("creation_gate") else None
        return None


def test_every_door_notes_its_gate_right_after_it_was_let_in() -> None:
    """A door without the note would make a constructor wait 30 seconds for itself again (GitHub #473)."""
    doors: List[str] = []
    without: List[str] = []
    package = Path(melder.__file__).parent
    for file in sorted(package.rglob("*.py")):
        text = file.read_text(encoding="utf-8")
        if "admit_ticket" not in text or file.name.startswith("creation_gate"):
            continue
        found = _Doors(file.name)
        found.visit(ast.parse(text))
        doors.extend(found.doors)
        without.extend(found.without)

    assert without == []
    assert len(set(doors)) >= 9, f"the doors that were found: {doors}"
