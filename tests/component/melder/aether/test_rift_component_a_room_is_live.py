"""
Component: a room is live, static rooms too (GitHub #594).

What is in a world that a room links shows in the room and can be used there, under the room's rules, with no refresh by
anybody. What has gone leaves the room, and no read fails because it went. Until this change a room worked its lists out
once, when it linked a world, and again on a rule change or `refresh_runtime_projections()`: a spell bound afterwards
wasn't listed, a scope that the room opened was refused, and after a spell ended the listings raised. Rooms are asked
through their own viewer and commands, as an agent would ask.
"""
import threading
from typing import Iterator, Optional, Set, Tuple

import pytest

import melder as md
from melder.aether.conduit.conduit import Conduit
from melder.nexus.rift.rift import Rift
from tests._codegen_system_support import reset_runtime_singletons
from tests._rooms_support import Rooms
from tests._threads_beside_changes_support import Threads, make_class


@pytest.fixture(autouse=True)
def fresh_runtime() -> Iterator[None]:
    """Give each test an Aether and a Nexus of its own."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def open_room(kind: str) -> Tuple[Rooms, Conduit, Rift]:
    """
    Make one dynamic world with `Store` and `Vault`, and open a room of one kind on it.

    Args:
        kind: "static", "capability" or "codegen".

    Returns:
        Tuple[Rooms, Conduit, Rift]: The rooms helper, the world's root and the open room.
    """
    rooms = Rooms("kitchen")
    rift = rooms.open("agent", "kitchen", kind=kind)
    return rooms, rooms.roots["kitchen"], rift


def bind_late(root: Conduit, kind: str, name: str, binding_name: Optional[str] = None) -> str:
    """
    Bind a new spell after the room was linked. A static room shows live objects only, so build it once for one.

    Args:
        root: The world's root.
        kind: The room's kind.
        name: The spell's name.
        binding_name: Its binding name, for a second spell of a name.

    Returns:
        str: The new spell id.
    """
    # A class of its own content, or a second spell of a name would collide with the first one's id.
    root.bind(
        spell=make_class(name, frame="kitchen", binding=binding_name or ""), existence="unique", permissions="create",
        binding_name=binding_name,
    )
    spell_id = root.find_spell_id(name, None, binding_name)
    if kind == "static":
        root.meld(spell_id=spell_id)
    return spell_id


def shown_spells(rift: Rift) -> Set[str]:
    """
    Return the spell ids that the room's viewer lists.

    Args:
        rift: The room.

    Returns:
        Set[str]: Spell ids.
    """
    listed = rift.space.frame_viewer.list_visible_target_ids(frame_name="kitchen", source_kind="spell")
    # A listed id ends with the spell id, which holds no colon.
    return {source_id.rsplit(":", 1)[1] for source_id in listed}


def shown_conduits(rift: Rift) -> Set[str]:
    """
    Return the conduit ids that the room's viewer lists.

    Args:
        rift: The room.

    Returns:
        Set[str]: Conduit ids.
    """
    listed = rift.space.frame_viewer.list_visible_target_ids(frame_name="kitchen", source_kind="conduit")
    return {source_id.rsplit(":", 1)[1] for source_id in listed}


def counted(rift: Rift) -> Tuple[int, int]:
    """
    Return the viewer's spell count and conduit count.

    Args:
        rift: The room.

    Returns:
        Tuple[int, int]: Spells, then conduits.
    """
    viewer = rift.space.frame_viewer
    return viewer.count_spell_records(frame_name="kitchen"), viewer.count_conduit_records(frame_name="kitchen")


def fetched(rift: Rift, spell_id: str) -> str:
    """
    Ask the room for a spell by its id, and return the id of what it hands out.

    Args:
        rift: The room.
        spell_id: The spell id.

    Returns:
        str: The id of the handed-out spell.
    """
    return rift.space.command_system.get_spell_by_spell_id(spell_id, frame_name="kitchen").spell_id


def second_root() -> Conduit:
    """
    Add a second root, with one spell, to the world of the rooms.

    Returns:
        Conduit: The second root.
    """
    book = md.Spellbook(aetheric_frame="kitchen")
    book.bind(spell=make_class("Other", frame="kitchen"), existence="unique", permissions="create")
    return book.conjure(name="second-root")


# --- live: what comes after the link


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_spell_bound_after_the_link_was_not_listed(kind: str) -> None:
    """The room lists it and hands it out at once."""
    _, root, rift = open_room(kind)

    spell_id = bind_late(root, kind, "Late")

    assert spell_id in shown_spells(rift)
    if kind == "static":
        # A static room hands out the live object itself.
        assert rift.space.command_system.get_spell_by_spell_id(spell_id, frame_name="kitchen") is root.meld(
            spell_id=spell_id,
        )
    else:
        assert fetched(rift, spell_id) == spell_id


def test_a_static_room_shows_a_late_spell_only_once_it_has_a_live_object() -> None:
    """A static room shows live objects only, also for what comes later."""
    _, root, rift = open_room("static")
    root.bind(spell=make_class("Late", frame="kitchen"), existence="unique", permissions="create")
    spell_id = root.find_spell_id("Late", None, None)

    assert spell_id not in shown_spells(rift)
    root.meld(spell_id=spell_id)
    assert spell_id in shown_spells(rift)


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_scope_opened_after_the_link_was_not_listed(kind: str) -> None:
    """A lesser conduit that the program opens shows, and the room hands it out."""
    _, root, rift = open_room(kind)

    scope = root.create_lesser_conduit()

    assert scope.id in shown_conduits(rift)
    if kind != "static":  # a static room hands out no conduit
        assert rift.space.command_system.get_conduit_by_id(scope.id, frame_name="kitchen") is scope


def test_a_scope_that_the_room_opened_was_refused_to_it() -> None:
    """A capability room takes something in the scope that it opened, with its next call."""
    _, root, rift = open_room("capability")
    commands = rift.space.command_system

    scope = commands.create_lesser_conduit(root.id, frame_name="kitchen")

    assert commands.meld(scope.id, "Store", frame_name="kitchen") is not None
    assert scope.id in shown_conduits(rift)


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_notched_spell_was_listed_under_its_old_version(kind: str) -> None:
    """A notch publishes the new version, and the room shows that one."""
    _, root, rift = open_room(kind)
    first = root.find_spell_id("Store", None, None)
    if kind == "static":
        root.meld(spell_id=first)
    index = root.get_spell_by_spell_id(first).spell_index
    second = root.bind_inactive(
        spell=make_class("Store", frame="kitchen", version=2), spell_index=index, existence="unique",
    )

    root.notch_spell(spell_index=index, spell_id=second)
    if kind == "static":
        root.meld(spell_id=second)

    assert second in shown_spells(rift)
    assert first not in shown_spells(rift)


# --- judged: the rules apply to what comes later


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_late_spell_under_a_rule_that_hides_spells_stays_hidden(kind: str) -> None:
    """No listing and no count shows it."""
    rooms, root, rift = open_room(kind)
    rooms.show_spells("kitchen", False)

    spell_id = bind_late(root, kind, "Late")

    assert spell_id not in shown_spells(rift)
    assert shown_spells(rift) == set()
    assert counted(rift)[0] == 0


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_nothing_fetches_a_late_spell_from_a_world_closed_to_commands(kind: str) -> None:
    """The world's command rule holds for what comes later."""
    rooms, root, rift = open_room(kind)
    rooms.rules("kitchen").begin_command_change().deny_frame_enable().commit_change()

    spell_id = bind_late(root, kind, "Late")

    with pytest.raises(ValueError):
        fetched(rift, spell_id)


