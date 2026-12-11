"""
Component: one registry owns spell-id ownership, and a bind registers in one atomic step (0.2.8327, GitHub #361 under
epic #359, patch spell_id_registry_2026_12_09).

A spell_id belongs to one Spellbook in its uniqueness scope - the process under process-wide unique spell ids (the
default), the frame under per-frame ones. Every Book claims the id in its frame's `SpellIdRegistry` when it binds,
before conjure too, so a second Book binding the same object is refused at that bind (`ensure_bound` answers it as
found), whatever the timing; the id is released when the Book gives it up. Through 0.2.8326 a Book's ids reached the
frame only at its conjure, and two Books racing one object could both own it (#359). Real Spellbooks and frames
throughout; nothing is mocked.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Iterator, List, Optional, Tuple, Union

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

Outcome = Union[str, Tuple[str, bool], SpellIdCollisionError]


class _Held:
    """A target one Book holds and another Book asks for."""


class _Tenant:
    """A target bound in two frames."""


class _Released:
    """A target released by one Book and bound by another."""


class _Slotted:
    """A target bound at an address another spell already holds, so its bind is refused after the guard."""


class _Occupant:
    """The spell holding the address `_Slotted` asks for."""


class _Moved:
    """A target whose ownership is transferred between two Books."""


class _Seen:
    """A target one Book holds before conjure, seen by another Book's questions."""


@pytest.fixture(autouse=True)
def isolated_aether() -> Iterator[None]:
    """
    Give each test a fresh Aether singleton, so frames, registries and the spell-id regime never leak.

    Yields:
        None: Control returns to the test between the two resets.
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


def _set_regime(process_wide: bool) -> None:
    """
    Install the spell-id regime before any frame exists; the first frame seals it.

    Args:
        process_wide: True for process-wide unique spell ids, False for per-frame ones.
    """
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
    Spellbook._aether._configuration = configuration


def _book(frame: str = "default") -> Spellbook:
    """
    A dynamic-posture Spellbook of `frame` with one phase worker (dynamic, so it binds after conjure).

    Args:
        frame: The aetheric frame the Book belongs to.

    Returns:
        Spellbook: The new, unconjured Book.
    """
    configuration = SpellbookConfiguration(frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _fresh_class(name: str) -> type:
    """
    A class no other test binds, so its spell_id is new to the registry.

    Args:
        name: The class name, part of its spell_id.

    Returns:
        type: The class.
    """
    return type(name, (), {"__doc__": f"Raced target {name}.", "marker": name})


def _race(calls: List[Callable[[], Union[str, Tuple[str, bool]]]]) -> List[Outcome]:
    """
    Run the calls at once on their own threads, released together by a barrier.

    Args:
        calls: One zero-argument call per thread.

    Returns:
        List[Outcome]: Each call's return value, or the `SpellIdCollisionError` it raised, in call order. Any other
            error re-raises in the test thread.
    """
    barrier = threading.Barrier(len(calls))

    def run(call: Callable[[], Union[str, Tuple[str, bool]]]) -> Outcome:
        """
        Wait for every thread, then make the call.

        Args:
            call: The call to make.

        Returns:
            Outcome: The call's return value, or the collision it was refused with.
        """
        barrier.wait(timeout=30)
        try:
            return call()
        except SpellIdCollisionError as refused:
            return refused

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(run, call) for call in calls]
        return [future.result(timeout=90) for future in futures]


def test_a_second_book_is_refused_an_object_another_book_holds_before_conjure() -> None:
    """Neither Book conjured: the second bind of one object is refused at once, naming its spell_id."""
    holder = _book()
    other = _book()
    spell_id = holder.bind(spell=_Held, existence=Existence.many, permissions="create")
    with pytest.raises(SpellIdCollisionError) as refused:
        other.bind(spell=_Held, existence=Existence.many, permissions="create")
    assert refused.value.spell_id == spell_id
    assert other.find_spell_by_spell_id(spell_id) is None
    assert holder.find_spell_by_spell_id(spell_id) is not None
    assert holder._aetheric_frame.spell_id_registry.owner_of(spell_id) is holder


def test_process_wide_ids_refuse_a_book_of_another_frame_before_conjure() -> None:
    """Under process-wide spell ids a Book of another frame is refused too, with neither Book conjured."""
    _set_regime(process_wide=True)
    holder = _book("tenant_a")
    other = _book("tenant_b")
    spell_id = holder.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    with pytest.raises(SpellIdCollisionError):
        other.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    assert other._aetheric_frame.spell_id_registry.owner_of(spell_id) is holder


def test_per_frame_ids_let_two_frames_own_one_object_and_still_refuse_within_a_frame() -> None:
    """Under per-frame spell ids Books of two frames each own the object; a second Book of one frame is refused."""
    _set_regime(process_wide=False)
    first = _book("tenant_a")
    second = _book("tenant_b")
    same_frame = _book("tenant_a")
    spell_id = first.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    assert second.bind(spell=_Tenant, existence=Existence.many, permissions="create") == spell_id
    with pytest.raises(SpellIdCollisionError):
        same_frame.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    assert first._aetheric_frame.spell_id_registry.owner_of(spell_id) is first
    assert second._aetheric_frame.spell_id_registry.owner_of(spell_id) is second


@pytest.mark.parametrize("process_wide", [True, False], ids=["process_wide", "per_frame"])
def test_each_frame_takes_the_aethers_registry_or_its_own_by_regime(process_wide: bool) -> None:
    """Process-wide ids: every frame shares the Aether's registry. Per-frame ids: each frame owns a registry."""
    _set_regime(process_wide)
    first = _book("tenant_a")._aetheric_frame.spell_id_registry
    second = _book("tenant_b")._aetheric_frame.spell_id_registry
    shared = Spellbook._aether._spell_id_registry
    if process_wide:
        assert first is shared and second is shared
    else:
        assert first is not second and shared not in (first, second)


