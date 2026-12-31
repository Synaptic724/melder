"""
Component tests - a long chain of dependencies conjures and melds (#574).

Three walks called themselves once or more for every link of a chain: the two cycle checks at conjure and the plan
writer at the first meld. A chain longer than Python's recursion limit allows raised `RecursionError` instead of
building. Most cases here lower the limit, so that a chain of a few hundred links shows what a chain of thousands
shows under the default one.

The generated first build of a shared chain still calls one function per link, so the shared cases stay below the
limit they run under.
"""
import sys
from contextlib import contextmanager
from typing import Iterator, List, Optional, Type

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._threads_beside_changes_support import new_book, reset_aether


class _Link:
    """One link of a chain. It holds the link below it, or nothing at the bottom."""

    def __init__(self) -> None:
        """Start as a bottom link, which holds nothing."""
        self._cleaned = False
        self.inner: Optional[object] = None
        self.ended: Optional[List[object]] = None

    def cleanup(self) -> None:
        """Note the order of the ends, if a test asks, and let go of the link below. It can run twice."""
        if self._cleaned:
            return
        if self.ended is not None:
            self.ended.append(self)
        del self.inner
        del self.ended
        self._cleaned = True


def _link(index: int, inner_class: type) -> Type[_Link]:
    """
    Make one link class whose constructor takes `inner_class`.

    Args:
        index: The link's place in the chain, for its name.
        inner_class: The class of the link below it.

    Returns:
        Type[_Link]: The new class.
    """

    def __init__(self, inner: inner_class) -> None:
        """Keep the link below, which the container ends."""
        _Link.__init__(self)
        self.inner = inner

    return type("Link{0}".format(index), (_Link,), {"__init__": __init__})


def _chain(length: int) -> List[Type[_Link]]:
    """
    Make `length` link classes, each taking the one before it in its constructor.

    Args:
        length: How many links.

    Returns:
        List[Type[_Link]]: The classes, the bottom one first.
    """
    classes: List[Type[_Link]] = [type("Link0", (_Link,), {})]
    for index in range(1, length):
        classes.append(_link(index, classes[-1]))
    return classes


def _links_under(top: _Link) -> List[_Link]:
    """
    Walk a built chain from its top without recursion.

    Args:
        top: The link to start at.

    Returns:
        List[_Link]: The links, `top` first.
    """
    links = [top]
    while links[-1].inner is not None:
        links.append(links[-1].inner)
    return links


@contextmanager
def _frames_allowed(limit: int) -> Iterator[None]:
    """
    Run the block with Python's recursion limit at `limit`, then put the old one back.

    The limit counts for every thread, so it also holds for the compiler's worker threads.

    Args:
        limit: The most frames one thread may have inside the block.

    Returns:
        Iterator[None]: The block's scope.
    """
    previous = sys.getrecursionlimit()
    sys.setrecursionlimit(limit)
    try:
        yield
    finally:
        sys.setrecursionlimit(previous)


def _conjured(existence: str, classes: List[type], **options: object) -> Conduit:
    """
    Bind every class with `existence` in one Book and conjure it.

    Args:
        existence: The existence of every binding.
        classes: The classes to bind.
        options: Further bind options, such as a managed mode.

    Returns:
        Conduit: The root Conduit.
    """
    book = new_book("long-chain")
    for one in classes:
        book.bind(spell=one, existence=existence, permissions="create", **options)
    return book.conjure(name="long-chain")


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """One Aether for each test."""
    reset_aether()
    yield
    reset_aether()


def test_a_long_chain_of_many_links_conjures_and_melds() -> None:
    """A transient chain longer than the recursion limit allows conjures and is built whole."""
    classes = _chain(400)

    with _frames_allowed(300):
        conduit = _conjured("many", classes)
        top = conduit.meld(spell=classes[-1])

    links = _links_under(top)
    assert [type(link) for link in links] == list(reversed(classes))


