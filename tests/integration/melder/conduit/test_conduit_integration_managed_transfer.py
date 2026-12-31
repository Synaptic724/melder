"""
Integration: managed pools and owner stamps through ownership transfers (STORY-2026-10-15-managed_ownership_transfer).

Real dynamic worlds: one frame, the owner root ("owner") and the receiving root ("target") in two Books. A moving
transfer carries every member's pool to the target and stamps every member that carries a stamp onto the target's
store; a transfer without a move gives the target fresh pools and leaves the old objects undisposed; a transfer that
fails after its rows moved leaves every pool, stamp and registry entry where it was. The same stamps decide where a
`unique` version's object lives after a failed transfer or a notch on the new owner.

A transfer moves the pool, which is what builds the objects. An object that somebody has out is a thing of its own, and
goes back into the pool that built it. So a transfer without the objects, which leaves that pool behind, is refused
while one is out (D74, #519, 2026-12-29). A pool that was left behind ends when its spell comes back (D72, #497).
"""
import gc
from collections.abc import Iterator
from typing import Any, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.conduit.creations.release_managed_spell import ReleaseManagedSpell
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration
from tests._spell_identity_test_support import version_of

pytestmark = pytest.mark.integration


class Session:
    """The managed class: records its builds and whether it was disposed."""

    built: List["Session"] = []

    def __init__(self) -> None:
        """Record the build; not closed."""
        self.closed = False
        Session.built.append(self)

    def close(self) -> None:
        """The disposal method: mark closed."""
        self.closed = True

    def flush(self) -> None:
        """A second disposal step the parked version's binding names (its binding, not its version)."""


class Keeper:
    """A `unique` class; its staged second version is `version_of(Keeper, version=2)`."""

    def close(self) -> None:
        """Nothing to release."""


class Desk:
    """A `unique` consumer that keeps one pooled Session for its whole life."""

    def __init__(self, session: Session) -> None:
        """Keep the Session."""
        self.session = session


class Anchor:
    """A plain spell so the target Book conjures a root."""


def _reset_world() -> None:
    """Install a fresh Aether (and with it a fresh ReleaseManagedSpell) for Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons and an empty build log."""
    _reset_world()
    Session.built = []
    yield
    _reset_world()


def _configuration() -> SpellbookConfiguration:
    """A dynamic Book configuration with one phase worker."""
    configuration = SpellbookConfiguration()
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return configuration


def _world(target_class: type = Session) -> Tuple[Spellbook, Spellbook, Conduit, Conduit, str]:
    """
    Two Books in one dynamic frame: the owner binds the class under test, the target binds Anchor.

    Args:
        target_class: Session (managed, limit 16, disposal "close") or Keeper (unique).

    Returns:
        Tuple: (owner Book, target Book, owner root, target root, the spell id of the owner's version).
    """
    configuration = _configuration()
    owner_book = Spellbook(configuration=configuration)
    if target_class is Session:
        spell_id = owner_book.bind(spell=Session, existence=Existence.managed_spell_quantity, permissions="create",
                                   disposal_method_names=["close"], managed_spell_limit=16)
    else:
        spell_id = owner_book.bind(spell=Keeper, existence=Existence.unique, permissions="create")
    target_book = Spellbook(configuration=configuration)
    target_book.bind(spell=Anchor, existence=Existence.unique, permissions="create")
    owner = owner_book.conjure(dynamic=True, name="owner")
    target = target_book.conjure(dynamic=True, name="target")
    return owner_book, target_book, owner, target, spell_id


def _lease_two(conduit: Conduit, spell_id: str) -> Tuple[Session, Session]:
    """Lease two objects and release both, so the pool holds two idle objects."""
    one = conduit.meld(spell_id=spell_id)
    two = conduit.meld(spell_id=spell_id)
    ReleaseManagedSpell().release(one)
    ReleaseManagedSpell().release(two)
    return one, two


def _park_second_version(owner_book: Spellbook, owner: Conduit, spell_id: str, target_class: type = Session) -> Any:
    """
    Stage a second version of the owner's spell after conjure (a stamped parked member) and return its Spell.

    Args:
        owner_book: The owner Book.
        owner: The owner root.
        spell_id: The active version's id.
        target_class: Session (limit 8, disposal "close" and "flush") or Keeper (disposal "close"). The staged
            class is `version_of(target_class, version=2)`: one object is one spell (S1 of
            EPIC-2026-10-18-spell_identity_is_the_code), so a version is new code under the same name, and its
            settings and disposal names are its binding.

    Returns:
        Spell: The parked version.
    """
    spell_index = owner_book.find_spell_by_spell_id(spell_id).spell_index
    if target_class is Session:
        parked_id = owner.bind_inactive(spell=version_of(Session, version=2), spell_index=spell_index,
                                        existence=Existence.managed_spell_quantity, permissions="create",
                                        disposal_method_names=["close", "flush"], managed_spell_limit=8)
    else:
        parked_id = owner.bind_inactive(spell=version_of(Keeper, version=2), spell_index=spell_index,
                                        existence=Existence.unique, permissions="create",
                                        disposal_method_names=["close"])
    return owner_book._get_owned_spell(parked_id)


