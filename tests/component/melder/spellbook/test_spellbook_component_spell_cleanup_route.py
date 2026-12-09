"""
Component tests: one clean route retires a spell (spell_cleanup_route_2026_11_30, 0.2.8318; #343, items C1-C3 of
#209).

`Conduit.cleanup_spell` is the agents' way in and `Spellbook.cleanup_spell` the Book's, through the root conduit once
the Book is conjured; a direct `Spell.cleanup()` enters the same route. Every lineage end - the last version of an
index retired, active or parked, or an index a fold or a move emptied - runs `Spellbook._destroy_spell_index`.

- C1: the frame keeps its live link to a Book's spell ids from conjure to the root's teardown. Through 0.2.8317 the
  removal of a Book's last spell dropped the link, so the spell ids the Book bound afterwards were invisible to every
  duplicate check that reads it: another Book's bind in the same frame, a Book's bind in another frame under
  process-wide spell ids, and a second Book's conjure. The root's teardown now drops the root's whole frame entry,
  which it left behind when the Book listed no index.
- C2: an index that ends takes its creation gate with it. Through 0.2.8317 a gate stayed in the frame controller's
  registry for every index that a `cleanup_spell`, a post-conjure `bind_inactive`'s fold or an index move ended.
- C3: a version moved between indexes is admitted on its new index's gate. Through 0.2.8317 a version kept the gate
  of the index its owner stamp found, so a staged, merged or split version notched active was admitted on a gate the
  rest of its index did not use.
- The route: a direct `Spell.cleanup()` is `cleanup_spell`. Through 0.2.8317 it released no contract, left
  index-link borrowers subscribed to a destroyed index, refused a parked version, and refused with texts of its own.
- The posture (the owner's decisions, 2026-11-30): a spell is retired one at a time only in a dynamic frame and only
  where a spell can be bound. An automatic frame, and a dynamic one that refuses binding (`disable_bind`, or
  `disable_all_transactions_after_conjure` once conjured), keep their spells until their Book goes - its cleanup, or
  the root conduit's teardown - so every way in refuses them and nothing changes. Through 0.2.8317 a direct
  `Spell.cleanup()` removed such a frame's spell, `cleanup_spell` refused an automatic frame's only at the
  invalidation, and the bind flags did not apply.

The registry reads (`_spell_registry`, `_spell_index_creation_gates`) are the state under test: a leaked frame entry
or gate has no other observable effect. (The frame's links to each Book's spell ids, `_selected_spell_registry`, left
with the spell-id registry at 0.2.8327, GitHub #361.)
"""

import re
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Callable, Iterator, List, Optional, Set, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization.creation_gate import CreationGate

from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
)


class _First:
    """The only spell of the Book a test empties."""


class _Second:
    """Bound by the emptied Book after its last spell went, then by another Book."""


class _ServiceA:
    """An index's active version, bound under spellframe 'service' and binding name 'a'."""


class _ServiceB:
    """A version staged on `_ServiceA`'s index, under the same binding."""


class _Solo:
    """The sole member of its own index."""


@pytest.fixture(autouse=True)
def reset_aether_singleton_for_spell_cleanup_route() -> Iterator[None]:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.
    Returns:
        Iterator[None]: Control returns to the test between the two resets.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _make_book(frame: str = "default", dynamic: bool = True) -> Spellbook:
    """
    Purpose:
        A Spellbook of `frame` in the dynamic (or the automatic) posture, with one phase worker.
    Args:
        frame (str): The aetheric frame the Book belongs to.
        dynamic (bool): True for the dynamic posture, False for the automatic one.
    Returns:
        Spellbook: The new, unconjured Book.
    """
    configuration = SpellbookConfiguration(frame)
    if dynamic:
        apply_dynamic_defaults_for_spellbook_configuration(configuration)
    else:
        apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _frame(name: str) -> AethericFrame:
    """
    Purpose:
        The live frame registered under `name`.
    Args:
        name (str): The frame name.
    Returns:
        AethericFrame: The frame.
    """
    return Spellbook._aether._aetheric_frames[name]


