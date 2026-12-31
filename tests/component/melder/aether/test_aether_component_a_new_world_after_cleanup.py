"""
A program ends the Aether, and begins again in the same process (0.2.8352, GitHub #496).

`Aether.cleanup()` ends everything, and makes room for a new root. Until 0.2.8351, the class `Spellbook` went on
holding the root from the import. So every Spellbook that somebody built after a cleanup asked a cleaned root, and
raised. The class behind the view of a static room held a root in the same way.

Nothing in this file sets a reference by hand. A program can't know that it would have to, and the tests that did
it are the reason why no test had shown the fault.
"""
import gc
import weakref
from typing import Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.rift.frame_viewer.frame_viewer import FrameViewer
from melder.nexus.rift.rift import Rift


class Thing:
    """Something that every world here builds."""


class LeftBehind:
    """Something that only a Spellbook of the ended world knows."""


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


def _world(frame_name: str) -> Conduit:
    """
    Build one world the way every program does: bind, then conjure.

    Args:
        frame_name: The frame that the world lives in.

    Returns:
        Conduit: The root of the new world.
    """
    book = Spellbook(aetheric_frame=frame_name)
    book.bind(spell=Thing, existence="many")
    return book.conjure(name="root")


def _published_world(frame_name: str) -> Conduit:
    """
    Build one dynamic world whose spells a room may see.

    Args:
        frame_name: The frame that the world lives in.

    Returns:
        Conduit: The root of the new world. It has one `unique` spell, which nobody has melded yet.
    """
    book = Spellbook(aetheric_frame=frame_name)
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        ai_native=True,
        rift_enabled=True,
    )
    book.bind(spell=Thing, existence="unique")
    return book.conjure(name="root")


def _rift(space_type: str, frame_names: List[str]) -> Rift:
    """
    Switch the live Aether's Nexus on, and make one Rift with one room.

    Args:
        space_type: The kind of the room, such as "static".
        frame_names: The frames that a room may look at.

    Returns:
        Rift: The new Rift. It isn't linked to a frame yet.
    """
    nexus = Aether().nexus
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(2)
    configuration.with_allowed_target_frame_names(frame_names)
    nexus.activate(configuration)
    rift_configuration = nexus.create_rift_configuration()
    rift_configuration.with_space_type(space_type)
    return nexus.create_rift(configuration=rift_configuration, rift_name="room")


def _view_of_a_static_room(frame_name: str) -> FrameViewer:
    """
    Open a static room that looks at one frame.

    Args:
        frame_name: The frame to look at.

    Returns:
        FrameViewer: What the room sees.
    """
    rift = _rift("static", [frame_name])
    rift.mark_active()
    rift.create_frame_link(frame_name)
    return rift.space.frame_viewer


@pytest.mark.parametrize("ask_for_the_aether_first", [False, True], ids=["spellbook_first", "aether_first"])
def test_no_spellbook_could_be_built_after_aether_cleanup(ask_for_the_aether_first: bool) -> None:
    """
    The next Spellbook starts a new, empty world, in which every name and every class is free again.

    Both orders count, because each of them failed with an error of its own: "Nexus must be initialized with an
    Aether instance." when nobody had asked for `Aether()` yet, and "Aether has already been cleaned." after that.
    """
    assert isinstance(_world("ops").meld(Thing), Thing)
    ended = Aether()
    ended.cleanup()
    if ask_for_the_aether_first:
        assert Aether() is not ended

    root = _world("ops")

    assert isinstance(root.meld(Thing), Thing)
    assert Aether() is not ended
    assert Aether().list_frame_names() == ("ops",)
    assert Aether().get_conduit_by_name("root", "ops") is root


def test_one_world_can_follow_another_again_and_again() -> None:
    """Each round ends its world, and the next one doesn't notice, as in a test suite that starts afresh each time."""
    for _ in range(3):
        assert isinstance(_world("ops").meld(Thing), Thing)
        Aether().cleanup()


def test_a_spellbook_of_the_ended_world_does_not_reach_into_the_next_one() -> None:
    """
    A Spellbook keeps the Aether that it was built with, also when that one is gone.

    A Spellbook that never conjured has no root, so nobody ends it with its Aether. When it asked the live Aether
    instead, it would find spells that aren't its own.
    """
    left_behind = Spellbook(aetheric_frame="ops")
    left_behind.bind(spell=LeftBehind, existence="many")
    Aether().cleanup()
    new_book = Spellbook(aetheric_frame="ops")
    new_book.bind(spell=Thing, existence="many")
    root = new_book.conjure(name="root")

    assert new_book.inspect_spell(Thing, aetheric_frame="ops") is not None
    assert left_behind.inspect_spell(Thing, aetheric_frame="ops") is None
    with pytest.raises(RuntimeError, match="already been cleaned"):
        left_behind.conjure(name="late")
    assert Aether().list_root_conduit_names("ops") == ("root",)
    assert isinstance(root.meld(Thing), Thing)


def test_a_cleaned_spellbook_lets_go_of_its_aether() -> None:
    """Somebody may keep the Spellbook and the root of an ended world. The Aether behind them is freed all the same."""
    book = Spellbook(aetheric_frame="ops")
    book.bind(spell=Thing, existence="many")
    root = book.conjure(name="root")
    ended = weakref.ref(Aether())

    Aether().cleanup()
    gc.collect()

    assert book.cleaned and root.cleaned
    assert ended() is None


def test_a_static_room_of_the_second_world_asked_the_ended_aether() -> None:
    """
    A static room shows the spells that are live, and it finds that out in its own world.

    The first world here has such a room, too. The viewer's class took the Aether that was live when the process
    opened its first static room, and held it from then on.
    """
    _published_world("ops").meld(Thing)
    assert _view_of_a_static_room("ops").list_spell_names(frame_name="ops") == ["Thing"]
    Aether().cleanup()

    root = _published_world("ops")
    view = _view_of_a_static_room("ops")

    assert view.list_spell_names(frame_name="ops") == []
    root.meld(Thing)
    assert view.list_spell_names(frame_name="ops") == ["Thing"]


def test_nexus_creates_a_frame_in_the_second_world_and_moves_no_other_spellbook() -> None:
    """
    The frame and its root belong to the live Aether. A Spellbook of the ended world stays with its own.

    Nexus used to set the reference of the class before it made a frame, and that moved every Spellbook.
    """
    left_behind = Spellbook(aetheric_frame="ops")
    Aether().cleanup()
    assert isinstance(_world("ops").meld(Thing), Thing)

    conduit = _rift("capability", []).create_nexus_frame(frame_name="made")

    assert Aether().get_conduit_by_id(conduit.id, "made") is conduit
    assert sorted(Aether().list_frame_names()) == ["made", "ops"]
    assert left_behind.inspect_spell(Thing, aetheric_frame="ops") is None
