"""
Component: a borrowed spell is answered by the version its spell_id names, active or not (#558; the owner's rule of
2026-12-30).

Before this rule the borrowed side answered through the version family (the SpellIndex): `get_spell_in_contracts` and
`find_contracted_spell` gave the version the borrower had active for any id of the index, the lists left a parked loan
out or paired its id with another version's Spell, and one parked loan made `get_all_spells_in_contracts` raise. Meld
refuses a parked loan, before and after.
"""
from typing import Any, Iterator, List, Optional, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Versions:
    """
    A lender with version 1 of `Thing` active and version 2 staged, and a borrower linked to it.

    Contract:
        - `old` is version 1's spell_id, `new` version 2's, `index` their SpellIndex.
        - Nothing is borrowed until `borrow` or `follow` is called.
    """

    def __init__(self, frame: str) -> None:
        """
        Make the two roots and the two versions.

        Args:
            frame: The world's frame name.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender", {"spell": self.world.make("Thing", version=1), "existence": "unique", "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.lender.link(self.borrower)
        self.old: str = spell_id_of(self.lender, "Thing")
        self.index: Any = self.lender.get_spell_by_spell_id(self.old).spell_index
        self.new: str = self.lender.bind_inactive(
            spell=self.world.make("Thing", version=2), spell_index=self.index, existence="unique",
            permissions="create",
        )

    def borrow(self, *spell_ids: str) -> None:
        """
        Borrow these versions, each by its own id.

        Args:
            *spell_ids: The versions.
        """
        for spell_id in spell_ids:
            self.borrower.add_spell_to_contract(spell_id=spell_id, conduit=self.lender)

    def follow(self) -> None:
        """Borrow the whole index, so that the borrower follows the lender's notches."""
        self.borrower.add_index_to_contract(index=self.index, conduit=self.lender)

    def move_on(self) -> None:
        """Notch the lender to version 2, which parks a borrowed version 1."""
        self.lender.notch_spell(spell_index=self.index, spell_id=self.new)