@pytest.mark.parametrize(
    ("frames", "conjured"),
    [(("default", "default"), False), (("default", "default"), True), (("tenant_a", "tenant_b"), True)],
    ids=["one_frame_before_conjure", "one_frame_after_conjure", "two_frames_process_wide"],
)
def test_racing_books_never_both_own_one_spell_id(frames: Tuple[str, str], conjured: bool) -> None:
    """Two Books bind one fresh object at the same moment, 25 times: each time one binds and the other is refused."""
    books = [_book(frame) for frame in frames]
    if conjured:
        for number, book in enumerate(books):
            book.conjure(dynamic=True, name=f"racer_{number}")
    for round_number in range(25):
        target = _fresh_class(f"_RacedBind{round_number}")
        outcomes = _race([
            lambda book=book: book.bind(spell=target, existence=Existence.many, permissions="create")
            for book in books
        ])
        bound = [outcome for outcome in outcomes if isinstance(outcome, str)]
        refused = [outcome for outcome in outcomes if isinstance(outcome, SpellIdCollisionError)]
        assert (len(bound), len(refused)) == (1, 1), outcomes
        winner = books[outcomes.index(bound[0])]
        assert books[0]._aetheric_frame.spell_id_registry.owner_of(bound[0]) is winner
        assert sum(1 for book in books if book.find_spell_by_spell_id(bound[0]) is not None) == 1


@pytest.mark.parametrize("conjured", [False, True], ids=["before_conjure", "after_conjure"])
def test_ensure_bound_across_books_binds_once_and_never_raises(conjured: bool) -> None:
    """Two Books ensure one fresh object at once, 25 times: one binds, the other finds it, neither raises."""
    books = [_book(), _book()]
    if conjured:
        for number, book in enumerate(books):
            book.conjure(dynamic=True, name=f"ensurer_{number}")
    for round_number in range(25):
        target = _fresh_class(f"_RacedEnsure{round_number}")
        outcomes = _race([
            lambda book=book: book.ensure_bound(spell=target, existence=Existence.many, permissions="create")
            for book in books
        ])
        assert all(isinstance(outcome, tuple) for outcome in outcomes), outcomes
        assert {outcome[0] for outcome in outcomes} == {Bind.spell_id_inspector(target)}
        assert sorted(outcome[1] for outcome in outcomes) == [False, True]


