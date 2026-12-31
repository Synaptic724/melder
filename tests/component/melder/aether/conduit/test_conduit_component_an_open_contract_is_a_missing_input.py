"""
Component tests: a SpellContract that nobody has filled is a missing input like any other (GitHub #532, melder
0.2.8367).

A meld that needs it raises before anything is built, and names the class, the parameter and the contract. Until then,
there are two ways to fill the hole: lend the provider, or hand the value over in the `override`, on any level.

Until 0.2.8366, the class with the contract and the one right above it were refused, also when the `override` had the
value. And every class further up was built, with the SpellContract object in place of what was asked for, and no error.
"""
from contextlib import nullcontext
from typing import Any, Callable, Dict, List, Protocol

import pytest

from melder.aether.spellbook.spell import Spell
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import pull, spell_id_of
from tests._open_contracts_support import Chain, Handed, refused, thing_of
from tests._threads_beside_changes_support import Threads, new_book, reset_aether, wait_until

EACH = pytest.mark.parametrize("name", Chain.CLASSES)


@pytest.fixture(autouse=True)
def fresh_aether() -> Any:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


# --- the refusal ------------------------------------------------------------------------------------------------------
@EACH
@pytest.mark.parametrize("checked", [False, True], ids=["right_after_conjure", "after_a_whole_check"])
def test_a_meld_that_needs_an_open_contract_raises_before_anything_is_built(name: str, checked: bool) -> None:
    """However far the hole is below the melded class, the meld names it, and builds nothing."""
    chain = Chain(f"open-{name}-{checked}")
    root = chain.root("root", *Chain.CLASSES)
    if checked:
        root.validate_resolution()

    error = refused(lambda: root.meld(name))

    assert isinstance(error, MeldExecutionError)
    assert (error.spell_name, error.param_name, error.unresolved_params) == ("ByContract", "thing", ("thing",))
    assert error.expected_type.startswith("SpellContract(") and "Thing" in error.expected_type
    assert error.inner is None
    assert chain.built == []


def test_the_error_names_the_contract_the_spellbook_that_lacks_it_and_both_ways_out() -> None:
    """Whoever reads it knows what to contract, where, and which `override` does it instead."""
    chain = Chain("words")
    root = chain.root("root", *Chain.CLASSES)

    text = str(refused(lambda: root.meld("Top")))

    assert "ByContract.thing is left open by its SpellContract(" in text
    assert "(frame_key='thing', binding_key='__default__')" in text
    assert "is contracted to the Spellbook of Top" in text
    assert "add_index_to_contract" in text and "add_spell_to_contract" in text
    assert "override={'thing': ...} when melding ByContract" in text
    assert "'>thing' (or '**thing')" in text


def test_an_open_contract_is_no_debt() -> None:
    """A whole check passes over it, and a refused meld leaves no incident behind."""
    chain = Chain("no-debt")
    root = chain.root("root", *Chain.CLASSES)

    root.validate_resolution()
    refused(lambda: root.meld("Top"))
    root.validate_resolution()

    assert root._list_incidents(None) == ()


# --- the first way out: the override ----------------------------------------------------------------------------------
@pytest.mark.parametrize("name, key", [
    ("ByContract", "thing"), ("ByContract", "__args__"),
    ("Above", "below>thing"), ("Above", "**thing"),
    ("Top", "below>below>thing"), ("Top", "**thing"),
])
def test_a_value_in_the_override_fills_the_hole(name: str, key: str) -> None:
    """It works on the class itself, by name and by position, and from every level above it. It counts for one meld."""
    chain = Chain(f"override-{name}-{key}")
    root = chain.root("root", *Chain.CLASSES)
    value = Handed()

    made = root.meld(name, override={key: [value] if key == "__args__" else value})

    assert type(made).__name__ == name
    assert thing_of(made) is value
    refused(lambda: root.meld(name))


@pytest.mark.parametrize("key", ["below", "below>below"])
def test_a_part_that_is_replaced_needs_no_contract(key: str) -> None:
    """What the override puts in place of ByContract, or of what holds it, takes the hole with it."""
    chain = Chain(f"replaced-{key}")
    root = chain.root("root", *Chain.CLASSES)
    value = Handed()

    made = root.meld("Top", override={key: value})

    assert (made.below if key == "below" else made.below.below) is value


def test_a_stored_object_never_asks_for_its_contract() -> None:
    """A `unique` that was built with a value from the override is handed out afterward, also to what takes it."""
    chain = Chain("stored", ByContract={"existence": "unique"})
    root = chain.root("root", *Chain.CLASSES)
    value = Handed()

    first = root.meld("ByContract", override={"thing": value})

    assert root.meld("ByContract") is first
    assert root.meld("Top").below.below is first
    assert first.thing is value


