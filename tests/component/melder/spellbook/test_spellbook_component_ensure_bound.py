"""
Component: `Spellbook.ensure_bound` binds an object or reports that it is already registered, in one step;
`check_if_bound` asks the same question as a bool; `process_wide_unique_spell_ids` reads the Aether's spell-id regime
(0.2.8325, GitHub #358).

`ensure_bound` opens one bind window, runs the duplicate spell-ID guard's own test inside it, and returns
`(spell_id, False)` for a target registered where that test counts - this Book's active or parked versions, or the
frame's registry, which spans every frame of the process under process-wide spell ids - with nothing built and no bind
hook run; otherwise it binds the target inside the same window and returns `(spell_id, True)`. Every bind-family
transaction of one Book waits for that window, so racing threads on one Book bind once and none raises. Real
Spellbooks and frames throughout; nothing is mocked.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration


class _Alpha:
    """A target bound, found, parked and released across the tests."""


class _Beta:
    """A target one Book registers and another Book of the frame asks for."""


class _Staged:
    """An index's active version, bound under spellframe 'service' and binding name 'a'."""


class _Tenant:
    """A target registered in one frame and asked for from another."""


class _Raced:
    """A target several threads ensure at once."""


class _Hooked:
    """A target bound once, then ensured again while registration callbacks are watching."""


class _Fresh:
    """A target bound through `ensure_bound` while registration callbacks are watching."""


class _Posture:
    """A target registered before conjure in a frame that refuses binding after it."""


class _Provider:
    """The provider `_RefusedLate` asks for by class; bound only under a spellframe, a class lookup cannot reach it."""


class _RefusedLate:
    """A late-bound spell whose window is refused at its commit (HIDDEN_PROVIDER) while `_Provider` is framed."""

    def __init__(self, provider: _Provider) -> None:
        """
        Keep the injected provider.

        Args:
            provider (_Provider): The provider, injected by class lookup.
        """
        self.provider = provider


def _bound_function() -> str:
    """
    A function target, bound and found by `ensure_bound` like a class.

    Returns:
        str: A fixed marker.
    """
    return "bound"


class _Existing:
    """The class of an existing object bound and found by `ensure_bound`."""

    def __init__(self, value: int) -> None:
        """
        Keep one value, part of the object's spell_id.

        Args:
            value (int): Any value.
        """
        self.value = value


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


def _book(frame: str = "default") -> Spellbook:
    """
    A dynamic-posture Spellbook of `frame` with one phase worker (dynamic, so `cleanup_spell` may retire a spell).

    Args:
        frame: The aetheric frame the Book belongs to.

    Returns:
        Spellbook: The new, unconjured Book.
    """
    configuration = SpellbookConfiguration(frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _uncached_dynamic_book(frame: str) -> Spellbook:
    """
    A Book on its own frame, settled dynamic with creation caching off, not yet conjured: the world in which a late
    bind is compiled right after its window commits and stays bound and broken when its compile fails (#362).

    Args:
        frame: The frame the Book lives on; each test uses its own.

    Returns:
        Spellbook: The Book.
    """
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        system_caching_enabled=False,
    )
    return book


def _ensure(book: Spellbook, target: Any) -> Tuple[str, bool]:
    """
    `ensure_bound(target)` with the arguments every test here uses unless it says otherwise.

    Args:
        book: The Book to ensure the target in.
        target: The class, function or object.

    Returns:
        Tuple[str, bool]: What `ensure_bound` returned.
    """
    return book.ensure_bound(spell=target, existence=Existence.many, permissions="create")


@pytest.mark.parametrize(
    ("target_factory", "existence"),
    [
        (lambda: _Alpha, Existence.many),
        (lambda: _bound_function, Existence.unique),
        (lambda: _Existing(7), Existence.unique),
    ],
    ids=["class", "function", "existing_object"],
)
def test_ensure_bound_binds_a_target_once_and_then_reports_it_registered(
        target_factory: Callable[[], Any],
        existence: Existence,
) -> None:
    """First call: (bind's spell_id, True) and the Book owns it; second call: (the same spell_id, False)."""
    book = _book()
    target = target_factory()
    spell_id = Bind.spell_id_inspector(target)
    assert book.ensure_bound(spell=target, existence=existence, permissions="create") == (spell_id, True)
    assert book.find_spell_by_spell_id(spell_id) is not None
    assert book.ensure_bound(spell=target, existence=existence, permissions="create") == (spell_id, False)
    with pytest.raises(SpellIdCollisionError):
        book.bind(spell=target, existence=existence, permissions="create", binding_name="again")