def _retire(book: Spellbook, root: Conduit, spell: Spell, door: str) -> None:
    """
    Purpose:
        Retire `spell` through one of the route's three ways in.
    Args:
        book (Spellbook): The owning Book.
        root (Conduit): The Book's root conduit.
        spell (Spell): The version to retire.
        door (str): "conduit" for `Conduit.cleanup_spell`, "book" for `Spellbook.cleanup_spell`, "direct" for a
            direct `Spell.cleanup()`.
    Returns:
        None.
    """
    if door == "conduit":
        root.cleanup_spell(spell=spell)
    elif door == "book":
        book.cleanup_spell(spell=spell)
    else:
        spell.cleanup()


def _service_world() -> Tuple[Spellbook, Conduit, SpellIndex, str]:
    """
    Purpose:
        A conjured Book whose only index holds `_ServiceA`, active.
    Returns:
        Tuple[Spellbook, Conduit, SpellIndex, str]: The Book, its root conduit, the index and `_ServiceA`'s spell_id.
    """
    book = _make_book()
    id_a = book.bind(
        spell=_ServiceA, existence=Existence.many, permissions="create", spellframe="service", binding_name="a",
    )
    root = book.conjure(dynamic=True, name="services")
    return book, root, book.find_spell_by_spell_id(id_a).spell_index, id_a


def _stage_b(root: Conduit, index: SpellIndex) -> str:
    """
    Purpose:
        Stage `_ServiceB` on `index` after conjure: bound on an index of its own, stamped there, folded onto `index`.
    Args:
        root (Conduit): The Book's root conduit.
        index (SpellIndex): `_ServiceA`'s index.
    Returns:
        str: `_ServiceB`'s spell_id.
    """
    return root.bind_inactive(
        spell=_ServiceB, spell_index=index, existence=Existence.many, permissions="create", spellframe="service",
        binding_name="a",
    )


def _gate_ids(root: Conduit) -> Set[str]:
    """
    Purpose:
        The index ids the frame's creation-gate controller holds a spell-index gate under.
    Args:
        root (Conduit): A root conduit of the frame.
    Returns:
        Set[str]: The registered index ids.
    """
    return set(root._creation_gate_controller._spell_index_creation_gates)


def _assert_meld_waits_for(gate: Optional[CreationGate], meld: Callable[[], object]) -> None:
    """
    Purpose:
        Prove a meld is admitted on `gate`: with the gate closed the meld waits, and it completes once it reopens.
    Contract:
        - One meld runs first with the gate open, so the version's context is built and the timed meld is a warm one
          that would return at once if it did not wait at this gate.
        - The timed meld runs on a worker thread; its result is read through the future, so a meld that failed
          raises its own error here, and one that never finishes raises TimeoutError.
    Args:
        gate (Optional[CreationGate]): The gate registered under the version's current index id.
        meld (Callable[[], object]): The meld of the version.
    Raises:
        AssertionError: When no gate is registered, or the meld did not wait.
        TimeoutError: When the meld does not finish within 30 seconds of the gate reopening.
        Exception: Whatever the meld raises.
    """
    assert gate is not None, "no creation gate is registered under the version's index"
    meld()
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        gate.close()
        pending = executor.submit(meld)
        _finished, unfinished = wait([pending], timeout=0.5)
        gate.open()
        pending.result(timeout=30)
    finally:
        executor.shutdown(wait=False)
    assert unfinished, "the meld did not wait at its index's closed gate: the version is admitted on another gate"


