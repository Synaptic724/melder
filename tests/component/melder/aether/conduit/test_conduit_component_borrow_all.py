"""
Component: a borrower borrows all from a conduit it is linked to (#565, rows 1 to 10 of the signed design).

`borrow_all_indexes` or `borrow_all_spell_ids` lends what the lender owns then, every version, active or not, and what
it gets later: a late bind, `bind_inactive`, a transfer in. Each loan comes with the permission asked for, or the
spell's own when that is lower; a blocked version never comes. `stop_borrowing_all`, or the link's end, takes back what
borrow all brought, and what was borrowed by hand stays.
"""
import threading
from types import ModuleType
from typing import Any, Iterator, List, Optional, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.bind.scan import scan_bind
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether

WAYS = ["indexes", "spell_ids"]


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Pair:
    """
    A lender linked to a borrower.

    Contract:
        - The lender binds `Thing` (version 1) and `Other` for `create`, `Readable` for `read` and `Hidden` with
          `block`, unless it is made empty.
    """

    def __init__(self, frame: str, policy: Optional[Policies] = None, empty: bool = False) -> None:
        """
        Make the two roots.

        Args:
            frame: The world's frame name.
            policy: The lender's link policy, set before the link.
            empty: Conjure the lender with nothing bound.
        """
        self.world: World = World(frame)
        spells = [] if empty else [
            {"spell": self.world.make(name, version=1), "existence": "unique", "permissions": permissions}
            for name, permissions in [("Thing", "create"), ("Other", "create"), ("Readable", "read"),
                                      ("Hidden", "block")]
        ]
        self.lender: Conduit = self.world.root("lender", *spells)
        if policy is not None:
            self.lender.set_new_policy(policy)
        self.borrower: Conduit = self.world.root("borrower")
        self.lender.link(self.borrower)

    def borrow_all(self, way: str, permissions: str = "create") -> None:
        """Borrow all from the lender, by index or by spell id."""
        call = self.borrower.borrow_all_indexes if way == "indexes" else self.borrower.borrow_all_spell_ids
        assert call(conduit=self.lender, permissions=permissions) is True

    def index_of(self, name: str) -> Any:
        """The lender's SpellIndex of this spell."""
        return self.lender.get_spell_by_spell_id(spell_id_of(self.lender, name)).spell_index

    def add_version(self, name: str, version: int, permissions: str = "create", through_book: bool = False) -> str:
        """Bind another version of a lender's spell, not active, through the Conduit or the Book."""
        target = self.lender._spellbook if through_book else self.lender
        return target.bind_inactive(
            spell=self.world.make(name, version=version), spell_index=self.index_of(name), existence="unique",
            permissions=permissions,
        )


def borrowed(borrower: Conduit, lender: Conduit) -> List[str]:
    """Every loan from the lender as `name@version`, parked ones too."""
    listing = borrower.get_all_spells_in_contracts(validate=False) or {}
    return sorted(f"{spell.spell_name}@{spell.spell.version}" for _, spell in listing.get(lender.id, []))


def refuse_in_borrower(monkeypatch: pytest.MonkeyPatch, borrower: Conduit, name: str) -> None:
    """
    Make the borrower's Book fail to take one spell, as a fault of its own would.

    A name can't clash: one address holds one active spell in a world, so a failing Book stands in for whatever could
    stop a loan.
    """
    book = borrower._spellbook
    for method in ("_add_contracted_spell", "_add_inactive_contracted_spell"):
        add = getattr(book, method)

        def failing(spell: Any, conduit_id: str, add: Any = add) -> None:
            """Refuse the named spell and take the others."""
            if spell.spell_name == name:
                raise RuntimeError(f"the borrower's Book can't take {name}")
            add(spell, conduit_id)

        monkeypatch.setattr(book, method, failing)


def refused(borrower: Conduit, name: str) -> bool:
    """Whether the borrower can't meld this name."""
    try:
        borrower.meld(name)
    except KeyError:
        return True
    return False


@pytest.mark.parametrize("way", WAYS)
def test_borrow_all_lends_every_spell_the_lender_has(way: str) -> None:
    """Every spell but the blocked one, a `read` one as `read`."""
    pair = Pair(f"all-{way}")

    pair.borrow_all(way)

    assert borrowed(pair.borrower, pair.lender) == ["Other@1", "Readable@1", "Thing@1"]
    assert pair.borrower.meld("Thing").version == 1
    assert pair.borrower.meld("Other").version == 1
    assert refused(pair.borrower, "Hidden")


@pytest.mark.parametrize("way", WAYS)
def test_a_whitelist_all_lender_lends_everything_but_its_blocked_spells(way: str) -> None:
    """`whitelist_all` lends everything for what the borrower asks, but never a blocked spell (#569)."""
    pair = Pair(f"white-{way}", Policies.whitelist_all)

    pair.borrow_all(way)

    assert pair.borrower.meld("Readable").version == 1
    assert refused(pair.borrower, "Hidden")


