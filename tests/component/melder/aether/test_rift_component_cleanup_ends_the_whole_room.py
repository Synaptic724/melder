"""
Component: `rift.cleanup()` ends a room as `remove_rift` does (#495, D79).

The README and the operating sheet for agents end a room with `rift.cleanup()`. Until 0.2.8366, that cleaned the room
and told nobody: Nexus went on listing it. The next change of the access rules raised for every room on its frame, its
name stayed taken, its frame went on counting for the limit of frames, and `remove_rift` refused it.
"""
import threading
import time
from typing import Callable, Dict, Iterator, List

import pytest

import melder as md
from melder.aether.conduit.conduit import Conduit
from melder.nexus.nexus import Nexus
from melder.nexus.nexus_frame_manager import NexusFrameManager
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


def by_cleanup(nexus: Nexus, rift: Rift) -> None:
    """End a room by itself."""
    rift.cleanup()


def by_remove_rift(nexus: Nexus, rift: Rift) -> None:
    """End a room through Nexus."""
    nexus.remove_rift(rift.id)


# The two calls that end a room. Each test that takes them holds for both.
WAYS: Dict[str, Callable[[Nexus, Rift], None]] = {"cleanup": by_cleanup, "remove_rift": by_remove_rift}


def hold_inside(rooms: Rooms, rift: Rift, threads: Threads, leave: threading.Event) -> List[object]:
    """
    Put a thread into a room, which stays until the test lets go.

    Args:
        rooms: The rooms.
        rift: The room.
        threads: Runs the thread.
        leave: Lets it go.

    Returns:
        List[object]: Gets what the thread's call returned, once it has left.
    """
    inside, answers = threading.Event(), []

    def work() -> str:
        """Stay inside, and answer at the end."""
        inside.set()
        assert leave.wait(10)
        return "finished"

    threads.start(lambda: answers.append(rooms.call_inside(rift, work)), "agent")
    assert inside.wait(10)
    return answers


# --- what is left behind


def test_the_next_room_couldnt_open_after_a_direct_cleanup() -> None:
    """With the settings as they come, rooms are on one frame at a time. The ended room still counted."""
    rooms = Rooms("first", "second")
    rooms.open("one", "first").cleanup()

    second = rooms.open("two", "second")

    assert rooms.seen(second, "second") == 2


def test_a_change_of_the_rules_raised_after_a_direct_cleanup() -> None:
    """The room that is still open gets the change."""
    rooms = Rooms("shared")
    goes, stays = rooms.open("goes", "shared"), rooms.open("stays", "shared")

    goes.cleanup()
    rooms.show_spells("shared", False)

    assert rooms.seen(stays, "shared") == 0


@pytest.mark.parametrize("way", WAYS)
def test_an_ended_room_leaves_no_trace_in_nexus(way: str) -> None:
    """Neither its id, nor its name, nor its gate."""
    rooms = Rooms("shop")
    room = rooms.open("room", "shop")
    rift_id = room.id

    WAYS[way](rooms.nexus, room)

    assert room.cleaned
    assert not rooms.nexus.has_rift(rift_id)
    assert rooms.nexus.get_rift_gate(rift_id) is None
    with pytest.raises(ValueError, match="was not found"):
        rooms.nexus.get_rift_by_name("room")
    with pytest.raises(ValueError, match="was not found"):
        rooms.nexus.remove_rift(rift_id)
    assert rooms.open("room", "shop").id != rift_id


@pytest.mark.parametrize("way", WAYS)
def test_a_second_cleanup_does_nothing(way: str) -> None:
    """Also when the first end came through Nexus."""
    rooms = Rooms("shop")
    room = rooms.open("room", "shop")

    WAYS[way](rooms.nexus, room)
    room.cleanup()

    assert room.cleaned


def test_a_room_can_end_while_nexus_is_switched_off() -> None:
    """`remove_rift` needs an activated Nexus, and a cleanup must always work."""
    rooms = Rooms("shop")
    room = rooms.open("room", "shop")
    rift_id = room.id

    rooms.nexus.deactivate()
    room.cleanup()
    rooms.nexus.activate()

    assert not rooms.nexus.has_rift(rift_id)