def _lender_world() -> Tuple[Spellbook, Spellbook, Conduit, Conduit, str, str, str]:
    """
    Purpose:
        A lender with `_ServiceA` active and `_ServiceB` parked on its index and `_Solo` alone in its own index, and a
        borrower linked to it with nothing contracted yet.
    Returns:
        Tuple: (lender_book, borrower_book, lender, borrower, id_a, id_b, id_solo).
    """
    lender_book = _make_book()
    borrower_book = _make_book()
    id_a = lender_book.bind(
        spell=_ServiceA, existence=Existence.unique, permissions="create", spellframe="service", binding_name="a",
    )
    id_solo = lender_book.bind(spell=_Solo, existence=Existence.unique, permissions="create", binding_name="solo")
    lender = lender_book.conjure(dynamic=True, name="lender")
    borrower = borrower_book.conjure(dynamic=True, name="borrower")
    index = lender_book.find_spell_by_spell_id(id_a).spell_index
    id_b = lender.bind_inactive(
        spell=_ServiceB, spell_index=index, existence=Existence.unique, permissions="create", spellframe="service",
        binding_name="a",
    )
    lender.link(borrower)
    return lender_book, borrower_book, lender, borrower, id_a, id_b, id_solo


def _link_index_of(lender_book: Spellbook, lender: Conduit, borrower: Conduit, spell_id: str) -> str:
    """
    Purpose:
        The borrower contracts the whole index of `spell_id`.
    Returns:
        str: The index's id.
    """
    index = lender_book.find_spell_by_spell_id(spell_id).spell_index
    with borrower.transaction("link", conduits=[borrower, lender]):
        assert borrower.add_index_to_contract(index=index, conduit=lender, permissions="create")
    return index.id


def _grant(lender_book: Spellbook, lender: Conduit, borrower: Conduit, spell_id: str) -> None:
    """
    Purpose:
        The borrower contracts one active version by its Spell (a version grant).
    Returns:
        None.
    """
    spell = lender_book.find_spell_by_spell_id(spell_id)
    with borrower.transaction("link", conduits=[borrower, lender]):
        assert borrower.add_spell_to_contract(spell=spell, conduit=lender, permissions="create")


def _borrowed(borrower_book: Spellbook, lender: Conduit) -> Tuple[List[str], List[str], List[str]]:
    """
    Purpose:
        What the borrower Book holds for the lender: active entries, parked entries and borrowed ids, by spell_id.
    Returns:
        Tuple[List[str], List[str], List[str]]: The three sorted id lists.
    """
    active = sorted(borrower_book._contracted_spells_by_id.get(lender._id, {}))
    parked = sorted(borrower_book._inactive_contracted_spells.get(lender._id, {}))
    ids = sorted(borrower_book._contracted_spell_ids.get(lender._id, set()))
    return active, parked, ids


# --- C1: the frame keeps an emptied Book's spell ids -------------------------------------------------------------


@pytest.mark.parametrize("door", ["conduit", "book", "direct"])
def test_an_emptied_books_later_spell_is_refused_to_another_book_of_its_frame(door: str) -> None:
    """
    Book A's last spell is retired, A binds `_Second`, and Book B of the same frame binding `_Second` too is refused
    as a duplicate. Through 0.2.8317 the retirement dropped the frame's link to A's ids and B's bind went through.
    """
    book_a = _make_book()
    root = book_a.conjure(dynamic=True, name="emptied")
    book_b = _make_book()
    try:
        first_id = book_a.bind(spell=_First, existence=Existence.many)
        _retire(book_a, root, book_a.find_spell_by_spell_id(first_id), door)
        book_a.bind(spell=_Second, existence=Existence.many)
        with pytest.raises(RuntimeError, match="Spell ID collision detected"):
            book_b.bind(spell=_Second, existence=Existence.many)
    finally:
        book_b.cleanup()
        root.cleanup()