def test_a_cleaned_book_releases_every_spell_id_it_held() -> None:
    """Once the holding Book is cleaned up, another Book binds the object it was refused."""
    holder = _book()
    other = _book()
    spell_id = holder.bind(spell=_Released, existence=Existence.many, permissions="create")
    with pytest.raises(SpellIdCollisionError):
        other.bind(spell=_Released, existence=Existence.many, permissions="create")
    holder.cleanup()
    assert other.bind(spell=_Released, existence=Existence.many, permissions="create") == spell_id
    assert other._aetheric_frame.spell_id_registry.owner_of(spell_id) is other


def test_cleanup_spell_releases_the_spell_id_for_another_book() -> None:
    """After the holder retires the spell with `cleanup_spell`, a conjured Book of the frame binds the object."""
    holder = _book()
    other = _book()
    spell_id = holder.bind(spell=_Released, existence=Existence.many, permissions="create")
    holder.conjure(dynamic=True, name="holder")
    other.conjure(dynamic=True, name="other")
    holder.cleanup_spell(spell=holder.find_spell_by_spell_id(spell_id))
    assert holder._aetheric_frame.spell_id_registry.owner_of(spell_id) is None
    assert other.bind(spell=_Released, existence=Existence.many, permissions="create") == spell_id


def test_a_bind_refused_after_its_claim_leaves_the_object_free() -> None:
    """
    A bind refused at its address claim, after the spell-id claim, releases that claim: the object binds elsewhere.
    """
    occupant_book = _book()
    refused_book = _book()
    occupant_book.bind(
        spell=_Occupant, existence=Existence.many, permissions="create", spellframe="slot", binding_name="a",
    )
    with pytest.raises(RuntimeError):
        refused_book.bind(
            spell=_Slotted, existence=Existence.many, permissions="create", spellframe="slot", binding_name="a",
        )
    spell_id = Bind.spell_id_inspector(_Slotted)
    assert refused_book._aetheric_frame.spell_id_registry.owner_of(spell_id) is None
    assert refused_book.bind(spell=_Slotted, existence=Existence.many, permissions="create") == spell_id


def test_a_transfer_moves_the_registry_entry_to_the_target_book() -> None:
    """After `transfer_spell_ownership` the target Book owns the spell_id, and a third Book is still refused."""
    owner_book = _book()
    target_book = _book()
    spell_id = owner_book.bind(spell=_Moved, existence=Existence.unique, permissions="create")
    owner = owner_book.conjure(dynamic=True, name="owner")
    target = target_book.conjure(dynamic=True, name="target")
    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)
    registry = owner_book._aetheric_frame.spell_id_registry
    assert registry.owner_of(spell_id) is target_book
    with pytest.raises(SpellIdCollisionError):
        _book().bind(spell=_Moved, existence=Existence.unique, permissions="create")


def test_another_books_questions_see_a_registration_made_before_conjure() -> None:
    """`check_if_bound`, `registered_spell_id` and `inspect_spell` of another Book see an unconjured Book's spell."""
    holder = _book()
    other = _book()
    spell_id = holder.bind(spell=_Seen, existence=Existence.many, permissions="create")
    assert other.check_if_bound(_Seen) is True
    assert other.registered_spell_id(_Seen) == spell_id
    found: Optional[str] = other.inspect_spell(_Seen)
    assert found == spell_id
    assert other.ensure_bound(spell=_Seen, existence=Existence.many, permissions="create") == (spell_id, False)