@pytest.mark.parametrize("way", WAYS)
def test_only_what_the_lender_owns_is_lent(way: str) -> None:
    """A spell that the lender has borrowed itself doesn't go on."""
    pair = Pair(f"owned-{way}")
    other = pair.world.lender("other", "Elsewhere")
    other.link(pair.lender)
    pair.lender.add_spell_to_contract(spell_id=spell_id_of(other, "Elsewhere"), conduit=other)

    pair.borrow_all(way)

    assert refused(pair.borrower, "Elsewhere")


@pytest.mark.parametrize("way, permissions, asked_again, other_ask", [
    ("indexes", "create", "read", "Readable"),
    ("spell_ids", "create", "read", "Readable"),
    ("indexes", "read", "read", "Thing"),
    ("spell_ids", "read", "read", "Thing"),
])
def test_each_spell_comes_with_the_permission_asked_or_its_own_when_lower(
    way: str, permissions: str, asked_again: str, other_ask: str,
) -> None:
    """A loan borrowed by hand at the permission it came with is the same loan; another permission is refused."""
    pair = Pair(f"perm-{way}-{permissions}")
    pair.borrow_all(way, permissions)
    spell_id = spell_id_of(pair.lender, other_ask)

    assert pair.borrower.add_spell_to_contract(spell_id=spell_id, conduit=pair.lender, permissions=asked_again)
    with pytest.raises(RuntimeError):
        pair.borrower.add_spell_to_contract(spell_id=spell_id, conduit=pair.lender, permissions="create")


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("how", ["bind", "ensure_bound", "book"])
def test_a_spell_bound_later_is_lent_before_the_bind_returns(way: str, how: str) -> None:
    """A late bind lends the new spell, from the Conduit or the Book."""
    pair = Pair(f"late-{way}-{how}")
    pair.borrow_all(way)
    thing = pair.world.make("Later", version=1)
    if how == "bind":
        spell_id = pair.lender.bind(spell=thing, existence="unique", permissions="create")
    elif how == "ensure_bound":
        spell_id, _ = pair.lender.ensure_bound(spell=thing, existence="unique", permissions="create")
    else:
        spell_id = pair.lender._spellbook.bind(spell=thing, existence="unique", permissions="create")

    assert pair.borrower.find_contracted_spell(spell_id) is not None
    assert pair.borrower.meld("Later").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_scanned_spell_is_lent(way: str) -> None:
    """A late `scan` lends what it bound."""
    pair = Pair(f"scan-{way}")
    pair.borrow_all(way)
    module = ModuleType(f"borrow_all_scan_{way}")

    class Scanned:
        """Bound by the scan."""

        version = 7

    scan_bind(existence="unique", permissions="create")(Scanned)
    Scanned.__module__ = module.__name__
    module.Scanned = Scanned

    pair.lender.scan(module)

    assert pair.borrower.meld("Scanned").version == 7


@pytest.mark.parametrize("way", WAYS)
def test_a_class_of_the_borrower_that_waits_is_told(way: str) -> None:
    """A consumer that waits for a spell the lender didn't have builds after the lender binds it."""
    pair = Pair(f"waits-{way}", empty=True)
    consumer = pair.borrower.bind(spell=pair.world.make("Waiting", takes="Arrives"), existence="many")
    pair.borrow_all(way)
    with pytest.raises(Exception, match="Arrives"):
        pair.borrower.meld(spell_id=consumer)

    pair.lender.bind(spell=pair.world.make("Arrives", version=3), existence="unique", permissions="create")

    assert pair.borrower.meld(spell_id=consumer).got.version == 3


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("through_book", [False, True])
def test_a_version_bound_inactive_is_lent_not_active(way: str, through_book: bool) -> None:
    """It is held parked, and melded after the lender notches to it."""
    pair = Pair(f"inactive-{way}-{through_book}")
    pair.borrow_all(way)

    second = pair.add_version("Thing", 2, through_book=through_book)

    assert "Thing@2" in borrowed(pair.borrower, pair.lender)
    assert pair.borrower.meld("Thing").version == 1
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=second)
    assert pair.borrower.meld("Thing").version == 2


