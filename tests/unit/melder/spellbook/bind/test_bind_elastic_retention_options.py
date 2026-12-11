"""
Unit: the five elastic retention settings at the Bind seam (0.2.8322, GitHub #351).

A managed binding in `elastic` mode may set `managed_spell_baseline_idle`, `managed_spell_stretch_percent`,
`managed_spell_settle_time_seconds`, `managed_spell_decay_percent_per_interval` and
`managed_spell_decay_interval_seconds` - the parameters of the elastic pool, fixed until 0.2.8322. Bind checks them
once, after the limit (the baseline is bounded by it), refuses them on the other two modes and on every other existence
before a Spell exists, and hands the Spell the normalized values: ints as ints, seconds as floats, None where the
binding left one unset (the pool's default). They are settings of the binding, never part of the spell_id.
"""
import math
from typing import Any, Dict, List, Tuple

import pytest

from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.aether.spellbook.spell_compiler.spell_examiner.profiles.binding_profile import (
    ClassBindingProfile,
    SpellBindingKind,
    SpellBindingProfile,
)
from melder.aether.spellbook.spell_compiler.spell_examiner.profiles.general_profile import (
    SpellGeneralProfile,
)

RETENTION_NAMES: Tuple[str, ...] = (
    "managed_spell_baseline_idle",
    "managed_spell_stretch_percent",
    "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval",
    "managed_spell_decay_interval_seconds",
)
VALID_SETTINGS: Dict[str, Any] = {
    "managed_spell_baseline_idle": 4,
    "managed_spell_stretch_percent": 25,
    "managed_spell_settle_time_seconds": 30,
    "managed_spell_decay_percent_per_interval": 50,
    "managed_spell_decay_interval_seconds": 5,
}
INT_SETTINGS: Tuple[str, ...] = (
    "managed_spell_baseline_idle", "managed_spell_stretch_percent", "managed_spell_decay_percent_per_interval",
)


# -------------------------
# Targets and test doubles
# -------------------------


class PooledTarget:
    """A managed target class with one zero-argument reset method."""

    def reset(self) -> None:
        """Zero-argument reset."""


class StubSpell:
    """Records the keywords Bind constructs a Spell with; counts constructions."""

    constructed: List["StubSpell"] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """
        Capture the construction keywords.

        Args:
            *args: Positional arguments, kept for completeness.
            **kwargs: The keywords Bind passes the Spell.
        """
        self.args = args
        self.kwargs = kwargs
        StubSpell.constructed.append(self)


class StubGeneralProfile(SpellGeneralProfile):
    """General profile whose completion step records nothing (the stub spell is not a real Spell)."""

    def complete_with_spell(self, spell: Any) -> None:
        """
        Accept the stub spell.

        Args:
            spell: The stub spell.
        """
        self.resolution_profile = object()


class StubExaminer:
    """Examiner double returning one fixed binding profile for any target."""

    def __init__(self, profile: SpellBindingProfile) -> None:
        """
        Hold the profile to return.

        Args:
            profile: The binding profile every call returns.
        """
        self.profile = profile

    def create_profile(self, obj: Any, profile_name: str, show_dunders: bool = False, max_repr: int = 120) -> Any:
        """
        Return the fixed profile wrapped in a general profile.

        Args:
            obj: The target (ignored).
            profile_name: The profile name (ignored).
            show_dunders: Ignored.
            max_repr: Ignored.

        Returns:
            Any: A general profile around the fixed binding profile.
        """
        return StubGeneralProfile(binding_profile=self.profile, resolution_profile=None)

    def cleanup(self) -> None:
        """Nothing to release."""


class StubSpellbook:
    """The Spellbook read Bind makes here: no configured disposal names."""

    def __init__(self) -> None:
        """No configured disposal names."""
        self._configured_disposal_method_names = frozenset()


def class_profile() -> ClassBindingProfile:
    """
    The class profile the examiner double returns; it decides no spell_id (bind's id is the target's code).

    Returns:
        ClassBindingProfile: A profile of `PooledTarget`.
    """
    return ClassBindingProfile(
        kind=SpellBindingKind.CLASS,
        original_object=PooledTarget,
        name="Pooled",
        qualname="Pooled",
        module="golden_mod",
        bases=["object"],
        mro=["Pooled", "object"],
        annotations={},
        origin_file=None,
        origin_line=None,
        init_signature="(self)",
        source_preview="",
        is_dataclass=False,
        decorated=False,
        method_names=["reset"],
    )


@pytest.fixture(autouse=True)
def patch_bind(monkeypatch: pytest.MonkeyPatch) -> Any:
    """
    Replace Spell with the recording double, the examiner with the fixed-profile double, and neutralize the guard.

    raising=True keeps every seam loud: a rename makes this fixture fail instead of patching nothing.
    """
    StubSpell.constructed = []
    monkeypatch.setattr("melder.aether.spellbook.bind.bind.Spell", StubSpell, raising=True)
    monkeypatch.setattr("melder.aether.spellbook.bind.bind.assert_allowed", lambda *a, **k: None, raising=True)
    monkeypatch.setattr(
        "melder.aether.spellbook.bind.bind.SpellExaminer", lambda: StubExaminer(class_profile()), raising=True,
    )
    yield