def test_an_emptied_books_later_spell_is_refused_to_a_book_of_another_frame() -> None:
    """
    Under process-wide spell ids a Book of another frame binding the emptied Book's later spell is refused as a
    duplicate. Through 0.2.8317 the other frame's check read the dropped link and the bind went through.
    """
    book_a = _make_book()
    root_a = book_a.conjure(dynamic=True, name="emptied")
    book_c = _make_book("spell-cleanup-route-other")
    root_c = book_c.conjure(dynamic=True, name="other")
    try:
        first_id = book_a.bind(spell=_First, existence=Existence.many)
        root_a.cleanup_spell(spell=book_a.find_spell_by_spell_id(first_id))
        book_a.bind(spell=_Second, existence=Existence.many)
        with pytest.raises(RuntimeError, match="Spell ID collision detected"):
            book_c.bind(spell=_Second, existence=Existence.many)
    finally:
        root_c.cleanup()
        root_a.cleanup()


def test_an_emptied_book_is_refused_a_spell_an_unconjured_book_holds() -> None:
    """
    Book D binds `_Second` before its conjure, and the emptied Book A's bind of it is refused at once: D claimed the
    id at its bind (0.2.8327, GitHub #361), and D conjures with it. Through 0.2.8317 A's check read the dropped link;
    through 0.2.8326 A's bind went through and D's conjure was refused by its integrity check.
    """
    book_a = _make_book()
    root_a = book_a.conjure(dynamic=True, name="emptied")
    book_d = _make_book()
    try:
        first_id = book_a.bind(spell=_First, existence=Existence.many)
        root_a.cleanup_spell(spell=book_a.find_spell_by_spell_id(first_id))
        second_id = book_d.bind(spell=_Second, existence=Existence.many)
        with pytest.raises(RuntimeError, match="Spell ID collision detected"):
            book_a.bind(spell=_Second, existence=Existence.many)
        root_d = book_d.conjure(dynamic=True, name="second")
        assert root_d.get_spell_by_spell_id(second_id, "default") is not None
    finally:
        book_d.cleanup()
        root_a.cleanup()


@pytest.mark.parametrize("emptied", [False, True], ids=["never_bound", "emptied_by_cleanup_spell"])
def test_a_torn_down_root_leaves_no_frame_entry(emptied: bool) -> None:
    """
    A root's teardown takes the root's whole entry out of the frame's spell registry, whatever the Book still lists.
    Through 0.2.8317 it removed only the indexes the Book listed and skipped the call when the Book listed none.
    """
    book = _make_book()
    root = book.conjure(dynamic=True, name="torn-down")
    root_id = root._id
    frame = _frame("default")
    if emptied:
        solo_id = book.bind(spell=_Solo, existence=Existence.many)
        root.cleanup_spell(spell=book.find_spell_by_spell_id(solo_id))
    root.cleanup()
    assert root_id not in frame._spell_registry


# --- C2: an index that ends takes its creation gate ------------------------------------------------------------


@pytest.mark.parametrize("door", ["conduit", "book", "direct"])
def test_retiring_an_indexs_last_version_unregisters_its_gate(door: str) -> None:
    """The index the retirement of its sole member destroys leaves no gate registered under its id."""
    book = _make_book()
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    root = book.conjure(dynamic=True, name="gates")
    controller = root._creation_gate_controller
    try:
        solo = book.find_spell_by_spell_id(solo_id)
        index_id = solo.spell_index.id
        assert controller.get_spell_index_gate(index_id) is not None
        _retire(book, root, solo, door)
        assert controller.get_spell_index_gate(index_id) is None
    finally:
        root.cleanup()


def test_a_post_conjure_bind_inactive_leaves_no_gate_behind() -> None:
    """
    The index a post-conjure `bind_inactive` binds its version on, stamps it there and folds it away from leaves no
    gate behind. Through 0.2.8317 one gate stayed registered per staged version.
    """
    _book, root, index, _id_a = _service_world()
    try:
        before = _gate_ids(root)
        _stage_b(root, index)
        assert _gate_ids(root) == before
    finally:
        root.cleanup()