def _registry(owner: Conduit, target: Conduit) -> List[Tuple[str, str, int, int]]:
    """
    The registry's rows for Session and its versions: (spell id, holding root label, count, idle count), sorted.

    A staged version is a class of its own (one object is one spell), registered under that class, so the rows
    of every Session subclass count; a subclass with no live pool adds none.
    """
    labels = {owner.id: "owner", target.id: "target"}
    return sorted(
        (row["spell_id"], labels.get(row["holding_conduit_id"], row["holding_conduit_id"]), row["count"],
         row["idle_count"])
        for cls in (Session, *Session.__subclasses__())
        for row in ReleaseManagedSpell().describe(cls)
    )


def _failing_transfer(owner: Conduit, target: Conduit, spell_id: str, move: bool,
                      monkeypatch: pytest.MonkeyPatch) -> None:
    """Run a transfer that fails after its rows moved (the impact gating raises) and expect its error."""

    def boom(self: TransferOfOwnership, **kwargs: Any) -> None:
        raise RuntimeError("forced failure after the rows moved")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", boom)
    with pytest.raises(RuntimeError, match="forced failure after the rows moved"):
        owner.transfer_spell_ownership(spell=spell_id, target_conduit=target, move_creations=move)
    monkeypatch.undo()


def test_a_move_carries_the_pool_its_idle_objects_and_the_stamp_to_the_target() -> None:
    """The same pool object moves; the target's meld reuses an idle object; the registry names the target."""
    owner_book, target_book, owner, target, spell_id = _world()
    one, two = _lease_two(owner, spell_id)
    pool = owner._creations.get_managed_quantity(spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)

    assert owner._creations.get_managed_quantity(spell_id) is None
    assert target._creations.get_managed_quantity(spell_id) is pool
    assert _registry(owner, target) == [(spell_id, "target", 2, 2)]
    leased = target.meld(spell_id=spell_id)
    assert leased in (one, two)
    assert len(Session.built) == 2


def test_releases_after_a_move_reach_the_moved_pool() -> None:
    """A release by class after the move puts the object back into the pool the target now holds."""
    owner_book, target_book, owner, target, spell_id = _world()
    _lease_two(owner, spell_id)
    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)

    leased = target.meld(spell_id=spell_id)
    assert _registry(owner, target) == [(spell_id, "target", 2, 1)]
    ReleaseManagedSpell().release(leased)
    assert _registry(owner, target) == [(spell_id, "target", 2, 2)]
    assert not leased.closed


def test_a_parked_version_moved_and_notched_in_leases_from_its_moved_pool() -> None:
    """The parked version's pool and its stamp both move, so after a notch on the target it leases from that pool."""
    owner_book, target_book, owner, target, spell_id = _world()
    parked = _park_second_version(owner_book, owner, spell_id)
    parked_pool = owner._creations.get_managed_quantity(parked.spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)

    assert owner._creations.get_managed_quantity(parked.spell_id) is None
    assert target._creations.get_managed_quantity(parked.spell_id) is parked_pool
    target.notch_spell(spell_index=parked.spell_index, spell=parked)
    leased = target.meld(spell=Session)
    assert parked_pool.count == 1
    ReleaseManagedSpell().release(leased)
    assert parked_pool.idle_count == 1


def test_a_move_leaves_no_pool_registered_under_the_owner() -> None:
    """Every version's pool is registered under the target after a move; none under the owner."""
    owner_book, target_book, owner, target, spell_id = _world()
    parked = _park_second_version(owner_book, owner, spell_id)
    _lease_two(owner, spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)

    assert _registry(owner, target) == sorted([(spell_id, "target", 2, 2), (parked.spell_id, "target", 0, 0)])


def test_no_move_gives_the_target_a_fresh_pool_and_disposes_nothing() -> None:
    """The target builds from its own empty pool; the objects the owner pooled stay undisposed."""
    owner_book, target_book, owner, target, spell_id = _world()
    one, two = _lease_two(owner, spell_id)
    old_pool = owner._creations.get_managed_quantity(spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target, move_creations=False)

    new_pool = target._creations.get_managed_quantity(spell_id)
    assert new_pool is not None and new_pool is not old_pool
    assert _registry(owner, target) == [(spell_id, "target", 0, 0)]
    leased = target.meld(spell_id=spell_id)
    assert leased not in (one, two)
    assert not one.closed and not two.closed


