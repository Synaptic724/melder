"""
Component tests: an index link keeps only the versions that it would hand over (GitHub #609).

A borrower holds a SpellIndex link that asks `create`, and the lender's active version allows only `read`, so the link
hands that version over to nobody. Another reason brings it (a pulled class, a cluster that shares everything, borrow
all). When that reason goes, or its borrow is refused half way, the version goes with it, and the borrower's meld by
the index raises `KeyError` again. The version that the link did hand over stays.
"""
from collections.abc import Iterator
from typing import Any, Callable, Dict, List, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import Policies
from melder.aether.spellbook.bind.spell_index import SpellIndex
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether


class LentIndex:
    """
    A lender whose `Gear` got a `read` version after a borrower took the index with `create`.

    Contract:
        - `first` is version 1, bound `create` and handed over at the link; `second` is version 2, bound `read` and
          active since the lender's notch, which the link hands over to nobody.
        - `Machine` takes a `Gear` and a `Bolt`.
        - The borrower is linked to the lender and holds the index link.
    """

    def __init__(self, frame: str, *, bolt_permissions: str = "create", policy: Optional[Policies] = None) -> None:
        """
        Make the two roots, borrow the index and notch the lender to the `read` version.

        Args:
            frame: The world's frame name.
            bolt_permissions: The permission the lender's `Bolt` is bound with.
            policy: The lender's link policy, set before the link.
        """
        self.world: World = World(frame)
        gear = self.world.make("Gear", version=1)
        bolt = self.world.make("Bolt")

        def __init__(made: Any, gear: gear, bolt: bolt) -> None:
            """Take both parts by their type."""

        machine = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine", "__init__": __init__,
                                       "frame": frame})
        self.owner: Conduit = self.world.root(
            "owner",
            {"spell": gear, "existence": "unique", "permissions": "create"},
            {"spell": bolt, "existence": "unique", "permissions": bolt_permissions},
            {"spell": machine, "existence": "unique", "permissions": "create"},
        )
        if policy is not None:
            self.owner.set_new_policy(policy)
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.owner)
        self.first: str = spell_id_of(self.owner, "Gear")
        self.index: SpellIndex = self.owner.get_spell_by_spell_id(self.first).spell_index
        self.borrower.add_index_to_contract(index=self.index, conduit=self.owner, permissions="create")
        self.second: str = self.owner.bind_inactive(
            spell=self.world.make("Gear", version=2), spell_index=self.index, existence="unique", permissions="read",
        )
        self.owner.notch_spell(spell_index=self.index, spell_id=self.second)

    def on_loan(self) -> List[int]:
        """Return the versions of `Gear` that the borrower has on loan, parked ones too."""
        listing = self.borrower.get_all_spells_in_contracts(validate=False) or {}
        return sorted(
            spell.spell.version for _, spell in listing.get(self.owner.id, []) if spell.spell.__name__ == "Gear"
        )

    def borrow(self, name: str, **options: Any) -> None:
        """
        Borrow one of the lender's classes by its spell_id, asking `create` unless the options say otherwise.

        Args:
            name: The class's name.
            **options: Handed on to `add_spell_to_contract`.
        """
        options.setdefault("permissions", "create")
        with self.borrower.transaction("link", conduits=[self.borrower, self.owner]):
            self.borrower.add_spell_to_contract(spell_id=spell_id_of(self.owner, name), conduit=self.owner, **options)

    def release(self, name: str) -> None:
        """
        Release the root of an earlier borrow.

        Args:
            name: The class that was borrowed.
        """
        with self.borrower.transaction("link", conduits=[self.borrower, self.owner]):
            self.borrower.remove_root_from_contracts(root_spell_id=spell_id_of(self.owner, name))


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def a_released_class(lent: LentIndex) -> None:
    """Borrow `Machine`, which brings the `read` version, and release it."""
    lent.borrow("Machine")
    lent.release("Machine")


def a_borrow_refused_half_way(lent: LentIndex) -> None:
    """Hold `Bolt` for reading, then borrow `Machine` with its parts asking `create`: refused after `Gear` came."""
    lent.borrow("Bolt", permissions="read")
    with pytest.raises(RuntimeError):
        lent.borrow("Machine", link_dependencies=True)


