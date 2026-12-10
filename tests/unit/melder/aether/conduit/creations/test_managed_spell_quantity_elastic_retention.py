"""
Unit: an elastic managed pool runs with the retention settings its binding chose (0.2.8322, GitHub #351).

`ManagedSpellQuantity` sizes an elastic pool from the Spell's five retention settings where the binding set them -
the idle floor (`managed_spell_baseline_idle`), the stretch headroom, the pressure window, the decay percent and the
decay interval - and from the elastic defaults (min(20, limit), 0, 1800 s, 10%, 600 s) where it did not. A rebind
under the same spell_id with other settings re-sizes the band the same way and destroys nothing. Every timing case runs
on a fake clock, so the stretch, the settle window and each decay step are exact.
"""
from typing import Any, Callable, Dict, List, Optional

import pytest

from melder.aether.conduit.creations.managed_spell_quantity import ManagedSpellQuantity
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode


class _Clock:
    """Mutable fake monotonic clock that drives the elastic retention."""

    def __init__(self, value: float = 0.0) -> None:
        """
        Start at the given reading.

        Args:
            value: The first reading.
        """
        self.value = value

    def __call__(self) -> float:
        """Return the current reading."""
        return self.value


class _Pooled:
    """A pooled object that writes its disposal to a shared log."""

    def __init__(self, label: str, log: List[str]) -> None:
        """
        Keep the label and the log.

        Args:
            label: Name written to the log.
            log: The test's shared, ordered log.
        """
        self.label = label
        self.log = log

    def close(self) -> None:
        """Log one disposal."""
        self.log.append(f"close:{self.label}")


class _SpellStub:
    """The Spell fields a pool reads, for one managed binding with its retention settings."""

    def __init__(
            self,
            *,
            mode: ManagedSpellMode = ManagedSpellMode.elastic,
            limit: int = 256,
            baseline_idle: Optional[int] = None,
            stretch_percent: Optional[int] = None,
            settle_time_seconds: Optional[float] = None,
            decay_percent_per_interval: Optional[int] = None,
            decay_interval_seconds: Optional[float] = None,
    ) -> None:
        """
        Keep the identity, the managed options and the five retention settings.

        Args:
            mode: The managed mode.
            limit: The managed limit.
            baseline_idle: The bound idle floor, or None for the default.
            stretch_percent: The bound stretch headroom, or None.
            settle_time_seconds: The bound pressure window, or None.
            decay_percent_per_interval: The bound decay percent, or None.
            decay_interval_seconds: The bound decay interval, or None.
        """
        self.spell_id = "managed-sid"
        self.spell_name = "Pooled"
        self.spell: type = _Pooled
        self.binding_name = "pooled"
        self.aetheric_frame = "frame-1"
        self.existence = Existence.managed_spell_quantity
        self.disposal_method_names = ["close"]
        self.managed_spell_mode = mode
        self.managed_spell_limit = limit
        self.managed_spell_timeout_seconds = 1.0 if mode is ManagedSpellMode.queue else None
        self.managed_spell_reset_methods = ()
        self.managed_spell_baseline_idle = baseline_idle
        self.managed_spell_stretch_percent = stretch_percent
        self.managed_spell_settle_time_seconds = settle_time_seconds
        self.managed_spell_decay_percent_per_interval = decay_percent_per_interval
        self.managed_spell_decay_interval_seconds = decay_interval_seconds


SETTINGS: Dict[str, Any] = {
    "baseline_idle": 4,
    "stretch_percent": 25,
    "settle_time_seconds": 30.0,
    "decay_percent_per_interval": 50,
    "decay_interval_seconds": 5.0,
}


def _pool(clock: _Clock, **options: Any) -> ManagedSpellQuantity:
    """
    Build one pool over a stub Spell, on the given fake clock.

    Args:
        clock: The fake clock.
        **options: `_SpellStub` keywords.

    Returns:
        ManagedSpellQuantity: The pool, owned by root "root-1".
    """
    return ManagedSpellQuantity(spell=_SpellStub(**options), owner_conduit_id="root-1", time_func=clock)


def _lease(pool: ManagedSpellQuantity, build: Callable[[], object]) -> object:
    """
    Lease the way an emitted plan does: an idle pop, else reserve a place and build.

    Args:
        pool: The pool.
        build: Builds the object when reserve hands back a place.

    Returns:
        object: The leased object.
    """
    try:
        return pool._idle.pop()
    except IndexError:
        served = pool.reserve()
        return build() if served is None else served


