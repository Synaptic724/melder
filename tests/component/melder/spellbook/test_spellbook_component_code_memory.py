"""
Component tests - what a Book remembers about code, and binds that were refused before (GitHub #409, #411, #554,
#555).

A Book remembers the code it has read from its first bind to the end of the conjure, and after that for one bind
window each. The memory is seen only in the Bind's digest, so these tests look there.
"""
import copy
import threading
from typing import Any, Dict, Iterator, List, Optional

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


def _reset_world() -> None:
    """Replace the process singletons with a fresh Aether and Nexus."""
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_worlds() -> Iterator[None]:
    """Give each case a fresh world and leave a fresh one behind."""
    _reset_world()
    yield
    _reset_world()


def _book() -> Spellbook:
    """A Spellbook with one phase worker."""
    configuration = SpellbookConfiguration("default").with_defaults()
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame="default", configuration=configuration)


def _remembered(book: Spellbook) -> int:
    """How many code objects the Book's Bind remembers; the only sign of the memory there is."""
    return len(book._bind._spell_code_digest._code_memo)


def _classes(count: int, prefix: str) -> List[type]:
    """Classes of their own that share their code's shape and differ by name."""
    space: Dict[str, Any] = {"__name__": __name__}
    source = "".join(f"class {prefix}{index}:\n    def work(self) -> int:\n        return {index}\n"
                     for index in range(count))
    exec(source, space)
    return [space[f"{prefix}{index}"] for index in range(count)]


class Pool:
    """A pool that hands out numbers."""

    def take(self) -> int:
        """Hand out a number."""
        return 1


def test_a_book_forgets_the_code_it_read_once_it_is_conjured() -> None:
    """The memory serves the binds before the conjure, and is gone after it."""
    book = _book()
    book.bind(spell=Pool, existence=Existence.unique)
    assert _remembered(book) > 0

    book.conjure(name="root")

    assert _remembered(book) == 0


def test_a_late_bind_window_forgets_the_code_it_read() -> None:
    """A window after conjure has a memory of its own, gone at its end."""
    book = _book()
    book.bind(spell=Pool, existence=Existence.unique)
    book.conjure(dynamic=True, name="root")
    first, second = _classes(2, "Late")

    with book.transaction("bind"):
        book.bind(spell=first, existence=Existence.unique)
        assert _remembered(book) > 0
        book.bind(spell=second, existence=Existence.unique)

    assert _remembered(book) == 0


def test_binds_beside_each_other_after_conjure_get_the_ids_of_a_fresh_digest() -> None:
    """Windows that end and forget beside other binds don't disturb their ids."""
    book = _book()
    book.bind(spell=Pool, existence=Existence.unique)
    book.conjure(dynamic=True, name="root")
    batches = [_classes(5, f"Batch{batch}_") for batch in range(4)]
    errors: List[BaseException] = []
    answers: Dict[type, str] = {}

    def bind_all(batch: List[type]) -> None:
        """Bind each class in a window of its own, and keep what it got."""
        try:
            for made in batch:
                answers[made] = book.bind(spell=made, existence=Existence.unique)
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=bind_all, args=(batch,)) for batch in batches]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert len(answers) == 20
    assert all(answers[made] == SpellCodeDigest().spell_id(made) for made in answers)


class Link:
    """One link of a chain."""

    def __init__(self, value: int, following: Optional[Link]) -> None:
        """Keep a value and the next link."""
        self.value, self.following = value, following


class State:
    """A state of a door."""

    def __init__(self, name: str) -> None:
        """Start with no next state."""
        self.name, self.following = name, None


def _chain(last: int) -> Link:
    """300 links, the last one holding `last`."""
    head = Link(last, None)
    for _ in range(299):
        head = Link(0, head)
    return head


def _door(stays_closed: bool) -> State:
    """A door that opens and closes, or stays closed."""
    opened, closed = State("open"), State("closed")
    opened.following, closed.following = closed, (closed if stays_closed else opened)
    return opened


@pytest.mark.parametrize(
    "one, other",
    [
        pytest.param(_chain(1), _chain(2), id="two_long_chains_that_differ_at_their_end"),
        pytest.param(_door(False), _door(True), id="two_doors_that_differ_in_their_circle"),
    ],
)
def test_two_things_that_were_taken_for_one_are_both_bound(one: Any, other: Any) -> None:
    """The second bind was refused as already registered."""
    book = _book()

    first = book.bind(spell=one, existence=Existence.unique, binding_name="one")
    second = book.bind(spell=other, existence=Existence.unique, binding_name="other")

    assert first != second


def test_a_class_stays_bound_after_one_of_its_objects_is_copied() -> None:
    """Copying an object made `check_if_bound` say no and `ensure_bound` raise."""
    made = type("Crate", (), {"__module__": __name__, "__qualname__": "Crate", "__slots__": ("weight",)})
    book = _book()
    book.bind(spell=made, existence=Existence.unique)
    crate = made()
    crate.weight = 1

    copy.copy(crate)

    assert book.check_if_bound(made)
    book.ensure_bound(spell=made, existence=Existence.unique)
