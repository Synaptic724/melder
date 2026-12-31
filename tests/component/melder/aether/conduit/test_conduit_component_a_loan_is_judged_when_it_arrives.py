"""
Component tests: a borrowed class is judged for the borrower when its loan commits (GitHub #592).

Until #592 the borrower had no verdict for a loan it never melded, which kept its Book's flag up: every warm meld of
that Book took the checking path until the loan was melded or checked. Each way a loan arrives is covered: by spell, by
index, by borrowing all, through a sharing cluster, by the lender's notch and by the lender's late bind. A loan that
can't be built in its lender's Book is refused with its reasons at its meld, and the loan itself raises nothing. A
loan is judged when it arrives only if it is compiled and the borrower holds all it is built on; otherwise its first
meld judges it, and a check of the borrower reports it as before.
"""

import threading
from collections.abc import Callable, Iterator
from typing import Any, ClassVar, Dict, List, Optional, Protocol, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.meld import Meld
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Lent:
    """A class that a lender lends, with nothing to build it from."""


class Part:
    """What NeedsPart takes."""


class NeedsPart:
    """A lent class that needs a part."""

    def __init__(self, part: Part) -> None:
        """
        Keep the part.

        Args:
            part: The part.
        """
        self.part = part


class Greeter(Protocol):
    """The contract the two versions of an index provide."""


class English:
    """The first version of the lent index."""


class French:
    """The version the lender notches to."""


class Own:
    """A class of the borrower's own."""


class Late:
    """A class the lender binds after the borrower borrowed all."""


class Base:
    """The part that both sides of the diamond take."""


class Left:
    """One side of the diamond."""

    def __init__(self, base: Base) -> None:
        """
        Keep the base.

        Args:
            base: The base.
        """
        self.base = base


class Right:
    """The other side of the diamond."""

    def __init__(self, base: Base) -> None:
        """
        Keep the base.

        Args:
            base: The base.
        """
        self.base = base


class Top:
    """A class whose two parts share one part."""

    def __init__(self, left: Left, right: Right) -> None:
        """
        Keep both sides.

        Args:
            left: One side.
            right: The other.
        """
        self.left = left
        self.right = right


class Counted:
    """A lent class that counts how often it is built."""

    built: ClassVar[int] = 0

    def __init__(self) -> None:
        """Count this build."""
        Counted.built += 1


