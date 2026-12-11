"""
Unit: a Spell carries the elastic retention settings Bind normalized (0.2.8322, GitHub #351).

The five settings are native, read-only per-version policy like the four managed options: set once at construction,
read through properties that refuse a cleaned Spell, never placed in `metadata`, and recorded in the binding manifest
only when set, so a Spell that sets none keeps the binding hash it had before they existed.
"""
from typing import Any, Callable, Dict, Tuple

import pytest

from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_types.spell_types import SpellType

RETENTION_NAMES: Tuple[str, ...] = (
    "managed_spell_baseline_idle",
    "managed_spell_stretch_percent",
    "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval",
    "managed_spell_decay_interval_seconds",
)
# One reader per property, so a parametrized test reads each one by its name.
READERS: Dict[str, Callable[[Spell], Any]] = {
    "managed_spell_baseline_idle": lambda spell: spell.managed_spell_baseline_idle,
    "managed_spell_stretch_percent": lambda spell: spell.managed_spell_stretch_percent,
    "managed_spell_settle_time_seconds": lambda spell: spell.managed_spell_settle_time_seconds,
    "managed_spell_decay_percent_per_interval": lambda spell: spell.managed_spell_decay_percent_per_interval,
    "managed_spell_decay_interval_seconds": lambda spell: spell.managed_spell_decay_interval_seconds,
}


class _States:
    """SpellSystemStates stand-in: Spell construction only reads the reference."""


class _SpellbookStub:
    """Minimal owner: Spell reads `_spell_system_states` at construction and asks the Book to remove it on cleanup."""

    def __init__(self) -> None:
        """Hold a states stand-in."""
        self._spell_system_states = _States()

    def cleanup_spell(self, *, spell: Spell) -> None:
        """
        Run the local teardown the way the Book's cleanup route does.

        Args:
            spell: The Spell to clean.
        """
        spell._spellbook_cleanup = True
        spell.cleanup()


class Pooled:
    """A managed target class."""

    def reset(self) -> None:
        """Zero-argument reset."""


def _spell(**options: Any) -> Spell:
    """
    Build one elastic managed class Spell with the given options.

    Args:
        **options: Spell keywords beyond the fixed identity (managed options, metadata).

    Returns:
        Spell: The Spell, owned by a stub Book.
    """
    return Spell(
        spell=Pooled,
        spell_index=SpellIndex("managed-version"),
        spellframe=None,
        binding_name=None,
        spell_name="Pooled",
        existence=Existence.managed_spell_quantity,
        spell_type=SpellType.SPELL,
        spell_id="managed-version",
        permissions=Permissions.create,
        aetheric_frame="default",
        spellbook=_SpellbookStub(),
        managed_spell_mode=ManagedSpellMode.elastic,
        managed_spell_limit=64,
        **options,
    )


def _values(spell: Spell) -> Tuple[Any, ...]:
    """
    Read the five properties.

    Args:
        spell: A live Spell.

    Returns:
        Tuple[Any, ...]: The five settings, in `RETENTION_NAMES` order.
    """
    return (
        spell.managed_spell_baseline_idle,
        spell.managed_spell_stretch_percent,
        spell.managed_spell_settle_time_seconds,
        spell.managed_spell_decay_percent_per_interval,
        spell.managed_spell_decay_interval_seconds,
    )


def test_an_elastic_spell_exposes_its_retention_settings() -> None:
    """The five properties return the values the Spell was built with."""
    spell = _spell(
        managed_spell_baseline_idle=4,
        managed_spell_stretch_percent=25,
        managed_spell_settle_time_seconds=30.0,
        managed_spell_decay_percent_per_interval=50,
        managed_spell_decay_interval_seconds=5.0,
    )
    try:
        assert _values(spell) == (4, 25, 30.0, 50, 5.0)
    finally:
        spell.cleanup()


def test_a_spell_built_without_settings_reports_five_nones() -> None:
    """Unset settings read None: the pool's defaults apply."""
    spell = _spell()
    try:
        assert _values(spell) == (None, None, None, None, None)
    finally:
        spell.cleanup()


def test_the_settings_are_native_keywords_not_metadata() -> None:
    """Passing the settings does not put them in `metadata`; other keywords still do."""
    spell = _spell(managed_spell_baseline_idle=4, managed_spell_decay_interval_seconds=5.0, team="pools")
    try:
        assert spell.metadata == {"team": "pools"}
    finally:
        spell.cleanup()


def test_the_settings_are_in_the_binding_manifest() -> None:
    """The manifest describes each setting; a set one moves the binding hash, so it is another binding."""
    plain = _spell()
    tuned = _spell(managed_spell_baseline_idle=4)
    try:
        assert plain.binding_manifest.describe()["managed_spell_baseline_idle"] is None
        assert tuned.binding_manifest.describe()["managed_spell_baseline_idle"] == 4
        assert plain.binding_hash != tuned.binding_hash
        assert plain.store_key != tuned.store_key
    finally:
        plain.cleanup()
        tuned.cleanup()


@pytest.mark.parametrize("name", RETENTION_NAMES)
def test_the_settings_refuse_a_cleaned_spell(name: str) -> None:
    """Each property raises the cleaned RuntimeError once the Spell is cleaned, like the four managed options."""
    spell = _spell(managed_spell_baseline_idle=4)
    spell.cleanup()
    with pytest.raises(RuntimeError):
        READERS[name](spell)


@pytest.mark.parametrize("name", RETENTION_NAMES)
def test_the_settings_are_read_only(name: str) -> None:
    """There is no setter: changing a setting takes another binding (cleanup_spell, then bind)."""
    spell = _spell(managed_spell_baseline_idle=4)
    try:
        with pytest.raises(AttributeError):
            setattr(spell, name, 1)
        assert spell.managed_spell_baseline_idle == 4
    finally:
        spell.cleanup()