def bind_with(existence: Existence = Existence.managed_spell_quantity, **options: Any) -> StubSpell:
    """
    Bind `PooledTarget` through a fresh Bind with the given existence and options.

    Args:
        existence: The binding's existence.
        **options: Bind keywords (the managed options among them).

    Returns:
        StubSpell: The Spell double Bind constructed.
    """
    binder = Bind(StubSpellbook())
    try:
        return binder.bind(Permissions.create, existence, aetheric_frame="f", spell=PooledTarget, **options)
    finally:
        binder.cleanup()


def retention_values(spell: StubSpell) -> Tuple[Any, ...]:
    """
    The five retention values Bind handed the Spell, in `RETENTION_NAMES` order.

    Args:
        spell: The Spell double.

    Returns:
        Tuple[Any, ...]: The five values.
    """
    return tuple(spell.kwargs[name] for name in RETENTION_NAMES)


# -------------------------
# Normalization
# -------------------------


def test_an_elastic_binding_without_settings_hands_the_spell_five_nones() -> None:
    """Unset settings stay None, so the pool keeps its defaults and the manifest hashes nothing new."""
    spell = bind_with()
    assert spell.kwargs["managed_spell_mode"] is ManagedSpellMode.elastic
    assert retention_values(spell) == (None, None, None, None, None)


def test_an_elastic_binding_hands_the_spell_its_settings_normalized() -> None:
    """Ints stay ints and seconds become floats; 30 and 5 seconds arrive as 30.0 and 5.0."""
    spell = bind_with(managed_spell_limit=64, **VALID_SETTINGS)
    values = retention_values(spell)
    assert values == (4, 25, 30.0, 50, 5.0)
    assert [type(value) for value in values] == [int, int, float, int, float]


@pytest.mark.parametrize("name", RETENTION_NAMES)
def test_one_setting_leaves_the_other_four_unset(name: str) -> None:
    """Each setting is independent: binding one leaves the others None."""
    spell = bind_with(managed_spell_limit=64, **{name: VALID_SETTINGS[name]})
    values = dict(zip(RETENTION_NAMES, retention_values(spell)))
    assert values.pop(name) == VALID_SETTINGS[name]
    assert set(values.values()) == {None}


@pytest.mark.parametrize(
    "settings",
    [
        {"managed_spell_baseline_idle": 0},
        {"managed_spell_baseline_idle": 64},
        {"managed_spell_stretch_percent": 0},
        {"managed_spell_stretch_percent": 1000},
        {"managed_spell_settle_time_seconds": 0},
        {"managed_spell_decay_percent_per_interval": 0},
        {"managed_spell_decay_percent_per_interval": 100},
        {"managed_spell_decay_interval_seconds": 0.001},
    ],
)
def test_the_range_boundaries_are_accepted(settings: Dict[str, Any]) -> None:
    """A baseline of 0 or the limit, 0 settle time, 0 or 100 percent decay and any stretch are valid settings."""
    ((name, value),) = settings.items()
    spell = bind_with(managed_spell_limit=64, **settings)
    expected = tuple(
        (float(value) if "seconds" in name else value) if other == name else None for other in RETENTION_NAMES
    )
    values = retention_values(spell)
    assert values == expected
    assert type(values[RETENTION_NAMES.index(name)]) is (float if "seconds" in name else int)


def test_the_baseline_is_bounded_by_the_default_limit_too() -> None:
    """With no limit given the elastic limit is 256, so a baseline of 256 binds and 257 is refused."""
    assert bind_with(managed_spell_baseline_idle=256).kwargs["managed_spell_baseline_idle"] == 256
    with pytest.raises(ValueError, match="managed_spell_baseline_idle must be between 0 and 256, got 257"):
        bind_with(managed_spell_baseline_idle=257)


# -------------------------
# Refusals: mode and existence
# -------------------------


@pytest.mark.parametrize("name", RETENTION_NAMES)
@pytest.mark.parametrize(
    "mode_options",
    [
        {"managed_spell_mode": "limited_quantity", "managed_spell_limit": 4},
        {"managed_spell_mode": ManagedSpellMode.queue, "managed_spell_limit": 4, "managed_spell_timeout_seconds": 1.0},
    ],
)
def test_a_setting_outside_the_elastic_mode_is_refused(mode_options: Dict[str, Any], name: str) -> None:
    """limited_quantity and queue never stretch or decay: a setting there is a ValueError naming it, nothing built."""
    with pytest.raises(ValueError, match=f"{name} only apply to managed_spell_mode 'elastic'") as caught:
        bind_with(**mode_options, **{name: VALID_SETTINGS[name]})
    assert "managed_spell_mode='elastic'" in str(caught.value)
    assert StubSpell.constructed == []


