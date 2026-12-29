"""
Component: a spell that needs a spell space, melded through a conduit (wave 4 of #497; #413, #471).

A class that lives as long as a spell space can only be built in one, and so can a class that takes such an object. A
conduit refuses both and says why. Until 0.2.8362 that error only came while nothing else was built on the class;
otherwise an internal one did. And the conduit went by the last check, also when a new one was owed. So a class was
still refused after what it takes had been put right, and it was let through after that had come to need a spell space.
"""
from typing import Any, Iterator, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._threads_beside_changes_support import make_class, new_book, reset_aether

NEEDS_A_SPACE = "must be built from a spellspace"


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def class_that_takes(name: str, part: type) -> type:
    """
    Make a class whose constructor takes an object of another class, by its type.

    Args:
        name: The new class's name.
        part: What it takes. It keeps it as `part`.

    Returns:
        type: The new class.
    """
    def __init__(self: Any, part: part) -> None:
        """Keep what came."""
        self.part = part

    return make_class(name, __init__=__init__)


def three_in_a_row(dynamic: bool) -> Conduit:
    """
    Conjure a root with a Whole that takes a Middle, which takes a Part that lives as long as a spell space.

    Args:
        dynamic: Whether the world is dynamic.

    Returns:
        Conduit: The root.
    """
    book = new_book("row")
    part = make_class("Part")
    middle = class_that_takes("Middle", part)
    book.bind(spell=part, existence="unique_per_spell_space", permissions="create")
    book.bind(spell=middle, existence="many", permissions="create")
    book.bind(spell=class_that_takes("Whole", middle), existence="many", permissions="create")
    return book.conjure(dynamic=dynamic, name="root")


def report_on_a_session(session_lives: str, report_lives: str) -> Tuple[Conduit, type, str]:
    """
    Conjure a dynamic root with a Report that takes a Session.

    Args:
        session_lives: The Session's existence.
        report_lives: The Report's existence.

    Returns:
        Tuple: The root, the Session's class, and its spell id.
    """
    book = new_book("report")
    session = make_class("Session")
    spell_id = book.bind(spell=session, existence=session_lives, permissions="create")
    book.bind(spell=class_that_takes("Report", session), existence=report_lives, permissions="create")
    return book.conjure(dynamic=True, name="root"), session, spell_id


def bind_again(root: Conduit, session: type, spell_id: str, lives: str) -> None:
    """
    Give the Session another existence.

    Args:
        root: Its root.
        session: Its class.
        spell_id: Its spell id, which stays the same.
        lives: The new existence.
    """
    root.cleanup_spell(spell_id=spell_id)
    assert root.bind(spell=session, existence=lives, permissions="create") == spell_id


# --- the error, whatever is built on the class


@pytest.mark.parametrize("dynamic", [True, False])
@pytest.mark.parametrize("name", ["Part", "Middle", "Whole"])
def test_a_conduit_refuses_it_and_says_why(name: str, dynamic: bool) -> None:
    """Each time, and also after a spell space has built it."""
    root = three_in_a_row(dynamic)

    with pytest.raises(RuntimeError, match=f"'{name}'.*{NEEDS_A_SPACE}"):
        root.meld(name)
    with root.enter_spellspace() as space:
        assert type(space.meld(name)).__name__ == name
    with pytest.raises(RuntimeError, match=f"'{name}'.*{NEEDS_A_SPACE}"):
        root.meld(name)


@pytest.mark.parametrize("dynamic", [True, False])
def test_a_second_start_from_the_saved_plans_refuses_it_in_the_same_way(dynamic: bool) -> None:
    """The plans come from the cache then, and what needs a spell space is still known."""
    three_in_a_row(dynamic).cleanup()
    reset_aether()
    root = three_in_a_row(dynamic)
    assert len(set(root._spellbook._get_or_create_caching_system().cached_spell_ids)) == 3

    for name in ("Part", "Middle", "Whole"):
        with pytest.raises(RuntimeError, match=f"'{name}'.*{NEEDS_A_SPACE}"):
            root.meld(name)