def _reset_aether() -> None:
    """Install a fresh Aether singleton for Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """
    Give each test its own Aether.

    Yields:
        None.
    """
    _reset_aether()
    yield
    _reset_aether()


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


def _pair(frame: str, lender_book: Spellbook) -> Tuple[Conduit, Conduit]:
    """
    Conjure the lender's root and a borrower with a class of its own, and link them.

    Args:
        frame: The frame of both Books.
        lender_book: The lender's Book, bound and not conjured.

    Returns:
        Tuple[Conduit, Conduit]: The lender's root and the borrower's.
    """
    lender = lender_book.conjure(dynamic=True, name=f"{frame}-lender")
    borrower_book = Spellbook(aetheric_frame=frame)
    borrower_book.bind(spell=Own, existence=Existence.many)
    borrower = borrower_book.conjure(dynamic=True, name=f"{frame}-borrower")
    assert lender.link(borrower)
    return lender, borrower


def _loan(borrower: Conduit, lender: Conduit, lent_id: str, way: str) -> None:
    """
    Lend one class to the borrower the way named.

    Args:
        borrower: The borrowing root.
        lender: The lending root.
        lent_id: The lent class's spell_id.
        way: "a spell", "an index", "borrow all" or "a cluster".
    """
    if way == "a spell":
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")
    elif way == "an index":
        index = lender._spellbook.find_spell_by_spell_id(lent_id).spell_index
        borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    elif way == "borrow all":
        borrower.borrow_all_indexes(conduit=lender)
    else:
        cloud = lender.get_conduit_cloud()
        cloud.create_cluster("team", share_everything=True)
        cloud.add_conduit_to_cluster(lender, "team")
        cloud.add_conduit_to_cluster(borrower, "team")


def _passes(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """
    Note every resolution pass (phases 5-11) by the spell it resolves.

    Args:
        monkeypatch: The test's patcher.

    Returns:
        List[str]: The spell names, in order.
    """
    passes: List[str] = []
    real = Spellbook._run_resolution_phases_for_target_spell

    def counting(book: Spellbook, conduit_id: str, spell: Spell) -> object:
        """Note the spell, then run its pass."""
        passes.append(spell.spell_name)
        return real(book, conduit_id, spell)

    monkeypatch.setattr(Spellbook, "_run_resolution_phases_for_target_spell", counting)
    return passes


def _hold_the_judging(monkeypatch: pytest.MonkeyPatch) -> Tuple[threading.Event, threading.Event]:
    """
    Hold the judging of Lent on the thread named "linker", inside the judging's holds.

    Args:
        monkeypatch: The test's patcher.

    Returns:
        Tuple[threading.Event, threading.Event]: Set when the judging is on Lent; set it to let the judging go on.
    """
    at_loan = threading.Event()
    release = threading.Event()
    real = Meld._ensure_lineage_resolvable

    def held(meld: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """Wait on Lent for the test, then judge."""
        if threading.current_thread().name == "linker" and spell.spell_name == "Lent":
            at_loan.set()
            release.wait(10)
        real(meld, spell, override_map)

    monkeypatch.setattr(Meld, "_ensure_lineage_resolvable", held)
    return at_loan, release


def _started(name: str, job: Callable[[], object], errors: List[BaseException]) -> threading.Thread:
    """
    Run a job on a thread of its own, keeping what it raises.

    Args:
        name: The thread's name.
        job: What to run.
        errors: Gets what the job raises.

    Returns:
        threading.Thread: The started thread.
    """

    def run() -> None:
        """Run the job."""
        try:
            job()
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=run, name=name, daemon=True)
    thread.start()
    return thread


def _verdict(borrower: Conduit, spell_id: str) -> SpellValidity:
    """
    Return the borrower's verdict for a spell.

    Args:
        borrower: The borrowing root.
        spell_id: The spell.

    Returns:
        SpellValidity: The verdict; unknown when there is none.
    """
    state = borrower.get_resolution_state()
    return SpellValidity.unknown if state is None else state.get_spell_validity(spell_id) or SpellValidity.unknown


@pytest.mark.parametrize("way", ["a spell", "an index", "borrow all"])
def test_592_a_loan_is_judged_once_it_is_made(way: str) -> None:
    """A loan the borrower never melds has its verdict as soon as the call returns."""
    lender_book = _book("loan-once")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-once", lender_book)

    if way == "a spell":
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")
    elif way == "an index":
        index = lender_book.find_spell_by_spell_id(lent_id).spell_index
        borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    else:
        borrower.borrow_all_indexes(conduit=lender)

    assert _verdict(borrower, lent_id) is SpellValidity.valid


def test_592_a_loan_in_a_link_transaction_is_judged_when_it_commits() -> None:
    """Inside the transaction nothing is judged; once it has committed, the loan is."""
    lender_book = _book("loan-commit")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-commit", lender_book)

    with borrower.transaction("link", conduits=[borrower, lender]):
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")
        inside = _verdict(borrower, lent_id)

    assert inside is not SpellValidity.valid
    assert _verdict(borrower, lent_id) is SpellValidity.valid


def test_592_a_sharing_cluster_judges_what_a_member_takes_in() -> None:
    """A conduit that joins a sharing cluster has verdicts for what it takes."""
    lender_book = _book("loan-cluster")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender = lender_book.conjure(dynamic=True, name="loan-cluster-a")
    borrower_book = Spellbook(aetheric_frame="loan-cluster")
    borrower_book.bind(spell=Own, existence=Existence.many)
    borrower = borrower_book.conjure(dynamic=True, name="loan-cluster-b")
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team", share_everything=True)
    cloud.add_conduit_to_cluster(lender, "team")

    cloud.add_conduit_to_cluster(borrower, "team")

    assert _verdict(borrower, lent_id) is SpellValidity.valid


def test_592_the_version_a_lender_notches_to_is_judged_for_its_borrower() -> None:
    """A borrower of the index gets a verdict for the version that the notch brings."""
    lender_book = _book("loan-notch")
    english_id = lender_book.bind(spell=English, spellframe=Greeter, binding_name="greeter",
                                  existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-notch", lender_book)
    index = lender_book.find_spell_by_spell_id(english_id).spell_index
    borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    french_id = lender.bind_inactive(spell=French, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                     existence=Existence.many, permissions="create")

    lender.notch_spell(spell_index=index, spell_id=french_id)

    assert _verdict(borrower, french_id) is SpellValidity.valid


def test_592_a_lenders_late_bind_is_judged_for_who_borrows_all() -> None:
    """What the lender binds later arrives in a borrower of everything already judged."""
    lender_book = _book("loan-late")
    lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-late", lender_book)
    borrower.borrow_all_indexes(conduit=lender)

    late_id = lender.bind(spell=Late, existence=Existence.many, permissions="create")

    assert _verdict(borrower, late_id) is SpellValidity.valid


def test_592_a_loan_its_lender_cannot_build_is_refused_at_its_meld_and_judged_again_when_it_can() -> None:
    """A loan that fails in its lender's Book is refused with its reason, without the loan raising; then judged anew."""
    lender_book = _book("loan-broken")
    framed_id = lender_book.bind(spell=Part, spellframe="spectrum", binding_name="Part", existence=Existence.many,
                                 permissions="create")
    lender, borrower = _pair("loan-broken", lender_book)
    with pytest.raises(SpellbookValidationError):
        lender.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    needs_id, _bound = lender_book.ensure_bound(spell=NeedsPart, existence=Existence.many, permissions="create")

    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions="create")

    assert _verdict(borrower, needs_id) is not SpellValidity.valid
    with pytest.raises(SpellbookValidationError, match="NeedsPart"):
        borrower.meld(NeedsPart)

    lender.cleanup_spell(spell_id=framed_id)
    part_id = lender.bind(spell=Part, existence=Existence.many, permissions="create")
    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender)

    assert isinstance(borrower.meld(NeedsPart).part, Part)
    assert _verdict(borrower, needs_id) is SpellValidity.valid


