"""
Component: a change of the access rules never leaves the rules of a frame stuck (#424, and the window of #495).

Until 0.2.8366, a set that was copied from a changed one kept the id of a predecessor that only the other set had. Its
first trim, at the 15th change, followed that id and raised KeyError. The builder still took the rules for its draft,
although they were in use, and `discard_change()` cleaned them: after that, no rule of that set could be changed, and no
room could be opened on the frame. A change whose rooms couldn't be refreshed ended the same way.
"""
import threading
from typing import Any, Callable, Dict, Iterator, List

import pytest

from melder.nexus.nexus import Nexus
from melder.nexus.rift.rift import Rift
from tests._codegen_system_support import reset_runtime_singletons
from tests._rooms_support import Rooms
from tests._threads_beside_changes_support import Threads, wait_until


@pytest.fixture(autouse=True)
def fresh_runtime() -> Iterator[None]:
    """Give each test an Aether and a Nexus of its own."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def one_change(rooms: Rooms, frame: str, family: str) -> None:
    """
    Make and commit one change in one family.

    Args:
        rooms: The rooms.
        frame: Whose rules.
        family: "view", "command" or "codegen".
    """
    rules = rooms.rules(frame)
    if family == "view":
        rules.begin_view_change().set_spell_operation("visible", allow=False).commit_change()
    elif family == "command":
        rules.begin_command_change().deny_conduit_enable().commit_change()
    else:
        rules.begin_codegen_change().use_profile("safe").commit_change()


# --- the copied set


@pytest.mark.parametrize("changes_before", [0, 1, 14, 20])
def test_the_15th_change_of_a_copied_set_raised_a_key_error(changes_before: int) -> None:
    """Forty go through, however much the first set has seen before."""
    rooms = Rooms("copied")
    for number in range(changes_before):
        rooms.show_spells("copied", bool(number % 2))
    rooms.nexus.register_named_frame_acl_configuration(
        "copied", rooms.nexus.get_named_frame_acl_configuration("copied"), contract_name="strict",
    )

    for number in range(40):
        rooms.show_spells("copied", bool(number % 2), contract_name="strict")

    assert not rooms.rules("copied").change_active


def test_the_15th_change_after_the_first_room_raised_a_key_error() -> None:
    """The case of the ticket: the rules had been changed once before the room was opened."""
    rooms = Rooms("ticket")
    rooms.show_spells("ticket", False)
    room = rooms.open("open", "ticket")

    for number in range(40):
        rooms.show_spells("ticket", bool(number % 2))

    assert rooms.seen(room, "ticket") == 2


# --- a change whose rooms can't be refreshed


@pytest.mark.parametrize("family", ["view", "command", "codegen"])
def test_a_change_that_couldnt_refresh_a_room_blocked_every_later_one(family: str) -> None:
    """A thread stays inside the room for longer than a refresh waits."""
    rooms = Rooms("busy", timeout=0.2)
    room = rooms.open("open", "busy")
    inside, leave = threading.Event(), threading.Event()

    def work() -> None:
        """Stay inside until the test lets go."""
        inside.set()
        assert leave.wait(10)

    with Threads() as threads:
        threads.start(lambda: rooms.call_inside(room, work), "agent")
        assert inside.wait(10)
        try:
            with pytest.raises(RuntimeError) as failed:
                one_change(rooms, "busy", family)
        finally:
            leave.set()

    assert "The access rules of frame 'busy' have changed, and every new room gets them." in str(failed.value)
    assert "Timeout waiting for Rift gate" in str(failed.value)
    assert "Timeout waiting for Rift gate" in str(failed.value.__cause__)
    rules = rooms.rules("busy")
    assert not rules.change_active
    rules.discard_change()
    rooms.open("new", "busy")
    one_change(rooms, "busy", family)


def test_the_error_of_a_failed_refresh_names_a_way_out_that_works() -> None:
    """The open room has the old rules until somebody does what the error says. A new one has the new rules."""
    rooms = Rooms("told", timeout=0.2)
    room = rooms.open("open", "told")

    with pytest.raises(RuntimeError, match=r"Call refresh_runtime_projections\(\) on each open room, from outside"):
        rooms.call_inside(room, lambda: rooms.show_spells("told", False))

    assert (rooms.seen(room, "told"), rooms.seen(rooms.open("new", "told"), "told")) == (2, 0)
    room.refresh_runtime_projections()
    assert rooms.seen(room, "told") == 0


def test_a_change_that_is_refused_keeps_its_draft_until_it_is_discarded() -> None:
    """Such a draft never was in use, so discarding it takes nothing away."""
    rooms = Rooms("refused")
    room = rooms.open("open", "refused")
    draft = rooms.rules("refused").begin_view_change().set_spell_operation("no such operation", allow=True)

    with pytest.raises(ValueError):
        draft.commit_change()

    rules = rooms.rules("refused")
    assert rules.change_active
    rules.discard_change()
    rooms.show_spells("refused", False)
    assert rooms.seen(room, "refused") == 0


# --- a room that ends beside the change


def end_at(step: str, rooms: Rooms, stays: Rift, goes: Rift, monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """
    Let one room end on another thread, right when a refresh has reached a step.

    Args:
        step: "asked", "closed", "drained" or "refreshed": what the refresh has just done with the room that stays,
            which was opened first.
        rooms: The rooms.
        stays: The room that stays.
        goes: The room that ends.
        monkeypatch: Pytest's.

    Returns:
        List[str]: Gets the step once the room has ended.
    """
    ended: List[str] = []

    def end() -> None:
        """End the other room the way that is meant, and wait for it."""
        if not ended:
            ended.append(step)
            with Threads() as threads:
                threads.start(lambda: rooms.nexus.remove_rift(goes_id), "the other room")

    goes_id, stays_id = goes.id, stays.id
    owner, name = {
        "asked": (Rift, "list_assigned_frame_names"), "closed": (Nexus, "disable_rift_gate"),
        "drained": (Nexus, "_wait_until_rift_gate_is_idle"), "refreshed": (Rift, "refresh_runtime_projections"),
    }[step]
    original: Callable[..., Any] = getattr(owner, name)

    def patched(self: Any, *values: Any, **options: Any) -> Any:
        """Do the step, and then let the other room end, when it was for the room that stays."""
        answer = original(self, *values, **options)
        if self is stays or (values and values[0] == stays_id):
            end()
        return answer

    monkeypatch.setattr(owner, name, patched)
    return ended


@pytest.mark.parametrize("step", ["asked", "closed", "drained", "refreshed"])
def test_a_change_failed_when_another_room_ended_in_the_same_moment(step: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Whichever step the refresh has reached, the room that stays gets the rules."""
    rooms = Rooms("beside")
    stays, goes = rooms.open("stays", "beside"), rooms.open("goes", "beside")

    with monkeypatch.context() as patch:
        ended = end_at(step, rooms, stays, goes, patch)
        rooms.show_spells("beside", False)

    assert ended == [step]
    assert rooms.seen(stays, "beside") == 0
    assert rooms.seen(rooms.open("goes", "beside"), "beside") == 0