# --- the second way out: the provider ---------------------------------------------------------------------------------
def after_a_refused_meld(chain: Chain) -> Conduit:
    """The provider comes after a meld has asked for it."""
    root = chain.root("root", *Chain.CLASSES)
    refused(lambda: root.meld("Top"))
    chain.fill(root)
    return root


def before_the_first_meld(chain: Chain) -> Conduit:
    """The provider comes after conjure, and nobody has melded yet."""
    root = chain.root("root", *Chain.CLASSES)
    chain.fill(root)
    return root


def before_the_bind(chain: Chain) -> Conduit:
    """The provider is there first, and the classes are bound late."""
    root = chain.root("root")
    chain.fill(root)
    chain.bind(root)
    return root


def after_a_late_bind(chain: Chain) -> Conduit:
    """The classes are bound late, are refused, and then the provider comes."""
    root = chain.root("root")
    chain.bind(root)
    refused(lambda: root.meld("Top"))
    chain.fill(root)
    return root


def between_two_whole_checks(chain: Chain) -> Conduit:
    """The whole check runs with the hole, and again without it."""
    root = chain.root("root", *Chain.CLASSES)
    root.validate_resolution()
    refused(lambda: root.meld("Top"))
    chain.fill(root)
    root.validate_resolution()
    return root


def by_its_index(chain: Chain) -> Conduit:
    """The provider comes with its whole index, and not as one version."""
    root = chain.root("root", *Chain.CLASSES)
    refused(lambda: root.meld("Top"))
    lender = chain.root("lender", "Thing")
    root.link(lender)
    index = lender._spellbook.find_spell_by_spell_id(spell_id_of(lender, "Thing")).spell_index
    root.add_index_to_contract(index=index, conduit=lender)
    return root


@EACH
@pytest.mark.parametrize("order", [
    after_a_refused_meld, before_the_first_meld, before_the_bind, after_a_late_bind, between_two_whole_checks,
    by_its_index,
], ids=lambda order: order.__name__)
def test_a_provider_that_comes_fills_the_hole_in_every_order(name: str, order: Callable[[Chain], Conduit]) -> None:
    """The next meld builds on it, whatever was melded or checked before."""
    chain = Chain(f"{order.__name__}-{name}")
    root = order(chain)

    assert isinstance(thing_of(root.meld(name)), chain.classes["Thing"])


def test_a_provider_that_leaves_opens_the_hole_again_and_one_that_returns_fills_it() -> None:
    """Without the provider, the next meld asks again, and an override helps meanwhile."""
    chain = Chain("leaves")
    root = chain.root("root", *Chain.CLASSES)
    lender = chain.fill(root)
    assert isinstance(thing_of(root.meld("Top")), chain.classes["Thing"])
    value = Handed()

    chain.open_again(root, lender)
    for name in Chain.CLASSES:
        refused(lambda: root.meld(name))
    assert thing_of(root.meld("Top", override={"**thing": value})) is value

    pull(root, lender, "Thing")
    for name in Chain.CLASSES:
        assert isinstance(thing_of(root.meld(name)), chain.classes["Thing"])


def test_an_object_that_exists_is_handed_out_after_its_provider_has_left() -> None:
    """A cut link takes nothing back. Only what has to be built anew asks for the contract."""
    chain = Chain("exists", Top={"existence": "unique"})
    root = chain.root("root", *Chain.CLASSES)
    lender = chain.fill(root)
    made = root.meld("Top")

    root.sever_link(lender)

    assert root.meld("Top") is made
    refused(lambda: root.meld("Above"))


def test_a_lesser_conduit_asks_the_same_spellbook() -> None:
    """The hole is there for a scope below the root as well, and the root's provider fills it."""
    chain = Chain("lesser", ByContract={"existence": "unique_per_conduit"})
    root = chain.root("root", *Chain.CLASSES)
    lesser = root.create_lesser_conduit(name="lesser")

    refused(lambda: lesser.meld("Top"))
    chain.fill(root)

    assert isinstance(thing_of(lesser.meld("Top")), chain.classes["Thing"])


# --- every lifetime ---------------------------------------------------------------------------------------------------
LIVES: Dict[str, Dict[str, Any]] = {
    "many": {},
    "unique": {},
    "unique_per_conduit": {},
    "unique_per_conduit_lineage": {},
    "unique_per_conduit_cluster": {},
    "unique_per_spell_space": {},
    "managed_spell_quantity": {
        "managed_spell_mode": "queue", "managed_spell_limit": 1, "managed_spell_timeout_seconds": 2,
    },
}