def _burst(pool: ManagedSpellQuantity, size: int, log: List[str]) -> None:
    """
    Lease `size` objects at once (each a miss on an empty pool), then give every one back in lease order.

    Args:
        pool: The pool.
        size: How many objects the burst holds at once.
        log: The disposal log the objects write to.
    """
    objects = [_lease(pool, lambda n=n: _Pooled(f"o{n}", log)) for n in range(size)]
    for obj in objects:
        pool.put_back(obj)


def _cycle(pool: ManagedSpellQuantity, log: List[str]) -> None:
    """
    Lease one object and give it back: a return that runs the pool's retention band at the clock's reading.

    Args:
        pool: The pool.
        log: The disposal log, for an object built when nothing is idle.
    """
    pool.put_back(_lease(pool, lambda: _Pooled("fresh", log)))


def _retention(pool: ManagedSpellQuantity) -> Dict[str, Any]:
    """
    The pool's retention policy as `describe()` reports it.

    Args:
        pool: The pool.

    Returns:
        Dict[str, Any]: Baseline, ceiling, target and the four timing settings.
    """
    snapshot = pool.describe()
    return {
        name: snapshot[name]
        for name in (
            "baseline_idle", "max_idle", "target_idle", "stretch_percent", "settle_time_seconds",
            "decay_percent_per_interval", "decay_interval_seconds",
        )
    }


# --- sizes ----------------------------------------------------------------------------------------------------------

def test_unset_settings_keep_the_elastic_defaults() -> None:
    """A binding that sets none runs as before 0.2.8322: baseline min(20, limit), no headroom, 1800 s, 10% per 600 s."""
    pool = _pool(_Clock())
    assert _retention(pool) == {
        "baseline_idle": 20, "max_idle": 256, "target_idle": 20, "stretch_percent": 0,
        "settle_time_seconds": 1800.0, "decay_percent_per_interval": 10, "decay_interval_seconds": 600.0,
    }


def test_the_pool_takes_each_setting_the_binding_gave() -> None:
    """Every bound setting replaces its default; the ceiling stays the limit and the target starts at the baseline."""
    pool = _pool(_Clock(), limit=64, **SETTINGS)
    assert _retention(pool) == {
        "baseline_idle": 4, "max_idle": 64, "target_idle": 4, "stretch_percent": 25,
        "settle_time_seconds": 30.0, "decay_percent_per_interval": 50, "decay_interval_seconds": 5.0,
    }


@pytest.mark.parametrize(
    ("option", "key", "value"),
    [
        ("stretch_percent", "stretch_percent", 75),
        ("settle_time_seconds", "settle_time_seconds", 12.5),
        ("decay_percent_per_interval", "decay_percent_per_interval", 0),
        ("decay_interval_seconds", "decay_interval_seconds", 1.0),
    ],
)
def test_one_setting_keeps_the_other_defaults(option: str, key: str, value: Any) -> None:
    """Setting one timing value leaves the baseline at min(20, limit) and the other values at their defaults."""
    pool = _pool(_Clock(), **{option: value})
    retention = _retention(pool)
    assert retention.pop(key) == value
    assert retention["baseline_idle"] == 20
    defaults = {
        "stretch_percent": 0, "settle_time_seconds": 1800.0, "decay_percent_per_interval": 10,
        "decay_interval_seconds": 600.0,
    }
    del defaults[key]
    assert {name: retention[name] for name in defaults} == defaults


