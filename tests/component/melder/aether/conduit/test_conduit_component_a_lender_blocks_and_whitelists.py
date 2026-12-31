"""
Component: a lender blocks and whitelists single spells and whole spell indexes (#569, D94, rows 1 to 14).

A block takes the access away at once from every borrower that holds it and keeps the loan, so that taking the block
off gives it back; a loan given up meanwhile stays gone. A whitelist opens a spell or an index under `block_all`;
`whitelist_all` lends everything but what is blocked; and what is said about a spell beats what is said about its
index, which beats the conduit's policy.
"""
import threading
from collections.abc import Iterator
from types import ModuleType
from typing import Any, Callable, List, Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.bind.scan import scan_bind
from melder.aether.spellbook.spellbinder import SpellBinder
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether

# Every way a borrower comes to hold a spell.
HOLDS = ["hand", "index", "all_indexes", "all_ids", "cluster"]


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Pair:
    """
    A lender and a borrower.

    Contract:
        - The lender binds `Thing` and `Other` (version 1, `unique`) and `Shared` (version 1, for its cluster), all for
          `create`.
        - With `linked=False` the two aren't linked yet; a `block_all` lender links only once it whitelists something.
    """

    def __init__(self, frame: str, policy: Optional[Policies] = None, linked: bool = True) -> None:
        """
        Make the two roots.

        Args:
            frame: The world's frame name.
            policy: The lender's link policy, set before the link.
            linked: Whether the lender links the borrower.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root("lender", *[
            {"spell": self.world.make(name, version=1), "existence": existence, "permissions": "create"}
            for name, existence in [("Thing", "unique"), ("Other", "unique"),
                                    ("Shared", "unique_per_conduit_cluster")]
        ])
        if policy is not None:
            self.lender.set_new_policy(policy)
        self.borrower: Conduit = self.world.root("borrower")
        if linked:
            self.lender.link(self.borrower)

    def id(self, name: str) -> str:
        """The lender's active version of this name."""
        return spell_id_of(self.lender, name)

    def index(self, name: str) -> Any:
        """The lender's SpellIndex of this name."""
        return self.lender.get_spell_by_spell_id(self.id(name)).spell_index

    def version(self, name: str, number: int, permissions: str = "create", **options: Any) -> str:
        """Bind another version of a lender's spell, not active, and return its spell_id."""
        existence = "unique_per_conduit_cluster" if name == "Shared" else "unique"
        return self.lender.bind_inactive(
            spell=self.world.make(name, version=number), spell_index=self.index(name), existence=existence,
            permissions=permissions, **options,
        )

    def cluster(self) -> Any:
        """Put both into a cluster that the lender leads, and return the cloud."""
        cloud = self.lender.get_conduit_cloud()
        cloud.create_cluster("team")
        for conduit in (self.lender, self.borrower):
            cloud.add_conduit_to_cluster(conduit, "team")
        cloud.get_cluster("team").elect_leader(self.lender.id)
        return cloud


def hold(pair: Pair, how: str) -> str:
    """Give the borrower a loan in one of the ways it can hold one, and return the name that it holds."""
    if how == "hand":
        pair.borrower.add_spell_to_contract(spell_id=pair.id("Thing"), conduit=pair.lender)
    elif how == "index":
        pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender)
    elif how == "all_indexes":
        pair.borrower.borrow_all_indexes(conduit=pair.lender)
    elif how == "all_ids":
        pair.borrower.borrow_all_spell_ids(conduit=pair.lender)
    else:
        pair.cluster()
        return "Shared"
    return "Thing"


def borrowed(borrower: Conduit, lender: Conduit) -> List[str]:
    """Every loan from the lender as `name@version`, parked ones too."""
    listing = borrower.get_all_spells_in_contracts(validate=False) or {}
    return sorted(f"{spell.spell_name}@{spell.spell.version}" for _, spell in listing.get(lender.id, []))


def miss(borrower: Conduit, name: str) -> str:
    """What a meld by name says when it misses, or "" when it builds."""
    try:
        borrower.meld(name)
    except KeyError as error:
        return str(error)
    return ""


