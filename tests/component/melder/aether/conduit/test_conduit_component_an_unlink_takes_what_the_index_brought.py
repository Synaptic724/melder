"""
Component tests: unlinking an index takes only what the index brought (GitHub #606).

A version stays while something that brought it holds it. A borrow by hand, before or after the index link, a
dependency and a cluster's share survive the unlink, and each still ends its own way. A version that only the index
brought goes.
"""
from collections.abc import Iterator
from typing import Any, List, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


class Lent:
    """A lender with `Tool`, and a borrower linked to it."""

    def __init__(self, frame: str) -> None:
        """
        Make the two roots.

        Args:
            frame: The world's frame name.
        """
        self.world: World = World(frame)
        self.owner: Conduit = self.world.root("owner", {"spell": self.world.make("Tool", version=1),
                                                        "existence": "unique", "permissions": "create"})
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.owner)
        self.first: str = spell_id_of(self.owner, "Tool")
        self.index: SpellIndex = self.owner.get_spell_by_spell_id(self.first).spell_index

    def borrow_index(self) -> None:
        """Borrow the whole index."""
        self.borrower.add_index_to_contract(index=self.index, conduit=self.owner)

    def unlink_index(self) -> None:
        """Unlink the index."""
        self.borrower.remove_index_from_contract(index_id=self.index.id, conduit=self.owner)

    def on_loan(self) -> List[int]:
        """Return the versions of `Tool` on loan."""
        listing = self.borrower.get_all_spells_in_contracts(validate=False) or {}
        return sorted(
            spell.spell.version for _, spell in listing.get(self.owner.id, []) if spell.spell.__name__ == "Tool"
        )


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def shared_in_a_cluster(lent: Lent) -> Tuple[Any, Any]:
    """Put both in a plain cluster that shares the tool, and return the cloud and the cluster."""
    cloud = lent.borrower.get_conduit_cloud()
    cloud.create_cluster("kit")
    for member in (lent.owner, lent.borrower):
        cloud.add_conduit_to_cluster(member, "kit")
    cluster = cloud.get_cluster("kit")
    cluster.add_and_share_spell(lent.owner, lent.owner.get_spell_by_spell_id(lent.first))
    return cloud, cluster


@pytest.mark.parametrize("how", ["by hand first", "by hand after", "cluster share first", "cluster share after"])
def test_a_version_that_something_else_brought_stays_after_the_unlink(how: str) -> None:
    """The borrower still melds it, and only once the other reason goes too does it go."""
    lent = Lent(f"kept-{how}".replace(" ", "-"))
    cloud = None
    if how == "by hand first":
        pull(lent.borrower, lent.owner, "Tool")
    if how == "cluster share first":
        cloud, _ = shared_in_a_cluster(lent)
    lent.borrow_index()
    if how == "by hand after":
        pull(lent.borrower, lent.owner, "Tool")
    if how == "cluster share after":
        cloud, _ = shared_in_a_cluster(lent)

    lent.unlink_index()

    assert lent.on_loan() == [1]
    assert lent.borrower.meld("Tool") is lent.owner.meld("Tool")
    if cloud is None:
        with lent.borrower.transaction("link", conduits=[lent.borrower, lent.owner]):
            lent.borrower.remove_spell_from_contract(spell_id=lent.first, conduit=lent.owner)
    else:
        cloud.remove_conduit_from_cluster(lent.borrower, "kit")
    assert lent.on_loan() == []


def test_a_version_that_only_the_index_brought_goes_with_it() -> None:
    """A notched version that nothing else asked for is taken by the unlink, and the hand loan of the first stays."""
    lent = Lent("index-only")
    pull(lent.borrower, lent.owner, "Tool")
    lent.borrow_index()
    second = lent.owner.bind_inactive(spell=lent.world.make("Tool", version=2), spell_index=lent.index,
                                      existence="unique", permissions="create")
    lent.owner.notch_spell(spell_index=lent.index, spell_id=second)
    assert lent.on_loan() == [1, 2]

    lent.unlink_index()

    assert lent.on_loan() == [1]


def test_a_dependency_stays_after_the_unlink_until_its_root_is_released() -> None:
    """A pulled class's part survives the unlink of its index, and goes when the class is released."""
    lent = Lent("dependency")
    tool = lent.owner.get_spell_by_spell_id(lent.first).spell

    def __init__(made: Any, tool: tool) -> None:
        """Take the tool by its type."""

    machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                   "frame": "dependency"})
    lent.owner.bind(spell=machine, existence="unique", permissions="create")
    lent.borrow_index()
    pull(lent.borrower, lent.owner, "Machine", link_dependencies=True)

    lent.unlink_index()

    assert lent.on_loan() == [1]
    with lent.borrower.transaction("link", conduits=[lent.borrower, lent.owner]):
        lent.borrower.remove_root_from_contracts(root_spell_id=spell_id_of(lent.owner, "Machine"))
    assert lent.on_loan() == []