def test_a_late_scope_under_a_conduit_rule_refuses_to_build() -> None:
    """A conduit rule that closes conduits closes the ones opened later too."""
    rooms, root, rift = open_room("capability")
    rooms.rules("kitchen").begin_command_change().deny_conduit_enable().commit_change()

    scope = root.create_lesser_conduit()

    with pytest.raises(ValueError, match="disabled"):
        rift.space.command_system.meld(scope.id, "Store", frame_name="kitchen")


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_rule_naming_one_spell_opens_no_second_one_of_its_name_to_the_viewer(kind: str) -> None:
    """A spell that takes the name later isn't opened by the rule."""
    rooms, root, rift = open_room(kind)
    store = root.find_spell_id("Store", None, None)
    if kind == "static":
        root.meld(spell_id=store)
    rooms.rules("kitchen").begin_view_change().set_spell_operation(
        "visible", allow=True, rule_name="only_store", conditions={"spell_name": "Store"},
    ).commit_change()

    bind_late(root, kind, "Store", binding_name="second")

    assert shown_spells(rift) == {store}


@pytest.mark.parametrize("kind", ["capability", "codegen"])
def test_a_rule_naming_one_spell_opens_no_second_one_of_its_name_to_commands(kind: str) -> None:
    """Commands hand out the spell that the rule named, and not its namesake."""
    rooms, root, rift = open_room(kind)
    store = root.find_spell_id("Store", None, None)
    rooms.rules("kitchen").begin_command_change().set_spell_operation(
        "enable", allow=True, rule_name="only_store", conditions={"spell_name": "Store"},
    ).commit_change()

    namesake = bind_late(root, kind, "Store", binding_name="second")

    assert fetched(rift, store) == store
    with pytest.raises(ValueError, match="disabled"):
        fetched(rift, namesake)


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_rule_added_while_the_room_is_open_applies_to_what_came_later(kind: str) -> None:
    """A rule change holds for every spell, however new."""
    rooms, root, rift = open_room(kind)
    spell_id = bind_late(root, kind, "Late")
    assert spell_id in shown_spells(rift)

    rooms.show_spells("kitchen", False)
    assert shown_spells(rift) == set()

    rooms.show_spells("kitchen", True)
    assert spell_id in shown_spells(rift)