def test_a_change_without_the_gate_failed_when_another_room_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    """The same with `with_projection_refresh_gate(False)`, where no refresh waits for anybody."""
    rooms = Rooms("ungated", gated=False)
    stays, goes = rooms.open("stays", "ungated"), rooms.open("goes", "ungated")

    with monkeypatch.context() as patch:
        ended = end_at("refreshed", rooms, stays, goes, patch)
        rooms.show_spells("ungated", False)

    assert ended == ["refreshed"]
    assert rooms.seen(stays, "ungated") == 0


@pytest.mark.parametrize("error", [ValueError("broken"), AttributeError("broken")])
def test_an_error_of_a_room_that_is_still_open_goes_on(error: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a room that has ended is left out."""
    rooms = Rooms("broken")
    room = rooms.open("open", "broken")

    def fail(self: Rift, **options: Any) -> Dict[str, object]:
        """Stand in for a refresh that finds something wrong."""
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(Rift, "refresh_runtime_projections", fail)
        with pytest.raises(type(error), match="broken"):
            rooms.show_spells("broken", False)

    assert not rooms.rules("broken").change_active
    rooms.show_spells("broken", False)
    assert rooms.seen(room, "broken") == 0


def test_rooms_open_and_end_while_the_rules_change_again_and_again() -> None:
    """Nothing raises on either side, and the last change counts in the room that was there all the time."""
    rooms = Rooms("traffic")
    stays, done = rooms.open("stays", "traffic"), threading.Event()
    opened: List[str] = []

    def come_and_go() -> None:
        """Open rooms and end them, by turns with both calls, until the changes are through."""
        while not done.is_set() or len(opened) < 6:
            guest = rooms.open(f"guest-{len(opened)}", "traffic")
            opened.append(guest.id)
            if len(opened) % 2:
                guest.cleanup()
            else:
                rooms.nexus.remove_rift(guest.id)

    with Threads() as threads:
        threads.start(come_and_go, "guests")
        wait_until(lambda: len(opened) > 1, "two rooms were opened")
        try:
            for number in range(30):
                rooms.show_spells("traffic", bool(number % 2))
            rooms.show_spells("traffic", False)
        finally:
            done.set()

    assert rooms.seen(stays, "traffic") == 0
    assert not any(rooms.nexus.has_rift(rift_id) for rift_id in opened)
