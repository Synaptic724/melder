"""
Component: a conjure runs on the Spellbook's worker threads and ends them; every check after it runs on the thread
that asked (GitHub #622).

A conjured Book holds no worker thread, whichever path conjured it. A meld that has to resolve and
`validate_resolution()` run their compiler passes on the calling thread, with the same results.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Iterator, List, Optional, Protocol, Set

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.synchronization.unit_of_work import UnitOfWork


class Shape(Protocol):
    """What a consumer of the changing class asks for."""

    def draw(self) -> int: ...


class Square:
    """The first version."""

    def draw(self) -> int:
        """Returns: int: 1."""
        return 1


class Circle:
    """The second version."""

    def draw(self) -> int:
        """Returns: int: 2."""
        return 2


def _consumer(name: str) -> type:
    """
    A class of its own that asks for Shape.

    Args:
        name: Its class name, distinct per class so each has a spell id of its own.

    Returns:
        type: The class.
    """

    class Consumer:
        def __init__(self, shape: Shape) -> None:
            self.shape = shape

    Consumer.__name__ = Consumer.__qualname__ = name
    return Consumer


class Chicken:
    """Half of a circle that no conjure accepts."""

    def __init__(self, egg: Egg) -> None:
        self.egg = egg


class Egg:
    """The other half."""

    def __init__(self, chicken: Chicken) -> None:
        self.chicken = chicken


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """
    Isolate each test behind a fresh Aether.

    Yields:
        None.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture()
