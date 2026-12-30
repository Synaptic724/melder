"""
Component: a borrowed index hands over no version that the lender blocks (#568, D90; #572).

A link lends one version at a time, so the lender checks each one before it goes over: at the borrow, when a later
version is added and when a notch makes another version active. A version it blocks, or one whose permission is too
small for the link, isn't handed over, and while it is active the borrower has nothing in its place. Before 0.2.8384
only the active version was checked at the borrow, so a blocked version was lent and could be melded after a notch.
"""
from typing import Any, Iterator, List, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Link:
    """
    A lender with `Thing` version 1, linked to a borrower.

    Contract:
        - `first` is version 1's spell_id and `index` its SpellIndex.
        - Nothing is borrowed until `borrow_index` is called.
    """

    def __init__(self, frame: str, policy: Optional[Policies] = None) -> None:
        """
        Make the two roots.

        Args:
            frame: The world's frame name.
            policy: The lender's link policy, set before the link.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender", {"spell": self.world.make("Thing", version=1), "existence": "unique", "permissions": "create"},
        )
        if policy is not None:
            self.lender.set_new_policy(policy)
        self.borrower: Conduit = self.world.root("borrower")
        self.lender.link(self.borrower)
        self.first: str = spell_id_of(self.lender, "Thing")
        self.index: Any = self.lender.get_spell_by_spell_id(self.first).spell_index

    def add_version(self, version: int, permissions: str, through_book: bool = False) -> str:
        """
        Bind another version of `Thing`, not active.

        Args:
            version: Its number.
            permissions: The permission it is bound with.
            through_book: Bind it through the lender's Book instead of the Conduit.

        Returns:
            str: Its spell_id.
        """
        target = self.lender._spellbook if through_book else self.lender
        return target.bind_inactive(
            spell=self.world.make("Thing", version=version), spell_index=self.index, existence="unique",
            permissions=permissions,
        )

    def borrow_index(self, permissions: str = "create") -> None:
        """Borrow the whole index."""
        self.borrower.add_index_to_contract(index=self.index, conduit=self.lender, permissions=permissions)

    def notch(self, spell_id: str) -> None:
        """Make this version the active one."""
        self.lender.notch_spell(spell_index=self.index, spell_id=spell_id)


def on_loan(borrower: Conduit, lender: Conduit) -> List[int]:
    """The versions the borrower has on loan from the lender, parked ones too."""
    listing = borrower.get_all_spells_in_contracts(validate=False) or {}
    return sorted(spell.spell.version for _, spell in listing.get(lender.id, []))


def melded(borrower: Conduit) -> int:
    """The version the borrower melds by name."""
    return borrower.meld("Thing").version


@pytest.mark.parametrize("before_the_borrow", [True, False])
def test_a_blocked_version_is_not_handed_over(before_the_borrow: bool) -> None:
    """Added before or after the borrow, a blocked version never reaches the borrower."""
    link = Link(f"blocked-{before_the_borrow}")
    if before_the_borrow:
        blocked = link.add_version(2, "block")
        link.borrow_index()
    else:
        link.borrow_index()
        blocked = link.add_version(2, "block")

    assert on_loan(link.borrower, link.lender) == [1]
    assert link.borrower.find_contracted_spell(blocked) is None
    assert melded(link.borrower) == 1


def test_a_notch_to_a_blocked_version_leaves_the_borrower_nothing_in_its_place() -> None:
    """The meld is refused and says the lender blocks the version; a notch back gives the old one again."""
    link = Link("notch-to-blocked")
    link.borrow_index()
    blocked = link.add_version(2, "block")

    link.notch(blocked)

    with pytest.raises(KeyError, match="block"):
        link.borrower.meld("Thing")
    assert on_loan(link.borrower, link.lender) == [1]
    link.notch(link.first)
    assert melded(link.borrower) == 1


def test_a_meld_by_the_blocked_versions_spell_id_says_why() -> None:
    """Asking for the blocked version by its id says the lender blocks it."""
    link = Link("by-id")
    link.borrow_index()
    blocked = link.add_version(2, "block")
    link.notch(blocked)

    with pytest.raises(KeyError, match="block"):
        link.borrower.meld(spell_id=blocked)


@pytest.mark.parametrize("version_permission, link_permission, handed_over", [
    ("read", "create", False),
    ("read", "read", True),
    ("create", "read", True),
    ("create", "create", True),
    ("block", "read", False),
])
def test_a_later_version_needs_a_permission_big_enough_for_the_link(
    version_permission: str, link_permission: str, handed_over: bool,
) -> None:
    """A version whose own permission is below what the link asks isn't handed over."""
    link = Link(f"permission-{version_permission}-{link_permission}")
    link.borrow_index(link_permission)
    second = link.add_version(2, version_permission)

    link.notch(second)

    assert on_loan(link.borrower, link.lender) == ([1, 2] if handed_over else [1])