def _needs_part(frame: str) -> Tuple[Conduit, Conduit, str, str]:
    """
    Link a borrower to a lender of Part and NeedsPart, lending neither yet.

    Args:
        frame: The frame of both Books.

    Returns:
        Tuple[Conduit, Conduit, str, str]: The lender's root, the borrower's, and the ids of Part and NeedsPart.
    """
    lender_book = _book(frame)
    part_id = lender_book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = lender_book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender, borrower = _pair(frame, lender_book)
    return lender, borrower, part_id, needs_id


def test_592_a_loan_whose_part_the_borrower_lacks_is_left_for_its_meld() -> None:
    """A class lent without its part isn't judged at the loan; its meld refuses it until the part is lent (#602)."""
    lender, borrower, part_id, needs_id = _needs_part("loan-part")

    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions="create", link_dependencies=False)

    assert _verdict(borrower, needs_id) is not SpellValidity.valid
    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.meld(NeedsPart)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender, permissions="create")

    assert isinstance(borrower.meld(NeedsPart).part, Part)
    assert _verdict(borrower, needs_id) is SpellValidity.valid


def test_592_a_check_of_a_borrower_that_lacks_a_part_reports_it_as_before() -> None:
    """A check of the borrower still judges the loan against the borrower's Book, as it did before the loan was."""
    lender, borrower, _part_id, needs_id = _needs_part("loan-checked")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions="create", link_dependencies=False)

    with pytest.raises(SpellbookValidationError, match="not visible"):
        borrower.validate_resolution()


@pytest.mark.parametrize("order", ["part first", "part last"])
def test_592_a_loan_is_judged_once_the_borrower_holds_its_part(order: str) -> None:
    """With the part lent too, before or after, the class is judged, checks pass and it builds."""
    lender, borrower, part_id, needs_id = _needs_part("loan-held")
    lent = [part_id, needs_id] if order == "part first" else [needs_id, part_id]

    for spell_id in lent:
        borrower.add_spell_to_contract(spell_id=spell_id, conduit=lender, permissions="create")

    assert _verdict(borrower, needs_id) is SpellValidity.valid
    borrower.validate_resolution()
    assert isinstance(borrower.meld(NeedsPart).part, Part)