@pytest.mark.parametrize("existence", ["unique", "unique_per_conduit", "unique_per_conduit_lineage"])
def test_the_first_meld_of_a_long_shared_chain_builds_it_once(existence: str) -> None:
    """The plan writer used three frames a link; the first meld now builds the chain, and keeps it."""
    classes = _chain(150)

    with _frames_allowed(350):
        conduit = _conjured(existence, classes)
        top = conduit.meld(spell=classes[-1])
        middle = conduit.meld(spell=classes[70])

    links = _links_under(top)
    assert [type(link) for link in links] == list(reversed(classes))
    assert middle is links[149 - 70]


def test_the_first_meld_of_a_long_spell_space_chain_builds_it_once() -> None:
    """The same for a chain that lives in a spell space."""
    classes = _chain(150)

    with _frames_allowed(350):
        conduit = _conjured("unique_per_spell_space", classes)
        with conduit.enter_spellspace() as space:
            top = space.meld(spell=classes[-1])
            links = _links_under(top)
            assert space.meld(spell=classes[70]) is links[149 - 70]

    assert len(links) == 150


def test_a_chain_of_shared_and_transient_links_in_turn_builds() -> None:
    """Shared links with transient ones between them nest the plan's misses as well."""
    classes = _chain(240)
    book = new_book("long-chain")
    for index, one in enumerate(classes):
        book.bind(spell=one, existence="unique" if index % 2 else "many", permissions="create")

    with _frames_allowed(350):
        conduit = book.conjure(name="long-chain")
        top = conduit.meld(spell=classes[-1])

    assert len(_links_under(top)) == 240


def test_a_long_managed_chain_is_leased_link_by_link() -> None:
    """A managed chain's misses lease each link below, which nested the plan writer too."""
    classes = _chain(120)

    with _frames_allowed(300):
        conduit = _conjured(
            "managed_spell_quantity", classes, managed_spell_mode="limited_quantity", managed_spell_limit=1
        )
        top = conduit.meld(spell=classes[-1])

    assert len(_links_under(top)) == 120


def test_an_override_meld_of_a_long_chain_builds_it() -> None:
    """A meld that overrides writes its own plan, over the same chain."""
    classes = _chain(150)

    def __init__(self, inner: classes[-1], tag: str = "plain") -> None:
        """Keep the chain and the tag, which a caller may override."""
        _Link.__init__(self)
        self.inner = inner
        self.tag = tag

    rig = type("Rig", (_Link,), {"__init__": __init__})

    with _frames_allowed(350):
        conduit = _conjured("unique", [*classes, rig])
        top = conduit.meld(spell=rig, override={"tag": "mine"})

    assert top.tag == "mine"
    assert len(_links_under(top)) == 151


def test_a_long_chain_of_disposable_links_is_ended_consumers_first() -> None:
    """Disposal of a long chain ends each link before the link it holds."""
    classes = _chain(150)
    ended: List[object] = []

    with _frames_allowed(350):
        book = new_book("long-chain", disposal=["cleanup"])
        for one in classes:
            book.bind(spell=one, existence="unique", permissions="create")
        conduit = book.conjure(name="long-chain")
        top = conduit.meld(spell=classes[-1])
        links = _links_under(top)
        for link in links:
            link.ended = ended
        conduit.cleanup()

    assert ended == links


def test_a_long_cycle_is_reported_as_a_cycle_and_not_as_a_recursion_error() -> None:
    """A cycle longer than the recursion limit is refused with the cycle's own message."""
    classes = [_link(0, _Link)]
    for index in range(1, 350):
        classes.append(_link(index, classes[-1]))
    classes[0].__init__.__annotations__ = {"inner": classes[-1], "return": None}
    book = new_book("long-chain")
    for one in classes:
        book.bind(spell=one, existence="many", permissions="create")

    with _frames_allowed(300), pytest.raises(SpellbookValidationError) as refused:
        book.conjure(name="long-chain")

    assert "is part of a dependency cycle" in str(refused.value)