def give_up(pair: Pair, how: str) -> None:
    """The borrower drops the loan itself, in the way that goes with how it holds it."""
    if how in ("hand", "index"):
        with pair.borrower.transaction("link", conduits=[pair.borrower, pair.lender]):
            if how == "hand":
                pair.borrower.remove_spell_from_contract(spell_id=pair.id("Thing"), conduit=pair.lender)
            else:
                pair.borrower.remove_index_from_contract(index_id=pair.index("Thing").id, conduit=pair.lender)
    elif how in ("all_indexes", "all_ids"):
        assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True
    else:
        pair.lender.get_conduit_cloud().remove_conduit_from_cluster(pair.borrower, "team")


@pytest.mark.parametrize("how", HOLDS)
def test_a_block_takes_a_loan_away_at_once_and_an_unblock_gives_it_back(how: str) -> None:
    """Rows 3, 4 and 7: the borrower is refused by name and by id, and the lender isn't."""
    pair = Pair(f"block-{how}")
    name = hold(pair, how)
    spell_id = pair.id(name)
    assert miss(pair.borrower, name) == ""

    assert pair.lender.block_spells(spell_ids=[spell_id]) is True

    assert "blocks" in miss(pair.borrower, name)
    with pytest.raises(KeyError, match="blocks"):
        pair.borrower.meld(spell_id=spell_id)
    assert pair.borrower.find_contracted_spell(spell_id) is None
    # The loan stays on record, so the listing and the validation go on beside a held-back copy.
    listed = (pair.borrower.get_all_spells_in_contracts() or {}).get(pair.lender.id, [])
    assert spell_id not in [listed_id for listed_id, _ in listed]
    assert all(pair.borrower.validate_contracts_and_define().values())
    assert pair.lender.meld(name).version == 1
    assert pair.lender.unblock_spells(spell_ids=[spell_id]) is True
    assert pair.borrower.meld(name).version == 1


@pytest.mark.parametrize("how", HOLDS)
def test_a_blocked_index_takes_every_member_away_and_gives_them_back(how: str) -> None:
    """Rows 1, 3 and 4, for an index with a parked version."""
    pair = Pair(f"index-{how}")
    name = "Shared" if how == "cluster" else "Thing"
    second = pair.version(name, 2)
    hold(pair, how)
    held = borrowed(pair.borrower, pair.lender)

    assert pair.lender.block_spell_index(spell_id=second) is True

    assert "blocks" in miss(pair.borrower, name)
    assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith(name)] == []
    assert pair.lender.unblock_spell_index(spell_id=pair.id(name)) is True
    assert borrowed(pair.borrower, pair.lender) == held
    assert pair.borrower.meld(name).version == 1


def test_a_blocked_index_cant_be_borrowed_and_what_is_bound_into_it_later_isnt_lent() -> None:
    """Row 1: no borrow by id or by index, borrow all leaves it out, and so does a later bind."""
    pair = Pair("refused")
    second = pair.version("Thing", 2)
    pair.lender.block_spell_index(spell_id=pair.id("Thing"))

    for borrow in (
        lambda: pair.borrower.add_spell_to_contract(spell_id=pair.id("Thing"), conduit=pair.lender),
        lambda: pair.borrower.add_spell_to_contract(spell_id=second, conduit=pair.lender),
        lambda: pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender),
    ):
        with pytest.raises(RuntimeError, match="blocks"):
            borrow()
    pair.borrower.borrow_all_indexes(conduit=pair.lender)
    third = pair.version("Thing", 3)

    assert borrowed(pair.borrower, pair.lender) == ["Other@1", "Shared@1"]
    assert "blocks" in miss(pair.borrower, "Thing")
    pair.lender.unblock_spell_index(spell_id=third)
    assert borrowed(pair.borrower, pair.lender) == ["Other@1", "Shared@1", "Thing@1", "Thing@2", "Thing@3"]
    assert pair.borrower.meld("Thing").version == 1


def test_blocking_some_members_leaves_the_rest_to_the_borrower() -> None:
    """Row 7: the borrower keeps what isn't blocked, and has nothing while a blocked one is active."""
    pair = Pair("some")
    first = pair.id("Thing")
    second, third = pair.version("Thing", 2), pair.version("Thing", 3)
    pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender)

    pair.lender.block_spells(spell_ids=[second, third])

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1"]
    pair.lender.notch_spell(spell_index=pair.index("Thing"), spell_id=second)
    assert "blocks" in miss(pair.borrower, "Thing")
    pair.lender.notch_spell(spell_index=pair.index("Thing"), spell_id=first)
    assert pair.borrower.meld("Thing").version == 1
    pair.lender.unblock_spells(spell_ids=[second, third])
    assert borrowed(pair.borrower, pair.lender) == ["Thing@1", "Thing@2", "Thing@3"]