@pytest.mark.parametrize("way", ["a spell", "an index", "borrow all", "a cluster"])
def test_592_a_class_borrowed_and_never_melded_leaves_the_borrowers_melds_unchecked(
        way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The symptom: a warm meld of the borrower's own class doesn't take the checking path after an unused loan."""
    lender_book = _book("loan-warm")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-warm", lender_book)
    borrower.meld(Own)
    _loan(borrower, lender, lent_id, way)
    checked: List[str] = []
    real = Meld._ensure_lineage_resolvable

    def counting(meld: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """Note a meld that takes the checking path."""
        checked.append(spell.spell_name)
        real(meld, spell, override_map)

    monkeypatch.setattr(Meld, "_ensure_lineage_resolvable", counting)

    borrower.meld(Own)
    borrower.meld(Own)

    assert checked == []


def test_592_judging_a_loan_builds_nothing() -> None:
    """A loan is judged without a single object of it being made."""
    Counted.built = 0
    lender_book = _book("loan-builds")
    lent_id = lender_book.bind(spell=Counted, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-builds", lender_book)

    borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")

    assert _verdict(borrower, lent_id) is SpellValidity.valid
    assert Counted.built == 0


def test_592_a_judged_loan_melds_without_a_pass_also_from_a_lesser(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first meld of a loan uses the verdict it got on arrival, from the root and from a lesser of it."""
    lender_book = _book("loan-first")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-first", lender_book)
    borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")
    passes = _passes(monkeypatch)

    assert isinstance(borrower.meld(Lent), Lent)
    assert isinstance(borrower.create_lesser_conduit().meld(Lent), Lent)
    assert passes == []


def test_592_two_conduits_that_lend_each_other_judge_without_waiting_for_each_other() -> None:
    """Loans made both ways at once are both judged; neither judging holds what the other needs."""
    first_book = _book("loan-mutual")
    first_id = first_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    second_book = Spellbook(aetheric_frame="loan-mutual")
    second_id = second_book.bind(spell=Own, existence=Existence.many, permissions="create")
    first = first_book.conjure(dynamic=True, name="loan-mutual-a")
    second = second_book.conjure(dynamic=True, name="loan-mutual-b")
    assert first.link(second)
    errors: List[BaseException] = []

    takes_second = _started("first", lambda: first.add_spell_to_contract(
        spell_id=second_id, conduit=second, permissions="create"), errors)
    takes_first = _started("second", lambda: second.add_spell_to_contract(
        spell_id=first_id, conduit=first, permissions="create"), errors)
    takes_second.join(20)
    takes_first.join(20)

    assert not takes_second.is_alive() and not takes_first.is_alive()
    assert errors == []
    assert _verdict(first, second_id) is SpellValidity.valid
    assert _verdict(second, first_id) is SpellValidity.valid


@pytest.mark.parametrize("gone", ["the borrower", "the lender"])
def test_592_a_shutdown_while_a_loan_is_judged_fails_nothing(gone: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A conduit that ends while its loan is judged leaves the call that made the loan unharmed."""
    lender_book = _book("loan-gone")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-gone", lender_book)
    monkeypatch.setattr(Conduit, "_TEARDOWN_DRAIN_SECONDS", 0.05)
    at_loan, release = _hold_the_judging(monkeypatch)
    errors: List[BaseException] = []
    linker = _started("linker", lambda: borrower.add_spell_to_contract(
        spell_id=lent_id, conduit=lender, permissions="create"), errors)
    assert at_loan.wait(10), "the judging never reached Lent"

    (borrower if gone == "the borrower" else lender).cleanup()
    release.set()
    linker.join(20)

    assert not linker.is_alive()
    assert errors == []


@pytest.mark.parametrize("change", ["a notch", "a transfer"])
def test_592_a_lenders_change_waits_until_its_loan_is_judged(change: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A lender's notch or transfer made while its loan is judged waits for the judging, then goes through."""
    lender_book = _book("loan-wait")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    english_id = lender_book.bind(spell=English, spellframe=Greeter, binding_name="greeter",
                                  existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-wait", lender_book)
    index = lender_book.find_spell_by_spell_id(english_id).spell_index
    french_id = lender.bind_inactive(spell=French, spell_index=index, spellframe=Greeter, binding_name="greeter",
                                     existence=Existence.many, permissions="create")
    target = Spellbook(aetheric_frame="loan-wait").conjure(dynamic=True, name="loan-wait-target")
    assert lender.link(target)
    at_loan, release = _hold_the_judging(monkeypatch)
    errors: List[BaseException] = []
    linker = _started("linker", lambda: borrower.add_spell_to_contract(
        spell_id=lent_id, conduit=lender, permissions="create"), errors)
    assert at_loan.wait(10), "the judging never reached Lent"

    if change == "a notch":
        changer = _started("changer", lambda: lender.notch_spell(spell_index=index, spell_id=french_id), errors)
    else:
        changer = _started("changer", lambda: lender.transfer_spell_ownership(
            spell=english_id, target_conduit=target), errors)
    changer.join(0.5)
    waited = changer.is_alive()
    release.set()
    linker.join(20)
    changer.join(20)

    assert waited, f"{change} did not wait for the judging"
    assert not linker.is_alive() and not changer.is_alive()
    assert errors == []
    assert _verdict(borrower, lent_id) is SpellValidity.valid


@pytest.mark.parametrize("fault", ["the pass fails", "a late bind is open", "the meld refuses it"])
def test_592_a_loan_that_cannot_be_judged_stays_owed_and_the_loan_stands(
        fault: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A judging that fails doesn't fail the call that lent; the loan is judged by its first meld."""
    lender_book = _book("loan-fault")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-fault", lender_book)

    def failing(meld: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """Fail the judging of the loan."""
        if fault == "the pass fails":
            raise PhaseExecutionError("root_blueprints_local", [ValueError("broken on purpose")])
        if fault == "the meld refuses it":
            raise SpellbookValidationError([spell])
        raise MeldExecutionError(spell_id=spell.spell_id, spell_name=spell.spell_name, message="late bind open",
                                 late_bind_open=True)

    with monkeypatch.context() as patched:
        patched.setattr(Meld, "_ensure_lineage_resolvable", failing)
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")

    assert _verdict(borrower, lent_id) is not SpellValidity.valid
    assert isinstance(borrower.meld(Lent), Lent)
    assert _verdict(borrower, lent_id) is SpellValidity.valid


@pytest.mark.parametrize("error", [RuntimeError, AttributeError, MeldExecutionError])
def test_592_an_unexplained_fault_while_judging_is_raised(
        error: type, monkeypatch: pytest.MonkeyPatch) -> None:
    """A fault that no shutdown or cut link explains isn't swallowed by the judging."""
    lender_book = _book("loan-raise")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-raise", lender_book)

    def failing(meld: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """Fail in a way no departure or late bind explains."""
        if error is MeldExecutionError:
            raise MeldExecutionError(spell_id=spell.spell_id, spell_name=spell.spell_name,
                                     message="broken on purpose")
        raise error("broken on purpose")

    monkeypatch.setattr(Meld, "_ensure_lineage_resolvable", failing)

    with pytest.raises(error, match="on purpose"):
        borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")


@pytest.mark.parametrize("waiting", ["the lent class", "its part"])
def test_592_a_loan_that_waits_to_be_compiled_is_left_for_its_meld(
        waiting: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Judging compiles nothing: a loan whose class or part a change left to recompile is judged by its first meld."""
    lender_book = _book("loan-stale")
    part_id = lender_book.bind(spell=Part, existence=Existence.many, permissions="create")
    needs_id = lender_book.bind(spell=NeedsPart, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-stale", lender_book)
    stale = lender_book.find_spell_by_spell_id(needs_id if waiting == "the lent class" else part_id)
    stale.invalidate_spell()
    passes = _passes(monkeypatch)

    borrower.add_spell_to_contract(spell_id=part_id, conduit=lender, permissions="create")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions="create")

    assert "NeedsPart" not in passes
    assert stale.system_state.validity is SpellValidity.gated
    assert _verdict(borrower, needs_id) is not SpellValidity.valid
    assert isinstance(borrower.meld(NeedsPart).part, Part)


def test_592_borrowing_all_of_a_class_and_its_part_leaves_the_borrowers_melds_unchecked(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """The symptom with a part: borrowing everything judges the class and its part, so own melds stay unchecked."""
    lender, borrower, _part_id, needs_id = _needs_part("loan-warm-parts")
    borrower.meld(Own)
    borrower.borrow_all_indexes(conduit=lender)
    checked: List[str] = []
    real = Meld._ensure_lineage_resolvable

    def counting(meld: Meld, spell: Spell, override_map: Optional[Dict[str, Any]] = None) -> None:
        """Note a meld that takes the checking path."""
        checked.append(spell.spell_name)
        real(meld, spell, override_map)

    monkeypatch.setattr(Meld, "_ensure_lineage_resolvable", counting)

    borrower.meld(Own)

    assert checked == []
    assert _verdict(borrower, needs_id) is SpellValidity.valid


def test_592_a_spell_cleaned_up_while_the_loans_are_gathered_fails_nothing(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """A lender's cleanup of an owed loan, beside a new loan, leaves the call that made the new loan unharmed."""
    lender, borrower, _part_id, needs_id = _needs_part("loan-cleanup")
    lent_id = lender.bind(spell=Lent, existence=Existence.many, permissions="create")
    borrower.add_spell_to_contract(spell_id=needs_id, conduit=lender, permissions="create")
    gathered = threading.Event()
    release = threading.Event()
    real = Conduit._classes_owed_a_check

    def held(conduit: Conduit, spellbook: Spellbook, conduit_id: str, *, borrowed_only: bool = False) -> List[Spell]:
        """Hold the linker once it has read its loans."""
        loans = real(conduit, spellbook, conduit_id, borrowed_only=borrowed_only)
        if threading.current_thread().name == "linker" and not gathered.is_set():
            gathered.set()
            release.wait(10)
        return loans

    monkeypatch.setattr(Conduit, "_classes_owed_a_check", held)
    errors: List[BaseException] = []
    linker = _started("linker", lambda: borrower.add_spell_to_contract(
        spell_id=lent_id, conduit=lender, permissions="create"), errors)
    assert gathered.wait(10), "the linker never read its loans"

    cleaner = _started("cleaner", lambda: lender.cleanup_spell(spell_id=needs_id), errors)
    # A cleanup that doesn't wait for the read is done by now; one that waits is let through by the release.
    cleaner.join(0.5)
    release.set()
    cleaner.join(20)
    linker.join(20)

    assert not linker.is_alive() and not cleaner.is_alive()
    assert errors == []
    assert _verdict(borrower, lent_id) is SpellValidity.valid


def test_592_a_diamond_of_parts_borrowed_whole_is_judged() -> None:
    """A class whose parts share a part is judged once everything is held, and builds."""
    lender_book = _book("loan-diamond")
    for part in (Base, Left, Right):
        lender_book.bind(spell=part, existence=Existence.many, permissions="create")
    top_id = lender_book.bind(spell=Top, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-diamond", lender_book)

    borrower.borrow_all_indexes(conduit=lender)

    assert _verdict(borrower, top_id) is SpellValidity.valid
    assert isinstance(borrower.meld(Top).left.base, Base)


def test_592_a_loan_owed_a_deferred_compile_gets_it_when_judged() -> None:
    """A borrowed class that was invalidated and recompiled by its lender's check is judged with its deferred lane."""
    lender_book = _book("loan-deferred")
    lent_id = lender_book.bind(spell=Lent, existence=Existence.many, permissions="create")
    lender, borrower = _pair("loan-deferred", lender_book)
    lent = lender_book.find_spell_by_spell_id(lent_id)
    lent.invalidate_spell()
    lender.validate_resolution()

    borrower.add_spell_to_contract(spell_id=lent_id, conduit=lender, permissions="create")

    assert _verdict(borrower, lent_id) is SpellValidity.valid
    assert lent.resolution_required is False
    assert isinstance(borrower.meld(Lent), Lent)
