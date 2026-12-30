"""
Component tests for `disable_contract_mutation`: it refuses the program's own contract calls, never the cleanup
(GitHub #482).

Contract:
    - With the switch on, every public call that adds or removes a contract raises, and names the setting.
    - Links are still made and cut.
    - A cluster still lends and takes back, and a root that ends takes its loans with it.
"""
from typing import Callable, Iterator, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from tests._linked_roots_support import World, names_of_links, spell_id_of
from tests._threads_beside_changes_support import new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def _switched(frame: str, existence: str = "unique") -> Tuple[World, Conduit, Conduit]:
    """Make a world whose frame has the switch on, a root that owns `Thing`, and a root that borrows."""
    world = World(frame)
    book = new_book(frame, disposal=["close"])
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, disable_contract_mutation=True,
    )
    book.bind(spell=world.make("Thing"), existence=existence, permissions="create")
    owner = book.conjure(dynamic=True, name="owner")
    return world, owner, world.root("borrower")


def _index(owner: Conduit) -> object:
    """Return the spell index of the owner's `Thing`."""
    return owner.get_spell_by_spell_id(spell_id_of(owner, "Thing")).spell_index


CALLS = {
    "add_spell": lambda b, o: b.add_spell_to_contract(spell_id=spell_id_of(o, "Thing"), conduit=o),
    "add_with_dependencies": lambda b, o: b.add_spell_to_contract_with_dependencies(
        spell_id=spell_id_of(o, "Thing"), conduit=o
    ),
    "add_index": lambda b, o: b.add_index_to_contract(index=_index(o), conduit=o),
    "add_spells": lambda b, o: b.add_spells_to_contract([spell_id_of(o, "Thing")], conduit=o),
    "remove_spell": lambda b, o: b.remove_spell_from_contract(spell_id=spell_id_of(o, "Thing"), conduit=o),
    "remove_spells": lambda b, o: b.remove_spells_from_contract(spell_ids=[spell_id_of(o, "Thing")], conduit=o),
    "remove_index": lambda b, o: b.remove_index_from_contract(index_id=_index(o).id, conduit=o),
    "remove_root": lambda b, o: b.remove_root_from_contracts(root_spell_id=spell_id_of(o, "Thing"), conduit=o),
    "borrow_all_indexes": lambda b, o: b.borrow_all_indexes(conduit=o),
    "borrow_all_spell_ids": lambda b, o: b.borrow_all_spell_ids(conduit=o),
    "stop_borrowing_all": lambda b, o: b.stop_borrowing_all(conduit=o),
    "block_spells": lambda b, o: o.block_spells(spell_ids=[spell_id_of(o, "Thing")]),
    "unblock_spells": lambda b, o: o.unblock_spells(spell_ids=[spell_id_of(o, "Thing")]),
    "block_spell_index": lambda b, o: o.block_spell_index(spell_id=spell_id_of(o, "Thing")),
    "unblock_spell_index": lambda b, o: o.unblock_spell_index(spell_id=spell_id_of(o, "Thing")),
    "whitelist_spells": lambda b, o: o.whitelist_spells(spell_ids=[spell_id_of(o, "Thing")]),
    "unwhitelist_spells": lambda b, o: o.unwhitelist_spells(spell_ids=[spell_id_of(o, "Thing")]),
    "whitelist_spell_index": lambda b, o: o.whitelist_spell_index(spell_id=spell_id_of(o, "Thing")),
    "unwhitelist_spell_index": lambda b, o: o.unwhitelist_spell_index(spell_id=spell_id_of(o, "Thing")),
}


@pytest.mark.parametrize("name", sorted(CALLS))
def test_the_switch_refuses_a_contract_call(name: str) -> None:
    """Each public call that adds or removes a contract raises, also inside a link transaction."""
    _world, owner, borrower = _switched(f"switch_{name}")
    borrower.link(owner)
    call: Callable[[Conduit, Conduit], object] = CALLS[name]

    with borrower.transaction("link", conduits=[borrower, owner]):
        with pytest.raises(RuntimeError, match="disable_contract_mutation"):
            call(borrower, owner)

    assert borrower.get_spell_in_contracts(spell_id_of(owner, "Thing")) is None


@pytest.mark.parametrize("name", ["add_spell", "add_index", "borrow_all_indexes"])
def test_the_switch_refuses_a_contract_call_outside_a_transaction(name: str) -> None:
    """The calls that open a transaction of their own are refused before they open one."""
    _world, owner, borrower = _switched(f"switch_alone_{name}")
    borrower.link(owner)

    with pytest.raises(RuntimeError, match="disable_contract_mutation"):
        CALLS[name](borrower, owner)


def test_links_are_still_made_and_cut_with_the_switch_on() -> None:
    """The switch is about contracts, not about links."""
    _world, owner, borrower = _switched("switch_links")

    borrower.link(owner)
    assert names_of_links(borrower) == ["owner"]

    borrower.sever_link(owner)
    assert names_of_links(borrower) == []


def test_a_cluster_still_lends_and_takes_back_with_the_switch_on() -> None:
    """What a cluster lends is not a call of the program."""
    _world, owner, member = _switched("switch_cluster", existence="unique_per_conduit_cluster")
    owner.link(member)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(owner, "team")
    cloud.add_conduit_to_cluster(member, "team")
    cloud.get_cluster("team").elect_leader(owner.id)

    assert member.meld("Thing") is owner.meld("Thing")

    cloud.remove_conduit_from_cluster(member, "team")
    assert member.get_spell_in_contracts(spell_id_of(owner, "Thing")) is None


def test_a_root_that_ends_takes_its_loans_with_it_with_the_switch_on() -> None:
    """Cleanup removes contracts, whatever the switch says."""
    _world, owner, member = _switched("switch_cleanup", existence="unique_per_conduit_cluster")
    owner.link(member)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(owner, "team")
    cloud.add_conduit_to_cluster(member, "team")
    spell_id = spell_id_of(owner, "Thing")
    assert member.get_spell_in_contracts(spell_id) is not None

    owner.cleanup()

    assert member.get_spell_in_contracts(spell_id) is None