def test_a_whitelist_all_lender_hands_over_no_blocked_version() -> None:
    """`whitelist_all` lends every version but a blocked one (#569, D94)."""
    link = Link("whitelist", Policies.whitelist_all)
    link.borrow_index()
    blocked = link.add_version(2, "block")

    link.notch(blocked)

    with pytest.raises(KeyError, match="block"):
        link.borrower.meld("Thing")
    assert on_loan(link.borrower, link.lender) == [1]


def test_taking_an_index_whose_active_version_is_blocked_is_refused() -> None:
    """An index link still needs an allowed active version."""
    link = Link("active-blocked")
    blocked = link.add_version(2, "block")
    link.notch(blocked)

    with pytest.raises(RuntimeError, match="create permissions"):
        link.borrow_index()


def test_a_transfer_keeping_loans_goes_through_while_a_blocked_version_is_active() -> None:
    """The borrower follows the new owner with what it may have, and nothing is active for it."""
    link = Link("transfer")
    link.borrow_index()
    blocked = link.add_version(2, "block")
    link.notch(blocked)
    heir = link.world.root("heir")

    link.lender.transfer_spell_ownership(spell=blocked, target_conduit=heir, force_unshare=False)

    assert on_loan(link.borrower, heir) == [1]
    with pytest.raises(KeyError, match="block"):
        link.borrower.meld("Thing")
    heir.notch_spell(spell_index=link.index, spell_id=link.first)
    assert melded(link.borrower) == 1


def test_taking_the_index_back_leaves_nothing_behind() -> None:
    """A copy that a notch made of a version bound through the Book goes back too."""
    link = Link("take-back")
    link.borrow_index()
    second = link.add_version(2, "create", through_book=True)
    link.notch(second)

    link.borrower.remove_index_from_contract(index_id=link.index.id, conduit=link.lender)

    assert link.borrower.find_contracted_spell(second) is None
    assert link.borrower.find_contracted_spell(link.first) is None
    with pytest.raises(KeyError):
        link.borrower.meld("Thing")


def test_taking_back_an_index_with_a_kept_out_version_asks_for_nothing_it_never_had() -> None:
    """Giving the index back works while a blocked version is in it."""
    link = Link("take-back-blocked")
    link.borrow_index()
    link.add_version(2, "block")

    link.borrower.remove_index_from_contract(index_id=link.index.id, conduit=link.lender)

    assert on_loan(link.borrower, link.lender) == []


def test_index_borrowers_are_told_of_a_version_bound_through_the_book() -> None:
    """The Book's own `bind_inactive` reaches the borrower as the Conduit's does (#572)."""
    link = Link("book")
    link.borrow_index()

    link.add_version(2, "create", through_book=True)

    assert on_loan(link.borrower, link.lender) == [1, 2]


def test_a_copy_that_a_later_policy_let_through_goes_back_too() -> None:
    """A `read` version kept out at its bind, given at a notch once the lender is `whitelist_all`, is a loan."""
    link = Link("policy-later")
    link.borrow_index()
    blocked = link.add_version(2, "read")
    link.lender.set_new_policy(Policies.whitelist_all)
    link.notch(blocked)
    assert melded(link.borrower) == 2
    assert on_loan(link.borrower, link.lender) == [1, 2]

    link.borrower.remove_index_from_contract(index_id=link.index.id, conduit=link.lender)

    assert link.borrower.find_contracted_spell(blocked) is None
    with pytest.raises(KeyError):
        link.borrower.meld("Thing")