def test_a_baseline_at_the_limit_is_a_fixed_capacity_pool_whatever_the_timing() -> None:
    """Baseline = limit: a return above it evicts the oldest idle object; the timing settings have nothing to act on."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=3, baseline_idle=3, settle_time_seconds=0.0, decay_percent_per_interval=100,
                 decay_interval_seconds=1.0)
    assert _retention(pool) == {
        "baseline_idle": 3, "max_idle": 3, "target_idle": 3, "stretch_percent": 0,
        "settle_time_seconds": 0.0, "decay_percent_per_interval": 100, "decay_interval_seconds": 1.0,
    }
    _burst(pool, 5, log)
    assert log == ["close:o0", "close:o1"]
    assert (pool.idle_count, pool.count, pool.target_idle) == (3, 3, 3)
    clock.value = 1000.0
    _cycle(pool, log)
    assert (pool.idle_count, pool.count, log) == (3, 3, ["close:o0", "close:o1"])


# --- stretch and the pressure window ----------------------------------------------------------------------------------

def test_stretch_percent_adds_headroom_while_a_burst_returns() -> None:
    """Baseline 2, stretch 50%: returns of a burst of 10 raise the target to 4, 7 and 12, never trimming."""
    log: List[str] = []
    pool = _pool(_Clock(), limit=100, baseline_idle=2, stretch_percent=50)
    _burst(pool, 10, log)
    assert (pool.target_idle, pool.idle_count, pool.count, log) == (12, 10, 10, [])


def test_without_stretch_a_burst_raises_the_target_to_its_size() -> None:
    """The same burst with the default 0% headroom keeps exactly what it built."""
    log: List[str] = []
    pool = _pool(_Clock(), limit=100, baseline_idle=2)
    _burst(pool, 10, log)
    assert (pool.target_idle, pool.idle_count, pool.count, log) == (10, 10, 10, [])


def test_a_zero_settle_time_keeps_no_burst() -> None:
    """With no pressure window a miss never stretches the target: each return above the baseline trims the oldest."""
    log: List[str] = []
    pool = _pool(_Clock(), limit=100, baseline_idle=2, settle_time_seconds=0.0)
    _burst(pool, 5, log)
    assert log == ["close:o0", "close:o1", "close:o2"]
    assert (pool.target_idle, pool.idle_count, pool.count) == (2, 2, 2)


def test_returns_within_the_settle_time_keep_the_burst() -> None:
    """A settle time of 30 s: a return at 29 s is still under pressure, so nothing decays or is trimmed."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=100, baseline_idle=2, settle_time_seconds=30.0)
    _burst(pool, 10, log)
    clock.value = 29.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, log) == (10, 10, [])


# --- decay ----------------------------------------------------------------------------------------------------------

def test_decay_follows_the_bound_percent_and_interval() -> None:
    """Settle 30 s, 50% per 60 s: the stretched target of 10 falls to 5 at 30 s and to 2 at 90 s, oldest trimmed."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=100, baseline_idle=2, settle_time_seconds=30.0, decay_percent_per_interval=50,
                 decay_interval_seconds=60.0)
    _burst(pool, 10, log)
    assert pool.target_idle == 10
    clock.value = 30.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, pool.count) == (5, 5, 5)
    assert log == ["close:o0", "close:o1", "close:o2", "close:o3", "close:o4"]
    clock.value = 89.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count) == (5, 5)
    clock.value = 90.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, pool.count) == (2, 2, 2)
    assert log[5:] == ["close:o5", "close:o6", "close:o7"]


def test_the_defaults_keep_the_same_burst_through_that_quiet_minute() -> None:
    """With the default 1800 s settle time the burst is still under pressure at 90 s: nothing decays."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=100, baseline_idle=2)
    _burst(pool, 10, log)
    clock.value = 90.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, log) == (10, 10, [])


def test_missed_decay_steps_apply_together_one_step_trimmed_per_return() -> None:
    """At 210 s four 60 s steps are due: the target drops to the baseline at once; a return trims one step's worth."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=100, baseline_idle=2, settle_time_seconds=30.0, decay_percent_per_interval=50,
                 decay_interval_seconds=60.0)
    _burst(pool, 10, log)
    clock.value = 210.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count) == (2, 5)
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, pool.count, len(log)) == (2, 2, 2, 8)


def test_a_zero_baseline_lets_a_settled_pool_drain_completely() -> None:
    """Baseline 0 and 100% decay: once settled, one return destroys every idle object."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=10, baseline_idle=0, settle_time_seconds=10.0, decay_percent_per_interval=100,
                 decay_interval_seconds=5.0)
    _burst(pool, 4, log)
    assert (pool.target_idle, pool.idle_count) == (4, 4)
    clock.value = 10.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, pool.count) == (0, 0, 0)
    assert sorted(log) == ["close:o0", "close:o1", "close:o2", "close:o3"]


