"""
Component tests for what `block_all` and `whitelist_all` promise, and for what a borrow may ask (GitHub #422).

Contract:
    - A conduit with `block_all` takes part in no contract: no link from either side, and no cluster. It can be set
      only on a conduit with no link, no loan and in no cluster.
    - `whitelist_all` lends every spell for what the borrower asks, `create` or `read`, also one bound with `block`,
      and it can be set while there are links.
    - `block` is nothing that a borrow can ask for, under any policy.
    - What a cluster lends by itself goes on working for a blocked spell of a `whitelist_all` conduit.
"""
from typing import Iterator

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def _lender(world: World, permissions: str, existence: str = "unique") -> Conduit:
    """Conjure the root that owns `Thing`, bound with the given permissions."""
    return world.root("lender", {"spell": world.make("Thing"), "existence": existence, "permissions": permissions})


def _holds(borrower: Conduit, lender: Conduit) -> bool:
    """Tell whether the borrower holds the lender's `Thing`."""
    return borrower.get_spell_in_contracts(spell_id_of(lender, "Thing")) is not None


def test_a_block_all_conduit_cant_be_linked_to() -> None:
    """Whoever links to a `block_all` conduit is refused, and no link is left."""
    world = World("policy_block_in")
    one, other = world.root("one"), world.root("other")
    other.set_new_policy("block_all")

    with pytest.raises(RuntimeError, match="block_all"):
        one.link(other)

    assert names_of_links(one) == []
    assert names_of_links(other) == []


def test_a_block_all_conduit_cant_start_a_link() -> None:
    """A `block_all` conduit that links is refused, and no link is left."""
    world = World("policy_block_out")
    one, other = world.root("one"), world.root("other")
    other.set_new_policy("block_all")

    with pytest.raises(RuntimeError, match="block_all"):
        other.link(one)

    assert names_of_links(other) == []


def test_block_all_cant_be_set_while_the_conduit_is_in_a_cluster() -> None:
    """A cluster member has to leave first, also when its cluster lends nothing to or from it."""
    world = World("policy_block_member")
    one = world.root("one")
    cloud = one.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(one, "team")

    with pytest.raises(RuntimeError, match="cluster"):
        one.set_new_policy("block_all")

    assert one.policy is Policies.default
    cloud.remove_conduit_from_cluster(one, "team")
    one.set_new_policy("block_all")
    assert one.policy is Policies.block_all


def test_a_block_all_conduit_cant_join_a_cluster() -> None:
    """The join is refused, and the conduit is in no cluster."""
    world = World("policy_block_join")
    one = world.root("one")
    one.set_new_policy("block_all")
    cloud = one.get_conduit_cloud()
    cloud.create_cluster("team")

    with pytest.raises(RuntimeError, match="block_all"):
        cloud.add_conduit_to_cluster(one, "team")

    assert cloud.get_clusters_for_conduit(one.id) == []


@pytest.mark.parametrize("asked", ["create", "read"])
def test_whitelist_all_lends_a_blocked_spell_for_what_the_borrower_asks(asked: str) -> None:
    """A spell bound with `block` is lent for `create` or `read`, and whoever asked for `create` can meld it."""
    world = World(f"policy_white_block_{asked}")
    lender, borrower = _lender(world, "block"), world.root("borrower")
    lender.set_new_policy("whitelist_all")

    pull(borrower, lender, "Thing", permissions=asked)

    assert _holds(borrower, lender)
    if asked == "create":
        assert type(borrower.meld("Thing")).__name__ == "Thing"


def test_whitelist_all_lends_a_read_spell_for_create() -> None:
    """A spell bound with `read` is lent for `create` too."""
    world = World("policy_white_read")
    lender, borrower = _lender(world, "read"), world.root("borrower")
    lender.set_new_policy("whitelist_all")

    pull(borrower, lender, "Thing", permissions="create")

    assert type(borrower.meld("Thing")).__name__ == "Thing"


def test_whitelist_all_can_be_set_while_there_are_links() -> None:
    """It only opens more, so links don't stand in its way."""
    world = World("policy_white_linked")
    one, other = world.root("one"), world.root("other")
    one.link(other)

    one.set_new_policy("whitelist_all")

    assert one.policy is Policies.whitelist_all


@pytest.mark.parametrize("policy, bound", [("default", "create"), ("whitelist_all", "block")])
def test_a_borrow_that_asks_for_block_is_refused(policy: str, bound: str) -> None:
    """Nobody can ask for `block`, and nothing is lent."""
    world = World(f"policy_ask_block_{policy}")
    lender, borrower = _lender(world, bound), world.root("borrower")
    lender.set_new_policy(policy)

    with pytest.raises(RuntimeError, match="block"):
        pull(borrower, lender, "Thing", permissions="block")

    assert not _holds(borrower, lender)


def test_an_index_link_that_asks_for_block_is_refused() -> None:
    """The same holds for a link to a whole spell index."""
    world = World("policy_index_block")
    lender, borrower = _lender(world, "create"), world.root("borrower")
    borrower.link(lender)
    index = lender.get_spell_by_spell_id(spell_id_of(lender, "Thing")).spell_index

    with pytest.raises(RuntimeError, match="block"):
        borrower.add_index_to_contract(index=index, conduit=lender, permissions="block")

    assert not _holds(borrower, lender)


def test_a_cluster_of_a_whitelist_all_conduit_still_lends_its_blocked_spell() -> None:
    """The cluster asks `create` for it, which `whitelist_all` grants, so the member melds the shared object."""
    world = World("policy_cluster_block")
    lender = _lender(world, "block", existence="unique_per_conduit_cluster")
    member = world.root("member")
    lender.set_new_policy("whitelist_all")
    lender.link(member)
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(lender, "team")
    cloud.add_conduit_to_cluster(member, "team")
    cloud.get_cluster("team").elect_leader(lender.id)

    assert member.meld("Thing") is lender.meld("Thing")