@pytest.mark.parametrize("how", HOLDS)
def test_a_loan_given_up_while_blocked_stays_gone(how: str) -> None:
    """Row 14: what the borrower dropped in the meantime doesn't come back with the unblock."""
    pair = Pair(f"given-up-{how}")
    name = hold(pair, how)
    spell_id = pair.id(name)
    pair.lender.block_spells(spell_ids=[spell_id])

    give_up(pair, how)
    assert "blocks" not in miss(pair.borrower, name)
    pair.lender.unblock_spells(spell_ids=[spell_id])

    assert f"{name}@1" not in borrowed(pair.borrower, pair.lender)
    assert pair.borrower.find_contracted_spell(spell_id) is None


@pytest.mark.parametrize("how", HOLDS)
def test_a_link_ended_while_blocked_takes_the_held_back_loan_with_it(how: str) -> None:
    """Row 14, ending the link: nothing comes back, not even once the two link again."""
    pair = Pair(f"ended-{how}")
    name = hold(pair, how)
    spell_id = pair.id(name)
    pair.lender.block_spells(spell_ids=[spell_id])

    pair.lender.sever_link(pair.borrower)
    pair.lender.unblock_spells(spell_ids=[spell_id])

    assert pair.borrower.find_contracted_spell(spell_id) is None
    pair.lender.link(pair.borrower)
    assert f"{name}@1" not in borrowed(pair.borrower, pair.lender)


@pytest.mark.parametrize("how", ["bind", "ensure_bound", "book", "bind_inactive", "scan", "binder"])
def test_block_index_at_registration_blocks_the_index(how: str) -> None:
    """Row 2: each way of registering can say it, and `bind_inactive` blocks the older versions too."""
    pair = Pair(f"registered-{how}")
    pair.borrower.borrow_all_indexes(conduit=pair.lender)
    name = "Later"
    spell = pair.world.make("Later", version=1)
    if how == "bind":
        spell_id = pair.lender.bind(spell=spell, existence="unique", permissions="create", block_index=True)
    elif how == "ensure_bound":
        spell_id, created = pair.lender.ensure_bound(spell=spell, existence="unique", block_index=True)
        assert created
    elif how == "book":
        spell_id = pair.lender._spellbook.bind(spell=spell, existence="unique", block_index=True)
    elif how == "bind_inactive":
        name = "Thing"
        spell_id = pair.version("Thing", 2, block_index=True)
    elif how == "scan":
        module = ModuleType("blocks_scan_module")

        class Scanned:
            """Bound by the scan."""

            version = 1

        scan_bind(existence="unique", permissions="create", block_index=True)(Scanned)
        Scanned.__module__ = module.__name__
        module.Scanned = Scanned
        name = "Scanned"
        spell_id = pair.lender.scan(module)[0]
    else:
        binder = SpellBinder(pair.lender._spellbook)
        spell_id = binder.bind(spell).with_blocked_index().finalize()

    assert "blocks" in miss(pair.borrower, name)
    assert pair.borrower.find_contracted_spell(spell_id) is None
    assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith(name)] == []
    with pytest.raises(RuntimeError, match="unblock_spell_index"):
        pair.lender.whitelist_spell_index(spell_id=spell_id)


def test_ensure_bound_leaves_an_already_bound_spell_as_it_is() -> None:
    """Row 2: as with its permission, `block_index` changes nothing on a spell that is already bound."""
    pair = Pair("again")
    spell = pair.lender.get_spell_by_spell_id(pair.id("Thing")).spell
    pair.borrower.add_spell_to_contract(spell_id=pair.id("Thing"), conduit=pair.lender)

    spell_id, created = pair.lender.ensure_bound(spell=spell, existence="unique", block_index=True)

    assert (spell_id, created) == (pair.id("Thing"), False)
    assert pair.borrower.meld("Thing").version == 1