def test_a_zero_decay_percent_still_decays_one_object_per_step() -> None:
    """0% per interval rounds up to a step of one: the target falls by one object per interval once settled."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=100, baseline_idle=2, settle_time_seconds=10.0, decay_percent_per_interval=0,
                 decay_interval_seconds=5.0)
    _burst(pool, 6, log)
    clock.value = 10.0
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, log) == (5, 5, ["close:o0"])


# --- rebind ---------------------------------------------------------------------------------------------------------

def test_a_rebind_with_new_settings_resizes_the_band_and_destroys_nothing() -> None:
    """Default pool stretched by a burst of 30, rebound with the five settings: new band, every object alive."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=64)
    _burst(pool, 30, log)
    assert pool.target_idle == 30
    pool._rebind_spell(_SpellStub(limit=64, **SETTINGS))
    assert _retention(pool) == {
        "baseline_idle": 4, "max_idle": 64, "target_idle": 4, "stretch_percent": 25,
        "settle_time_seconds": 30.0, "decay_percent_per_interval": 50, "decay_interval_seconds": 5.0,
    }
    assert (pool.count, pool.idle_count, log) == (30, 30, [])


def test_after_a_rebind_a_return_under_pressure_stretches_with_the_new_headroom() -> None:
    """The burst's miss still counts within the new 30 s window: 30 idle stretch the target to 30 + 25% = 37."""
    log: List[str] = []
    clock = _Clock()
    pool = _pool(clock, limit=64)
    _burst(pool, 30, log)
    pool._rebind_spell(_SpellStub(limit=64, **SETTINGS))
    _cycle(pool, log)
    assert (pool.target_idle, pool.idle_count, log) == (37, 30, [])


def test_a_rebind_with_equal_settings_keeps_the_stretched_target() -> None:
    """The same five settings again (an ownership transfer's restamp) re-point the Spell and keep the state."""
    log: List[str] = []
    pool = _pool(_Clock(), limit=64, **SETTINGS)
    _burst(pool, 12, log)
    # Baseline 4 and 25% headroom: the returns of 5, 7, 9 and 12 idle objects stretch the target to 6, 8, 11, 15.
    assert pool.target_idle == 15
    rebound = _SpellStub(limit=64, **SETTINGS)
    pool._rebind_spell(rebound)
    assert pool.spell is rebound
    assert (pool.target_idle, pool.count, pool.idle_count, log) == (15, 12, 12, [])


@pytest.mark.parametrize("option", sorted(SETTINGS))
def test_a_rebind_that_changes_one_setting_restarts_the_target_at_the_baseline(option: str) -> None:
    """Any one of the five differing is a new policy: the target restarts at the (possibly new) baseline."""
    log: List[str] = []
    pool = _pool(_Clock(), limit=64, **SETTINGS)
    _burst(pool, 12, log)
    changed = dict(SETTINGS)
    changed[option] = {"baseline_idle": 6, "stretch_percent": 10, "settle_time_seconds": 45.0,
                       "decay_percent_per_interval": 20, "decay_interval_seconds": 9.0}[option]
    pool._rebind_spell(_SpellStub(limit=64, **changed))
    assert pool.target_idle == changed["baseline_idle"]
    assert _retention(pool)["baseline_idle"] == changed["baseline_idle"]
    assert (pool.count, pool.idle_count, log) == (12, 12, [])


def test_a_rebind_to_limited_quantity_fixes_the_band_and_drops_the_elastic_settings() -> None:
    """Elastic with settings -> limited_quantity 5: baseline, ceiling and target 5; the timing back to the defaults."""
    pool = _pool(_Clock(), limit=64, **SETTINGS)
    assert (pool.baseline_idle, pool.describe()["stretch_percent"]) == (4, 25)
    pool._rebind_spell(_SpellStub(mode=ManagedSpellMode.limited_quantity, limit=5))
    assert _retention(pool) == {
        "baseline_idle": 5, "max_idle": 5, "target_idle": 5, "stretch_percent": 0,
        "settle_time_seconds": 1800.0, "decay_percent_per_interval": 10, "decay_interval_seconds": 600.0,
    }


def test_a_rebind_to_elastic_with_settings_sizes_the_band_like_a_fresh_pool() -> None:
    """limited_quantity 2 -> elastic with the five settings: the band a fresh pool of those settings gets."""
    pool = _pool(_Clock(), mode=ManagedSpellMode.limited_quantity, limit=2)
    pool._rebind_spell(_SpellStub(limit=64, **SETTINGS))
    assert _retention(pool) == _retention(_pool(_Clock(), limit=64, **SETTINGS)) == {
        "baseline_idle": 4, "max_idle": 64, "target_idle": 4, "stretch_percent": 25,
        "settle_time_seconds": 30.0, "decay_percent_per_interval": 50, "decay_interval_seconds": 5.0,
    }