@pytest.mark.parametrize("way", WAYS)
def test_the_borrower_follows_notches_and_holds_every_version(way: str) -> None:
    """Versions from before the switch-on are held too, and the active one is melded."""
    pair = Pair(f"notch-{way}")
    first = spell_id_of(pair.lender, "Thing")
    second = pair.add_version("Thing", 2)
    pair.borrow_all(way)

    assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith("Thing")] == [
        "Thing@1", "Thing@2",
    ]
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=second)
    assert pair.borrower.meld("Thing").version == 2
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=first)
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_blocked_version_never_comes(way: str) -> None:
    """Added later or notched to, a blocked version stays out, and the meld is refused while it is active."""
    pair = Pair(f"blocked-{way}")
    pair.borrow_all(way)
    first = spell_id_of(pair.lender, "Thing")
    blocked = pair.add_version("Thing", 2, permissions="block")

    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=blocked)

    assert pair.borrower.find_contracted_spell(blocked) is None
    with pytest.raises(KeyError, match="block"):
        pair.borrower.meld("Thing")
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=first)
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_blocked_active_version_leaves_the_rest_to_borrow(way: str) -> None:
    """The index is taken and holds nothing active until an allowed version is."""
    pair = Pair(f"blocked-active-{way}")
    first = spell_id_of(pair.lender, "Thing")
    blocked = pair.add_version("Thing", 2, permissions="block")
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=blocked)

    pair.borrow_all(way)

    with pytest.raises(KeyError, match="block"):
        pair.borrower.meld("Thing")
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=first)
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_spell_transferred_into_the_lender_is_lent(way: str) -> None:
    """A transfer in lends like a late bind."""
    pair = Pair(f"in-{way}")
    giver = pair.world.lender("giver", "Moved")
    pair.borrow_all(way)

    giver.transfer_spell_ownership(spell=spell_id_of(giver, "Moved"), target_conduit=pair.lender)

    assert not refused(pair.borrower, "Moved")


def test_a_spell_transferred_away_with_its_loans_is_an_ordinary_loan_afterwards() -> None:
    """Stopping borrow all from the old lender leaves what moved with the spell."""
    pair = Pair("away")
    heir = pair.world.root("heir")
    pair.borrow_all("indexes")
    pair.lender.transfer_spell_ownership(spell=spell_id_of(pair.lender, "Thing"), target_conduit=heir,
                                         force_unshare=False)

    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True

    assert pair.borrower.meld("Thing").version == 1
    assert refused(pair.borrower, "Other")


def test_add_to_spell_index_moves_a_version_for_an_index_borrower() -> None:
    """By index, a moved version goes from one borrowed index and comes with the other."""
    pair = Pair("move")
    staged = pair.add_version("Thing", 2)
    pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))
    pair.borrow_all("indexes")

    pair.lender.add_to_spell_index(spell_id=staged, target_index=pair.index_of("Thing"))

    assert pair.borrower.find_contracted_spell(staged) is not None
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=staged)
    assert pair.borrower.meld("Thing").version == 2


@pytest.mark.parametrize("way", WAYS)
def test_a_version_taken_out_into_its_own_index_stays_borrowed(way: str) -> None:
    """By index the new index is lent with nothing active; by spell id what is held stays held."""
    pair = Pair(f"split-{way}")
    staged = pair.add_version("Thing", 2)
    pair.borrow_all(way)

    pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))

    assert pair.borrower.find_contracted_spell(staged) is not None
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_stopping_gives_back_what_borrow_all_brought_and_keeps_what_was_asked_by_hand(way: str) -> None:
    """The one asked by hand still melds; the rest go."""
    pair = Pair(f"stop-{way}")
    pair.borrower.add_spell_to_contract(spell_id=spell_id_of(pair.lender, "Thing"), conduit=pair.lender)
    pair.borrow_all(way)

    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1"]
    assert pair.borrower.meld("Thing").version == 1
    assert refused(pair.borrower, "Other")
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")
    assert refused(pair.borrower, "Later")


@pytest.mark.parametrize("way", WAYS)
def test_stopping_keeps_an_index_that_was_borrowed_by_hand(way: str) -> None:
    """An index borrowed by hand stays, with every version of it."""
    pair = Pair(f"keep-index-{way}")
    pair.add_version("Thing", 2)
    pair.borrower.add_index_to_contract(index=pair.index_of("Thing"), conduit=pair.lender)
    pair.borrow_all(way)

    pair.borrower.stop_borrowing_all(conduit=pair.lender)

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1", "Thing@2"]


def test_a_hand_ask_under_borrow_all_indexes_stays_after_stopping() -> None:
    """Asking for one spell while its index is borrowed by borrow all is kept when borrow all ends."""
    pair = Pair("hand-under-all")
    pair.borrow_all("indexes")
    pair.borrower.add_spell_to_contract(spell_id=spell_id_of(pair.lender, "Other"), conduit=pair.lender)

    pair.borrower.stop_borrowing_all(conduit=pair.lender)

    assert borrowed(pair.borrower, pair.lender) == ["Other@1"]