def test_an_index_move_that_empties_its_source_takes_the_sources_gate() -> None:
    """A version split out of its index and moved back: the index the move emptied leaves no gate behind."""
    book, root, index, _id_a = _service_world()
    try:
        before = _gate_ids(root)
        id_b = _stage_b(root, index)
        root.remove_from_spell_index(spell_id=id_b, source_index=index)
        root.add_to_spell_index(spell_id=id_b, target_index=index)
        assert book._get_owned_spell(id_b).spell_index is index
        assert _gate_ids(root) == before
    finally:
        root.cleanup()


def test_disposing_a_lone_parked_version_takes_its_indexs_gate() -> None:
    """A parked version alone in the index a split minted is disposed: that index leaves no gate behind."""
    book, root, index, _id_a = _service_world()
    try:
        before = _gate_ids(root)
        id_b = _stage_b(root, index)
        root.remove_from_spell_index(spell_id=id_b, source_index=index)
        root.cleanup_spell(spell=book._get_owned_spell(id_b))
        assert _gate_ids(root) == before
    finally:
        root.cleanup()


# --- C3: a moved version is admitted on its index's gate -------------------------------------------------------


def test_a_staged_version_notched_active_is_admitted_on_its_indexs_gate() -> None:
    """
    A version staged after conjure and notched active is admitted on the gate of the index it serves. Through
    0.2.8317 it was admitted on the gate of the index it was bound on and folded away from.
    """
    _book, root, index, _id_a = _service_world()
    try:
        id_b = _stage_b(root, index)
        root.notch_spell(spell_index=index, spell_id=id_b)
        gate = root._creation_gate_controller.get_spell_index_gate(index.id)
        _assert_meld_waits_for(gate, lambda: root.meld(spell_id=id_b))
    finally:
        root.cleanup()


def test_a_merged_version_notched_active_is_admitted_on_its_indexs_gate() -> None:
    """A version split out, moved back with `add_to_spell_index` and notched active is admitted on its index's gate."""
    _book, root, index, _id_a = _service_world()
    try:
        id_b = _stage_b(root, index)
        root.remove_from_spell_index(spell_id=id_b, source_index=index)
        root.add_to_spell_index(spell_id=id_b, target_index=index)
        root.notch_spell(spell_index=index, spell_id=id_b)
        gate = root._creation_gate_controller.get_spell_index_gate(index.id)
        _assert_meld_waits_for(gate, lambda: root.meld(spell_id=id_b))
    finally:
        root.cleanup()


def test_a_split_version_notched_active_is_admitted_on_its_new_indexs_gate() -> None:
    """
    A version split into an index of its own, notched active there once its old index's active version is retired,
    is admitted on its new index's gate. Through 0.2.8317 no gate was registered under the new index until a context
    build, and the version was admitted on the gate of the index it was bound on.
    """
    book, root, index, id_a = _service_world()
    try:
        id_b = _stage_b(root, index)
        root.remove_from_spell_index(spell_id=id_b, source_index=index)
        new_index = book._get_owned_spell(id_b).spell_index
        root.cleanup_spell(spell=book.find_spell_by_spell_id(id_a))
        root.notch_spell(spell_index=new_index, spell_id=id_b)
        gate = root._creation_gate_controller.get_spell_index_gate(new_index.id)
        _assert_meld_waits_for(gate, lambda: root.meld(spell_id=id_b))
    finally:
        root.cleanup()


# --- The route: a direct Spell.cleanup() is cleanup_spell -------------------------------------------------------


def test_a_direct_cleanup_of_a_sole_member_drops_its_index_link() -> None:
    """
    A direct cleanup of an index-linked sole member takes it out of the borrower and drops the borrower's link to
    the destroyed index. Through 0.2.8317 the borrower kept both.
    """
    lender_book, borrower_book, lender, borrower, _id_a, _id_b, id_solo = _lender_world()
    index_id = _link_index_of(lender_book, lender, borrower, id_solo)
    try:
        lender_book.find_spell_by_spell_id(id_solo).cleanup()
        assert _borrowed(borrower_book, lender) == ([], [], [])
        assert index_id not in borrower_book._contracted_indexes
    finally:
        borrower.cleanup()
        lender.cleanup()