# --- a check that is owed comes first


def test_a_refused_meld_doesnt_decide_the_next_one() -> None:
    """The Report lives longer than its Session, so it's refused for that. Then the Session is put right."""
    root, session, spell_id = report_on_a_session("unique", "unique")
    bind_again(root, session, spell_id, "unique_per_spell_space")
    for _ in range(2):
        with pytest.raises(SpellbookValidationError, match="Report"):
            root.meld("Report")

    bind_again(root, session, spell_id, "unique")

    assert isinstance(root.meld("Report").part, session)


@pytest.mark.parametrize("asked_before", [True, False])
def test_it_can_be_melded_as_soon_as_nothing_in_it_needs_a_spell_space(asked_before: bool) -> None:
    """It takes no refused meld before, and no `validate_resolution()` after."""
    root, session, spell_id = report_on_a_session("unique_per_spell_space", "many")
    if asked_before:
        with pytest.raises(RuntimeError, match=NEEDS_A_SPACE):
            root.meld("Report")

    bind_again(root, session, spell_id, "unique")

    assert isinstance(root.meld("Report").part, session)


def test_it_is_refused_as_soon_as_something_in_it_needs_a_spell_space() -> None:
    """The first meld after the change says so, and a spell space can build it."""
    root, session, spell_id = report_on_a_session("unique", "many")
    assert isinstance(root.meld("Report").part, session)

    bind_again(root, session, spell_id, "unique_per_spell_space")

    for _ in range(2):
        with pytest.raises(RuntimeError, match=f"'Report'.*{NEEDS_A_SPACE}"):
            root.meld("Report")
    with root.enter_spellspace() as space:
        assert isinstance(space.meld("Report").part, session)


# --- the calls that only look


def test_the_calls_that_only_look_dont_go_by_a_check_that_is_out_of_date() -> None:
    """They never run a check. While one is owed, they say what is there, as for any other spell."""
    root, session, spell_id = report_on_a_session("unique", "unique")
    bind_again(root, session, spell_id, "unique_per_spell_space")
    with pytest.raises(SpellbookValidationError):
        root.meld("Report")
    bind_again(root, session, spell_id, "unique")

    assert root.has_live_creation("Report") is False
    assert root.describe_live_creation_status("Report")["is_live"] is False
    with pytest.raises(ValueError, match="not live"):
        root.meld_existing_spell("Report")

    report = root.meld("Report")
    assert root.has_live_creation("Report") is True
    assert root.meld_existing_spell("Report") is report


def test_a_part_that_was_only_checked_along_with_its_user_isnt_refused_by_its_old_mark() -> None:
    """The meld of the Whole reads the Middle anew, and leaves the Middle's own check to the Middle's next meld."""
    root = three_in_a_row(True)
    with root.enter_spellspace() as space:
        part = type(space.meld("Part"))
    bind_again(root, part, root._spellbook.registered_spell_id(part), "unique")
    assert type(root.meld("Whole")).__name__ == "Whole"

    assert root.has_live_creation("Middle") is False
    assert type(root.meld("Middle")).__name__ == "Middle"


@pytest.mark.parametrize("name", ["Part", "Middle", "Whole"])
def test_the_calls_that_only_look_refuse_what_a_current_check_has_found(name: str) -> None:
    """A conduit's stores can't answer for a spell space."""
    root = three_in_a_row(True)

    for look in (root.has_live_creation, root.describe_live_creation_status, root.meld_existing_spell):
        with pytest.raises(RuntimeError, match=f"'{name}'.*{NEEDS_A_SPACE}"):
            look(name)


def test_a_class_for_a_spell_space_is_refused_also_while_a_check_is_owed() -> None:
    """What it is bound as can't be out of date."""
    root, session, spell_id = report_on_a_session("unique", "unique_per_spell_space")
    bind_again(root, session, spell_id, "unique_per_spell_space")

    with pytest.raises(RuntimeError, match=f"'Report'.*{NEEDS_A_SPACE}"):
        root.has_live_creation("Report")