def test_only_the_owner_blocks_or_whitelists() -> None:
    """Row 6: a borrower can't block or whitelist what it borrowed."""
    pair = Pair("owner")
    thing = pair.id("Thing")
    pair.borrower.add_spell_to_contract(spell_id=thing, conduit=pair.lender)

    for call in (
        lambda: pair.borrower.block_spells(spell_ids=[thing]),
        lambda: pair.borrower.block_spell_index(spell_id=thing),
        lambda: pair.borrower.whitelist_spells(spell_ids=[thing]),
        lambda: pair.borrower.whitelist_spell_index(spell_id=thing),
        lambda: pair.borrower.unblock_spells(spell_ids=[thing]),
    ):
        with pytest.raises(RuntimeError):
            call()

    assert pair.borrower.meld("Thing").version == 1


def test_block_all_lends_only_what_is_whitelisted() -> None:
    """Rows 8 and 11: the whitelisted spell opens the link and is lent; the conduit borrows nothing."""
    pair = Pair("closed", Policies.block_all, linked=False)
    thing = pair.id("Thing")
    with pytest.raises(RuntimeError, match="block_all"):
        pair.lender.link(pair.borrower)
    pair.borrower.bind(spell=pair.world.make("Mine", version=1), existence="unique", permissions="create")

    pair.lender.whitelist_spells(spell_ids=[thing])
    pair.lender.link(pair.borrower)
    pair.borrower.add_spell_to_contract(spell_id=thing, conduit=pair.lender)

    assert pair.borrower.meld("Thing").version == 1
    with pytest.raises(RuntimeError, match="block_all"):
        pair.borrower.add_spell_to_contract(spell_id=pair.id("Other"), conduit=pair.lender)
    with pytest.raises(RuntimeError, match="block_all"):
        pair.lender.add_spell_to_contract(spell_id=spell_id_of(pair.borrower, "Mine"), conduit=pair.borrower)
    with pytest.raises(RuntimeError, match="block_all"):
        pair.lender.borrow_all_indexes(conduit=pair.borrower)
    pair.lender.unwhitelist_spells(spell_ids=[thing])
    assert "blocks" in miss(pair.borrower, "Thing")
    pair.lender.whitelist_spells(spell_ids=[thing])
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", ["all_indexes", "all_ids"])
def test_borrow_all_from_a_block_all_lender_gives_only_what_is_whitelisted(way: str) -> None:
    """Row 8: and what is whitelisted later comes too."""
    pair = Pair(f"closed-{way}", Policies.block_all, linked=False)
    pair.lender.whitelist_spells(spell_ids=[pair.id("Thing")])
    pair.lender.link(pair.borrower)

    hold(pair, way)

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1"]
    pair.lender.whitelist_spell_index(spell_id=pair.id("Other"))
    assert borrowed(pair.borrower, pair.lender) == ["Other@1", "Thing@1"]


def test_a_block_all_conduit_still_joins_no_cluster() -> None:
    """A whitelist opens lending, not clusters."""
    pair = Pair("no-cluster", Policies.block_all, linked=False)
    pair.lender.whitelist_spells(spell_ids=[pair.id("Shared")])
    cloud = pair.lender.get_conduit_cloud()
    cloud.create_cluster("team")

    with pytest.raises(RuntimeError, match="block_all"):
        cloud.add_conduit_to_cluster(pair.lender, "team")


def test_a_spell_or_index_is_blocked_or_whitelisted_never_both() -> None:
    """Row 9: the second call raises and says which to take off first."""
    pair = Pair("never-both")
    thing, other = pair.id("Thing"), pair.id("Other")

    pair.lender.block_spells(spell_ids=[thing])
    with pytest.raises(RuntimeError, match="unblock_spells"):
        pair.lender.whitelist_spells(spell_ids=[thing])
    assert pair.lender.unblock_spells(spell_ids=[thing]) is True
    pair.lender.whitelist_spells(spell_ids=[thing])
    with pytest.raises(RuntimeError, match="unwhitelist_spells"):
        pair.lender.block_spells(spell_ids=[thing])
    pair.lender.block_spell_index(spell_id=other)
    with pytest.raises(RuntimeError, match="unblock_spell_index"):
        pair.lender.whitelist_spell_index(spell_id=other)
    assert pair.lender.unblock_spell_index(spell_id=other) is True
    pair.lender.whitelist_spell_index(spell_id=other)
    with pytest.raises(RuntimeError, match="unwhitelist_spell_index"):
        pair.lender.block_spell_index(spell_id=other)