def test_no_move_with_a_parked_version_leases_from_the_target_after_a_notch() -> None:
    """
    The parked version is stamped onto the target, which composes its pool; the owner keeps its old one.

    Once that version is notched in, a release by class meets the second version's two pools - its class is its
    own, since one object is one spell - one in each root, both the selected version's, and raises the
    documented ambiguity; a release naming the conduit reaches the target's pool.
    """
    owner_book, target_book, owner, target, spell_id = _world()
    parked = _park_second_version(owner_book, owner, spell_id)
    old_parked_pool = owner._creations.get_managed_quantity(parked.spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target, move_creations=False)

    assert owner._creations.get_managed_quantity(parked.spell_id) is old_parked_pool
    new_parked_pool = target._creations.get_managed_quantity(parked.spell_id)
    assert new_parked_pool is not None and new_parked_pool is not old_parked_pool
    target.notch_spell(spell_index=parked.spell_index, spell=parked)
    leased = target.meld(spell=Session)
    assert (new_parked_pool.count, old_parked_pool.count) == (1, 0)
    with pytest.raises(ValueError, match="is managed by 2 pools"):
        ReleaseManagedSpell().release(leased)
    ReleaseManagedSpell().release(leased, conduit=target)
    assert new_parked_pool.idle_count == 1


def test_a_failed_move_leaves_the_pool_and_the_stamp_with_the_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """After the rollback the owner leases its own idle objects and a release by class reaches its pool."""
    owner_book, target_book, owner, target, spell_id = _world()
    one, two = _lease_two(owner, spell_id)
    pool = owner._creations.get_managed_quantity(spell_id)

    _failing_transfer(owner, target, spell_id, True, monkeypatch)

    assert owner._creations.get_managed_quantity(spell_id) is pool
    assert target._creations.get_managed_quantity(spell_id) is None
    assert _registry(owner, target) == [(spell_id, "owner", 2, 2)]
    leased = owner.meld(spell_id=spell_id)
    assert leased in (one, two)
    ReleaseManagedSpell().release(leased)
    assert _registry(owner, target) == [(spell_id, "owner", 2, 2)]


