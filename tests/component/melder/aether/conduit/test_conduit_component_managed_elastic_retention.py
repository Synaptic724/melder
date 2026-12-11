"""
Component: an elastic managed spell's retention settings reach its live pool (0.2.8322, GitHub #351).

Through a real dynamic Spellbook and its root conduit: the five settings bound with the spell size the pool the root's
store composes for it; a pool bound with no pressure window keeps no burst of released objects, where the defaults keep
it; `cleanup_spell` and `bind` with other settings re-size the same pool and destroy nothing; `bind_inactive` stages a
version with settings and a pool of its own, which a notch makes the one melds lease from; and Bind refuses a setting
outside `elastic` before anything is registered. Run under `-X gil=0`.
"""
from collections.abc import Iterator
from typing import Any, Dict, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.creations.managed_spell_quantity import ManagedSpellQuantity
from melder.aether.conduit.creations.release_managed_spell import ReleaseManagedSpell
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

SETTINGS: Dict[str, Any] = {
    "managed_spell_baseline_idle": 4,
    "managed_spell_stretch_percent": 25,
    "managed_spell_settle_time_seconds": 30,
    "managed_spell_decay_percent_per_interval": 50,
    "managed_spell_decay_interval_seconds": 5,
}


class Anchor:
    """A plain unique binding so the root has an ordinary spell beside the managed one."""


class Worker:
    """The managed class: a disposal method that logs through the class."""

    log: List[str] = []

    def close(self) -> None:
        """Record one disposal."""
        Worker.log.append("close")


class WorkerNext(Worker):
    """A second version of Worker: new code, so a new spell_id staged on Worker's index."""

    version = 2