def a_cluster_that_is_left(lent: LentIndex) -> None:
    """Join a cluster that shares everything, which brings the `read` version, and leave it."""
    cloud = lent.borrower.get_conduit_cloud()
    cloud.create_cluster("squad", share_everything=True)
    for member in (lent.owner, lent.borrower):
        cloud.add_conduit_to_cluster(member, "squad")
    cloud.remove_conduit_from_cluster(lent.borrower, "squad")


def a_cluster_that_is_deleted(lent: LentIndex) -> None:
    """Join a cluster that shares everything, and delete it."""
    cloud = lent.borrower.get_conduit_cloud()
    cloud.create_cluster("squad", share_everything=True)
    for member in (lent.owner, lent.borrower):
        cloud.add_conduit_to_cluster(member, "squad")
    cloud.delete_cluster("squad")


def borrow_all_by_index_then_stop(lent: LentIndex) -> None:
    """Borrow all by SpellIndex, which brings the `read` version, and stop."""
    lent.borrower.borrow_all_indexes(conduit=lent.owner)
    lent.borrower.stop_borrowing_all(conduit=lent.owner)


def borrow_all_by_spell_id_then_stop(lent: LentIndex) -> None:
    """Borrow all by spell id, which brings the `read` version, and stop."""
    lent.borrower.borrow_all_spell_ids(conduit=lent.owner)
    lent.borrower.stop_borrowing_all(conduit=lent.owner)


ENDINGS: Dict[str, Callable[[LentIndex], None]] = {
    "released class": a_released_class,
    "borrow refused half way": a_borrow_refused_half_way,
    "cluster left": a_cluster_that_is_left,
    "cluster deleted": a_cluster_that_is_deleted,
    "borrow all by index stopped": borrow_all_by_index_then_stop,
    "borrow all by spell id stopped": borrow_all_by_spell_id_then_stop,
}


@pytest.mark.parametrize("ending", sorted(ENDINGS))
def test_a_version_the_link_never_handed_over_goes_with_its_other_reason(ending: str) -> None:
    """Only the version the link handed over stays, and the meld by the index raises `KeyError` as before."""
    lent = LentIndex(f"never-handed-{ending}".replace(" ", "-"))

    ENDINGS[ending](lent)

    assert lent.on_loan() == [1]
    with pytest.raises(KeyError):
        lent.borrower.meld(spell_index_id=lent.index.id)


def test_a_refused_index_link_leaves_no_part_behind_that_another_link_never_handed_over() -> None:
    """A second index link whose parts are refused half way takes back the `read` version it had brought."""
    lent = LentIndex("refused-index-link", bolt_permissions="block")
    machine_index = lent.owner.get_spell_by_spell_id(spell_id_of(lent.owner, "Machine")).spell_index

    with pytest.raises(RuntimeError):
        lent.borrower.add_index_to_contract(index=machine_index, conduit=lent.owner, permissions="create")

    assert lent.on_loan() == [1]
    with pytest.raises(KeyError):
        lent.borrower.meld(spell_index_id=lent.index.id)


def test_a_lender_that_whitelists_all_keeps_the_version_its_link_hands_over() -> None:
    """Under `whitelist_all` the link hands `read` versions over too, so the version stays after a release."""
    lent = LentIndex("whitelist-all", policy=Policies.whitelist_all)

    a_released_class(lent)

    assert lent.on_loan() == [1, 2]
    assert lent.borrower.meld(spell_index_id=lent.index.id) is lent.owner.meld(spell_index_id=lent.index.id)


def test_a_version_blocked_after_it_was_lent_stays_on_loan_when_another_reason_goes() -> None:
    """A block said later holds the loan back; releasing a pulled class doesn't take what the link handed over."""
    lent = LentIndex("blocked-later")
    lent.owner.notch_spell(spell_index=lent.index, spell_id=lent.first)
    lent.borrow("Machine")
    lent.owner.block_spells(spell_ids=[lent.first])

    lent.release("Machine")

    with pytest.raises(KeyError, match="on loan here, but its lender blocks it"):
        lent.borrower.meld(spell_index_id=lent.index.id)
    lent.owner.unblock_spells(spell_ids=[lent.first])
    assert lent.borrower.meld(spell_index_id=lent.index.id) is lent.owner.meld(spell_index_id=lent.index.id)