# --- the threads inside


@pytest.mark.parametrize("way", WAYS)
def test_ending_a_room_waits_for_the_thread_inside(way: str) -> None:
    """Its call returns its value, a newcomer is refused meanwhile, and only then the room has ended."""
    rooms = Rooms("busy")
    room, leave = rooms.open("room", "busy"), threading.Event()

    with Threads() as threads:
        answers = hold_inside(rooms, room, threads, leave)
        ending = threads.start(lambda: WAYS[way](rooms.nexus, room), "the end")
        wait_until(lambda: not room.rift_gate.enabled, "the gate was closed")
        with pytest.raises(RuntimeError, match="RiftGate is closed"):
            room.create_frame_link("busy")
        assert ending.is_alive() and not room.cleaned
        leave.set()

    assert answers == ["finished"]
    assert room.cleaned


@pytest.mark.parametrize("first_way", WAYS)
@pytest.mark.parametrize("second_way", WAYS)
def test_an_end_that_timed_out_can_be_repeated(first_way: str, second_way: str) -> None:
    """The room stays registered with its gate closed, and either call ends it later."""
    rooms = Rooms("stuck", timeout=0.2)
    room, leave = rooms.open("room", "stuck"), threading.Event()
    rift_id = room.id

    with Threads() as threads:
        hold_inside(rooms, room, threads, leave)
        try:
            with pytest.raises(RuntimeError) as late:
                WAYS[first_way](rooms.nexus, room)
            assert rooms.nexus.has_rift(rift_id) and not room.cleaned
        finally:
            leave.set()

    assert "Rift 'room'" in str(late.value) and "1 thread(s) were still inside" in str(late.value)
    assert "call remove_rift or the Rift's own cleanup() again" in str(late.value)
    WAYS[second_way](rooms.nexus, room)
    assert room.cleaned and not rooms.nexus.has_rift(rift_id)


@pytest.mark.parametrize("way", WAYS)
def test_an_agent_can_end_the_room_that_it_is_inside(way: str) -> None:
    """Its own call isn't waited for, and returns."""
    rooms = Rooms("own", timeout=5.0)
    room = rooms.open("room", "own")

    def work() -> str:
        """End the room, and answer."""
        WAYS[way](rooms.nexus, room)
        return "done"

    begun = time.monotonic()
    assert rooms.call_inside(room, work) == "done"

    assert room.cleaned
    assert time.monotonic() - begun < 4.0


def test_two_threads_that_end_a_room_at_once_end_it_once() -> None:
    """Both calls return. The frame's count is given back once, so the limit still holds."""
    for number in range(20):
        rooms_name = f"both-{number}"
        rooms = Rooms(rooms_name)
        room, start = rooms.open("room", rooms_name), threading.Barrier(2)

        def end() -> None:
            """Wait for the other thread, and end the room."""
            start.wait(10)
            room.cleanup()

        with Threads() as threads:
            threads.start(end, "one")
            threads.start(end, "two")

        assert room.cleaned
        rooms.open("next", rooms_name)
        reset_runtime_singletons()


# --- the frames that Nexus makes