def test_several_refused_settings_are_named_together() -> None:
    """Two settings on a queue binding are refused in one message that names both."""
    with pytest.raises(ValueError) as caught:
        bind_with(
            managed_spell_mode="queue", managed_spell_limit=2, managed_spell_timeout_seconds=1.0,
            managed_spell_baseline_idle=1, managed_spell_decay_interval_seconds=5,
        )
    message = str(caught.value)
    assert "managed_spell_baseline_idle, managed_spell_decay_interval_seconds only apply" in message
    assert "Remove them" in message


@pytest.mark.parametrize("name", RETENTION_NAMES)
@pytest.mark.parametrize("existence", [Existence.unique, Existence.many, Existence.unique_per_conduit])
def test_a_setting_on_another_existence_is_refused(existence: Existence, name: str) -> None:
    """A retention setting on a non-managed binding is refused like the other managed options, nothing built."""
    with pytest.raises(ValueError, match=f"{name} only apply to Existence.managed_spell_quantity"):
        bind_with(existence, **{name: VALID_SETTINGS[name]})
    assert StubSpell.constructed == []


@pytest.mark.parametrize("existence", [Existence.unique, Existence.many])
def test_other_existences_hand_the_spell_five_nones(existence: Existence) -> None:
    """A binding of another existence carries no retention setting."""
    assert retention_values(bind_with(existence)) == (None, None, None, None, None)


# -------------------------
# Refusals: type and range
# -------------------------


@pytest.mark.parametrize("name", RETENTION_NAMES)
@pytest.mark.parametrize("value", [True, False, "4"])
def test_a_bool_or_a_string_is_refused(name: str, value: Any) -> None:
    """A bool is not a count or a number of seconds, and a string is not parsed: TypeError naming the setting."""
    with pytest.raises(TypeError, match=f"{name} must be"):
        bind_with(managed_spell_limit=64, **{name: value})
    assert StubSpell.constructed == []


@pytest.mark.parametrize("name", INT_SETTINGS)
def test_a_float_is_refused_where_an_int_is_expected(name: str) -> None:
    """The baseline, the stretch and the decay percent are whole numbers: 4.0 is a TypeError."""
    with pytest.raises(TypeError, match=f"{name} must be an int, got float"):
        bind_with(managed_spell_limit=64, **{name: 4.0})


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("managed_spell_baseline_idle", -1, "between 0 and 64, got -1"),
        ("managed_spell_baseline_idle", 65, "between 0 and 64, got 65"),
        ("managed_spell_stretch_percent", -1, "at least 0, got -1"),
        ("managed_spell_decay_percent_per_interval", -1, "between 0 and 100, got -1"),
        ("managed_spell_decay_percent_per_interval", 101, "between 0 and 100, got 101"),
    ],
)
def test_an_int_setting_out_of_its_range_is_refused(name: str, value: int, expected: str) -> None:
    """Each int setting has its range, the baseline's ending at the limit; the message names the setting and range."""
    with pytest.raises(ValueError, match=f"{name} must be {expected}"):
        bind_with(managed_spell_limit=64, **{name: value})
    assert StubSpell.constructed == []


def test_a_baseline_above_the_limit_names_the_limit() -> None:
    """The baseline's message says it is at most the limit, with the limit's value."""
    with pytest.raises(ValueError, match=r"at most managed_spell_limit \(8\)"):
        bind_with(managed_spell_limit=8, managed_spell_baseline_idle=9)


@pytest.mark.parametrize("value", [-1, -0.5, math.inf, math.nan])
def test_the_settle_time_must_be_finite_and_not_negative(value: float) -> None:
    """A negative, infinite or NaN settle time is a ValueError; 0 is allowed (no pressure window)."""
    expected = "managed_spell_settle_time_seconds must be a number of seconds finite and >= 0"
    with pytest.raises(ValueError, match=expected):
        bind_with(managed_spell_settle_time_seconds=value)


@pytest.mark.parametrize("value", [0, 0.0, -1, math.inf, math.nan])
def test_the_decay_interval_must_be_finite_and_positive(value: float) -> None:
    """A zero, negative, infinite or NaN decay interval is a ValueError."""
    expected = "managed_spell_decay_interval_seconds must be a number of seconds finite and > 0"
    with pytest.raises(ValueError, match=expected):
        bind_with(managed_spell_decay_interval_seconds=value)


# -------------------------
# The spell_id
# -------------------------


def test_retention_settings_do_not_change_the_spell_id() -> None:
    """The settings are the binding's, not the code's: every variant gets the class's one spell_id."""
    variants: List[Dict[str, Any]] = [
        {},
        dict(VALID_SETTINGS),
        {"managed_spell_baseline_idle": 0},
        {"managed_spell_decay_interval_seconds": 5.0},
    ]
    ids = {bind_with(managed_spell_limit=64, **variant).kwargs["spell_id"] for variant in variants}
    assert ids == {Bind.spell_id_inspector(PooledTarget)}