def test_a_direct_cleanup_of_a_granted_sole_member_drops_the_grant() -> None:
    """A direct cleanup of a version granted to a borrower drops the grant. Through 0.2.8317 the borrower kept it."""
    lender_book, borrower_book, lender, borrower, _id_a, _id_b, id_solo = _lender_world()
    _grant(lender_book, lender, borrower, id_solo)
    try:
        assert _borrowed(borrower_book, lender)[0] == [id_solo]
        lender_book.find_spell_by_spell_id(id_solo).cleanup()
        assert _borrowed(borrower_book, lender) == ([], [], [])
    finally:
        borrower.cleanup()
        lender.cleanup()


def test_a_direct_cleanup_disposes_a_parked_version() -> None:
    """
    A direct cleanup of a parked version disposes it, as `cleanup_spell` does, and index-link borrowers drop it.
    Through 0.2.8317 it raised "Spellbook could not resolve the requested local spell." and kept the version.
    """
    lender_book, borrower_book, lender, borrower, id_a, id_b, _id_solo = _lender_world()
    _link_index_of(lender_book, lender, borrower, id_a)
    spell_b = lender_book._get_owned_spell(id_b)
    try:
        spell_b.cleanup()
        assert spell_b._cleaned
        assert lender_book._get_owned_spell(id_b) is None
        assert _borrowed(borrower_book, lender) == ([id_a], [], [id_a])
    finally:
        borrower.cleanup()
        lender.cleanup()


@pytest.mark.parametrize("door", ["conduit", "book", "direct"])
def test_an_automatic_frame_refuses_spell_cleanup_after_conjure(door: str) -> None:
    """
    After conjure an automatic frame refuses every way into the route, and the spell stays live and meldable: its
    spells go only with the root conduit's teardown. Through 0.2.8317 a direct cleanup removed the spell.
    """
    book = _make_book(dynamic=False)
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    root = book.conjure(name="automatic")
    try:
        solo = book.find_spell_by_spell_id(solo_id)
        with pytest.raises(RuntimeError, match="^Dynamic environment is not enabled. cleanup_spell requires dynamic"):
            _retire(book, root, solo, door)
        assert not solo._cleaned
        assert book.find_spell_by_spell_id(solo_id) is solo
        assert isinstance(root.meld(spell_id=solo_id), _Solo)
    finally:
        root.cleanup()
    assert solo._cleaned


@pytest.mark.parametrize("door", ["book", "direct"])
def test_an_automatic_frame_refuses_spell_cleanup_before_conjure(door: str) -> None:
    """
    Before conjure an automatic frame refuses the Book's way in and a direct cleanup too: its spells go only with the
    Book. Through 0.2.8317 a direct cleanup removed the spell.
    """
    book = _make_book(dynamic=False)
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    solo = book.find_spell_by_spell_id(solo_id)
    try:
        with pytest.raises(RuntimeError, match="^Dynamic environment is not enabled. cleanup_spell requires dynamic"):
            if door == "book":
                book.cleanup_spell(spell=solo)
            else:
                solo.cleanup()
        assert not solo._cleaned
        assert book.find_spell_by_spell_id(solo_id) is solo
    finally:
        book.cleanup()
    assert solo._cleaned


@pytest.mark.parametrize("door", ["conduit", "book", "direct"])
def test_a_dynamic_frame_that_disables_transactions_after_conjure_refuses_spell_cleanup(door: str) -> None:
    """
    A dynamic frame that refuses new transactions after conjure - so a bind after conjure too - refuses every way into
    the route after conjure, and the spell stays live and meldable; its spells go with the root conduit's teardown.
    """
    book = _make_book()
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    book._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(True)
    root = book.conjure(dynamic=True, name="no-late-transactions")
    try:
        solo = book.find_spell_by_spell_id(solo_id)
        with pytest.raises(RuntimeError, match="^cleanup_spell is disabled for the current frame posture"):
            _retire(book, root, solo, door)
        assert not solo._cleaned
        assert book.find_spell_by_spell_id(solo_id) is solo
        assert isinstance(root.meld(spell_id=solo_id), _Solo)
    finally:
        root.cleanup()
    assert solo._cleaned