def nexus_with_frames_of_its_own(mode: str) -> Nexus:
    """
    Switch on a Nexus that makes frames for its rooms.

    Args:
        mode: "single" for one frame that all rooms share, or "one_per_workspace".

    Returns:
        Nexus: The activated Nexus.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_nexus_frame_mode(mode)
    configuration.with_max_nexus_frame_count(1 if mode == "single" else 4)
    nexus.activate(configuration)
    return nexus


def room_with_a_frame(nexus: Nexus, name: str) -> tuple[Rift, Conduit]:
    """
    Open a room, and let Nexus make or find its frame.

    Args:
        nexus: The Nexus.
        name: The room's name.

    Returns:
        tuple[Rift, Conduit]: The room, and the root of the frame.
    """
    rift = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("capability"), rift_name=name,
    )
    return rift, (rift.get_nexus_frame() if rift.list_accessible_nexus_frame_names() else rift.create_nexus_frame())


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("mode", ["single", "one_per_workspace"])
def test_a_frame_that_nexus_made_ends_with_its_last_room(mode: str, way: str) -> None:
    """Until 0.2.8366, it lived on after a direct cleanup, and nobody could end it through its room any more."""
    nexus = nexus_with_frames_of_its_own(mode)
    room, root = room_with_a_frame(nexus, "only")

    WAYS[way](nexus, room)

    assert root.cleaned


@pytest.mark.parametrize("way", WAYS)
def test_a_shared_frame_stays_while_another_room_is_open(way: str) -> None:
    """In the mode "single", all rooms share one frame."""
    nexus = nexus_with_frames_of_its_own("single")
    first, root = room_with_a_frame(nexus, "first")
    second, same = room_with_a_frame(nexus, "second")
    assert same is root

    WAYS[way](nexus, first)
    assert not root.cleaned
    WAYS[way](nexus, second)
    assert root.cleaned


@pytest.mark.parametrize("way", WAYS)
def test_a_room_is_cleaned_also_when_the_end_of_its_frame_raises(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The error arrives, and the room has ended all the same."""
    nexus = nexus_with_frames_of_its_own("single")
    room, _ = room_with_a_frame(nexus, "only")
    rift_id, space = room.id, room.space

    def refuse(self: NexusFrameManager, frame_name: str) -> None:
        """Stand in for a frame that can't be ended."""
        raise ValueError(f"{frame_name} is in use")

    with monkeypatch.context() as patch:
        patch.setattr(NexusFrameManager, "remove", refuse)
        with pytest.raises(ValueError, match="is in use"):
            WAYS[way](nexus, room)

    assert room.cleaned and space.cleaned
    assert not nexus.has_rift(rift_id)


@pytest.mark.parametrize("mode", ["single", "one_per_workspace"])
def test_a_frame_that_nexus_made_ends_with_its_room_also_while_nexus_is_switched_off(mode: str) -> None:
    """With a second room of its own frame beside it, where the mode allows one."""
    nexus = nexus_with_frames_of_its_own(mode)
    room, root = room_with_a_frame(nexus, "one")
    other_root = room_with_a_frame(nexus, "two")[1] if mode == "one_per_workspace" else None

    nexus.deactivate()
    room.cleanup()

    assert root.cleaned
    assert other_root is None or not other_root.cleaned


# --- the rooms that Nexus ends itself


def test_the_end_of_nexus_ends_its_rooms_as_before() -> None:
    """With a room that was ended by itself before, and one that is open."""
    rooms = Rooms("shop")
    gone, open_room = rooms.open("gone", "shop"), rooms.open("open", "shop")
    gone.cleanup()

    rooms.nexus.cleanup()

    assert open_room.cleaned
    open_room.cleanup()


def test_a_room_whose_creation_fails_leaves_nothing_behind(monkeypatch: pytest.MonkeyPatch) -> None:
    """Such a room was never registered, so it cleans itself."""
    rooms = Rooms("shop")
    made: List[Rift] = []

    def refuse(self: Nexus, rift: Rift) -> None:
        """Stand in for a registration that fails."""
        made.append(rift)
        raise RuntimeError("no place")

    with monkeypatch.context() as patch:
        patch.setattr(Nexus, "add_rift", refuse)
        with pytest.raises(RuntimeError, match="no place"):
            rooms.open("room", "shop")

    assert made[0].cleaned
    assert rooms.seen(rooms.open("room", "shop"), "shop") == 2


def test_the_readmes_way_of_ending_a_room_and_its_root() -> None:
    """The room first, in a `finally`, and then the root at the end of its block."""
    rooms = Rooms("readme")
    with rooms.roots["readme"] as root:
        room = rooms.open("alpha", "readme")
        try:
            assert root.meld("Store") is not None
        finally:
            room.cleanup()

    assert root.cleaned and room.cleaned
    assert md.Nexus().list_rift_ids() == []
