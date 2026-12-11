"""
Unit: SpellBinder stages the five elastic retention settings (0.2.8322, GitHub #351).

`as_managed_spell_quantity(..., baseline_idle=..., stretch_percent=..., settle_time_seconds=...,
decay_percent_per_interval=..., decay_interval_seconds=...)` stages them under the bind keywords
`managed_spell_baseline_idle` ... `managed_spell_decay_interval_seconds` in the payload `finalize()` sends to
`Spellbook.bind`, where Bind validates them; `bind(..., managed_spell_baseline_idle=...)` passes them the same way.
"""
from typing import Any, Dict, List, Tuple

import pytest

from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbinder import SpellBinder

RETENTION_NAMES: Tuple[str, ...] = (
    "managed_spell_baseline_idle",
    "managed_spell_stretch_percent",
    "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval",
    "managed_spell_decay_interval_seconds",
)


class RecordingBook:
    """Spellbook double (weak-referenceable) recording every bind payload."""

    def __init__(self) -> None:
        """Start with no calls."""
        self.calls: List[Dict[str, Any]] = []

    def bind(self, **kwargs: Any) -> str:
        """
        Record the payload and return a fake spell id.

        Args:
            **kwargs: The bind payload.

        Returns:
            str: A fake spell id.
        """
        self.calls.append(kwargs)
        return "spell-id"


class Pooled:
    """Managed target."""


def _finalize_with(**settings: Any) -> Dict[str, Any]:
    """
    Stage Pooled as an elastic managed spell with `settings` and return the payload `finalize()` sent.

    Args:
        **settings: `as_managed_spell_quantity` keywords.

    Returns:
        Dict[str, Any]: The bind payload.
    """
    book = RecordingBook()
    binder = SpellBinder(book)
    try:
        binder.bind(Pooled).as_managed_spell_quantity(**settings).finalize()
    finally:
        binder.cleanup()
    return book.calls[0]


def test_as_managed_spell_quantity_stages_the_settings_under_the_bind_names() -> None:
    """Each setting reaches Spellbook.bind under its `managed_spell_` name, as given."""
    call = _finalize_with(
        limit=64, baseline_idle=4, stretch_percent=25, settle_time_seconds=30, decay_percent_per_interval=50,
        decay_interval_seconds=5.0,
    )
    assert call["existence"] is Existence.managed_spell_quantity
    assert call["managed_spell_limit"] == 64
    assert [call[name] for name in RETENTION_NAMES] == [4, 25, 30, 50, 5.0]


def test_unset_settings_are_sent_as_none() -> None:
    """With no settings every retention keyword is None, so Bind keeps the elastic defaults."""
    call = _finalize_with()
    assert [call[name] for name in RETENTION_NAMES] == [None, None, None, None, None]


def test_the_next_registration_does_not_inherit_the_settings() -> None:
    """finalize() resets the binder: a later bind carries no retention setting."""
    book = RecordingBook()
    binder = SpellBinder(book)
    try:
        binder.bind(Pooled).as_managed_spell_quantity(baseline_idle=2, decay_interval_seconds=9.0).finalize()
        binder.bind(Pooled).as_unique().finalize()
    finally:
        binder.cleanup()
    second = book.calls[1]
    assert second["existence"] is Existence.unique
    assert not any(name in second for name in RETENTION_NAMES)


def test_bind_passthrough_keywords_carry_the_settings() -> None:
    """bind(..., managed_spell_baseline_idle=...) stages a setting through the passthrough payload."""
    book = RecordingBook()
    binder = SpellBinder(book)
    try:
        binder.bind(
            Pooled, existence=Existence.managed_spell_quantity, managed_spell_baseline_idle=3,
            managed_spell_settle_time_seconds=12.0,
        ).finalize()
    finally:
        binder.cleanup()
    call = book.calls[0]
    assert (call["managed_spell_baseline_idle"], call["managed_spell_settle_time_seconds"]) == (3, 12.0)


def test_the_settings_refuse_a_cleaned_binder() -> None:
    """A cleaned binder raises RuntimeError like every fluent method."""
    binder = SpellBinder(RecordingBook())
    binder.cleanup()
    with pytest.raises(RuntimeError):
        binder.as_managed_spell_quantity(baseline_idle=1)