def test_ensure_bound_finds_a_target_plain_bind_registered_and_keeps_its_binding() -> None:
    """A hit returns bind's spell_id with False whatever binding is asked for; the registered binding is unchanged."""
    book = _book()
    spell_id = book.bind(spell=_Alpha, existence=Existence.many, permissions="create", binding_name="first")
    registered = book.find_spell_by_spell_id(spell_id)
    answer = book.ensure_bound(spell=_Alpha, existence=Existence.unique, permissions="read", binding_name="second")
    assert answer == (spell_id, False)
    assert book.find_spell_by_spell_id(spell_id) is registered
    assert (registered.binding_name, registered.existence) == ("first", Existence.many)


def test_a_hit_runs_no_bind_hook_while_a_bind_through_ensure_bound_runs_every_one() -> None:
    """Registration callbacks stay silent for a hit; a target ensure_bound binds meets pre, activation and post."""
    book = _book()
    spell_id = book.bind(spell=_Hooked, existence=Existence.many, permissions="create")
    calls: List[Tuple[str, object]] = []
    book.add_bind_hooks(
        pre=[lambda reference: calls.append(("pre", reference))],
        activation=[lambda spell: calls.append(("activation", spell.spell_id))],
        post=[lambda spell: calls.append(("post", spell.spell_id))],
    )
    assert _ensure(book, _Hooked) == (spell_id, False)
    assert calls == []
    fresh_id, bound = _ensure(book, _Fresh)
    assert bound is True
    assert calls == [("pre", _Fresh), ("activation", fresh_id), ("post", fresh_id)]


def test_ensure_bound_finds_a_parked_version() -> None:
    """A version parked with `bind_inactive` is registered: ensure_bound returns its spell_id with False."""
    book = _book()
    active_id = book.bind(spell=_Staged, existence=Existence.many, permissions="create", spellframe="service",
                          binding_name="a")
    index = book.find_spell_by_spell_id(active_id).spell_index
    parked_id = book.bind_inactive(spell=_Alpha, spell_index=index, existence=Existence.many, permissions="create",
                                   spellframe="service", binding_name="a")
    assert _ensure(book, _Alpha) == (parked_id, False)


def test_ensure_bound_binds_again_once_cleanup_spell_released_the_registration() -> None:
    """After `cleanup_spell` the target is no longer registered, so ensure_bound binds it again."""
    book = _book()
    spell_id = book.bind(spell=_Alpha, existence=Existence.many, permissions="create")
    book.conjure(dynamic=True, name="released")
    book.cleanup_spell(spell=book.find_spell_by_spell_id(spell_id))
    assert _ensure(book, _Alpha) == (spell_id, True)
    assert _ensure(book, _Alpha) == (spell_id, False)


def test_ensure_bound_finds_a_spell_another_conjured_book_of_the_frame_registered() -> None:
    """The guard counts the frame's registry, so another conjured Book's spell is a hit this Book does not own."""
    owner = _book()
    other = _book()
    spell_id = owner.bind(spell=_Beta, existence=Existence.many, permissions="create")
    owner.conjure(dynamic=True, name="owner")
    assert _ensure(other, _Beta) == (spell_id, False)
    assert other.find_spell_by_spell_id(spell_id) is None
    assert other.check_if_bound(_Beta) is True


@pytest.mark.parametrize("process_wide", [True, False], ids=["process_wide", "per_frame"])
def test_ensure_bound_and_the_regime_property_follow_the_aethers_spell_id_regime(process_wide: bool) -> None:
    """
    Registered and conjured in frame A, ensured from a Book of frame B: a hit under process-wide spell ids, a fresh
    bind under per-frame ids; the Book's property reads the regime the Aether sealed.
    """
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
    Spellbook._aether._configuration = configuration
    owner = _book("tenant_a")
    spell_id = owner.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    owner.conjure(dynamic=True, name="tenant_a")
    probe = _book("tenant_b")
    assert probe.process_wide_unique_spell_ids is process_wide
    assert probe.process_wide_unique_spell_ids is Spellbook._aether.process_wide_unique_spell_ids
    assert _ensure(probe, _Tenant) == (spell_id, not process_wide)
    assert probe.check_if_bound(_Tenant) is True