def test_a_failed_transfer_without_a_move_leaves_no_pool_in_the_target(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pool the target's stamp composed is discarded; the owner keeps leasing and releasing its own pool."""
    owner_book, target_book, owner, target, spell_id = _world()
    one, two = _lease_two(owner, spell_id)
    pool = owner._creations.get_managed_quantity(spell_id)

    _failing_transfer(owner, target, spell_id, False, monkeypatch)

    assert owner._creations.get_managed_quantity(spell_id) is pool
    assert target._creations.get_managed_quantity(spell_id) is None
    assert _registry(owner, target) == [(spell_id, "owner", 2, 2)]
    leased = owner.meld(spell_id=spell_id)
    assert leased in (one, two)
    ReleaseManagedSpell().release(leased)
    assert not one.closed and not two.closed


def test_a_failed_move_leaves_a_parked_version_with_the_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """The parked version's pool and stamp go back too: notched in on the owner, it leases from its own pool."""
    owner_book, target_book, owner, target, spell_id = _world()
    parked = _park_second_version(owner_book, owner, spell_id)
    parked_pool = owner._creations.get_managed_quantity(parked.spell_id)

    _failing_transfer(owner, target, spell_id, True, monkeypatch)

    assert target._creations.get_managed_quantity(parked.spell_id) is None
    assert owner._creations.get_managed_quantity(parked.spell_id) is parked_pool
    owner.notch_spell(spell_index=parked.spell_index, spell=parked)
    leased = owner.meld(spell=Session)
    assert parked_pool.count == 1
    ReleaseManagedSpell().release(leased)
    assert parked_pool.idle_count == 1


def test_a_failed_transfer_without_a_move_leaves_a_parked_version_with_the_owner(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The parked version's composed target pool is discarded and its stamp goes back to the owner."""
    owner_book, target_book, owner, target, spell_id = _world()
    parked = _park_second_version(owner_book, owner, spell_id)
    parked_pool = owner._creations.get_managed_quantity(parked.spell_id)

    _failing_transfer(owner, target, spell_id, False, monkeypatch)

    assert target._creations.get_managed_quantity(parked.spell_id) is None
    assert owner._creations.get_managed_quantity(parked.spell_id) is parked_pool
    owner.notch_spell(spell_index=parked.spell_index, spell=parked)
    owner.meld(spell=Session)
    assert parked_pool.count == 1


def test_a_failed_transfer_leaves_a_unique_object_with_the_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """After the rollback the owner's meld returns the object it built before; the target stores none."""
    owner_book, target_book, owner, target, spell_id = _world(Keeper)
    first = owner.meld(spell_id=spell_id)

    _failing_transfer(owner, target, spell_id, True, monkeypatch)

    assert owner.meld(spell_id=spell_id) is first
    # Nothing of the spell is filed in the target, under any binding (STORY-2026-10-25-creations_store_slots_by_binding).
    assert target._creations.count_spell_creations(spell_id) == 0


def test_a_parked_unique_version_moved_and_notched_in_stores_its_object_in_the_target() -> None:
    """The moved parked version names the target's store, so its first meld there stores the object there."""
    owner_book, target_book, owner, target, spell_id = _world(Keeper)
    parked = _park_second_version(owner_book, owner, spell_id, Keeper)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)
    target.notch_spell(spell_index=parked.spell_index, spell=parked)
    built = target.meld(spell=Keeper)

    assert target._creations.get_creation(parked.store_key) is built
    assert owner._creations.count_spell_creations(parked.spell_id) == 0


def _refused_text(owner: Conduit, target: Conduit, spell_id: str, include_dependencies: bool = False) -> str:
    """
    Try a transfer without the objects, and return what its refusal says.

    Args:
        owner: The root that owns the spell.
        target: The root that would get it.
        spell_id: The spell to transfer.
        include_dependencies: Whether its dependencies come along.

    Returns:
        str: The text of the RuntimeError.
    """
    with pytest.raises(RuntimeError) as refusal:
        owner.transfer_spell_ownership(spell=spell_id, target_conduit=target, move_creations=False,
                                       include_dependencies=include_dependencies)
    return str(refusal.value)


def test_a_transfer_without_the_objects_is_refused_while_some_are_out() -> None:
    """The error names the spell, how many are out, and both ways on. Nothing has changed, and the owner goes on."""
    _, _, owner, target, spell_id = _world()
    with owner.managed_spell_meld(spell_id=spell_id) as idle:
        out = [owner.meld(spell_id=spell_id), owner.meld(spell_id=spell_id)]

    text = _refused_text(owner, target, spell_id)

    assert "'Session'" in text and "Still out: 2." in text
    assert "ReleaseManagedSpell().release(" in text and "move_creations=True" in text
    assert _registry(owner, target) == [(spell_id, "owner", 3, 1)]
    assert target._creations.get_managed_quantity(spell_id) is None
    assert owner.meld(spell_id=spell_id) is idle
    assert not any(session.closed for session in (idle, *out))


def test_a_transfer_without_the_objects_goes_through_once_they_are_back() -> None:
    """One that is still out is enough to refuse it. After the last one, the new owner starts with an empty pool."""
    _, _, owner, target, spell_id = _world()
    first, second = owner.meld(spell_id=spell_id), owner.meld(spell_id=spell_id)
    ReleaseManagedSpell().release(first)
    assert "Still out: 1." in _refused_text(owner, target, spell_id)

    ReleaseManagedSpell().release(second)
    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target, move_creations=False)

    assert _registry(owner, target) == [(spell_id, "target", 0, 0)]
    assert target.meld(spell_id=spell_id) not in (first, second)
    assert not first.closed and not second.closed


def test_an_object_of_a_version_that_isnt_active_refuses_it_too() -> None:
    """
    That version's pool would stay behind as well. Its object could then get into the pool that comes back later.

    So a pool with a limit of 1 lent out two objects (#519).
    """
    owner_book, _, owner, target, spell_id = _world()
    out = owner.meld(spell_id=spell_id)
    second = _park_second_version(owner_book, owner, spell_id)
    owner.notch_spell(spell_index=second.spell_index, spell=second)

    assert "Still out: 1." in _refused_text(owner, target, second.spell_id)

    ReleaseManagedSpell().release(out)
    owner.transfer_spell_ownership(spell=second.spell_id, target_conduit=target, move_creations=False)
    assert target.get_spell_by_spell_id(spell_id)._owner_conduit_id == target.id