@pytest.mark.parametrize("above", ["many", "unique_per_spell_space"])
@pytest.mark.parametrize("life", list(LIVES))
def test_an_open_contract_is_refused_in_every_lifetime_and_leaves_nothing_behind(life: str, above: str) -> None:
    """
    No place of a pool is taken, and no object is kept: once the provider is there, the same meld builds on it. The
    class at the top lives for one meld, or as long as a SpellSpace.
    """
    chain = Chain(f"life-{life}-{above}", ByContract={"existence": life, **LIVES[life]}, Top={"existence": above})
    root = chain.root("root", *Chain.CLASSES)
    if life == "unique_per_conduit_cluster":
        cloud = root.get_conduit_cloud()
        cloud.create_cluster("team")
        cloud.add_conduit_to_cluster(root, "team")
        cloud.get_cluster("team").elect_leader(root.id)
    in_a_space = "unique_per_spell_space" in (life, above)

    for _ in range(3):
        with root.enter_spellspace() if in_a_space else nullcontext(root) as scope:
            refused(lambda: scope.meld("Top"))
    assert chain.built == []
    chain.fill(root)

    with root.enter_spellspace() if in_a_space else nullcontext(root) as scope:
        assert isinstance(thing_of(scope.meld("Top")), chain.classes["Thing"])


# --- other shapes -----------------------------------------------------------------------------------------------------
class Nowhere:
    """A type that nobody binds."""


def mixed_classes(label: str) -> List[type]:
    """
    Make two things to lend, and a class that takes both by contract, and a third by its type.

    Args:
        label: A value of each class, so that no two tests bind the same code.

    Returns:
        List[type]: First, Second and Mixed.
    """

    class First:
        """Lent."""

        world = label

    class Second:
        """Lent as well."""

        world = label

    class Mixed:
        """Takes both by contract, and what nobody binds by its type."""

        world = label

        def __init__(
                self,
                typed: Nowhere,
                first: object = SpellContract(spell=First),
                second: object = SpellContract(spell=Second),
        ) -> None:
            """Keep them."""
            self.typed, self.first, self.second = typed, first, second

    return [First, Second, Mixed]


def test_the_error_lists_every_missing_input_and_no_filled_one() -> None:
    """Contracts and types that are missing stand side by side, in the order of the signature."""
    first, second, mixed = mixed_classes("mixed")
    book = new_book("mixed")
    book.bind(spell=mixed, existence="many")
    root = book.conjure(dynamic=True, name="root")
    lending = new_book("mixed")
    for thing in (first, second):
        lending.bind(spell=thing, existence="many", permissions="create")
    lender = lending.conjure(dynamic=True, name="lender")
    value = Handed()

    assert refused(lambda: root.meld("Mixed")).unresolved_params == ("typed", "first", "second")
    pull(root, lender, "First")
    only_contracts = refused(lambda: root.meld("Mixed", override={"typed": value}))
    assert only_contracts.unresolved_params == ("second",)
    assert "second is left open by its SpellContract(" in str(only_contracts)
    pull(root, lender, "Second")

    made = root.meld("Mixed", override={"typed": value})
    assert (made.typed, type(made.first), type(made.second)) == (value, first, second)


def test_a_function_with_an_open_contract_is_not_called() -> None:
    """A function that makes an object asks for its contract like a constructor."""
    chain = Chain("function")
    calls: List[object] = []

    def make_report(thing: object = SpellContract(spell=chain.classes["Thing"])) -> object:
        """Write down what came."""
        calls.append(thing)
        return Handed()

    book = new_book("function")
    book.bind(spell=make_report, existence="unique")
    root = book.conjure(dynamic=True, name="root")

    refused(lambda: root.meld("make_report"))
    assert calls == []
    chain.fill(root)
    root.meld("make_report")

    assert [type(thing) for thing in calls] == [chain.classes["Thing"]]


def test_a_collection_asks_for_the_contracts_of_its_members() -> None:
    """One member with a hole holds up the whole list, until the hole is filled."""
    chain = Chain("collection")

    class Part(Protocol):
        """What the members are bound under."""

    class Whole:
        """Takes all parts."""

        def __init__(self, parts: list[Part]) -> None:
            """Keep them."""
            self.parts = parts

    book = new_book("collection")
    book.bind(spell=chain.classes["ByContract"], spellframe=Part, existence="many")
    book.bind(spell=Whole, existence="many")
    root = book.conjure(dynamic=True, name="root")

    refused(lambda: root.meld("Whole"))
    chain.fill(root)

    assert [type(thing_of(part)) for part in root.meld("Whole").parts] == [chain.classes["Thing"]]


# --- whose contract it is ---------------------------------------------------------------------------------------------
def borrowing(chain: Chain, *lent: str) -> Dict[str, Conduit]:
    """
    Make a root that owns ByContract and Above, and one that has borrowed some of it and owns what's left.

    Args:
        chain: The world.
        *lent: What the second root borrows.

    Returns:
        Dict[str, Conduit]: "owner" and "borrower".
    """
    owned = [name for name in Chain.CLASSES if name in lent] or ["ByContract"]
    owner = chain.root("owner", *owned)
    borrower = chain.root("borrower")
    for name in lent:
        pull(borrower, owner, name)
    chain.bind(borrower, *(name for name in Chain.CLASSES if name not in lent))
    return {"owner": owner, "borrower": borrower}