def started(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """
    Record the name of every scheduler worker thread started from here on.

    Args:
        monkeypatch: Pytest's patcher.

    Returns:
        List[str]: The names, filled as threads start.
    """
    names: List[str] = []
    original = threading.Thread.start

    def start(thread: threading.Thread) -> None:
        if thread.name.startswith("MelderPhaseWorker-"):
            names.append(thread.name)
        original(thread)

    monkeypatch.setattr(threading.Thread, "start", start)
    return names


def _alive() -> Set[threading.Thread]:
    """
    Return every scheduler worker thread alive in this process.

    Returns:
        Set[threading.Thread]: The live worker threads.
    """
    return {thread for thread in threading.enumerate() if thread.name.startswith("MelderPhaseWorker-")}


def _unit_threads(monkeypatch: pytest.MonkeyPatch) -> Set[int]:
    """
    Record the thread of every compiler unit run from here on.

    Args:
        monkeypatch: Pytest's patcher.

    Returns:
        Set[int]: The thread identities, filled as units run.
    """
    idents: Set[int] = set()
    original = UnitOfWork.run_for_scheduler

    def run(unit: UnitOfWork) -> Optional[BaseException]:
        idents.add(threading.get_ident())
        return original(unit)

    monkeypatch.setattr(UnitOfWork, "run_for_scheduler", run)
    return idents


def _book(frame: str, dynamic: bool) -> Spellbook:
    """
    A Book on a frame of its own, with creation caching off.

    Args:
        frame: The frame's name.
        dynamic: Settle the frame dynamic.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    if dynamic:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
    return book


def _shape_world(frame: str, consumers: int) -> tuple:
    """
    A conjured dynamic world: Square as Shape, and classes that ask for it, each melded once.

    Args:
        frame: The frame's name.
        consumers: How many consumers to bind.

    Returns:
        tuple: (book, root, square spell id, consumer classes).
    """
    book = _book(frame, dynamic=True)
    square_id = book.bind(spell=Square, existence=Existence.many, permissions="create", spellframe=Shape)
    classes = [_consumer(f"{frame}_consumer_{number}") for number in range(consumers)]
    for target in classes:
        book.bind(spell=target, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name=f"{frame}-root")
    for target in classes:
        assert root.meld(target).shape.draw() == 1
    return book, root, square_id, classes


def _switch_to_circle(book: Spellbook, root: Conduit, square_id: str) -> None:
    """
    Park Circle beside Square and notch to it, which marks every consumer for a new check.

    Args:
        book: The world's Book.
        root: Its root conduit.
        square_id: Square's spell id.

    Returns:
        None.
    """
    index = book._spells_by_id[square_id].spell_index
    parked = root.bind_inactive(
        spell=Circle, spell_index=index, existence=Existence.many, permissions="create", spellframe=Shape,
    )
    circle_id = parked if isinstance(parked, str) else parked.spell_id
    root.notch_spell(spell_index=index, spell_id=circle_id)


@pytest.mark.parametrize("dynamic", [False, True])
def test_a_conjure_leaves_no_worker_threads(dynamic: bool, started: List[str]) -> None:
    """
    The conjure runs on worker threads and ends them before it returns.

    Args:
        dynamic: The frame's posture.
        started: Names of the worker threads started.

    Returns:
        None.
    """
    before = _alive()
    book = _book(f"end-{dynamic}", dynamic)
    book.bind(spell=Square, existence=Existence.unique, permissions="create")
    root = book.conjure(dynamic=dynamic, name="root")

    assert started, "the conjure ran on no worker thread"
    assert _alive() - before == set()
    assert root.meld(Square).draw() == 1


def test_a_conjure_that_fails_leaves_no_worker_threads(started: List[str]) -> None:
    """
    A refused conjure ends its worker threads too.

    Args:
        started: Names of the worker threads started.

    Returns:
        None.
    """
    before = _alive()
    book = _book("refused", dynamic=False)
    book.bind(spell=Chicken, existence=Existence.unique, permissions="create")
    book.bind(spell=Egg, existence=Existence.unique, permissions="create")

    with pytest.raises(SpellbookValidationError):
        book.conjure(name="root")

    assert started
    assert _alive() - before == set()


def test_an_upgraded_lesser_leaves_no_worker_threads() -> None:
    """
    The conjure of an existing conduit (`upgrade_to_normal`) leaves no worker thread behind.

    Returns:
        None.
    """
    book = _book("upgrade", dynamic=True)
    book.bind(spell=Square, existence=Existence.unique, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    lesser = root.create_lesser_conduit(name="child")
    configuration = SpellbookConfiguration("upgrade").with_defaults().finalize()
    before = _alive()

    lesser.upgrade_to_normal(name="upgraded", configuration=configuration)

    assert _alive() - before == set()


def test_a_late_bind_and_its_first_meld_run_on_the_calling_thread(
        started: List[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A class bound after conjure compiles and is resolved on the thread that bound and melded it.

    Args:
        started: Names of the worker threads started.
        monkeypatch: Pytest's patcher.

    Returns:
        None.
    """
    _, root, _, _ = _shape_world("late", consumers=1)
    before = _alive()
    started.clear()
    idents = _unit_threads(monkeypatch)
    late = _consumer("late_consumer")

    root.bind(spell=late, existence=Existence.many, permissions="create")
    assert root.meld(late).shape.draw() == 1

    assert started == []
    assert idents == {threading.get_ident()}
    assert _alive() - before == set()


def test_a_meld_of_a_marked_class_runs_its_check_on_the_calling_thread(
        started: List[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    After a notch, a consumer's next meld checks it on the calling thread and builds the new version.

    Args:
        started: Names of the worker threads started.
        monkeypatch: Pytest's patcher.

    Returns:
        None.
    """
    book, root, square_id, classes = _shape_world("marked", consumers=3)
    _switch_to_circle(book, root, square_id)
    before = _alive()
    started.clear()
    idents = _unit_threads(monkeypatch)

    assert [root.meld(target).shape.draw() for target in classes] == [2, 2, 2]

    assert started == []
    assert idents == {threading.get_ident()}
    assert _alive() - before == set()


def test_validate_resolution_runs_on_the_calling_thread(
        started: List[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    `validate_resolution()` checks every marked class on the calling thread.

    Args:
        started: Names of the worker threads started.
        monkeypatch: Pytest's patcher.

    Returns:
        None.
    """
    book, root, square_id, classes = _shape_world("validate", consumers=4)
    _switch_to_circle(book, root, square_id)
    before = _alive()
    started.clear()
    idents = _unit_threads(monkeypatch)

    root.validate_resolution()

    assert started == []
    assert idents == {threading.get_ident()}
    assert _alive() - before == set()
    assert [root.meld(target).shape.draw() for target in classes] == [2, 2, 2, 2]


def test_melds_of_marked_classes_from_many_threads_run_on_those_threads(
        started: List[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Threads that meld marked classes at once each run their own check, one after the other per Book, and no
    worker is started.

    Args:
        started: Names of the worker threads started.
        monkeypatch: Pytest's patcher.

    Returns:
        None.
    """
    book, root, square_id, classes = _shape_world("many", consumers=16)
    _switch_to_circle(book, root, square_id)
    before = _alive()
    started.clear()
    idents = _unit_threads(monkeypatch)
    barrier = threading.Barrier(8)

    def work(offset: int) -> List[tuple]:
        barrier.wait(timeout=10)
        return [(threading.get_ident(), root.meld(target).shape.draw()) for target in classes[offset::8] + classes[:2]]

    with ThreadPoolExecutor(max_workers=8) as pool:
        melded = [answer for answers in pool.map(work, range(8)) for answer in answers]

    assert [drawn for _, drawn in melded] == [2] * 32
    assert idents and idents <= {ident for ident, _ in melded}
    assert started == []
    assert _alive() - before == set()

def test_a_check_that_fails_on_the_calling_thread_raises_as_before(started: List[str]) -> None:
    """
    A second provider bound late makes a consumer ambiguous; its meld checks it on the calling thread and refuses it
    with the same error as before.

    Args:
        started: Names of the worker threads started.

    Returns:
        None.
    """
    book = _book("broken", dynamic=True)
    book.bind(
        spell=Square, existence=Existence.many, permissions="create", spellframe=Shape, binding_name="square",
    )
    target = _consumer("broken_consumer")
    book.bind(spell=target, existence=Existence.many, permissions="create")
    root = book.conjure(dynamic=True, name="root")
    assert root.meld(target).shape.draw() == 1
    root.bind(
        spell=Circle, existence=Existence.many, permissions="create", spellframe=Shape, binding_name="circle",
    )
    started.clear()

    with pytest.raises(SpellbookValidationError):
        root.meld(target)

    assert started == []