@pytest.mark.parametrize("way", WAYS)
def test_one_spell_cant_be_given_back_while_borrow_all_is_on(way: str) -> None:
    """Removing one, a list or an index by hand is refused and says to stop borrowing all first."""
    pair = Pair(f"one-{way}")
    pair.borrow_all(way)
    spell_id = spell_id_of(pair.lender, "Thing")

    for give_back in (
        lambda: pair.borrower.remove_spell_from_contract(spell_id=spell_id, conduit=pair.lender),
        lambda: pair.borrower.remove_spells_from_contract(spell_ids=[spell_id], conduit=pair.lender),
        lambda: pair.borrower.remove_index_from_contract(index_id=pair.index_of("Thing").id, conduit=pair.lender),
    ):
        with pytest.raises(RuntimeError, match="stop_borrowing_all"):
            give_back()
    assert pair.borrower.meld("Thing").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_removing_all_spells_ends_borrow_all(way: str) -> None:
    """Giving everything back over the link ends borrow all too."""
    pair = Pair(f"remove-all-{way}")
    pair.borrow_all(way)

    # Giving everything back over a link has no public call; the Conduit's own is used here.
    with pair.borrower.transaction("link", conduits=[pair.borrower, pair.lender]):
        pair.borrower._remove_all_spells_from_contract(conduit=pair.lender)
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")

    assert borrowed(pair.borrower, pair.lender) == []
    assert refused(pair.borrower, "Later")


@pytest.mark.parametrize("way", WAYS)
def test_the_end_of_the_link_ends_borrow_all(way: str) -> None:
    """Everything goes with the link, a loan by hand too, and linking again doesn't bring it back."""
    pair = Pair(f"sever-{way}")
    pair.borrower.add_spell_to_contract(spell_id=spell_id_of(pair.lender, "Other"), conduit=pair.lender)
    pair.borrow_all(way)

    pair.lender.sever_link(pair.borrower)
    assert refused(pair.borrower, "Thing")
    assert refused(pair.borrower, "Other")
    pair.lender.link(pair.borrower)
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")

    assert refused(pair.borrower, "Later")


@pytest.mark.parametrize("way", WAYS)
def test_switching_it_on_again_is_nothing_new_and_another_permission_is_refused(way: str) -> None:
    """The same ask again is fine; a different permission needs stopping first."""
    pair = Pair(f"again-{way}")
    pair.borrow_all(way)

    pair.borrow_all(way)
    with pytest.raises(RuntimeError, match="stop_borrowing_all"):
        pair.borrow_all(way, "read")