def test_an_object_that_a_pool_hasnt_built_doesnt_hide_one_that_is_out_of_another_pool() -> None:
    """Each version has a pool of its own. One with an object too many doesn't make up for one that is missing."""
    owner_book, _, owner, target, spell_id = _world()
    second = _park_second_version(owner_book, owner, spell_id)
    ReleaseManagedSpell().release(Session())
    owner.notch_spell(spell_index=second.spell_index, spell=second)
    owner.meld(spell_id=second.spell_id)
    assert _registry(owner, target) == sorted([(spell_id, "owner", 0, 1), (second.spell_id, "owner", 1, 0)])

    assert "Still out: 1." in _refused_text(owner, target, second.spell_id)


def test_an_object_that_was_lost_counts_as_out_and_the_ordinary_transfer_still_goes_through() -> None:
    """Nobody can give it back any more. Then the pool has to move along, and it goes on counting that object."""
    _, _, owner, target, spell_id = _world()
    owner.meld(spell_id=spell_id)
    Session.built.clear()
    gc.collect()

    assert "Still out: 1." in _refused_text(owner, target, spell_id)

    owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)
    assert _registry(owner, target) == [(spell_id, "target", 1, 0)]


def test_an_ordinary_transfer_goes_through_while_objects_are_out() -> None:
    """The pool moves along, so each object goes back into it: by its class, and by leaving its `with` block."""
    _, _, owner, target, spell_id = _world()
    by_class = owner.meld(spell_id=spell_id)
    with owner.managed_spell_meld(spell_id=spell_id) as by_block:
        owner.transfer_spell_ownership(spell=spell_id, target_conduit=target)
        assert _registry(owner, target) == [(spell_id, "target", 2, 0)]
        ReleaseManagedSpell().release(by_class)

    assert _registry(owner, target) == [(spell_id, "target", 2, 2)]
    assert {target.meld(spell_id=spell_id), target.meld(spell_id=spell_id)} == {by_class, by_block}


def test_a_pooled_dependency_that_comes_along_is_looked_at_too() -> None:
    """The error names the dependency, and the consumer hasn't moved either. With the objects, both go together."""
    _, _, owner, target, spell_id = _world()
    desk_id = owner.bind(spell=Desk, existence=Existence.unique, permissions="create")
    desk = owner.meld(spell=Desk)

    text = _refused_text(owner, target, desk_id, include_dependencies=True)

    assert "'Session'" in text and "Still out: 1." in text
    assert owner.meld(spell=Desk) is desk
    owner.transfer_spell_ownership(spell=desk_id, target_conduit=target, include_dependencies=True)
    assert target.meld(spell=Desk) is desk
    ReleaseManagedSpell().release(desk.session)
    assert _registry(owner, target) == [(spell_id, "target", 1, 1)]


def test_a_pooled_dependency_that_stays_doesnt_matter() -> None:
    """Its pool stays in use at the old owner, so the consumer can go without its object while one is out."""
    _, _, owner, target, spell_id = _world()
    desk_id = owner.bind(spell=Desk, existence=Existence.unique, permissions="create")
    desk = owner.meld(spell=Desk)

    owner.transfer_spell_ownership(spell=desk_id, target_conduit=target, move_creations=False)

    assert target.get_spell_by_spell_id(desk_id)._owner_conduit_id == target.id
    ReleaseManagedSpell().release(desk.session)
    assert _registry(owner, target) == [(spell_id, "owner", 1, 1)]


def test_a_pool_that_was_left_behind_ends_when_its_spell_comes_back() -> None:
    """
    A root has one pool for a spell, so the arriving one takes the place, and the old one's idle objects are closed.

    Version 1's pool is parked when the spell goes to the target without its objects, so it stays at the owner. Nobody
    can lease from it there: the owner doesn't own the spell any more.
    """
    owner_book, _, owner, target, spell_id = _world()
    left_behind = _lease_two(owner, spell_id)
    second = _park_second_version(owner_book, owner, spell_id)
    owner.notch_spell(spell_index=second.spell_index, spell=second)
    owner.transfer_spell_ownership(spell=second.spell_id, target_conduit=target, move_creations=False)
    old_pool = owner._creations.get_managed_quantity(spell_id)
    assert old_pool is not None and old_pool.idle_count == 2
    with pytest.raises(KeyError):
        owner.managed_spell_meld(spell_id=spell_id)
    assert not any(session.closed for session in left_behind), "leaving it behind closes nothing"

    target.notch_spell(spell_index=second.spell_index, spell_id=spell_id)
    with target.managed_spell_meld(spell_id=spell_id) as arriving:
        pass
    target.transfer_spell_ownership(spell=spell_id, target_conduit=owner)

    assert all(session.closed for session in left_behind)
    assert owner._creations.get_managed_quantity(spell_id) is not old_pool
    assert not arriving.closed
    with owner.managed_spell_meld(spell_id=spell_id) as leased:
        assert leased is arriving
