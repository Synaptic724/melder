"""
Component tests: a borrower holds every part of what it builds (GitHub #602).

A plain borrow brings the parts that exist, and refuses when one is blocked. A meld judges a borrowed class against the
borrower's Book, as `validate_resolution()` does (#600), so a part the borrower doesn't hold refuses the meld: also one
that appeared after the borrow. Before #602 a plain borrow took the class alone and its meld built with the lender's
part, so a blocked part reached the borrower inside the class that used it.
"""

from collections.abc import Iterator
from typing import List, Protocol, Tuple

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import pull
from tests._open_contracts_support import Chain, refused, thing_of
from tests._threads_beside_changes_support import reset_aether


class Leaf:
    """The part at the bottom."""


class Part:
    """What NeedsPart takes."""


class NeedsPart:
    """A class built with a part."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part.

        Args:
            part: The part.
        """
        self.part = part


class Middle:
    """A part that takes a part of its own."""

    def __init__(self, leaf: Leaf) -> None:
        """
        Keep the leaf.

        Args:
            leaf: The leaf.
        """
        self.leaf = leaf


class Top:
    """A class two parts deep."""

    def __init__(self, middle: Middle) -> None:
        """
        Keep the middle.

        Args:
            middle: The middle.
        """
        self.middle = middle


class Greeter(Protocol):
    """The contract the two versions of an index provide."""


class Plain:
    """The first version of the index, built with nothing."""


class Fancy:
    """The version the lender notches to, built with a part."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part.

        Args:
            part: The part.
        """
        self.part = part


class Closing:
    """A class built with a part and closed when its scope ends, so its `many` objects are tracked."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part.

        Args:
            part: The part.
        """
        self.part = part

    def close(self) -> None:
        """Nothing to close."""


class AlsoNeedsPart:
    """A second class built with the part."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part.

        Args:
            part: The part.
        """
        self.part = part


class Tool(Protocol):
    """One tool of a shed."""


class Saw:
    """The tool the lender has at the borrow."""


class Drill:
    """The tool the lender binds later."""


class Shed:
    """A class that takes every tool."""

    def __init__(self, tools: List[Tool]) -> None:
        """
        Keep the tools.

        Args:
            tools: Every tool there is.
        """
        self.tools = tools


class Polite:
    """The version of the greeter that the lender notches to."""


class Greets:
    """A class built with a greeter."""

    def __init__(self, greeter: Greeter) -> None:
        """
        Keep the greeter.

        Args:
            greeter: The greeter.
        """
        self.greeter = greeter


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """One Aether for each test."""
    reset_aether()
    yield
    reset_aether()


