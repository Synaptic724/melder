"""
Component: the access rules of a frame reach every room on it, whenever they are changed (#423, D45).

Until 0.2.8366, the first room on a frame copied the rule set `default` into one with the frame's name, and from then
on every room read the copy. A change without a name went into `default`: it was accepted, nothing raised, and no room
ever got it. Only a change that named the frame reached them, and that name didn't exist before the first room.
"""
from typing import Callable, Dict, Iterator, Tuple

import pytest

from melder.nexus.acl.frame_acl_configuration import FrameACLConfiguration
from melder.nexus.rift.rift import Rift
from tests._codegen_system_support import reset_runtime_singletons
from tests._rooms_support import Rooms


@pytest.fixture(autouse=True)
def fresh_runtime() -> Iterator[None]:
    """Give each test an Aether and a Nexus of its own."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def hide_spells(rooms: Rooms, frame: str) -> None:
    """Hide every spell of a frame."""
    rooms.show_spells(frame, False)


def deny_conduits(rooms: Rooms, frame: str) -> None:
    """Let no command hand out a conduit."""
    rooms.rules(frame).begin_command_change().deny_conduit_enable().commit_change()


def forbid_imports(rooms: Rooms, frame: str) -> None:
    """Go back to the profile whose code may not import."""
    rooms.rules(frame).begin_codegen_change().use_profile("safe").commit_change()


# What is changed, and how a room shows that it counts: the value before, and the one after.
CHANGES: Dict[str, Tuple[Callable[[Rooms, str], None], Callable[[Rift, str], object], object, object]] = {
    "view": (hide_spells, Rooms.seen, 2, 0),
    "command": (deny_conduits, Rooms.gets_the_root, True, False),
    "codegen": (forbid_imports, Rooms.may_import, True, False),
}


@pytest.mark.parametrize("family", CHANGES)
def test_a_change_after_the_first_room_took_hold_in_no_room(family: str) -> None:
    """It reaches the room that is open, at once, and the next one."""
    change, shows, before, after = CHANGES[family]
    rooms = Rooms("late")
    first = rooms.open("first", "late")
    assert shows(first, "late") == before

    change(rooms, "late")

    assert shows(first, "late") == after
    assert shows(rooms.open("second", "late"), "late") == after


@pytest.mark.parametrize("family", CHANGES)
def test_a_change_before_the_first_room_counts_as_it_did(family: str) -> None:
    """Nothing is different for whoever sets the rules first."""
    change, shows, _, after = CHANGES[family]
    rooms = Rooms("early")

    change(rooms, "early")

    assert shows(rooms.open("first", "early"), "early") == after


def test_a_whole_set_that_is_installed_after_the_first_room_took_hold_in_no_room() -> None:
    """`insert_head_frame_acl_configuration` takes no name at all, so nobody could reach the rooms with it."""
    rooms = Rooms("source", "bundle", most_frames=2)
    for change, _, _, _ in CHANGES.values():
        change(rooms, "source")
    strict = rooms.nexus.get_named_frame_acl_configuration("source")
    room = rooms.open("open", "bundle")

    rooms.nexus.insert_head_frame_acl_configuration("bundle", FrameACLConfiguration.create_from_selected_configurations(
        frame_name="bundle", view_configuration=strict.view_configuration,
        command_configuration=strict.command_configuration, codegen_configuration=strict.codegen_configuration,
        reason="strict", locked=True,
    ))

    assert [shows(room, "bundle") for _, shows, _, _ in CHANGES.values()] == [0, False, False]


def test_what_is_hidden_can_be_shown_again() -> None:
    """The open room follows every change, not only the first."""
    rooms = Rooms("again")
    room = rooms.open("open", "again")

    seen = []
    for visible in (False, True, False, True):
        rooms.show_spells("again", visible)
        seen.append(rooms.seen(room, "again"))

    assert seen == [0, 2, 0, 2]


def test_a_change_reaches_every_room_on_its_frame_and_no_other_frame() -> None:
    """Three rooms on two frames: the rules belong to the frame."""
    rooms = Rooms("here", "there", most_frames=2)
    both, here, there = (
        rooms.open("both", "here", "there"),
        rooms.open("here", "here", kind="capability"),
        rooms.open("there", "there"),
    )

    rooms.show_spells("here", False)

    assert (rooms.seen(both, "here"), rooms.seen(here, "here")) == (0, 0)
    assert (rooms.seen(both, "there"), rooms.seen(there, "there")) == (2, 2)


def test_opening_a_room_makes_no_set_of_its_own() -> None:
    """The room says which set it reads."""
    rooms = Rooms("plain")
    room = rooms.open("open", "plain")

    assert rooms.nexus.list_named_frame_acl_configuration_names("plain") == ["default"]
    assert room.get_selected_contract_names("plain") == {"view": "default", "command": "default", "codegen": "default"}


def test_a_set_with_the_name_of_its_frame_is_refused() -> None:
    """The rooms used to read such a set. Its rules would count for nobody now, and nobody would hear of it."""
    rooms = Rooms("shop")
    copy = rooms.nexus.get_named_frame_acl_configuration("shop")

    with pytest.raises(ValueError) as refused:
        rooms.nexus.register_named_frame_acl_configuration("shop", copy, contract_name="shop")

    assert "the name of its frame, 'shop'" in str(refused.value)
    assert "Change 'default' instead" in str(refused.value)
    assert rooms.nexus.list_named_frame_acl_configuration_names("shop") == ["default"]


def test_a_set_with_another_name_is_kept_and_read_by_no_room() -> None:
    """A Rift can't choose its set yet (#427)."""
    rooms = Rooms("shop")
    room = rooms.open("open", "shop")
    rooms.nexus.register_named_frame_acl_configuration(
        "shop", rooms.nexus.get_named_frame_acl_configuration("shop"), contract_name="strict",
    )

    rooms.show_spells("shop", False, contract_name="strict")

    assert rooms.nexus.list_named_frame_acl_configuration_names("shop") == ["default", "strict"]
    assert rooms.seen(room, "shop") == 2


@pytest.mark.parametrize("with_a_room", [False, True])
def test_a_change_that_names_the_frame_says_what_to_do(with_a_room: bool) -> None:
    """It was the only way that worked after the first room, and raised before it. Now it always raises."""
    rooms = Rooms("shop")
    if with_a_room:
        rooms.open("open", "shop")

    with pytest.raises(KeyError) as unknown:
        rooms.rules("shop").begin_view_change(contract_name="shop")

    assert "There is: default." in str(unknown.value)
    assert "leaves contract_name out" in str(unknown.value)
    assert not rooms.rules("shop").change_active