def test_a_spell_bound_with_block_stays_blocked_where_it_was_bound() -> None:
    """Choice 2: no call opens it, neither unblock nor whitelist."""
    pair = Pair("bound-block")
    hidden = pair.version("Thing", 2, permissions="block")

    with pytest.raises(RuntimeError, match="bound"):
        pair.lender.unblock_spells(spell_ids=[hidden])
    with pytest.raises(RuntimeError, match="block"):
        pair.lender.whitelist_spells(spell_ids=[hidden])


def test_a_call_that_names_one_wrong_spell_changes_nothing() -> None:
    """A list is checked whole before anything changes."""
    pair = Pair("atomic")
    thing = pair.id("Thing")
    pair.borrower.add_spell_to_contract(spell_id=thing, conduit=pair.lender)

    with pytest.raises(RuntimeError):
        pair.lender.block_spells(spell_ids=[thing, "0" * 64])

    assert pair.borrower.meld("Thing").version == 1


def test_the_calls_answer_whether_anything_changed() -> None:
    """Blocking says True also when it was blocked already; unblocking says whether a block was there."""
    pair = Pair("answers")
    thing = pair.id("Thing")

    assert pair.lender.unblock_spells(spell_ids=[thing]) is False
    assert pair.lender.block_spells(spell_ids=[thing]) is True
    assert pair.lender.block_spells(spell_ids=[thing]) is True
    assert pair.lender.unblock_spells(spell_ids=[thing]) is True
    assert pair.lender.unwhitelist_spell_index(spell_id=thing) is False


def test_a_lesser_conduit_cant_block() -> None:
    """Blocking changes contracts, which belong to normal conduits."""
    pair = Pair("lesser-block")
    lesser = pair.lender.create_lesser_conduit(name="child")

    with pytest.raises(RuntimeError, match="normal"):
        lesser.block_spells(spell_ids=[pair.id("Thing")])


def test_a_whole_index_can_be_whitelisted() -> None:
    """Row 10: every member opens, by any of its ids."""
    pair = Pair("whole", Policies.block_all, linked=False)
    second = pair.version("Thing", 2)

    pair.lender.whitelist_spell_index(spell_id=second)
    pair.lender.link(pair.borrower)
    pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender)

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1", "Thing@2"]


@pytest.mark.parametrize("how", ["hand", "index", "all_indexes", "all_ids"])
def test_whitelist_all_doesnt_lend_what_is_blocked(how: str) -> None:
    """Row 12: a change from before 0.2.8387, also for borrow all."""
    pair = Pair(f"open-{how}", Policies.whitelist_all)
    hidden = pair.version("Thing", 2, permissions="block")
    hold(pair, how)

    if how == "hand":
        with pytest.raises(RuntimeError, match="blocks"):
            pair.borrower.add_spell_to_contract(spell_id=hidden, conduit=pair.lender)
    pair.lender.notch_spell(spell_index=pair.index("Thing"), spell_id=hidden)

    assert pair.borrower.find_contracted_spell(hidden) is None
    assert miss(pair.borrower, "Thing") != ""


def test_a_whitelisted_spell_of_a_blocked_index_is_lent() -> None:
    """Row 13: the narrower setting wins."""
    pair = Pair("narrower")
    first = pair.id("Thing")
    second = pair.version("Thing", 2)
    pair.lender.block_spell_index(spell_id=first)
    pair.lender.whitelist_spells(spell_ids=[first])

    pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender)

    assert pair.borrower.meld("Thing").version == 1
    assert pair.borrower.find_contracted_spell(second) is None
    pair.lender.notch_spell(spell_index=pair.index("Thing"), spell_id=second)
    assert "blocks" in miss(pair.borrower, "Thing")
    pair.lender.notch_spell(spell_index=pair.index("Thing"), spell_id=first)
    assert pair.borrower.meld("Thing").version == 1


def test_a_version_split_from_a_blocked_index_stays_blocked_and_moved_into_an_open_one_is_lent() -> None:
    """The plan's choice 1, and that a moved version takes the rule of where it goes."""
    pair = Pair("split")
    second = pair.version("Thing", 2)
    pair.borrower.borrow_all_spell_ids(conduit=pair.lender)
    pair.lender.block_spell_index(spell_id=second)

    pair.lender.remove_from_spell_index(spell_id=second, source_index=pair.index("Thing"))

    assert pair.borrower.find_contracted_spell(second) is None
    with pytest.raises(RuntimeError, match="unblock_spell_index"):
        pair.lender.whitelist_spell_index(spell_id=second)
    pair.lender.unblock_spell_index(spell_id=pair.id("Thing"))
    assert pair.borrower.find_contracted_spell(second) is None
    pair.lender.add_to_spell_index(spell_id=second, target_index=pair.index("Thing"))
    assert pair.borrower.find_contracted_spell(second) is not None