def _book(frame: str) -> Spellbook:
    """
    Return a dynamic Book on `frame`, not conjured, with creation caching off.

    Args:
        frame: The frame name.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                system_caching_enabled=False)
    return book


def _pair(frame: str, part_permissions: str = "create") -> Tuple[Conduit, Conduit, str, str]:
    """
    Link a borrower to a lender of Part and NeedsPart, lending neither yet.

    Args:
        frame: The frame of both Books.
        part_permissions: The lending rule of Part.

    Returns:
        Tuple[Conduit, Conduit, str, str]: The lender's root, the borrower's, and the ids of Part and NeedsPart.
    """
    book = _book(frame)
    part_id = book.bind(spell=Part, existence=Existence.many, permissions=part_permissions)
    needs_id = book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name=f"{frame}-lender")
    borrower = Spellbook(aetheric_frame=frame).conjure(dynamic=True, name=f"{frame}-borrower")
    assert lender.link(borrower)
    return lender, borrower, part_id, needs_id


def _borrow(borrower: Conduit, lender: Conduit, spell_id: str, way: str) -> None:
    """
    Borrow one class by the call named.

    Args:
        borrower: The borrowing root.
        lender: The lending root.
        spell_id: The class.
        way: "a spell", "spells" or "an index".
    """
    if way == "a spell":
        borrower.add_spell_to_contract(spell_id=spell_id, conduit=lender)
    elif way == "spells":
        with borrower.transaction("link", conduits=[borrower, lender]):
            report = borrower.add_spells_to_contract(spell_ids=[spell_id], conduit=lender)
        assert report == {spell_id: True}
    else:
        index = lender._spellbook.find_spell_by_spell_id(spell_id).spell_index
        borrower.add_index_to_contract(index=index, conduit=lender)


@pytest.mark.parametrize("way", ["a spell", "an index"])
def test_602_a_plain_borrow_does_not_hand_out_a_part_the_lender_blocks(way: str) -> None:
    """A blocked part refuses the borrow of what is built with it, and nothing of it reaches the borrower."""
    lender, borrower, _part_id, needs_id = _pair("holds-block", part_permissions="block")

    with pytest.raises(RuntimeError, match="block"):
        _borrow(borrower, lender, needs_id, way)

    with pytest.raises(KeyError):
        borrower.meld(NeedsPart)
    with pytest.raises(KeyError):
        borrower.meld(Part)


def test_602_a_bulk_borrow_reports_a_class_with_a_blocked_part_as_not_borrowed() -> None:
    """The bulk call answers per class, and the class with the blocked part isn't borrowed."""
    lender, borrower, _part_id, needs_id = _pair("holds-block-bulk", part_permissions="block")

    with borrower.transaction("link", conduits=[borrower, lender]):
        report = borrower.add_spells_to_contract(spell_ids=[needs_id], conduit=lender)

    assert report == {needs_id: False}
    with pytest.raises(KeyError):
        borrower.meld(NeedsPart)


@pytest.mark.parametrize("way", ["a spell", "spells", "an index"])
def test_602_a_plain_borrow_brings_the_parts(way: str) -> None:
    """The borrower holds the part too, and both build."""
    lender, borrower, _part_id, needs_id = _pair("holds-brings")

    _borrow(borrower, lender, needs_id, way)

    assert isinstance(borrower.meld(NeedsPart).part, Part)
    assert isinstance(borrower.meld(Part), Part)


def test_602_a_borrow_brings_a_whole_chain_of_parts() -> None:
    """A class two parts deep arrives with both."""
    book = _book("holds-chain")
    book.bind(spell=Leaf, existence=Existence.many, permissions="create")
    book.bind(spell=Middle, existence=Existence.many, permissions="create")
    top_id = book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-chain-lender")
    borrower = Spellbook(aetheric_frame="holds-chain").conjure(dynamic=True, name="holds-chain-borrower")
    lender.link(borrower)

    borrower.add_spell_to_contract(spell_id=top_id, conduit=lender)

    assert isinstance(borrower.meld(Top).middle.leaf, Leaf)
    assert isinstance(borrower.meld(Leaf), Leaf)


def test_602_a_borrow_without_the_parts_is_refused_at_its_meld_until_they_are_borrowed() -> None:
    """`link_dependencies=False` takes the class alone; its meld names the part until the part is borrowed."""
    lender, borrower, part_id, needs_id = _pair("holds-alone")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_a_part_that_comes_after_the_borrow_has_to_be_borrowed() -> None:
    """A class lent before its part existed refuses the borrower until it borrows the part; the owner builds it."""
    book = _book("holds-later")
    lender = book.conjure(dynamic=True, name="holds-later-lender")
    needs_id = lender.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    borrower = Spellbook(aetheric_frame="holds-later").conjure(dynamic=True, name="holds-later-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    part_id = lender.bind(spell=Part, existence=Existence.many, permissions="create")

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)
    assert isinstance(lender.meld(NeedsPart).part, Part)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_a_check_of_the_borrower_and_its_meld_agree() -> None:
    """Without the part both refuse, in either order; with it both pass (#600)."""
    lender, borrower, part_id, needs_id = _pair("holds-agree")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    with pytest.raises(SpellbookValidationError):
        borrower.validate_resolution()
    with pytest.raises(SpellbookValidationError):
        borrower.meld(NeedsPart)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    borrower.validate_resolution()
    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_giving_the_part_back_refuses_the_meld_again() -> None:
    """A part the borrower gave back is no part of what it builds any more."""
    lender, borrower, part_id, needs_id = _pair("holds-back")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    assert isinstance(borrower.meld(NeedsPart).part, Part)

    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.remove_spell_from_contract(spell_id=part_id, conduit=lender)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


