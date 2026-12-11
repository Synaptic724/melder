"""
Unit tests: stamping an owner gives a managed spell its pool (STORY-2026-10-15-managed_quantity_pool, S3).

`Spell._add_owned_conduit` is every owner stamp - conjure, a post-conjure bind or bind_inactive, the transfer flip.
For a managed version it asks the owner root's store for the version's pool (`ensure_managed_quantity`, idempotent);
every other existence is stamped exactly as before.

Every test runs in a fresh, booted Aether (`fresh_aether_world`): a real root store registers the pool it composes
with the hosted `ReleaseManagedSpell`, so the result must not depend on the test module that ran before.
"""
from collections.abc import Iterator
from typing import Any, List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.creations.conduit_creations import ConduitCreations
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_types.spell_types import SpellType
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization.creation_gate_controller import CreationGateController


def _reset_world() -> None:
    """
    Install a fresh Aether, and with it the hosted ReleaseManagedSpell, for this module's stamps.

    A stamp into a real root store registers the version's pool with `ReleaseManagedSpell()`, which exists only
    while an Aether hosts it. A module that ran before this one can leave none: the frame tests reset the Aether
    singleton after each test and boot no new one. `Spellbook` and `Conduit` keep a class-level Aether reference,
    re-pointed here so the modules that run after this one meet the live instance (as `_reset_world` does in the
    managed store tests).
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether_world() -> Iterator[None]:
    """A fresh, booted Aether around every test, whatever the test module that ran before left behind."""
    _reset_world()
    yield
    _reset_world()


class _States:
    """SpellSystemStates stand-in: Spell construction only reads the reference."""


class _SpellbookStub:
    """Minimal owner: the Spell reads `_spell_system_states` and enters the Book's cleanup route on cleanup."""

    def __init__(self) -> None:
        """Hold a states stand-in."""
        self._spell_system_states = _States()

    def cleanup_spell(self, *, spell: Spell) -> None:
        """Run the local teardown the way the Book's cleanup route does."""
        spell._spellbook_cleanup = True
        spell.cleanup()


class Pooled:
    """A managed target class."""

    def close(self) -> None:
        """Release nothing."""


class _RecordingStore:
    """Store stand-in recording each ensure request."""

    def __init__(self) -> None:
        """Start with no requests."""
        self.ensured: List[Any] = []

    def ensure_managed_quantity(self, spell: Any) -> None:
        """Record the request."""
        self.ensured.append(spell)


def _spell(existence: Existence = Existence.managed_spell_quantity, **options: Any) -> Spell:
    """
    Build one class Spell.

    Args:
        existence: Its Existence.
        **options: Managed options for the constructor.

    Returns:
        Spell: The Spell.
    """
    if existence is Existence.managed_spell_quantity:
        options.setdefault("managed_spell_mode", ManagedSpellMode.elastic)
        options.setdefault("managed_spell_limit", 256)
    return Spell(
        spell=Pooled,
        spell_index=SpellIndex("managed-version"),
        spellframe=None,
        binding_name=None,
        spell_name="Pooled",
        existence=existence,
        spell_type=SpellType.SPELL,
        spell_id="managed-version",
        permissions=Permissions.create,
        aetheric_frame="default",
        spellbook=_SpellbookStub(),
        disposal_method_names=["close"],
        **options,
    )


def _stamp(spell: Spell, creations: Any) -> None:
    """
    Stamp the spell's owner the way conjure does.

    Args:
        spell: The Spell.
        creations: The owner root's store.
    """
    spell._add_owned_conduit(
        "root-1",
        "root",
        creations,
        dynamic_environment=False,
        creation_gate_controller=CreationGateController(),
        caching_enabled=False,
    )


def test_stamping_a_managed_spell_ensures_its_pool() -> None:
    """The owner store is asked once per stamp for the version's pool."""
    spell = _spell()
    store = _RecordingStore()
    try:
        _stamp(spell, store)
        assert store.ensured == [spell]
        assert spell._owner_creations is store
    finally:
        spell.cleanup()


def test_stamping_into_a_real_root_store_creates_the_pool_there() -> None:
    """The pool lands in the owner root's store under the spell_id, composed from the Spell."""
    spell = _spell(managed_spell_mode=ManagedSpellMode.limited_quantity, managed_spell_limit=5)
    store = ConduitCreations(conduit_id="root-1")
    try:
        _stamp(spell, store)
        pool = store.get_managed_quantity("managed-version")
        assert (pool.spell, pool.mode, pool.limit, pool.owner_conduit_id) == (
            spell, ManagedSpellMode.limited_quantity, 5, "root-1",
        )
        _stamp(spell, store)
        assert store.get_managed_quantity("managed-version") is pool
    finally:
        store.cleanup()
        spell.cleanup()


def test_stamping_a_non_managed_spell_asks_for_no_pool() -> None:
    """Every other existence is stamped as before."""
    spell = _spell(existence=Existence.unique)
    store = _RecordingStore()
    try:
        _stamp(spell, store)
        assert store.ensured == []
    finally:
        spell.cleanup()


def test_stamping_without_a_store_asks_for_no_pool() -> None:
    """A stamp that carries no store (no owner scope to hold a pool) composes nothing."""
    spell = _spell()
    try:
        _stamp(spell, None)
        assert spell._owner_creations is None
    finally:
        spell.cleanup()
