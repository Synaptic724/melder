"""
Component tests: a borrowed index keeps a version when another reason for it goes (GitHub #605).

A cluster that takes its loan back and a release of the root that brought a version take only their own reason: a version
that a remaining SpellIndex link covers stays lent. Unlinking the index releases its versions, and borrow all ends as
before.
"""
from collections.abc import Iterator
from typing import Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether


class Tool:
    """What the owner lends."""


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def root(name: str, *things: type) -> Conduit:
    """
    Conjure a dynamic root with a Book of its own that binds the things, lendable to everybody.

    Args:
        name: The root's name.
        *things: The classes to bind as unique.

    Returns:
        Conduit: The root.
    """
    book = new_book("kept", disposal=["close"])
    for thing in things:
        book.bind(spell=thing, existence="unique", permissions="create")
    return book.conjure(dynamic=True, name=name)


def index_of(owner: Conduit, name: str) -> SpellIndex:
    """
    Return the SpellIndex of a root's spell.

    Args:
        owner: The owner.
        name: The class's name.

    Returns:
        SpellIndex: The index of its active version.
    """
    return owner.get_spell_by_spell_id(spell_id_of(owner, name)).spell_index


def another_reason_goes(how: str) -> Tuple[Conduit, Conduit, SpellIndex]:
    """
    Give a borrower an index link and a second reason for the same version, then let that reason go.

    Args:
        how: Which second reason, and in which order.

    Returns:
        Tuple[Conduit, Conduit, SpellIndex]: The borrower, the owner and the borrowed index.
    """
    if how == "released pull":
        return a_released_pull()
    owner, borrower = root("smith", Tool), root("w")
    index = index_of(owner, "Tool")
    cloud = borrower.get_conduit_cloud()
    if how == "released loan by hand":
        pull(borrower, owner, "Tool")
        borrower.add_index_to_contract(index=index, conduit=owner)
        with borrower.transaction("link", conduits=[borrower, owner]):
            borrower.remove_root_from_contracts(root_spell_id=spell_id_of(owner, "Tool"))
        return borrower, owner, index
    if how.startswith("plain"):
        borrower.link(owner)
        cloud.create_cluster("squad")
        for member in (owner, borrower):
            cloud.add_conduit_to_cluster(member, "squad")
        cloud.get_cluster("squad").add_and_share_spell(owner, owner.get_spell_by_spell_id(spell_id_of(owner, "Tool")))
        borrower.add_index_to_contract(index=index, conduit=owner)
    else:
        if "index link first" in how:
            borrower.link(owner)
            borrower.add_index_to_contract(index=index, conduit=owner)
        cloud.create_cluster("squad", share_everything=True)
        for member in (owner, borrower):
            cloud.add_conduit_to_cluster(member, "squad")
        if "cluster first" in how:
            borrower.add_index_to_contract(index=index, conduit=owner)
    if how.endswith("deleted"):
        cloud.delete_cluster("squad")
    else:
        cloud.remove_conduit_from_cluster(borrower, "squad")
    return borrower, owner, index


def a_released_pull() -> Tuple[Conduit, Conduit, SpellIndex]:
    """
    Pull a class whose part a third root owns, borrow that part's index, and release the pulled class.

    Returns:
        Tuple[Conduit, Conduit, SpellIndex]: The borrower, the part's owner and the borrowed index.
    """
    world = World("kept-pull")
    part = world.make("Tool")
    parts = world.root("parts", {"spell": part, "existence": "unique", "permissions": "create"})
    machines = world.root("machines")
    pull(machines, parts, "Tool")

    def __init__(self: object, part: part) -> None:
        """Take a part by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": "kept-pull"})
    machines.bind(spell=machine, existence="unique", permissions="create")
    borrower = world.root("borrower")
    pull(borrower, machines, "Machine", link_dependencies=True)
    index = index_of(parts, "Tool")
    borrower.add_index_to_contract(index=index, conduit=parts)
    with borrower.transaction("link", conduits=[borrower, machines, parts]):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(machines, "Machine"))
    return borrower, parts, index


HOWS = (
    "shared everything, cluster first",
    "shared everything, index link first",
    "shared everything, cluster first, deleted",
    "plain cluster",
    "plain cluster, deleted",
    "released pull",
    "released loan by hand",
)


@pytest.mark.parametrize("how", HOWS)
def test_a_borrowed_index_keeps_its_version_when_another_reason_goes(how: str) -> None:
    """The borrower still melds it by the index id, and it is the owner's object."""
    borrower, owner, index = another_reason_goes(how)

    assert borrower.meld(spell_index_id=index.id) is owner.meld(spell_index_id=index.id)
    assert owner.name in names_of_links(borrower)


@pytest.mark.parametrize("how", HOWS)
def test_unlinking_the_index_then_releases_the_version(how: str) -> None:
    """The index link is the last reason: without it the version is gone."""
    borrower, owner, index = another_reason_goes(how)

    borrower.remove_index_from_contract(index_id=index.id, conduit=owner)

    with pytest.raises(KeyError):
        borrower.meld(spell_index_id=index.id)


def test_borrow_all_ending_keeps_a_version_an_index_link_holds() -> None:
    """Borrow all already asked for the index link; it still does."""
    owner, borrower = root("smith", Tool), root("w")
    borrower.link(owner)
    index = index_of(owner, "Tool")
    borrower.add_index_to_contract(index=index, conduit=owner)

    borrower.borrow_all_spell_ids(conduit=owner)
    borrower.stop_borrowing_all(conduit=owner)

    assert borrower.meld(spell_index_id=index.id) is owner.meld(Tool)


def test_a_version_that_no_index_link_covers_goes_with_its_last_reason() -> None:
    """A release without an index link drops the version, as before."""
    owner, borrower = root("smith", Tool), root("w")
    pull(borrower, owner, "Tool")

    with borrower.transaction("link", conduits=[borrower, owner]):
        borrower.remove_root_from_contracts(root_spell_id=spell_id_of(owner, "Tool"))

    with pytest.raises(KeyError):
        borrower.meld(Tool)