@pytest.mark.parametrize("existence", [Existence.many, Existence.unique_per_conduit])
def test_602_a_borrower_without_the_part_builds_no_object_of_its_own(existence: Existence) -> None:
    """An object the owner made already doesn't let a borrower build its own without the part."""
    book = _book("holds-built")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=existence, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-built-lender")
    borrower = Spellbook(aetheric_frame="holds-built").conjure(dynamic=True, name="holds-built-borrower")
    lender.link(borrower)
    lender.meld(NeedsPart)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


def test_602_a_unique_the_owner_built_is_handed_to_a_borrower_without_the_part() -> None:
    """Handing out an object that exists builds nothing, so it needs no part."""
    book = _book("holds-unique")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.unique, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-unique-lender")
    borrower = Spellbook(aetheric_frame="holds-unique").conjure(dynamic=True, name="holds-unique-borrower")
    lender.link(borrower)
    built = lender.meld(NeedsPart)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    assert borrower.meld(NeedsPart) is built


def test_602_an_object_the_borrower_stored_is_still_handed_out_after_it_gives_the_part_back() -> None:
    """What the borrower built and keeps stays usable (#588); only a new build needs the part."""
    book = _book("holds-stored")
    part_id = book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.unique_per_conduit, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-stored-lender")
    borrower = Spellbook(aetheric_frame="holds-stored").conjure(dynamic=True, name="holds-stored-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    stored = borrower.meld(NeedsPart)

    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.remove_spell_from_contract(spell_id=part_id, conduit=lender)

    assert borrower.meld(NeedsPart) is stored
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.create_lesser_conduit(name="bench").meld(NeedsPart)


@pytest.mark.parametrize("first_check", [False, True], ids=["meld first", "check first"])
def test_602_an_override_that_supplies_the_missing_part_builds(first_check: bool) -> None:
    """A part passed by name is no part the borrower has to hold."""
    lender, borrower, _part_id, needs_id = _pair("holds-override")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    if first_check:
        with pytest.raises(SpellbookValidationError):
            borrower.validate_resolution()
    mine = Part()

    assert borrower.meld(NeedsPart, override={"part": mine}).part is mine
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


def test_602_a_refusal_leaves_the_owner_and_other_borrowers_building() -> None:
    """One borrower's missing part is that borrower's alone: the owner and a borrower that holds it go on."""
    lender, borrower, _part_id, needs_id = _pair("holds-alone-refused")
    other = Spellbook(aetheric_frame="holds-alone-refused").conjure(dynamic=True, name="holds-other-borrower")
    lender.link(other)
    other.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    with pytest.raises(SpellbookValidationError):
        borrower.meld(NeedsPart)

    assert isinstance(lender.meld(NeedsPart).part, Part)
    assert isinstance(other.meld(NeedsPart).part, Part)


def test_602_a_borrowed_class_owed_a_deferred_compile_still_needs_its_part() -> None:
    """A class its owner invalidated compiles again at the borrower's meld, which refuses it without the part."""
    book = _book("holds-deferred")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-deferred-lender")
    borrower = Spellbook(aetheric_frame="holds-deferred").conjure(dynamic=True, name="holds-deferred-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    book.find_spell_by_spell_id(needs_id).invalidate_spell()

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


def test_602_a_borrow_all_leaves_a_class_with_a_blocked_part_refused() -> None:
    """Borrowing everything can't bring a blocked part, so what is built with it refuses."""
    lender, borrower, _part_id, _needs_id = _pair("holds-all", part_permissions="block")

    borrower.borrow_all_indexes(conduit=lender)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


def test_602_a_member_of_a_sharing_cluster_gets_no_blocked_part() -> None:
    """A sharing cluster lends what may be lent; a class built with a blocked part refuses in the other members."""
    lender, borrower, _part_id, _needs_id = _pair("holds-cluster", part_permissions="block")
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team", share_everything=True)
    cloud.add_conduit_to_cluster(lender, "team")
    cloud.add_conduit_to_cluster(borrower, "team")

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)


def test_602_a_cluster_told_to_share_without_parts_leaves_the_part_to_a_member_that_joins() -> None:
    """With dependency linking off, a joining member gets the class alone and is refused until it holds the part."""
    lender, borrower, part_id, needs_id = _pair("holds-cluster-bare")
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(lender, "team")
    cluster = cloud.get_cluster("team")
    cluster.set_auto_link_dependencies(False)
    cluster.add_and_share_spell(lender, lender._spellbook.find_spell_by_spell_id(needs_id))
    cloud.add_conduit_to_cluster(borrower, "team")

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_a_stripped_share_is_taken_back_whole_and_a_plain_borrow_brings_its_parts() -> None:
    """The cluster takes all of its share back (#599); the member's own borrow of the class then brings its parts."""
    book = _book("holds-strip")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    leaf_id = book.bind(spell=Leaf, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-strip-lender")
    borrower = Spellbook(aetheric_frame="holds-strip").conjure(dynamic=True, name="holds-strip-borrower")
    lender.link(borrower)
    # A loan of its own keeps the link when the cluster takes its shares back.
    borrower.add_spell_to_contract(spell_id=leaf_id, conduit=lender)
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team")
    cloud.add_conduit_to_cluster(lender, "team")
    cloud.add_conduit_to_cluster(borrower, "team")
    cluster = cloud.get_cluster("team")
    spell = lender._spellbook.find_spell_by_spell_id(needs_id)
    cluster.add_and_share_spell(lender, spell)
    borrower.meld(NeedsPart)

    cluster.remove_and_strip_spell(lender, spell)

    with pytest.raises(KeyError, match="No spell found"):
        borrower.meld(NeedsPart)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_a_borrower_that_cannot_link_the_parts_owner_is_refused_the_borrow() -> None:
    """A part that lives in a third conduit needs a link to it; a borrower that can't make one is refused."""
    stock_book = _book("holds-third")
    part_id = stock_book.bind(spell=Part, existence=Existence.many, permissions="create")
    stock = stock_book.conjure(dynamic=True, name="holds-third-stock")
    lender = Spellbook(aetheric_frame="holds-third").conjure(dynamic=True, name="holds-third-lender")
    lender.link(stock)
    lender.add_spell_to_contract(spell_id=part_id, conduit=stock)
    needs_id = lender.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    borrower = Spellbook(aetheric_frame="holds-third").conjure(dynamic=True, name="holds-third-borrower")
    borrower.set_new_policy("inbound_only")
    lender.link(borrower)

    with pytest.raises(RuntimeError):
        borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)

    with pytest.raises(KeyError):
        borrower.meld(NeedsPart)


def test_602_an_item_the_lender_adds_to_a_list_has_to_be_borrowed() -> None:
    """A list the borrowed class takes grows with the lender's bind; the borrower borrows the new item."""
    book = _book("holds-list")
    book.bind(spell=Saw, spellframe=Tool, binding_name="saw", existence=Existence.many, permissions="create")
    shed_id = book.bind(spell=Shed, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-list-lender")
    borrower = Spellbook(aetheric_frame="holds-list").conjure(dynamic=True, name="holds-list-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=shed_id, conduit=lender)
    assert len(borrower.meld(Shed).tools) == 1
    drill_id = lender.bind(spell=Drill, spellframe=Tool, binding_name="drill", existence=Existence.many,
                           permissions="create")

    with pytest.raises(SpellbookValidationError, match="Drill"):
        borrower.meld(Shed)

    borrower.add_spell_to_contract(spell_id=drill_id, conduit=lender)

    assert len(borrower.meld(Shed).tools) == 2


def test_602_a_borrower_of_an_index_borrows_a_new_versions_part_after_a_notch() -> None:
    """A notch brings the new version but not a part it needs; the borrower borrows it."""
    book = _book("holds-notch")
    part_id = book.bind(spell=Part, existence=Existence.many, permissions="create")
    plain_id = book.bind(spell=Plain, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                         permissions="create")
    lender = book.conjure(dynamic=True, name="holds-notch-lender")
    borrower = Spellbook(aetheric_frame="holds-notch").conjure(dynamic=True, name="holds-notch-borrower")
    lender.link(borrower)
    index = book.find_spell_by_spell_id(plain_id).spell_index
    borrower.add_index_to_contract(index=index, conduit=lender)
    fancy_id = lender.bind_inactive(spell=Fancy, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                    existence=Existence.many, permissions="create")
    lender.notch_spell(spell_index=index, spell_id=fancy_id)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(spellframe=Greeter, binding_name="greeter")

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    assert isinstance(borrower.meld(spellframe=Greeter, binding_name="greeter").part, Part)


def test_602_a_lesser_and_a_space_of_the_borrower_build_with_the_parts_it_holds() -> None:
    """The borrower's children meld through its Book, which holds the part."""
    lender, borrower, _part_id, needs_id = _pair("holds-children")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)

    assert isinstance(borrower.create_lesser_conduit(name="bench").meld(NeedsPart).part, Part)
    with borrower.enter_spellspace() as space:
        assert isinstance(space.meld(NeedsPart).part, Part)


def test_602_a_many_the_borrower_built_before_is_not_one_it_is_handed_again() -> None:
    """A tracked `many` object doesn't let the next meld build another one without the part."""
    book = _book("holds-many")
    part_id = book.bind(spell=Part, existence=Existence.many, permissions="create")
    closing_id = book.bind(spell=Closing, existence=Existence.many, permissions="create",
                           disposal_method_names=["close"])
    lender = book.conjure(dynamic=True, name="holds-many-lender")
    borrower = Spellbook(aetheric_frame="holds-many").conjure(dynamic=True, name="holds-many-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=closing_id, conduit=lender)
    borrower.meld(Closing)

    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.remove_spell_from_contract(spell_id=part_id, conduit=lender)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(Closing)


def test_602_a_stored_part_is_handed_in_without_its_own_parts() -> None:
    """A part whose object the borrower keeps is taken as it is, so what lies under it isn't needed again."""
    book = _book("holds-stored-part")
    leaf_id = book.bind(spell=Leaf, existence=Existence.many, permissions="create")
    book.bind(spell=Middle, existence=Existence.unique_per_conduit, permissions="create")
    top_id = book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-stored-part-lender")
    borrower = Spellbook(aetheric_frame="holds-stored-part").conjure(dynamic=True, name="holds-stored-part-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=top_id, conduit=lender)
    middle = borrower.meld(Middle)

    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.remove_spell_from_contract(spell_id=leaf_id, conduit=lender)

    assert borrower.meld(Top).middle is middle
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.create_lesser_conduit(name="bench").meld(Top)


@pytest.mark.parametrize("owner_first", [True, False], ids=["owner built before", "owner not built yet"])
def test_602_a_borrowers_failed_check_leaves_the_owner_and_other_borrowers_building(owner_first: bool) -> None:
    """A check that refuses one borrower must not clear the plan that the owner and the others build from."""
    lender, borrower, _part_id, needs_id = _pair("holds-check")
    other = Spellbook(aetheric_frame="holds-check").conjure(dynamic=True, name="holds-check-other")
    lender.link(other)
    other.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    if owner_first:
        lender.meld(NeedsPart)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.validate_resolution()

    assert isinstance(lender.meld(NeedsPart).part, Part)
    assert isinstance(other.meld(NeedsPart).part, Part)


@pytest.mark.parametrize("way", ["a spell", "spells", "an index"])
def test_602_a_part_held_with_another_permission_does_not_refuse_a_plain_borrow(way: str) -> None:
    """What the borrower holds counts with any permission: the borrow worked before it brought parts, and still does."""
    lender, borrower, part_id, needs_id = _pair("holds-perm")
    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender, permissions="read")

    _borrow(borrower, lender, needs_id, way)

    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_602_two_classes_that_share_a_part_borrow_with_different_permissions() -> None:
    """The first borrow brings the part; the second, asking to read, takes it as it is."""
    book = _book("holds-shared")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    also_id = book.bind(spell=AlsoNeedsPart, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-shared-lender")
    borrower = Spellbook(aetheric_frame="holds-shared").conjure(dynamic=True, name="holds-shared-borrower")
    lender.link(borrower)

    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)
    borrower.add_spell_to_contract(spell_id=also_id, conduit=lender, permissions="read")

    assert isinstance(borrower.meld(NeedsPart).part, Part)
    assert isinstance(borrower.meld(AlsoNeedsPart).part, Part)


def test_602_a_refused_index_borrow_takes_back_the_parts_it_had_added() -> None:
    """A part further down that is blocked refuses the index, and nothing the call brought stays."""
    book = _book("holds-back-out")
    book.bind(spell=Leaf, existence=Existence.many, permissions="block")
    book.bind(spell=Middle, existence=Existence.many, permissions="create")
    top_id = book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-back-out-lender")
    borrower = Spellbook(aetheric_frame="holds-back-out").conjure(dynamic=True, name="holds-back-out-borrower")
    lender.link(borrower)

    with pytest.raises(RuntimeError, match="block"):
        borrower.add_index_to_contract(index=book.find_spell_by_spell_id(top_id).spell_index, conduit=lender)

    for spell in (Top, Middle, Leaf):
        with pytest.raises(KeyError):
            borrower.meld(spell)


@pytest.mark.parametrize("parked", ["before the lender conjures", "after"])
def test_602_a_parked_versions_blocked_part_does_not_refuse_the_index(parked: str) -> None:
    """A version the borrower doesn't build now refuses nothing; its meld does, once the lender notches to it."""
    book = _book("holds-parked")
    book.bind(spell=Part, existence=Existence.many, permissions="block")
    plain_id = book.bind(spell=Plain, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                         permissions="create")
    index = book.find_spell_by_spell_id(plain_id).spell_index
    lender = book.conjure(dynamic=True, name="holds-parked-lender") if parked == "after" else None
    owner = book if lender is None else lender
    fancy_id = owner.bind_inactive(spell=Fancy, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                   existence=Existence.many, permissions="create")
    if lender is None:
        lender = book.conjure(dynamic=True, name="holds-parked-lender")
    borrower = Spellbook(aetheric_frame="holds-parked").conjure(dynamic=True, name="holds-parked-borrower")
    lender.link(borrower)

    borrower.add_index_to_contract(index=index, conduit=lender)

    assert isinstance(borrower.meld(spellframe=Greeter, binding_name="greeter"), Plain)
    lender.notch_spell(spell_index=index, spell_id=fancy_id)
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(spellframe=Greeter, binding_name="greeter")


def test_602_a_version_the_lender_notched_away_from_refuses_nothing() -> None:
    """The borrower builds the active version; a blocked part of an older one doesn't refuse the index."""
    book = _book("holds-left")
    book.bind(spell=Part, existence=Existence.many, permissions="block")
    fancy_id = book.bind(spell=Fancy, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                         permissions="create")
    lender = book.conjure(dynamic=True, name="holds-left-lender")
    index = book.find_spell_by_spell_id(fancy_id).spell_index
    plain_id = lender.bind_inactive(spell=Plain, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                    existence=Existence.many, permissions="create")
    lender.notch_spell(spell_index=index, spell_id=plain_id)
    borrower = Spellbook(aetheric_frame="holds-left").conjure(dynamic=True, name="holds-left-borrower")
    lender.link(borrower)

    borrower.add_index_to_contract(index=index, conduit=lender)

    assert isinstance(borrower.meld(spellframe=Greeter, binding_name="greeter"), Plain)


def test_602_a_pass_of_the_borrowers_own_class_lets_no_borrowed_contract_class_through() -> None:
    """The pass takes the missing `SpellContract` provider as a missing input; the borrowed class is still refused."""
    chain = Chain("holds-contract")
    owner = chain.root("owner", "ByContract")
    borrower = chain.root("borrower")
    pull(borrower, owner, "ByContract")
    chain.bind(borrower, *(name for name in Chain.CLASSES if name != "ByContract"))
    lender = chain.root("lender", "Thing")
    pull(owner, lender, "Thing")
    refused(lambda: borrower.meld("Top"))

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld("ByContract")

    pull(borrower, lender, "Thing")

    assert isinstance(thing_of(borrower.meld("ByContract")), chain.classes["Thing"])


def _greeting(frame: str) -> Tuple[Conduit, Conduit, str, str]:
    """
    Link a borrower to a lender of Greets and of the greeter it takes, lending neither yet.

    Args:
        frame: The frame of both Books.

    Returns:
        Tuple[Conduit, Conduit, str, str]: The lender's root, the borrower's, and the ids of Plain and Greets.
    """
    book = _book(frame)
    plain_id = book.bind(spell=Plain, spellframe=Greeter, binding_name="greeter", existence=Existence.many,
                         permissions="create")
    greets_id = book.bind(spell=Greets, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name=f"{frame}-lender")
    borrower = Spellbook(aetheric_frame=frame).conjure(dynamic=True, name=f"{frame}-borrower")
    assert lender.link(borrower)
    return lender, borrower, plain_id, greets_id


def _notch_to_polite(lender: Conduit, plain_id: str) -> str:
    """
    Stage Polite beside Plain and notch the greeter's index to it.

    Args:
        lender: The lending root.
        plain_id: The greeter's first version.

    Returns:
        str: The spell_id of Polite.
    """
    index = lender._spellbook.find_spell_by_spell_id(plain_id).spell_index
    polite_id = lender.bind_inactive(spell=Polite, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                     existence=Existence.many, permissions="create")
    lender.notch_spell(spell_index=index, spell_id=polite_id)
    return polite_id


@pytest.mark.parametrize("order", ["the part's index first", "the class first"])
def test_602_a_borrower_that_shares_a_parts_index_follows_its_notch(order: str) -> None:
    """Sharing the index is how a borrower follows the lender's notches, whichever it borrows first."""
    lender, borrower, plain_id, greets_id = _greeting("holds-follow")
    index = lender._spellbook.find_spell_by_spell_id(plain_id).spell_index
    steps = [lambda: borrower.add_index_to_contract(index=index, conduit=lender),
             lambda: borrower.add_spell_to_contract(spell_id=greets_id, conduit=lender)]
    for step in steps if order == "the part's index first" else reversed(steps):
        step()

    _notch_to_polite(lender, plain_id)

    assert isinstance(borrower.meld(Greets).greeter, Polite)


def test_602_a_part_borrowed_by_id_stays_that_version_after_a_notch() -> None:
    """A borrow by id is one version: after the notch the refusal names both ways to get the new one."""
    lender, borrower, plain_id, greets_id = _greeting("holds-by-id")
    borrower.add_spell_to_contract(spell_id=greets_id, conduit=lender)
    assert isinstance(borrower.meld(Greets).greeter, Plain)
    polite_id = _notch_to_polite(lender, plain_id)

    with pytest.raises(SpellbookValidationError, match="add_spell_to_contract.*add_index_to_contract"):
        borrower.meld(Greets)

    borrower.add_spell_to_contract(spell_id=polite_id, conduit=lender)

    assert isinstance(borrower.meld(Greets).greeter, Polite)


def test_602_a_borrowed_spell_space_class_without_its_part_is_refused_at_both_doors() -> None:
    """The missing part is named at the conduit's door too, before it would say the class needs a spell space."""
    book = _book("holds-space")
    part_id = book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.unique_per_spell_space, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-space-lender")
    borrower = Spellbook(aetheric_frame="holds-space").conjure(dynamic=True, name="holds-space-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)
    with borrower.enter_spellspace() as space:
        with pytest.raises(SpellbookValidationError, match="not visible"):
            space.meld(NeedsPart)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    with borrower.enter_spellspace() as space:
        assert isinstance(space.meld(NeedsPart).part, Part)


def test_602_a_deferred_compile_builds_with_a_part_passed_by_name() -> None:
    """A class its owner invalidated compiles at the borrower's meld, which builds with what is passed."""
    book = _book("holds-deferred-given")
    book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-deferred-given-lender")
    borrower = Spellbook(aetheric_frame="holds-deferred-given").conjure(
        dynamic=True, name="holds-deferred-given-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    book.find_spell_by_spell_id(needs_id).invalidate_spell()
    mine = Part()

    assert borrower.meld(NeedsPart, override={"part": mine}).part is mine


def test_602_a_borrowed_class_that_owes_its_own_plan_builds_with_what_is_passed() -> None:
    """A class the lender compiled only inside another plan compiles at the borrower's meld, with the part passed."""
    book = _book("holds-own-plan")
    book.bind(spell=Leaf, existence=Existence.many, permissions="create")
    middle_id = book.bind(spell=Middle, existence=Existence.many, permissions="create")
    top_id = book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="holds-own-plan-lender")
    borrower = Spellbook(aetheric_frame="holds-own-plan").conjure(dynamic=True, name="holds-own-plan-borrower")
    lender.link(borrower)
    borrower.add_spell_to_contract(spell_id=middle_id, conduit=lender, link_dependencies=False)
    book.find_spell_by_spell_id(top_id).invalidate_spell()
    book.find_spell_by_spell_id(middle_id).invalidate_spell()
    lender.meld(Top)
    mine = Leaf()

    assert borrower.meld(Middle, override={"leaf": mine}).leaf is mine
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(Middle)


@pytest.mark.parametrize("way, asked", [("a spell", "create"), ("a spell", "read"), ("an index", "create")])
def test_608_a_borrow_refused_over_a_blocked_part_names_the_class_and_the_part(way: str, asked: str) -> None:
    """The refusal says which part stands in the way and why, not that the borrower asked for `block`."""
    lender, borrower, _part_id, needs_id = _pair("names-block", part_permissions="block")

    with pytest.raises(RuntimeError) as refusal:
        if way == "a spell":
            borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions=asked)
        else:
            index = lender._spellbook.find_spell_by_spell_id(needs_id).spell_index
            borrower.add_index_to_contract(index=index, conduit=lender)

    message = str(refusal.value)
    assert message.startswith("Cannot borrow 'NeedsPart': its part 'Part' is bound with permissions=\"block\"")
    assert "link_dependencies=False" in message


def test_608_the_way_the_refusal_names_builds_the_class() -> None:
    """Borrowing the class alone and passing the part by name is a way through."""
    lender, borrower, _part_id, needs_id = _pair("names-way", part_permissions="block")

    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, link_dependencies=False)
    mine = Part()

    assert borrower.meld(NeedsPart, override={"part": mine}).part is mine


def test_608_a_borrow_refused_over_a_part_the_lender_blocks_names_the_class_too() -> None:
    """A block set on the lender already named the part; now the class that takes it as well."""
    lender, borrower, part_id, needs_id = _pair("names-lender-block")
    lender.block_spells(spell_ids=[part_id])

    with pytest.raises(RuntimeError, match="Cannot borrow 'NeedsPart': its part 'Part' can't be lent.*blocks it"):
        borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender)


def test_608_a_blocked_part_further_down_is_named_with_the_class_borrowed() -> None:
    """The class asked for and the part that stands in the way are named, whatever lies between."""
    book = _book("names-deep")
    book.bind(spell=Leaf, existence=Existence.many, permissions="block")
    book.bind(spell=Middle, existence=Existence.many, permissions="create")
    top_id = book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender = book.conjure(dynamic=True, name="names-deep-lender")
    borrower = Spellbook(aetheric_frame="names-deep").conjure(dynamic=True, name="names-deep-borrower")
    lender.link(borrower)

    with pytest.raises(RuntimeError, match="Cannot borrow 'Top': its part 'Leaf' is bound"):
        borrower.add_spell_to_contract(spell_id=top_id, conduit=lender)