@pytest.mark.parametrize("way", WAYS)
def test_a_switch_on_that_cant_lend_one_spell_lends_nothing(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """One loan that fails refuses the whole switch-on, and borrow all stays off."""
    pair = Pair(f"clash-{way}")
    refuse_in_borrower(monkeypatch, pair.borrower, "Other")

    with pytest.raises(RuntimeError, match="Other"):
        pair.borrow_all(way)

    assert borrowed(pair.borrower, pair.lender) == []
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")
    assert refused(pair.borrower, "Later")


@pytest.mark.parametrize("way", WAYS)
def test_a_late_bind_that_a_borrower_cant_take_stands_and_says_who(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The lender's spell stays bound, and the error names the borrower and the spell."""
    pair = Pair(f"cant-{way}")
    pair.borrow_all(way)
    refuse_in_borrower(monkeypatch, pair.borrower, "Unwanted")

    with pytest.raises(RuntimeError, match="borrower") as refusal:
        pair.lender.bind(spell=pair.world.make("Unwanted", version=2), existence="unique", permissions="create")

    assert "Unwanted" in str(refusal.value)
    assert pair.lender.meld("Unwanted").version == 2


@pytest.mark.parametrize("way", WAYS)
def test_a_lender_with_nothing_yet_lends_what_it_binds_later(way: str) -> None:
    """An empty lender's link stays, and its binds are lent."""
    pair = Pair(f"empty-{way}", empty=True)
    pair.borrow_all(way)

    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")

    assert pair.borrower.meld("Later").version == 1


def test_borrow_all_needs_a_link() -> None:
    """Without a link there is nothing to borrow over."""
    pair = Pair("unlinked")
    stranger = pair.world.root("stranger")

    with pytest.raises(RuntimeError, match="link"):
        stranger.borrow_all_indexes(conduit=pair.lender)


@pytest.mark.parametrize("way", WAYS)
def test_binds_beside_the_switch_on_arrive_exactly_once(way: str) -> None:
    """Spells bound while borrow all is switched on are each lent once."""
    pair = Pair(f"beside-{way}", empty=True)
    start = threading.Barrier(3)
    failures: List[BaseException] = []

    def bind_some(first: int) -> None:
        start.wait(timeout=10)
        try:
            for number in range(first, first + 20):
                pair.lender.bind(spell=pair.world.make(f"Bound{number}", version=1), existence="unique",
                                 permissions="create")
        except BaseException as error:
            failures.append(error)

    threads = [threading.Thread(target=bind_some, args=(first,)) for first in (0, 100)]
    for thread in threads:
        thread.start()
    start.wait(timeout=10)
    pair.borrow_all(way)
    for thread in threads:
        thread.join(timeout=60)

    assert not failures
    names = [f"Bound{number}@1" for first in (0, 100) for number in range(first, first + 20)]
    assert borrowed(pair.borrower, pair.lender) == sorted(names)


@pytest.mark.parametrize("way", WAYS)
def test_several_binds_in_one_bind_transaction_are_all_lent(way: str) -> None:
    """The window's end lends every late bind it holds."""
    pair = Pair(f"window-{way}")
    pair.borrow_all(way)
    book = pair.lender._spellbook

    with book.transaction("bind"):
        book.bind(spell=pair.world.make("FirstOfTwo", version=1), existence="unique", permissions="create")
        book.bind(spell=pair.world.make("SecondOfTwo", version=2), existence="unique", permissions="create")

    assert pair.borrower.meld("FirstOfTwo").version == 1
    assert pair.borrower.meld("SecondOfTwo").version == 2


@pytest.mark.parametrize("way", WAYS)
def test_block_cant_be_asked_for_all(way: str) -> None:
    """`block` is nothing that a borrow can ask for."""
    pair = Pair(f"block-ask-{way}")

    with pytest.raises(RuntimeError, match="block"):
        pair.borrow_all(way, "block")
    assert borrowed(pair.borrower, pair.lender) == []


def test_stopping_what_is_off_answers_false() -> None:
    """Nothing was on, so nothing was stopped."""
    pair = Pair("off")

    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is False


def test_both_ways_on_stop_together() -> None:
    """One stop ends both ways."""
    pair = Pair("both")
    pair.borrow_all("indexes")
    pair.borrow_all("spell_ids")

    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True

    assert borrowed(pair.borrower, pair.lender) == []
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")
    assert refused(pair.borrower, "Later")


def test_stopping_keeps_a_read_link_borrowed_by_hand() -> None:
    """A hand index link with another permission than borrow all stays with its own."""
    pair = Pair("hand-read")
    pair.borrower.add_index_to_contract(index=pair.index_of("Thing"), conduit=pair.lender, permissions="read")
    pair.borrow_all("indexes", "create")

    pair.borrower.stop_borrowing_all(conduit=pair.lender)

    assert borrowed(pair.borrower, pair.lender) == ["Thing@1"]
    with pytest.raises(RuntimeError):
        pair.borrower.add_spell_to_contract(
            spell_id=spell_id_of(pair.lender, "Thing"), conduit=pair.lender, permissions="create",
        )


def test_a_name_missed_after_the_link_ended_claims_no_loan() -> None:
    """A severed link's indexes are no longer on loan."""
    pair = Pair("severed-note")
    pair.borrow_all("indexes")
    pair.lender.sever_link(pair.borrower)

    with pytest.raises(KeyError) as miss:
        pair.borrower.meld("Thing")

    assert "on loan" not in str(miss.value)


@pytest.mark.parametrize("way", WAYS)
def test_a_transfer_keeping_loans_to_an_heir_that_is_borrowed_all_from_too(way: str) -> None:
    """The moved loan is the heir's ordinary one, which the heir's borrow all marks as well."""
    pair = Pair(f"heir-{way}")
    heir = pair.world.root("heir")
    pair.borrower.link(heir)
    call = pair.borrower.borrow_all_indexes if way == "indexes" else pair.borrower.borrow_all_spell_ids
    pair.borrow_all(way)
    call(conduit=heir)

    pair.lender.transfer_spell_ownership(spell=spell_id_of(pair.lender, "Readable"), target_conduit=heir,
                                         force_unshare=False)

    assert borrowed(pair.borrower, heir) == ["Readable@1"]
    pair.borrower.stop_borrowing_all(conduit=heir)
    assert borrowed(pair.borrower, heir) == ["Readable@1"]


def test_a_read_version_stays_after_its_index_moved_with_its_loan() -> None:
    """A `read` version lent by borrow all goes to the new owner with the link it moved on."""
    pair = Pair("read-moves")
    heir = pair.world.root("heir")
    pair.borrow_all("indexes")

    pair.lender.transfer_spell_ownership(spell=spell_id_of(pair.lender, "Readable"), target_conduit=heir,
                                         force_unshare=False)

    assert borrowed(pair.borrower, heir) == ["Readable@1"]


def test_a_failed_transfer_gives_borrow_all_its_loans_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """A rollback puts the marks back, so stopping afterwards takes the loan with it."""
    pair = Pair("rolled-back")
    heir = pair.world.root("heir")
    pair.borrow_all("indexes")

    def failing(self: Any, *args: Any) -> None:
        """Stand in for a late step of the transfer that fails."""
        raise RuntimeError("the cluster step failed")

    monkeypatch.setattr(
        "melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership.TransferOfOwnership._lend_cluster_shares",
        failing,
    )
    with pytest.raises(RuntimeError, match="the cluster step failed"):
        pair.lender.transfer_spell_ownership(spell=spell_id_of(pair.lender, "Thing"), target_conduit=heir,
                                             force_unshare=False)

    assert pair.borrower.meld("Thing").version == 1
    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True
    assert borrowed(pair.borrower, pair.lender) == []


@pytest.mark.parametrize("way", WAYS)
def test_a_transfer_in_that_a_borrower_cant_take_stands_and_says_who(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The transfer is done, and the error names the borrower."""
    pair = Pair(f"in-cant-{way}")
    giver = pair.world.lender("giver", "Unwanted")
    pair.borrow_all(way)
    refuse_in_borrower(monkeypatch, pair.borrower, "Unwanted")

    with pytest.raises(RuntimeError, match="Ownership was transferred"):
        giver.transfer_spell_ownership(spell=spell_id_of(giver, "Unwanted"), target_conduit=pair.lender)

    assert pair.lender.meld("Unwanted") is not None


@pytest.mark.parametrize("way", WAYS)
def test_borrow_all_and_stop_work_inside_one_link_transaction(way: str) -> None:
    """Both join an open link transaction, and nothing is ended early."""
    pair = Pair(f"window-link-{way}")

    with pair.borrower.transaction("link", conduits=[pair.borrower, pair.lender]):
        pair.borrow_all(way)
        assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is True
        pair.borrow_all(way)

    assert pair.borrower.meld("Thing").version == 1


def test_stop_fires_on_contract_removed() -> None:
    """Stopping is a removal, and the hook hears it once."""
    pair = Pair("hooked")
    heard: List[Tuple[Any, ...]] = []
    pair.borrower.register_conduit_hooks({"on_contract_removed": lambda *args: heard.append(args)})
    pair.borrow_all("indexes")

    pair.borrower.stop_borrowing_all(conduit=pair.lender)
    pair.borrower.stop_borrowing_all(conduit=pair.lender)

    assert len(heard) == 1


def test_stop_without_a_link_is_refused_and_leaves_no_transaction_open() -> None:
    """The refusal ends its own transaction, so the next call works."""
    pair = Pair("stop-unlinked")
    stranger = pair.world.root("stranger")

    with pytest.raises(RuntimeError, match="No contract found"):
        stranger.stop_borrowing_all(conduit=pair.lender)

    stranger.link(pair.lender)
    assert stranger.borrow_all_indexes(conduit=pair.lender) is True


def test_a_single_removal_from_an_unlinked_conduit_reports_the_missing_link() -> None:
    """The borrow all check leaves an unlinked conduit to the removal."""
    pair = Pair("remove-unlinked")
    stranger = pair.world.root("stranger")

    with pytest.raises(RuntimeError):
        with stranger.transaction("link", conduits=[stranger, pair.lender]):
            stranger.remove_spell_from_contract(spell_id=spell_id_of(pair.lender, "Thing"), conduit=pair.lender)


@pytest.mark.parametrize("way", WAYS)
def test_a_split_that_a_borrower_cant_take_stands_and_says_who(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The version keeps its own index, and the error names the borrower."""
    pair = Pair(f"split-cant-{way}")
    staged = pair.add_version("Thing", 2)
    pair.borrow_all(way)
    if way == "indexes":
        refuse_in_borrower(monkeypatch, pair.borrower, "Thing")

        with pytest.raises(RuntimeError, match="weren't given it"):
            pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))
    else:
        pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))

    assert pair.lender.get_spell_by_spell_id(staged).spell_index.id != pair.index_of("Thing").id