# --- gone: what ends after the link


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_listing_failed_after_a_spell_ended(kind: str) -> None:
    """The listings leave it out, and asking for it says that it isn't there."""
    _, root, rift = open_room(kind)
    vault = root.find_spell_id("Vault", None, None)
    if kind == "static":
        root.meld(spell_id=vault)

    root.cleanup_spell(spell_id=vault)

    assert vault not in shown_spells(rift)
    rift.space.frame_viewer.get_view_spell(frame_name="kitchen").list_spells()
    assert counted(rift)[0] == len(shown_spells(rift))
    with pytest.raises(ValueError, match="not found"):
        fetched(rift, vault)


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_listing_failed_after_a_root_conduit_ended(kind: str) -> None:
    """A second root that ends leaves the room with its spell."""
    rooms = Rooms("kitchen")
    second = second_root()
    rift = rooms.open("agent", "kitchen", kind=kind)
    second_id = second.id

    second.cleanup()

    assert second_id not in shown_conduits(rift)
    rift.space.frame_viewer.get_view_conduit(frame_name="kitchen").list_conduits()
    shown_spells(rift)
    assert counted(rift)[1] == len(shown_conduits(rift))
    if kind != "static":  # a static room hands out no conduit
        with pytest.raises(ValueError):
            rift.space.command_system.get_conduit_by_id(second_id, frame_name="kitchen")


# --- counts, and reads beside changes


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_the_counts_counted_what_the_room_did_not_show(kind: str) -> None:
    """The counts say what the lists show, also for a spell that a static room doesn't show yet."""
    rooms, root, rift = open_room(kind)
    root.bind(spell=make_class("Late", frame="kitchen"), existence="unique", permissions="create")

    assert counted(rift) == (len(shown_spells(rift)), len(shown_conduits(rift)))

    rooms.show_spells("kitchen", False)
    assert counted(rift) == (0, len(shown_conduits(rift)))


@pytest.mark.parametrize("kind", ["static", "capability", "codegen"])
def test_a_read_beside_binds_and_ends_never_failed(kind: str) -> None:
    """One thread binds, builds and ends spells while another reads and refreshes the room."""
    _, root, rift = open_room(kind)
    stop = threading.Event()

    def churn() -> None:
        """Bind a spell, build it and end it, until the reads are done."""
        number = 0
        while not stop.is_set():
            number += 1
            name = "Churn{0}".format(number)
            root.bind(spell=make_class(name, frame="kitchen"), existence="unique", permissions="create")
            root.meld(name)
            root.cleanup_spell(spell_id=root.find_spell_id(name, None, None))

    with Threads() as threads:
        threads.start(churn, name="churn")
        try:
            for _ in range(60):
                shown_spells(rift)
                counted(rift)
                rift.space.frame_viewer.get_view_spell(frame_name="kitchen").list_spells()
                rift.refresh_runtime_projections()
        finally:
            stop.set()