@pytest.mark.parametrize("lent", [("ByContract",), ("ByContract", "Above")], ids=["one_step_below", "two_steps_below"])
def test_a_class_above_a_borrowed_one_asks_its_own_spellbook(lent: tuple) -> None:
    """
    Whoever builds on a borrowed class needs what that class asks for in its own Spellbook, and gets it there without a
    check: with its provider it's built, and without it, refused again.
    """
    chain = Chain(f"borrowed-{len(lent)}")
    roots = borrowing(chain, *lent)
    borrower = roots["borrower"]

    assert "is contracted to the Spellbook of Top" in str(refused(lambda: borrower.meld("Top")))
    chain.built.clear()
    lender = chain.fill(borrower)
    assert isinstance(thing_of(borrower.meld("Top")), chain.classes["Thing"])
    chain.open_again(borrower, lender)
    refused(lambda: borrower.meld("Top"))
    pull(borrower, lender, "Thing")

    assert isinstance(thing_of(borrower.meld("Top")), chain.classes["Thing"])


def test_a_borrowed_class_that_is_melded_by_itself_asks_the_spellbook_that_owns_it() -> None:
    """
    It has one plan for everybody. So the owner's provider counts for it, and the borrower's doesn't. The borrower
    builds it once it holds that provider too (GitHub #602).
    """
    chain = Chain("by-itself")
    roots = borrowing(chain, "ByContract")
    owner, borrower = roots["owner"], roots["borrower"]
    lender = chain.fill(borrower)

    assert "is contracted to the Spellbook of ByContract" in str(refused(lambda: borrower.meld("ByContract")))
    assert isinstance(thing_of(borrower.meld("Top")), chain.classes["Thing"])
    chain.open_again(borrower, lender)
    pull(owner, lender, "Thing")

    refused(lambda: borrower.meld("Top"))
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld("ByContract")
    pull(borrower, lender, "Thing")

    assert isinstance(thing_of(borrower.meld("ByContract")), chain.classes["Thing"])


def test_a_borrowers_provider_leaves_the_owners_plans_alone() -> None:
    """The owner's own class above ByContract, and its verdict, stay as they were."""
    chain = Chain("alone")
    roots = borrowing(chain, "ByContract")
    owner, borrower = roots["owner"], roots["borrower"]
    chain.classes["Beside"] = type("Beside", (chain.classes["Above"],), {"world": "alone", "__module__": __name__})
    lender = chain.fill(owner)
    chain.bind(owner, "Beside")
    assert isinstance(thing_of(owner.meld("Beside")), chain.classes["Thing"])
    states = owner._spellbook._spell_system_states

    def verdicts() -> Dict[str, Any]:
        """Read the verdict of each class that the owner has."""
        return {index.id: states.get_by_index_id(index.id).validity for index in owner._spellbook._spells}

    before = verdicts()

    pull(borrower, lender, "Thing")

    assert verdicts() == before
    assert isinstance(thing_of(borrower.meld("Top")), chain.classes["Thing"])


# --- beside a whole check ---------------------------------------------------------------------------------------------
def test_a_meld_beside_a_check_of_the_class_below_is_refused_too(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    The check holds ByContract, whose provider was just given back, while another thread melds Top, which is built on
    it: the meld builds nothing and is refused, before the check ends or after it (GitHub #531).
    """
    chain = Chain("beside")
    root = chain.root("root", *Chain.CLASSES)
    lender = chain.fill(root)
    root.meld("Top")
    chain.open_again(root, lender)
    built_before = list(chain.built)
    holding: List[bool] = []
    go_on: List[bool] = []
    original = Spellbook._run_resolution_phases_for_target_spell

    def held(book: Spellbook, conduit_id: str, spell: Spell) -> object:
        """Stop the check at ByContract until the meld above it has had its turn."""
        if spell.spell_name == "ByContract" and not go_on:
            holding.append(True)
            wait_until(lambda: bool(go_on), "the meld beside the check")
        return original(book, conduit_id, spell)

    monkeypatch.setattr(Spellbook, "_run_resolution_phases_for_target_spell", held)
    with Threads() as threads:
        threads.start(root.validate_resolution, "check")
        wait_until(lambda: bool(holding), "the check to reach ByContract")
        meld = threads.start(lambda: refused(lambda: root.meld("Top")), "meld")
        meld.join(0.5)
        go_on.append(True)

    assert chain.built == built_before
    refused(lambda: root.meld("Top"))