def test_a_miss_elsewhere_claims_no_loan() -> None:
    """A name that nothing on loan serves is missed plainly."""
    pair = Pair("elsewhere")
    pair.borrow_all("indexes")

    with pytest.raises(KeyError) as miss:
        pair.borrower.meld("Nowhere")

    assert "on loan" not in str(miss.value)


@pytest.mark.parametrize("way", WAYS)
def test_a_broken_late_bind_still_reports_who_wasnt_given_it(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The compile's report carries the failed loan as a note."""
    pair = Pair(f"broken-{way}")
    pair.borrow_all(way)

    class Loop:
        """Takes itself, so its compile fails."""

        def __init__(self, other: "Loop") -> None:
            """Never built."""
            self.other = other

    refuse_in_borrower(monkeypatch, pair.borrower, "Loop")

    with pytest.raises(SpellbookValidationError) as report:
        pair.lender.bind(spell=Loop, existence="many", permissions="create")

    assert any("weren't given it" in note for note in getattr(report.value, "__notes__", []))


def test_binds_beside_stops_and_links_that_end_leave_nothing_behind() -> None:
    """A stop or a sever racing late binds never leaves a loan behind."""
    pair = Pair("churn", empty=True)
    stop = threading.Event()
    failures: List[BaseException] = []

    def keep_binding() -> None:
        number = 0
        while not stop.is_set() and number < 120:
            number += 1
            try:
                pair.lender.bind(spell=pair.world.make(f"Churn{number}", version=1), existence="unique",
                                 permissions="create")
            except BaseException as error:
                failures.append(error)
                return

    binder = threading.Thread(target=keep_binding)
    binder.start()
    try:
        for round_number in range(12):
            pair.borrow_all("indexes" if round_number % 2 else "spell_ids")
            if round_number % 3 == 2:
                pair.lender.sever_link(pair.borrower)
                pair.lender.link(pair.borrower)
            else:
                pair.borrower.stop_borrowing_all(conduit=pair.lender)
    finally:
        stop.set()
        binder.join(timeout=60)

    assert not failures
    assert borrowed(pair.borrower, pair.lender) == []


@pytest.mark.parametrize("way", WAYS)
def test_a_version_bound_inactive_that_a_borrower_cant_take_is_reported(
    way: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The version stays bound, and the error names the borrower."""
    pair = Pair(f"inactive-cant-{way}")
    pair.borrow_all(way)
    refuse_in_borrower(monkeypatch, pair.borrower, "Thing")

    with pytest.raises(RuntimeError, match="weren't given it"):
        pair.add_version("Thing", 2)

    assert len(pair.index_of("Thing").spells_in_index()) == 2


def test_a_link_that_holds_only_borrow_all_stays_when_the_last_loan_the_other_way_goes() -> None:
    """Borrow all from a lender with nothing yet keeps the link, and what the lender binds later arrives."""
    pair = Pair("kept-link", empty=True)
    pair.borrow_all("indexes")
    pair.borrower.bind(spell=pair.world.make("Mine", version=1), existence="unique", permissions="create")
    mine = spell_id_of(pair.borrower, "Mine")
    pair.lender.add_spell_to_contract(spell_id=mine, conduit=pair.borrower)

    with pair.lender.transaction("link", conduits=[pair.lender, pair.borrower]):
        pair.lender.remove_spell_from_contract(spell_id=mine, conduit=pair.borrower)
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")

    assert pair.borrower.meld("Later").version == 1


@pytest.mark.parametrize("ended_by", ["lender", "borrower"])
def test_an_ended_link_stops_answering_for_a_borrowed_index(ended_by: str) -> None:
    """The borrower's Book no longer tracks an index of a lender whose link ended, from either side."""
    pair = Pair(f"sever-index-{ended_by}")
    pair.borrow_all("indexes")
    index_id = pair.index_of("Thing").id
    assert pair.borrower.meld(spell_index_id=index_id).version == 1

    if ended_by == "lender":
        pair.lender.sever_link(pair.borrower)
    else:
        pair.borrower.sever_link(pair.lender)

    with pytest.raises(KeyError, match="No SpellIndex found"):
        pair.borrower.meld(spell_index_id=index_id)



def test_a_version_moved_between_indexes_stays_held_by_spell_id() -> None:
    """By spell id a move changes nothing held, and a notch at its new index is melded."""
    pair = Pair("move-ids")
    staged = pair.add_version("Thing", 2)
    pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))
    pair.borrow_all("spell_ids")

    pair.lender.add_to_spell_index(spell_id=staged, target_index=pair.index_of("Thing"))

    assert pair.borrower.find_contracted_spell(staged) is not None
    assert pair.borrower.meld("Thing").version == 1
    pair.lender.notch_spell(spell_index=pair.index_of("Thing"), spell_id=staged)
    assert pair.borrower.meld("Thing").version == 2