@pytest.mark.parametrize("door", ["book", "direct"])
def test_a_dynamic_frame_that_disables_bind_refuses_spell_cleanup_before_conjure(door: str) -> None:
    """
    A dynamic frame that disables binding refuses the Book's way in and a direct cleanup before conjure, and the spell
    stays live; its spells go with their Book.
    """
    book = _make_book()
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    book._aetheric_frame_configuration.with_disable_bind(True)
    solo = book.find_spell_by_spell_id(solo_id)
    try:
        with pytest.raises(RuntimeError, match="^cleanup_spell is disabled for the current frame posture"):
            if door == "book":
                book.cleanup_spell(spell=solo)
            else:
                solo.cleanup()
        assert not solo._cleaned
        assert book.find_spell_by_spell_id(solo_id) is solo
    finally:
        book.cleanup()
    assert solo._cleaned


@pytest.mark.parametrize("door", ["conduit", "book", "direct"])
def test_a_dynamic_frame_that_disables_bind_refuses_spell_cleanup_after_conjure(door: str) -> None:
    """
    A dynamic frame that disables binding refuses every way into the route after conjure too, and the spell stays live
    and meldable; its spells go with the root conduit's teardown.
    """
    book = _make_book()
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    book._aetheric_frame_configuration.with_disable_bind(True)
    root = book.conjure(dynamic=True, name="no-binds")
    try:
        solo = book.find_spell_by_spell_id(solo_id)
        with pytest.raises(RuntimeError, match="^cleanup_spell is disabled for the current frame posture"):
            _retire(book, root, solo, door)
        assert not solo._cleaned
        assert isinstance(root.meld(spell_id=solo_id), _Solo)
    finally:
        root.cleanup()
    assert solo._cleaned


@pytest.mark.parametrize("door", ["book", "direct"])
def test_a_dynamic_books_spell_is_retired_before_conjure(door: str) -> None:
    """
    Before conjure a dynamic frame retires an active spell through the Book's way in or a direct cleanup, with
    nothing to invalidate. Through 0.2.8317 `cleanup_spell` refused it at the invalidation, since nothing is stamped
    dynamic before conjure.
    """
    book = _make_book()
    solo_id = book.bind(spell=_Solo, existence=Existence.many)
    solo = book.find_spell_by_spell_id(solo_id)
    try:
        if door == "book":
            book.cleanup_spell(spell=solo)
        else:
            solo.cleanup()
        assert solo._cleaned
        assert book.find_spell_by_spell_id(solo_id) is None
        assert solo_id not in book._spell_ids
    finally:
        book.cleanup()


def test_a_direct_cleanup_refuses_an_active_member_with_parked_versions_as_cleanup_spell_does() -> None:
    """
    A direct cleanup of the active member of an index that also holds a parked version raises `cleanup_spell`'s
    refusal and changes nothing. Through 0.2.8317 it raised a refusal of its own.
    """
    lender_book, borrower_book, lender, borrower, id_a, id_b, _id_solo = _lender_world()
    _link_index_of(lender_book, lender, borrower, id_a)
    spell_a = lender_book.find_spell_by_spell_id(id_a)
    try:
        before = _borrowed(borrower_book, lender)
        pattern = "^cleanup_spell: spell " + re.escape(id_a) + " is the active member of a multi-member index"
        with pytest.raises(RuntimeError, match=pattern):
            spell_a.cleanup()
        assert not spell_a._cleaned
        assert lender_book.find_spell_by_spell_id(id_a) is spell_a
        assert lender_book._get_owned_spell(id_b) is not None
        assert _borrowed(borrower_book, lender) == before
    finally:
        borrower.cleanup()
        lender.cleanup()
