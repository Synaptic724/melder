"""
Component: the duplicate spell-ID guard raises `SpellIdCollisionError`, and `Spellbook.registered_spell_id` answers
the same question without binding (0.2.8324, GitHub #356).

Both raise sites - `Spellbook.bind` and `Spellbook.bind_inactive` - refuse an object whose spell_id is already
registered by a Book of its uniqueness scope (an active or a parked version, this Book's or another's, conjured or
not since 0.2.8327, GitHub #361), which spans the process by default and the frame under per-frame spell ids. They
now raise the typed error with the unchanged message and the colliding spell_id. `registered_spell_id(target)` reads
the same check and registers nothing, so, case by case, it is not None exactly when bind refuses. Real Spellbooks and
frames throughout; nothing is mocked.
"""
from typing import Iterator, Optional

import pytest

from melder import SpellIdCollisionError
from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration


class _Alpha:
    """A target the tests register under one binding and then try under another."""


class _Beta:
    """A target two Books of one frame both try to register."""


class _Staged:
    """An index's active version, bound under spellframe 'service' and binding name 'a'."""


class _Tenant:
    """A target registered in one frame and probed from another."""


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


def _bind_refusal(book: Spellbook, target: type) -> Optional[SpellIdCollisionError]:
    """
    Try `book.bind(target)` under a fresh binding name and report the collision it raised, if any.

    Callers use it where the guard is expected to refuse; a bind that succeeds instead stays registered, and the
    caller's assertion on the returned None fails.

    Args:
        book: The Book to bind in.
        target: The class to bind.

    Returns:
        Optional[SpellIdCollisionError]: The refusal, or None when the bind succeeded.
    """
    try:
        book.bind(spell=target, existence=Existence.many, permissions="create", binding_name="probe")
    except SpellIdCollisionError as error:
        return error
    return None


def test_bind_of_a_registered_object_raises_the_typed_error_with_its_spell_id() -> None:
    """`bind` refuses a second registration with `SpellIdCollisionError`: a RuntimeError, the id, the same text."""
    book = _book()
    spell_id = book.bind(spell=_Alpha, existence=Existence.many, permissions="create", binding_name="first")
    with pytest.raises(RuntimeError) as caught:
        book.bind(spell=_Alpha, existence=Existence.unique, permissions="create", binding_name="second")
    error = caught.value
    assert type(error) is SpellIdCollisionError
    assert error.spell_id == spell_id
    assert str(error) == str(SpellIdCollisionError.already_registered(spell_id=spell_id))
    assert str(error).startswith(f"Spell ID collision detected: this object is already registered as spell_id "
                                 f"{spell_id}. ")


def test_bind_inactive_of_a_registered_object_raises_it_too() -> None:
    """`bind_inactive`, the other raise site, refuses the same object with the same typed error."""
    book = _book()
    spell_id = book.bind(spell=_Staged, existence=Existence.many, permissions="create", spellframe="service",
                         binding_name="a")
    index = book.find_spell_by_spell_id(spell_id).spell_index
    with pytest.raises(SpellIdCollisionError) as caught:
        book.bind_inactive(spell=_Staged, spell_index=index, existence=Existence.many, permissions="create",
                           spellframe="service", binding_name="a")
    assert caught.value.spell_id == spell_id
    assert str(caught.value) == str(SpellIdCollisionError.already_registered(spell_id=spell_id))


def test_the_lookup_answers_none_for_an_object_never_registered_and_registers_nothing() -> None:
    """Unbound: None, twice; the Book still owns no spell under that id, and a bind afterwards succeeds."""
    book = _book()
    spell_id = Bind.spell_id_inspector(_Alpha)
    assert book.registered_spell_id(_Alpha) is None
    assert book.registered_spell_id(_Alpha) is None
    assert book.find_spell_by_spell_id(spell_id) is None
    assert book.bind(spell=_Alpha, existence=Existence.many, permissions="create") == spell_id