@pytest.mark.parametrize("way", WAYS)
def test_a_split_off_index_is_borrowed_by_index_only(way: str) -> None:
    """By index the new index is tracked though nothing of it is active; by spell id no index is."""
    pair = Pair(f"split-index-{way}")
    staged = pair.add_version("Thing", 2)
    pair.borrow_all(way)
    pair.lender.remove_from_spell_index(spell_id=staged, source_index=pair.index_of("Thing"))
    split_id = pair.lender.get_spell_by_spell_id(staged).spell_index.id

    with pytest.raises(KeyError) as miss:
        pair.borrower.meld(spell_index_id=split_id)

    assert ("No SpellIndex found" in str(miss.value)) is (way == "spell_ids")


@pytest.mark.parametrize("way", WAYS)
def test_what_the_lender_cleans_up_leaves_borrowers_of_all(way: str) -> None:
    """A lender's cleanup takes the spell from every borrower of all, parked versions too, and lending goes on."""
    pair = Pair(f"cleanup-{way}")
    staged = pair.add_version("Thing", 2)
    pair.borrow_all(way)

    pair.lender.cleanup_spell(spell_id=spell_id_of(pair.lender, "Other"))
    pair.lender.cleanup_spell(spell_id=staged)

    assert borrowed(pair.borrower, pair.lender) == ["Readable@1", "Thing@1"]
    assert refused(pair.borrower, "Other")
    pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")
    assert pair.borrower.meld("Later").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_late_bind_names_every_borrower_that_wasnt_given_it(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each borrower that couldn't take it is named, and the others get it."""
    pair = Pair(f"names-{way}")
    second, third = pair.world.root("second"), pair.world.root("third")
    for conduit in (second, third):
        pair.lender.link(conduit)
    for conduit in (pair.borrower, second, third):
        call = conduit.borrow_all_indexes if way == "indexes" else conduit.borrow_all_spell_ids
        call(conduit=pair.lender)
    refuse_in_borrower(monkeypatch, pair.borrower, "Later")
    refuse_in_borrower(monkeypatch, second, "Later")

    with pytest.raises(RuntimeError) as report:
        pair.lender.bind(spell=pair.world.make("Later", version=1), existence="unique", permissions="create")

    assert pair.borrower.id in str(report.value)
    assert second.id in str(report.value)
    assert third.id not in str(report.value)
    assert third.meld("Later").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_transfer_in_lends_every_version_of_the_index(way: str) -> None:
    """A spell moved in with its parked version comes whole to a borrower of all."""
    pair = Pair(f"in-versions-{way}")
    giver = pair.world.root(
        "giver", {"spell": pair.world.make("Moved", version=1), "existence": "unique", "permissions": "create"},
    )
    index = giver.get_spell_by_spell_id(spell_id_of(giver, "Moved")).spell_index
    giver.bind_inactive(spell=pair.world.make("Moved", version=2), spell_index=index, existence="unique",
                        permissions="create")
    pair.borrow_all(way)

    giver.transfer_spell_ownership(spell=spell_id_of(giver, "Moved"), target_conduit=pair.lender)

    assert [loan for loan in borrowed(pair.borrower, pair.lender) if loan.startswith("Moved")] == [
        "Moved@1", "Moved@2",
    ]
    assert pair.borrower.meld("Moved").version == 1


@pytest.mark.parametrize("way", WAYS)
def test_a_spell_transferred_away_without_its_loans_leaves_the_borrower(way: str) -> None:
    """Ending the loans at a transfer ends borrow all's copy too."""
    pair = Pair(f"unshare-{way}")
    heir = pair.world.root("heir")
    pair.borrow_all(way)

    pair.lender.transfer_spell_ownership(spell=spell_id_of(pair.lender, "Thing"), target_conduit=heir,
                                         force_unshare=True)

    assert refused(pair.borrower, "Thing")
    assert pair.borrower.meld("Other").version == 1


def test_borrow_all_and_stop_by_the_lenders_id() -> None:
    """`conduit_id` names the lender as well as the conduit does."""
    pair = Pair("by-id")

    assert pair.borrower.borrow_all_indexes(conduit_id=pair.lender.id) is True
    assert pair.borrower.meld("Thing").version == 1
    assert pair.borrower.stop_borrowing_all(conduit_id=pair.lender.id) is True
    assert refused(pair.borrower, "Thing")


@pytest.mark.parametrize("way", WAYS)
def test_an_unknown_permission_is_refused_and_lends_nothing(way: str) -> None:
    """Only `create` and `read` can be asked for."""
    pair = Pair(f"unknown-permission-{way}")

    with pytest.raises(ValueError, match="write"):
        pair.borrow_all(way, permissions="write")

    assert borrowed(pair.borrower, pair.lender) == []
    assert pair.borrower.stop_borrowing_all(conduit=pair.lender) is False


@pytest.mark.parametrize("way", WAYS)
def test_a_lesser_conduit_cant_borrow_all(way: str) -> None:
    """Contracts belong to normal conduits."""
    pair = Pair(f"lesser-{way}")
    lesser = pair.borrower.create_lesser_conduit(name="child")

    with pytest.raises(RuntimeError, match="normal"):
        lesser.borrow_all_indexes(conduit=pair.lender) if way == "indexes" else lesser.borrow_all_spell_ids(
            conduit=pair.lender
        )


@pytest.mark.parametrize("way", WAYS)
def test_a_cluster_loan_and_borrow_all_each_end_alone(way: str) -> None:
    """A spell lent by both stays while either holds it."""
    pair = Pair(f"cluster-{way}", empty=True)
    pair.lender.bind(spell=pair.world.make("Shared", version=1), existence="unique_per_conduit_cluster",
                     permissions="create")
    pair.lender.bind(spell=pair.world.make("Own", version=1), existence="unique", permissions="create")
    cloud = pair.lender.get_conduit_cloud()
    cloud.create_cluster("team")
    for conduit in (pair.lender, pair.borrower):
        cloud.add_conduit_to_cluster(conduit, "team")
    cloud.get_cluster("team").elect_leader(pair.lender.id)
    pair.borrow_all(way)

    pair.borrower.stop_borrowing_all(conduit=pair.lender)
    assert pair.borrower.meld("Shared").version == 1
    assert refused(pair.borrower, "Own")

    pair.borrow_all(way)
    cloud.remove_conduit_from_cluster(pair.borrower, "team")
    # A cluster-scoped spell melds only inside a cluster, so the loan itself is what shows that it stayed.
    assert borrowed(pair.borrower, pair.lender) == ["Own@1", "Shared@1"]
    pair.borrower.stop_borrowing_all(conduit=pair.lender)
    assert borrowed(pair.borrower, pair.lender) == []
