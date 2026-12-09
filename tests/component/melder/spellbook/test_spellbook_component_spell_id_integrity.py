"""
Component test: a second Spellbook binding an object another Book of its uniqueness scope holds is refused at its
bind (0.2.8327, GitHub #361; until then at its conjure, by `Spellbook._spell_id_integrity_checker`).

WHY THIS EXISTS. `spell_id` is the SHA256 of the object's code and does NOT include the frame or the bind call, so
two Spellbooks binding the same object mint the SAME id, and one object is one spell. Through 0.2.8326 a Book's
owned ids reached the frame only when its Conduit was constructed, so two Books that both bound BEFORE either
conjured were invisible to each other: both binds passed, and a preflight at the second conjure refused it. Every
Book now claims its spell_ids in the spell-id registry as it binds, so the second bind is refused at once, before
either conjures, and the conjure preflight is gone.

SCOPE, post owner-ruling 2026-08-02: uniqueness is PROCESS-WIDE. Two frames binding the same class are refused
just the same - the code has no frame in it, so a second frame was never an escape. Per-frame behaviour survives
solely as an opt-out (`process_wide_unique_spell_ids = False`), covered in
tests/component/melder/aether/test_aether_component_process_wide_spell_id_regime.py.
"""

from typing import Any

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError


class IntegrityTenantCache:
    """Bound identically by two Spellbooks to force a spell_id collision."""
    pass


class IntegrityOtherService:
    """A distinct class, so two books in one frame can coexist legitimately."""
    pass


@pytest.fixture(autouse=True)
def reset_aether_singleton_for_spell_id_integrity() -> None:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.
    Contract:
        - Resets before and after so frame state cannot leak between tests.
    Returns:
        None.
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


def _book(frame_name: str) -> Spellbook:
    """
    Purpose:
        Build a Spellbook bound to a named aetheric frame.
    Args:
        frame_name: The aetheric frame this Spellbook belongs to.
    Returns:
        Spellbook: A Spellbook configured for component tests.
    """
    spellbook = Spellbook(aetheric_frame=frame_name)
    spellbook.get_configuration().set_property(
        "phase_scheduler_workers_per_spellbook", 1
    )
    return spellbook


def test_component_second_book_is_refused_at_its_bind_in_the_same_frame() -> None:
    """
    Purpose:
        Prove the cross-Spellbook collision is refused where it happens - at the second Book's bind - in the window
        no bind-time check used to see: neither Book conjured.
    Contract:
        - Both books bind BEFORE either conjures, which is the ordinary usage order.
        - The second bind raises SpellIdCollisionError naming the spell_id and registers nothing.
        - Both Books conjure afterwards: the first with the object, the second without it.
    Returns:
        None.
    Raises:
        AssertionError: If the second bind is permitted, or a conjure is refused.
    """
    book_a = _book("integrity-tenant")
    book_b = _book("integrity-tenant")

    spell_id = book_a.bind(spell=IntegrityTenantCache, existence="unique")
    with pytest.raises(SpellIdCollisionError) as excinfo:
        book_b.bind(spell=IntegrityTenantCache, existence="unique")

    assert excinfo.value.spell_id == spell_id
    assert book_b.find_spell_by_spell_id(spell_id) is None
    assert book_a.conjure(name="integrity-conduit-a") is not None
    assert book_b.conjure(name="integrity-conduit-b") is not None


def test_component_second_book_is_refused_at_its_bind_in_another_frame() -> None:
    """
    Purpose:
        THE REGIME ITSELF. A spell_id is unique per PROCESS, so the same class bound in a SECOND frame is refused
        just as it is in the same frame, before either Book conjures.

    Contract:
        - Identical code, therefore identical spell_ids. The frame is not in the spell_id and never was.
        - The refusal must NOT advise moving frames - under this regime that is not an escape, and saying so sends
          the caller in a circle.

    History:
        This was written as a NEGATIVE CONTROL asserting per-frame multi-tenancy survived the integrity sweep. Owner
        ruling 2026-08-02 then made uniqueness process-wide, and the control was inverted: the cross-frame case is
        exactly what the regime exists to refuse. Until 0.2.8327 the refusal came at the second Book's conjure; it
        comes at its bind now (GitHub #361). Per-frame behaviour with the flag OFF is covered by
        `test_component_regime_off_restores_per_frame_isolation`.

    Returns:
        None.
    Raises:
        AssertionError: If the second frame's bind is allowed, or the refusal recommends a frame move.
    """
    book_a = _book("integrity-frame-a")
    book_b = _book("integrity-frame-b")

    book_a.bind(spell=IntegrityTenantCache, existence="unique")
    with pytest.raises(SpellIdCollisionError) as excinfo:
        book_b.bind(spell=IntegrityTenantCache, existence="unique")

    message = str(excinfo.value)
    assert "different aetheric frame" not in message.lower(), (
        "the refusal advises the one fix that cannot work here: the spell_id has no frame in it, so another frame "
        "mints the same id and the caller is sent in a circle"
    )