def _reset_aether() -> None:
    """Install a fresh Aether (and with it a fresh release registry) for Spellbook and Conduit."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """A fresh Aether and an empty log per test."""
    _reset_aether()
    Worker.log = []
    yield
    _reset_aether()


def _options(spell: type = Worker, **settings: Any) -> Dict[str, Any]:
    """
    Bind options of a Worker version at Worker's one address, with `settings` as its managed settings.

    Args:
        spell: The version's class.
        **settings: Managed bind options.

    Returns:
        Dict[str, Any]: Keyword arguments for `bind` and `bind_inactive`.
    """
    return dict(
        spell=spell, spellframe="workers", binding_name="worker", existence=Existence.managed_spell_quantity,
        permissions="create", disposal_method_names=["close"], **settings,
    )


def _dynamic_book() -> Spellbook:
    """
    A dynamic-posture Spellbook in the default frame, with Anchor bound.

    Returns:
        Spellbook: The Book, not yet conjured.
    """
    configuration = SpellbookConfiguration(aether_frame="default")
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    book = Spellbook(aetheric_frame="default", configuration=configuration)
    book.bind(spell=Anchor, existence=Existence.unique, permissions="create")
    return book


def _dynamic_root(**settings: Any) -> Tuple[Spellbook, Conduit, str]:
    """
    A conjured dynamic root with Anchor and Worker bound managed.

    Args:
        **settings: Worker's managed settings.

    Returns:
        Tuple[Spellbook, Conduit, str]: The Book, its root and Worker's spell_id.
    """
    book = _dynamic_book()
    spell_id = book.bind(**_options(**settings))
    root = book.conjure(dynamic=True, name="elastic-settings")
    return book, root, spell_id


def _pool_of(root: Conduit, spell_id: str) -> ManagedSpellQuantity:
    """
    Return the pool the root's store holds for a Worker version.

    Args:
        root: The owning root.
        spell_id: The version's spell_id.

    Returns:
        ManagedSpellQuantity: The pool.
    """
    pool = root._creations.get_managed_quantity(spell_id)
    assert pool is not None
    return pool


def _retention(pool: ManagedSpellQuantity) -> Tuple[Any, ...]:
    """
    The pool's band and timing as `describe()` reports them.

    Args:
        pool: The pool.

    Returns:
        Tuple[Any, ...]: Baseline, ceiling, stretch, settle, decay percent and decay interval.
    """
    snapshot = pool.describe()
    return (
        snapshot["baseline_idle"], snapshot["max_idle"], snapshot["stretch_percent"],
        snapshot["settle_time_seconds"], snapshot["decay_percent_per_interval"], snapshot["decay_interval_seconds"],
    )


def _burst(root: Conduit, spell_id: str, size: int) -> None:
    """
    Lease `size` objects at once through melds, then release every one.

    Args:
        root: The root to meld through.
        spell_id: The managed version to lease.
        size: How many objects are out at once.
    """
    objects = [root.meld(spell_id=spell_id) for _ in range(size)]
    for obj in objects:
        ReleaseManagedSpell().release(obj)


def test_the_bound_settings_size_the_pool_the_root_composes() -> None:
    """The Spell carries the normalized settings and its pool runs with them, the limit as its ceiling."""
    book, root, spell_id = _dynamic_root(managed_spell_limit=64, **SETTINGS)
    try:
        spell = book.find_spell_by_spell_id(spell_id)
        assert (
            spell.managed_spell_baseline_idle,
            spell.managed_spell_stretch_percent,
            spell.managed_spell_settle_time_seconds,
            spell.managed_spell_decay_percent_per_interval,
            spell.managed_spell_decay_interval_seconds,
        ) == (4, 25, 30.0, 50, 5.0)
        assert _retention(_pool_of(root, spell_id)) == (4, 64, 25, 30.0, 50, 5.0)
    finally:
        root.cleanup()
        book.cleanup()


def test_a_pool_bound_with_no_pressure_window_keeps_no_burst() -> None:
    """Baseline 1 and a settle time of 0: each release above one idle object disposes the oldest."""
    book, root, spell_id = _dynamic_root(
        managed_spell_limit=10, managed_spell_baseline_idle=1, managed_spell_settle_time_seconds=0,
    )
    try:
        _burst(root, spell_id, 4)
        pool = _pool_of(root, spell_id)
        assert (pool.count, pool.idle_count, Worker.log) == (1, 1, ["close", "close", "close"])
    finally:
        root.cleanup()
        book.cleanup()


def test_the_default_settings_keep_the_same_burst() -> None:
    """The same burst under the defaults (limit 10: ten idle objects kept) disposes nothing."""
    book, root, spell_id = _dynamic_root(managed_spell_limit=10)
    try:
        _burst(root, spell_id, 4)
        pool = _pool_of(root, spell_id)
        assert (pool.count, pool.idle_count, Worker.log) == (4, 4, [])
    finally:
        root.cleanup()
        book.cleanup()


def test_rebinding_with_other_settings_resizes_the_same_pool() -> None:
    """cleanup_spell, then bind with a baseline and a decay interval: one spell_id and pool, every object alive."""
    book, root, spell_id = _dynamic_root(managed_spell_limit=64)
    try:
        _burst(root, spell_id, 3)
        pool = _pool_of(root, spell_id)
        root.cleanup_spell(spell=book.find_spell_by_spell_id(spell_id))
        rebound_id = root.bind(
            **_options(managed_spell_limit=64, managed_spell_baseline_idle=2, managed_spell_decay_interval_seconds=5),
        )
        assert rebound_id == spell_id
        assert _pool_of(root, spell_id) is pool
        assert _retention(pool) == (2, 64, 0, 1800.0, 10, 5.0)
        assert (pool.count, pool.idle_count, Worker.log) == (3, 3, [])
        assert root.meld(spell_id=spell_id) is not None
    finally:
        root.cleanup()
        book.cleanup()


def test_bind_inactive_stages_a_version_with_its_own_settings_and_pool() -> None:
    """A staged version carries its settings and gets a pool sized by them; after a notch melds lease from it."""
    book, root, spell_id = _dynamic_root(managed_spell_limit=64, managed_spell_baseline_idle=3)
    try:
        index = book.find_spell_by_spell_id(spell_id).spell_index
        parked_id = root.bind_inactive(
            spell_index=index,
            **_options(
                WorkerNext, managed_spell_limit=32, managed_spell_baseline_idle=6, managed_spell_settle_time_seconds=0,
            ),
        )
        parked = book.find_spell_by_spell_id(parked_id)
        assert (parked.managed_spell_baseline_idle, parked.managed_spell_settle_time_seconds) == (6, 0.0)
        assert _retention(_pool_of(root, parked_id)) == (6, 32, 0, 0.0, 10, 600.0)
        assert _retention(_pool_of(root, spell_id))[:2] == (3, 64)
        root.notch_spell(spell_index=index, spell_id=parked_id)
        leased = root.meld(spell_id=parked_id)
        assert type(leased) is WorkerNext
        assert _pool_of(root, parked_id).count == 1
        ReleaseManagedSpell().release(leased, spell_id=parked_id)
        assert _pool_of(root, parked_id).idle_count == 1
    finally:
        root.cleanup()
        book.cleanup()


def test_a_setting_on_a_limited_binding_is_refused_with_nothing_registered() -> None:
    """Bind refuses a baseline on limited_quantity before registering; a corrected bind then succeeds."""
    book = _dynamic_book()
    try:
        with pytest.raises(ValueError, match="managed_spell_baseline_idle only apply to managed_spell_mode 'elastic'"):
            book.bind(
                **_options(
                    managed_spell_mode="limited_quantity", managed_spell_limit=2, managed_spell_baseline_idle=1,
                ),
            )
        assert book.find_spell_by_spell_id(Bind.spell_id_inspector(Worker)) is None
        spell_id = book.bind(**_options(managed_spell_mode="limited_quantity", managed_spell_limit=2))
        assert book.find_spell_by_spell_id(spell_id).managed_spell_baseline_idle is None
    finally:
        book.cleanup()