@pytest.mark.parametrize("how", ["hand", "index", "all_indexes", "cluster"])
def test_a_transfer_keeps_the_block_and_moves_what_is_held_back(how: str) -> None:
    """Row 5: the new owner has the block, and taking it off gives the loans back there."""
    pair = Pair(f"moved-{how}")
    name = hold(pair, how)
    spell_id = pair.id(name)
    pair.lender.block_spell_index(spell_id=spell_id)
    heir = pair.world.root("heir")
    if how == "cluster":
        pair.lender.get_conduit_cloud().add_conduit_to_cluster(heir, "team")

    pair.lender.transfer_spell_ownership(spell=spell_id, target_conduit=heir, force_unshare=False)

    assert pair.borrower.find_contracted_spell(spell_id) is None
    # The copy moved as held back: the miss names this spell as blocked, not as a version that never came.
    assert "lender blocks it now" in miss(pair.borrower, name)
    with pytest.raises(RuntimeError, match="unblock_spell_index"):
        heir.whitelist_spell_index(spell_id=spell_id)
    heir.unblock_spell_index(spell_id=spell_id)
    assert f"{name}@1" in borrowed(pair.borrower, heir)


@pytest.mark.parametrize("how", HOLDS)
def test_the_lenders_cleanup_takes_a_held_back_loan_without_an_error(how: str) -> None:
    """A spell that the lender disposes leaves every borrower, held back or not."""
    pair = Pair(f"disposed-{how}")
    name = hold(pair, how)
    spell_id = pair.id(name)
    pair.lender.block_spells(spell_ids=[spell_id])

    pair.lender.cleanup_spell(spell_id=spell_id)

    assert pair.borrower.find_contracted_spell(spell_id) is None
    assert f"{name}@1" not in borrowed(pair.borrower, pair.lender)


def test_a_consumer_of_a_blocked_spell_is_told_so_and_builds_again() -> None:
    """Row 3 for a `SpellContract`: the missing input says that the lender blocks it."""
    pair = Pair("consumer")
    consumer = pair.world.make("Consumer", takes="Thing")
    pair.borrower.bind(spell=consumer, existence="many", permissions="create")
    pair.borrower.add_spell_to_contract(spell_id=pair.id("Thing"), conduit=pair.lender)
    assert pair.borrower.meld("Consumer").got.version == 1

    pair.lender.block_spells(spell_ids=[pair.id("Thing")])

    with pytest.raises(UnresolvedInputError, match="blocks"):
        pair.borrower.meld("Consumer")
    pair.lender.unblock_spells(spell_ids=[pair.id("Thing")])
    assert pair.borrower.meld("Consumer").got.version == 1


def test_blocks_beside_borrows_binds_and_melds_leave_no_blocked_loan() -> None:
    """Blocking and unblocking while loans come and go: blocked means nobody holds it, at once and at the end."""
    pair = Pair("churn")
    other = pair.world.root("other")
    pair.lender.link(other)
    pair.borrower.borrow_all_indexes(conduit=pair.lender)
    index, first = pair.index("Thing"), pair.id("Thing")
    stop = threading.Event()
    failures: List[BaseException] = []

    def bind_versions() -> None:
        number = 1
        while not stop.is_set() and number < 30:
            number += 1
            pair.version("Thing", number)

    def borrow_and_give_back() -> None:
        while not stop.is_set():
            try:
                other.add_index_to_contract(index=index, conduit=pair.lender)
            except RuntimeError:
                continue
            with other.transaction("link", conduits=[other, pair.lender]):
                other.remove_index_from_contract(index_id=index.id, conduit=pair.lender)

    def meld_over_and_over() -> None:
        while not stop.is_set():
            try:
                pair.borrower.meld("Thing")
            except KeyError:
                pass

    def guarded(work: Callable[[], None]) -> Callable[[], None]:
        def run() -> None:
            try:
                work()
            except BaseException as error:
                failures.append(error)
                stop.set()

        return run

    threads = [threading.Thread(target=guarded(work))
               for work in (bind_versions, borrow_and_give_back, meld_over_and_over)]
    for thread in threads:
        thread.start()
    try:
        for _ in range(25):
            pair.lender.block_spell_index(spell_id=first)
            assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith("Thing")] == []
            pair.lender.unblock_spell_index(spell_id=first)
    finally:
        stop.set()
        for thread in threads:
            thread.join(timeout=60)

    assert not failures, failures
    pair.lender.block_spell_index(spell_id=first)
    assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith("Thing")] == []
    assert [loan for loan in borrowed(other, pair.lender) if loan.startswith("Thing")] == []
    pair.lender.unblock_spell_index(spell_id=first)
    versions = len(index.spells_in_index())
    assert len([loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith("Thing")]) == versions