def test_component_a_parked_spell_still_reserves_its_spell_id() -> None:
    """
    Purpose:
        THE SLEEPING-SPELL GUARANTEE. A spell staged inactive by `bind_inactive`
        is unmeldable, but its spell_id is still ALLOCATED and must still block a
        duplicate.
    Contract:
        - `EPIC-2026-06-14` named this failure in advance: "a dormant candidate's
          spell_id is still allocated/taken... bind could re-mint a duplicate of
          a sleeping spell."
        - `bind_inactive` adds to `_spell_ids` (existence) while claiming NO
          binding signature, so only the existence aggregate can catch this - the
          LookupContainer never sees a parked spell.
    Returns:
        None.
    Raises:
        AssertionError: If a parked id can be re-minted by another Spellbook.
    """
    owner = _book("integrity-parked")
    # Every version of an index is bound the way its first version was (2026-10-25), so the head and the staged
    # version share the string spellframe 'integrity'.
    owner.bind(spell=IntegrityTenantCache, existence="unique", spellframe="integrity")
    conduit = owner.conjure(dynamic=True, name="integrity-parked-conduit")

    spell_index = next(iter(owner.spells.keys()))
    parked_id: str = conduit.bind_inactive(
        spell=IntegrityOtherService,
        spell_index=spell_index,
        existence="unique",
        spellframe="integrity",
    )
    assert parked_id, "staging did not return a spell_id"

    # A SECOND book now binds the SAME staged class, so it mints the identical
    # spell_id (a spell_id is the class's code, whatever the bind call says,
    # since 0.2.8257) - which is parked, not active.
    # REFUSED AT BIND: the owner claimed the parked id in the spell-id registry
    # when it staged it (GitHub #361), conjured or not.
    intruder = _book("integrity-parked")

    with pytest.raises(RuntimeError) as excinfo:
        intruder.bind(spell=IntegrityOtherService, existence="unique")

    assert "collision" in str(excinfo.value).lower(), (
        "a PARKED spell_id failed to reserve its id. bind_inactive keeps "
        "existence in _spell_ids precisely so a sleeping spell cannot be "
        "duplicated; if this passes, the existence aggregate is active-only."
    )


def test_component_refusal_names_the_spell_id_and_the_remedies() -> None:
    """
    Purpose:
        Prove the refusal is diagnosable. The caller of a refused bind holds the object it passed; the error names
        the spell_id it collided on and says what to do.
    Contract:
        - `SpellIdCollisionError.spell_id` is the id the object's code gives (`Bind.spell_id_inspector`).
        - The message states the one-object-one-spell rule and the remedies (use the registered spell, or
          `cleanup_spell` it and bind again).
    Returns:
        None.
    Raises:
        AssertionError: If the error carries no spell_id or no remedy.
    """
    book_a = _book("integrity-message")
    book_b = _book("integrity-message")
    book_a.bind(spell=IntegrityTenantCache, existence="unique")

    with pytest.raises(SpellIdCollisionError) as excinfo:
        book_b.bind(spell=IntegrityTenantCache, existence="unique")

    assert excinfo.value.spell_id == Bind.spell_id_inspector(IntegrityTenantCache)
    message = str(excinfo.value)
    assert "one object is one spell" in message
    assert "cleanup_spell" in message


def test_component_conjure_allows_distinct_classes_in_one_frame() -> None:
    """
    Purpose:
        NEGATIVE CONTROL. Two Spellbooks legitimately sharing one frame must
        still both conjure when their bindings do not collide.
    Contract:
        - Distinct classes produce distinct fingerprints and distinct ids.
        - This is the shape existing cluster/contract fixtures rely on; if it
          fails, the registry refuses too much.
    Returns:
        None.
    Raises:
        AssertionError: If either conjure is refused.
    """
    book_a = _book("integrity-shared")
    book_b = _book("integrity-shared")

    book_a.bind(spell=IntegrityTenantCache, existence="unique")
    book_b.bind(spell=IntegrityOtherService, existence="unique")

    conduit_a = book_a.conjure(name="integrity-shared-a")
    conduit_b = book_b.conjure(name="integrity-shared-b")

    assert conduit_a is not None and conduit_b is not None