def test_the_lookup_answers_the_spell_id_of_an_active_version_exactly_when_bind_refuses() -> None:
    """Active: the lookup gives the id bind returned, and bind of the same object refuses."""
    book = _book()
    spell_id = book.bind(spell=_Alpha, existence=Existence.many, permissions="create", binding_name="first")
    assert book.registered_spell_id(_Alpha) == spell_id
    assert _bind_refusal(book, _Alpha) is not None


def test_the_lookup_answers_a_parked_version() -> None:
    """Parked with `bind_inactive`: the lookup gives its id, and bind refuses it."""
    book = _book()
    active_id = book.bind(spell=_Staged, existence=Existence.many, permissions="create", spellframe="service",
                          binding_name="a")
    index = book.find_spell_by_spell_id(active_id).spell_index
    parked_id = book.bind_inactive(spell=_Alpha, spell_index=index, existence=Existence.many, permissions="create",
                                   spellframe="service", binding_name="a")
    assert book.registered_spell_id(_Alpha) == parked_id
    assert _bind_refusal(book, _Alpha).spell_id == parked_id


def test_the_lookup_answers_none_once_cleanup_spell_released_the_registration() -> None:
    """After `cleanup_spell` the object is no longer registered: None, and binding it again succeeds."""
    book = _book()
    spell_id = book.bind(spell=_Alpha, existence=Existence.many, permissions="create")
    book.conjure(dynamic=True, name="released")
    book.cleanup_spell(spell=book.find_spell_by_spell_id(spell_id))
    assert book.registered_spell_id(_Alpha) is None
    assert book.bind(spell=_Alpha, existence=Existence.many, permissions="create") == spell_id


def test_the_lookup_sees_another_books_spell_from_its_bind() -> None:
    """
    Another Book of the frame: registered from its bind, conjured or not (0.2.8327, GitHub #361; until then only
    once it conjured) - the lookup names the id and the bind refuses, before and after the owner's conjure.
    """
    owner = _book()
    other = _book()
    owner.bind(spell=_Beta, existence=Existence.many, permissions="create")
    spell_id = other.registered_spell_id(_Beta)
    assert spell_id == Bind.spell_id_inspector(_Beta)
    with pytest.raises(SpellIdCollisionError) as caught:
        other.bind(spell=_Beta, existence=Existence.many, permissions="create")
    assert caught.value.spell_id == spell_id
    owner.conjure(dynamic=True, name="owner")
    assert other.registered_spell_id(_Beta) == spell_id
    with pytest.raises(SpellIdCollisionError):
        other.bind(spell=_Beta, existence=Existence.many, permissions="create")


@pytest.mark.parametrize("process_wide", [True, False], ids=["process_wide", "per_frame"])
def test_the_lookup_follows_the_spell_id_regime_across_frames(process_wide: bool) -> None:
    """
    Registered and conjured in frame A, probed from a Book of frame B: the id under the process-wide regime (bind
    refuses), None under per-frame spell ids (bind succeeds).
    """
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
    Spellbook._aether._configuration = configuration
    owner = _book("tenant_a")
    owner.bind(spell=_Tenant, existence=Existence.many, permissions="create")
    owner.conjure(dynamic=True, name="tenant_a")
    probe = _book("tenant_b")
    answer = probe.registered_spell_id(_Tenant)
    if process_wide:
        refusal = _bind_refusal(probe, _Tenant)
        assert answer == Bind.spell_id_inspector(_Tenant)
        assert refusal is not None and refusal.spell_id == answer
    else:
        assert answer is None
        spell_id = probe.bind(spell=_Tenant, existence=Existence.many, permissions="create")
        assert spell_id == Bind.spell_id_inspector(_Tenant)


def test_a_cleaned_book_refuses_the_lookup() -> None:
    """Like the Book's other lookups, `registered_spell_id` refuses a cleaned Book with a RuntimeError."""
    book = _book()
    book.cleanup()
    with pytest.raises(RuntimeError):
        book.registered_spell_id(_Alpha)