def lookups(borrower: Conduit, spell_id: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Ask both lookups for one id.

    Args:
        borrower: Who asks.
        spell_id: The id asked for.

    Returns:
        Tuple[Optional[str], Optional[str]]: The spell_id that `get_spell_in_contracts` and `find_contracted_spell`
        answer with, None for nothing.
    """
    hit = borrower.get_spell_in_contracts(spell_id)
    found = borrower.find_contracted_spell(spell_id)
    return (None if hit is None else hit[1].spell_id, None if found is None else found.spell_id)


def inbound(borrower: Conduit, lender: Conduit) -> List[Tuple[str, str]]:
    """
    Read the borrowed side of the listing by conduit.

    Args:
        borrower: Who asks.
        lender: About whom.

    Returns:
        List[Tuple[str, str]]: (listed id, the listed Spell's id), sorted.
    """
    listing = borrower.get_spells_in_contract_by_conduit(lender.id)
    return sorted((spell_id, spell.spell_id) for spell_id, spell in listing["inbound"])


def borrowed(borrower: Conduit, lender: Conduit) -> List[Tuple[str, str]]:
    """
    Read what the full list has from one lender.

    Args:
        borrower: Who asks.
        lender: From whom.

    Returns:
        List[Tuple[str, str]]: (listed id, the listed Spell's id), sorted.
    """
    listing = borrower.get_all_spells_in_contracts() or {}
    return sorted((spell_id, spell.spell_id) for spell_id, spell in listing.get(lender.id, []))


@pytest.mark.parametrize("how", ["each version borrowed", "following the index"])
def test_the_old_id_answers_the_old_version_while_the_new_one_is_held_too(how: str) -> None:
    """Both lookups used to answer the new version for the old id."""
    versions = Versions(f"exact-both-{how.split()[0]}")
    if how == "each version borrowed":
        versions.borrow(versions.old, versions.new)
    else:
        versions.follow()
    versions.move_on()

    assert lookups(versions.borrower, versions.old) == (versions.old, versions.old)
    assert lookups(versions.borrower, versions.new) == (versions.new, versions.new)


def test_an_id_that_was_never_borrowed_answers_nothing() -> None:
    """Both lookups used to answer the version the borrower had, for another version's id."""
    versions = Versions("exact-never")
    versions.borrow(versions.old)

    assert lookups(versions.borrower, versions.new) == (None, None)
    assert lookups(versions.borrower, versions.old) == (versions.old, versions.old)


def test_a_parked_loan_is_found_by_its_id() -> None:
    """Both lookups used to answer nothing for a parked loan."""
    versions = Versions("exact-parked")
    versions.borrow(versions.old)
    versions.move_on()

    assert lookups(versions.borrower, versions.old) == (versions.old, versions.old)
    assert lookups(versions.borrower, versions.new) == (None, None)


def test_the_lists_give_each_borrowed_version_once_with_its_own_spell() -> None:
    """The by-conduit lists paired the old id with the new Spell, and the full list gave the new one twice."""
    versions = Versions("exact-lists")
    versions.borrow(versions.old, versions.new)
    versions.move_on()
    each = sorted([(versions.old, versions.old), (versions.new, versions.new)])

    assert inbound(versions.borrower, versions.lender) == each
    assert borrowed(versions.borrower, versions.lender) == each
    by_name = versions.borrower.get_spells_in_contract_by_conduit_name("lender")
    assert sorted((spell_id, spell.spell_id) for spell_id, spell in by_name["inbound"]) == each


def test_a_parked_loan_is_listed_and_no_longer_makes_the_full_list_raise() -> None:
    """One parked loan was left out of the listing by conduit, and made the full list raise."""
    versions = Versions("exact-list-parked")
    versions.borrow(versions.old)
    versions.move_on()

    assert inbound(versions.borrower, versions.lender) == [(versions.old, versions.old)]
    assert borrowed(versions.borrower, versions.lender) == [(versions.old, versions.old)]


def test_a_link_with_a_parked_loan_validates_on_both_sides() -> None:
    """A link with a parked loan was reported as invalid, on the borrower's side and the lender's."""
    versions = Versions("exact-valid")
    versions.borrow(versions.old)
    versions.move_on()

    for conduit in (versions.borrower, versions.lender):
        assert conduit.validate_received_contracts() is True
        assert all(conduit.validate_contracts_and_define().values())


def test_meld_still_refuses_a_parked_loan() -> None:
    """A parked loan can be looked up and listed, and not melded."""
    versions = Versions("exact-meld")
    versions.borrow(versions.old, versions.new)
    versions.move_on()

    with pytest.raises(KeyError, match="No spell found"):
        versions.borrower.meld(spell_id=versions.old)
    assert versions.borrower.meld(spell_id=versions.new).version == 2


def test_a_cluster_member_finds_the_version_it_was_lent_after_the_owner_moved_on() -> None:
    """
    A member whose cluster loan was parked by the owner's notch couldn't find it. The cluster carries the notch too
    (#599), and the version it lent before stays listed.
    """
    world = World("exact-cluster")
    owner = world.root(
        "owner",
        {"spell": world.make("Thing", version=1), "existence": "unique_per_conduit_cluster", "permissions": "create"},
    )
    member = world.root("member")
    owner.link(member)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(owner, "team")
    cloud.add_conduit_to_cluster(member, "team")
    old = spell_id_of(owner, "Thing")
    index = owner.get_spell_by_spell_id(old).spell_index
    new = owner.bind_inactive(
        spell=world.make("Thing", version=2), spell_index=index, existence="unique_per_conduit_cluster",
        permissions="create",
    )

    owner.notch_spell(spell_index=index, spell_id=new)

    assert lookups(member, old) == (old, old)
    assert lookups(member, new) == (new, new)
    assert inbound(member, owner) == sorted([(old, old), (new, new)])