def test_leaving_block_all_lends_what_the_links_are_owed() -> None:
    """A link made for a whitelisted spell carries the rest once the lender stops being `block_all`."""
    pair = Pair("reopened", Policies.block_all, linked=False)
    second = pair.version("Thing", 2)
    pair.lender.whitelist_spells(spell_ids=[pair.id("Thing")])
    pair.lender.link(pair.borrower)
    pair.borrower.borrow_all_indexes(conduit=pair.lender)
    pair.lender.unwhitelist_spells(spell_ids=[pair.id("Thing")])

    pair.lender.set_new_policy(Policies.default)

    assert borrowed(pair.borrower, pair.lender) == ["Other@1", "Shared@1", "Thing@1", "Thing@2"]
    assert pair.borrower.meld("Thing").version == 1
    assert pair.borrower.find_contracted_spell(second) is not None


def test_a_member_that_joins_a_cluster_during_a_block_gets_the_spell_when_it_comes_off() -> None:
    """The cluster owes its members what it shares, also one that came while the spell was blocked."""
    pair = Pair("late-member")
    cloud = pair.cluster()
    pair.lender.block_spells(spell_ids=[pair.id("Shared")])
    third = pair.world.root("third")
    pair.lender.link(third)
    cloud.add_conduit_to_cluster(third, "team")
    assert "Shared@1" not in borrowed(third, pair.lender)

    pair.lender.unblock_spells(spell_ids=[pair.id("Shared")])

    assert "Shared@1" in borrowed(third, pair.lender)
    assert pair.borrower.meld("Shared") is pair.lender.meld("Shared")


def test_a_version_added_while_the_index_is_blocked_reaches_its_borrower_when_it_comes_off() -> None:
    """An index borrowed before the block is owed every version, also one added meanwhile."""
    pair = Pair("added-meanwhile")
    pair.borrower.add_index_to_contract(index=pair.index("Thing"), conduit=pair.lender)
    pair.lender.block_spell_index(spell_id=pair.id("Thing"))
    second = pair.version("Thing", 2)
    assert borrowed(pair.borrower, pair.lender) == []

    pair.lender.unblock_spell_index(spell_id=second)

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1", "Thing@2"]


def test_a_borrower_that_cant_take_its_copy_back_is_named_and_the_unblock_stands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other borrowers get theirs, the error names the one that didn't, and a later unblock gives it."""
    pair = Pair("cant-take")
    other = pair.world.root("other")
    pair.lender.link(other)
    for conduit in (pair.borrower, other):
        conduit.add_spell_to_contract(spell_id=pair.id("Thing"), conduit=pair.lender)
    pair.lender.block_spells(spell_ids=[pair.id("Thing")])

    def refusing(spell: Any, conduit_id: str) -> None:
        raise RuntimeError("the borrower's Book can't take it")

    monkeypatch.setattr(pair.borrower._spellbook, "_add_contracted_spell", refusing)
    with pytest.raises(RuntimeError, match="copy back") as report:
        pair.lender.unblock_spells(spell_ids=[pair.id("Thing")])

    assert pair.borrower.id in str(report.value) and other.id not in str(report.value)
    assert other.meld("Thing").version == 1
    assert pair.borrower.find_contracted_spell(pair.id("Thing")) is None
    monkeypatch.undo()
    pair.lender.block_spells(spell_ids=[pair.id("Thing")])
    pair.lender.unblock_spells(spell_ids=[pair.id("Thing")])
    assert pair.borrower.meld("Thing").version == 1