@pytest.mark.parametrize("conjured", [False, True], ids=["before_conjure", "after_conjure"])
def test_racing_threads_on_one_book_bind_once_and_every_call_gets_the_spell_id(conjured: bool) -> None:
    """Eight threads ensure one target at once: exactly one binds, all return its spell_id, none raises."""
    book = _book()
    if conjured:
        book.conjure(dynamic=True, name="racing")
    threads_count = 8
    barrier = threading.Barrier(threads_count)

    def ensure() -> Tuple[str, bool]:
        """
        Wait until every thread is ready, then ensure the target.

        Returns:
            Tuple[str, bool]: What `ensure_bound` returned on this thread; an error re-raises in the test thread.
        """
        barrier.wait(timeout=30)
        return _ensure(book, _Raced)

    with ThreadPoolExecutor(max_workers=threads_count) as pool:
        futures = [pool.submit(ensure) for _ in range(threads_count)]
        results = [future.result(timeout=90) for future in futures]
    assert {spell_id for spell_id, _ in results} == {Bind.spell_id_inspector(_Raced)}
    assert sum(1 for _, bound in results if bound) == 1


def test_ensure_bound_refuses_where_the_frame_posture_refuses_binding_even_for_a_registered_target() -> None:
    """A frame that refuses transactions after conjure refuses ensure_bound before it answers, as it refuses bind."""
    book = _book()
    book.bind(spell=_Posture, existence=Existence.many, permissions="create")
    book._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(True)
    book.conjure(dynamic=True, name="posture")
    with pytest.raises(RuntimeError, match="disabled"):
        _ensure(book, _Posture)
    assert book.check_if_bound(_Posture) is True


def test_a_late_bind_whose_compile_fails_raises_from_ensure_bound_and_the_next_call_finds_it() -> None:
    """
    After conjure the compile right after the window's commit fails: ensure_bound raises, the spell stays bound and
    broken, and the next call answers it found (#362, 0.2.8328; from 0.2.8325 to 0.2.8327 the refused bind was undone
    and the next call raised again).
    """
    book = _uncached_dynamic_book("ensure_bound_refused_late")
    book.conjure(dynamic=True, name="refused_late")
    book.bind(spell=_Provider, existence=Existence.many, spellframe="spectrum", binding_name="Provider")
    with pytest.raises(SpellbookValidationError):
        _ensure(book, _RefusedLate)
    assert book.check_if_bound(_RefusedLate) is True
    assert _ensure(book, _RefusedLate) == (Bind.spell_id_inspector(_RefusedLate), False)


def test_ensure_bound_joins_a_bind_window_already_open_on_the_thread() -> None:
    """Inside an open bind window, ensure_bound binds into that window and sees its own bind on the next call."""
    book = _book()
    spell_id = Bind.spell_id_inspector(_Alpha)
    with book.transaction("bind"):
        assert _ensure(book, _Alpha) == (spell_id, True)
        assert _ensure(book, _Alpha) == (spell_id, False)
    assert book.find_spell_by_spell_id(spell_id) is not None


def test_check_if_bound_agrees_with_registered_spell_id_case_by_case() -> None:
    """Unbound, bound, parked and released: check_if_bound is True exactly when registered_spell_id is not None."""
    book = _book()

    def agree(target: Any) -> bool:
        """
        Ask both questions and check they agree.

        Args:
            target: The target to ask about.

        Returns:
            bool: check_if_bound's answer.
        """
        answer = book.check_if_bound(target)
        assert answer is (book.registered_spell_id(target) is not None)
        return answer

    assert agree(_Alpha) is False
    active_id = book.bind(spell=_Staged, existence=Existence.many, permissions="create", spellframe="service",
                          binding_name="a")
    assert agree(_Staged) is True
    index = book.find_spell_by_spell_id(active_id).spell_index
    book.bind_inactive(spell=_Alpha, spell_index=index, existence=Existence.many, permissions="create",
                       spellframe="service", binding_name="a")
    assert agree(_Alpha) is True
    book.conjure(dynamic=True, name="agree")
    book.cleanup_spell(spell=book.find_spell_by_spell_id(Bind.spell_id_inspector(_Alpha)))
    assert agree(_Alpha) is False


@pytest.mark.parametrize(
    "ask",
    [
        lambda book: _ensure(book, _Alpha),
        lambda book: book.check_if_bound(_Alpha),
        lambda book: book.process_wide_unique_spell_ids,
    ],
    ids=["ensure_bound", "check_if_bound", "process_wide_unique_spell_ids"],
)
def test_a_cleaned_book_refuses_the_new_calls(ask: Callable[[Spellbook], Any]) -> None:
    """Like the Book's other calls, the three refuse a cleaned Book with a RuntimeError."""
    book = _book()
    book.cleanup()
    with pytest.raises(RuntimeError):
        ask(book)
