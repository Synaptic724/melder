"""
A world ends completely, whoever ends it (0.2.8352, GitHub #496).

A program can end a world in three ways: by its root, by its frame, or by the Aether with everything in it. From
0.2.8344 to 0.2.8351, the last two left a conjured Spellbook half cleaned. Its cleanup asked the Aether for the
RiskManager. The Aether and the frame refuse every question once they are marked as cleaned, so the cleanup stopped
at its second step, and only the log said so. The worker threads of the Spellbook stayed, and its claim on its
spell ids, too.
"""
import threading
from typing import Callable, Dict, Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook


class Thing:
    """Something that every world here builds."""


class Resource:
    """Something that has to be closed when its world ends."""

    def __init__(self) -> None:
        """Start open."""
        self.closed: int = 0

    def close(self) -> None:
        """Count each time that somebody closes it."""
        self.closed += 1


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


@pytest.fixture(params=["root", "frame", "aether"])
def end_the_world(request: pytest.FixtureRequest) -> Callable[[Conduit], None]:
    """
    Hand out one of the three ways to end a world.

    Args:
        request: Names the way.

    Returns:
        Callable[[Conduit], None]: Ends the world of the root that it's given.
    """
    ways: Dict[str, Callable[[Conduit], None]] = {
        "root": lambda root: root.cleanup(),
        "frame": lambda root: Aether().get_frame("ops").cleanup(),
        "aether": lambda root: Aether().cleanup(),
    }
    return ways[request.param]


def _book() -> Spellbook:
    """
    Make a Spellbook in the frame "ops", with two spells in it.

    Returns:
        Spellbook: It hasn't conjured yet.
    """
    book = Spellbook(aetheric_frame="ops")
    book.bind(spell=Thing, existence="many")
    book.bind(spell=Resource, existence="unique", disposal_method_names=["close"])
    return book


def test_the_worker_threads_of_a_world_stayed_after_its_end(
        end_the_world: Callable[[Conduit], None], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The threads that a conjure starts are gone when the world has ended. Five of them stayed each time.

    Since GitHub #622 a conjure ends them itself, so the threads are recorded as they start.
    """
    started: List[threading.Thread] = []
    original = threading.Thread.start

    def start(thread: threading.Thread) -> None:
        started.append(thread)
        original(thread)

    monkeypatch.setattr(threading.Thread, "start", start)
    root = _book().conjure(name="root")
    assert started, "without a thread that the conjure starts, this test shows nothing"

    end_the_world(root)

    assert [thread.name for thread in started if thread.is_alive()] == []


def test_a_class_could_not_be_bound_again_after_its_world_ended(end_the_world: Callable[[Conduit], None]) -> None:
    """The next world in that frame takes the same classes. It was refused with a `SpellIdCollisionError`."""
    end_the_world(_book().conjure(name="root"))

    root = _book().conjure(name="root")

    assert isinstance(root.meld(Thing), Thing)


def test_the_objects_of_a_world_are_closed_once(end_the_world: Callable[[Conduit], None]) -> None:
    """Each way to end a world disposes what the world has built, and does it once."""
    root = _book().conjure(name="root")
    resource = root.meld(Resource)

    end_the_world(root)

    assert resource.closed == 1


def test_an_ended_spellbook_refuses_every_question(end_the_world: Callable[[Conduit], None]) -> None:
    """Whoever still holds the Spellbook gets a clear error, and a second cleanup does nothing."""
    book = _book()
    end_the_world(book.conjure(name="root"))

    assert book.cleaned
    book.cleanup()
    with pytest.raises(RuntimeError, match="Spellbook has already been cleaned"):
        book.check_if_bound(Thing)
