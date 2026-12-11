"""
Unit: scan_bind declares the five elastic retention settings and a scan replays them (0.2.8322, GitHub #351).

`scan_bind` takes the settings as target options, stores them as given for Bind to validate at scan time, refuses their
names as application-metadata keys, names them in its repr, and `Scan.scan_module` replays them into
`Spellbook.bind`, so a scanned elastic binding matches a direct bind with the same settings.
"""
import types
import uuid
from collections.abc import Iterator
from typing import Any, Dict, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind import scan as scan_module
from melder.aether.spellbook.bind.scan import Scan, ScanBindMetadata, scan_bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import configure_frame_posture_for_spellbook_configuration

RETENTION_NAMES: Tuple[str, ...] = (
    "managed_spell_baseline_idle",
    "managed_spell_stretch_percent",
    "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval",
    "managed_spell_decay_interval_seconds",
)
SETTINGS: Dict[str, Any] = {
    "managed_spell_baseline_idle": 4,
    "managed_spell_stretch_percent": 25,
    "managed_spell_settle_time_seconds": 30,
    "managed_spell_decay_percent_per_interval": 50,
    "managed_spell_decay_interval_seconds": 5,
}


class RecordingBook:
    """Spellbook double recording every bind call a scan makes."""

    def __init__(self) -> None:
        """Start with no calls."""
        self.calls: List[Dict[str, Any]] = []

    def bind(self, **kwargs: Any) -> str:
        """
        Record the keywords and return a fake spell id.

        Args:
            **kwargs: The bind keywords the scan passes.

        Returns:
            str: A fake spell id.
        """
        self.calls.append(kwargs)
        return f"id-{len(self.calls)}"


def _module_with(target: type) -> types.ModuleType:
    """
    Place `target` in a fresh module that owns it (the scan refuses re-exports).

    Args:
        target: The decorated class.

    Returns:
        types.ModuleType: The module holding it.
    """
    module = types.ModuleType(f"elastic_scan_{uuid.uuid4().hex}")
    target.__module__ = module.__name__
    module.__dict__[target.__name__] = target
    return module


def _fresh_class() -> type:
    """
    A new managed target class per call.

    Returns:
        type: The class.
    """

    class Pooled:
        """Managed scan target."""

        def reset(self) -> None:
            """Zero-argument reset."""

    return Pooled


def _dynamic_book() -> Spellbook:
    """
    A dynamic-posture Spellbook in a frame of its own.

    Returns:
        Spellbook: The Book.
    """
    frame = f"elastic_scan_{uuid.uuid4().hex}"
    configuration = SpellbookConfiguration(frame)
    configuration.with_defaults()
    configure_frame_posture_for_spellbook_configuration(configuration, dynamic=True)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


@pytest.fixture(autouse=True)
def isolated_world() -> Iterator[None]:
    """Fresh Aether per test so frames and registries never leak."""
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def test_scan_bind_stores_the_settings_as_given() -> None:
    """The declaration keeps each setting unchanged (30 stays an int); Bind normalizes it at scan time."""
    target = scan_bind(
        existence=Existence.managed_spell_quantity, permissions="create", managed_spell_limit=64, **SETTINGS,
    )(_fresh_class())
    metadata = target.__dict__["__melder_scan_bind__"]
    assert isinstance(metadata, ScanBindMetadata)
    assert (
        metadata.managed_spell_baseline_idle,
        metadata.managed_spell_stretch_percent,
        metadata.managed_spell_settle_time_seconds,
        metadata.managed_spell_decay_percent_per_interval,
        metadata.managed_spell_decay_interval_seconds,
    ) == (4, 25, 30, 50, 5)


def test_scan_bind_without_settings_stores_none() -> None:
    """An undeclared setting is None, so the replay passes bind's defaults."""
    target = scan_bind(existence=Existence.managed_spell_quantity, permissions="create")(_fresh_class())
    metadata = target.__dict__["__melder_scan_bind__"]
    assert (
        metadata.managed_spell_baseline_idle,
        metadata.managed_spell_stretch_percent,
        metadata.managed_spell_settle_time_seconds,
        metadata.managed_spell_decay_percent_per_interval,
        metadata.managed_spell_decay_interval_seconds,
    ) == (None, None, None, None, None)


@pytest.mark.parametrize("name", RETENTION_NAMES)
def test_the_setting_names_are_reserved_metadata_keys(name: str) -> None:
    """Each setting is native to the bind chain, so the metadata check refuses it like every native name."""
    assert name in ScanBindMetadata.RESERVED_SPELL_METADATA_KEYS
    with pytest.raises(TypeError, match=name):
        scan_module._normalize_spell_metadata({name: "value"})


def test_repr_names_the_settings() -> None:
    """The declaration's repr shows the five settings for diagnostics."""
    target = scan_bind(
        existence=Existence.managed_spell_quantity, permissions="create", managed_spell_baseline_idle=3,
        managed_spell_decay_interval_seconds=9.5,
    )(_fresh_class())
    text = repr(target.__dict__["__melder_scan_bind__"])
    assert "managed_spell_baseline_idle=3" in text
    assert "managed_spell_stretch_percent=None" in text
    assert "managed_spell_settle_time_seconds=None" in text
    assert "managed_spell_decay_percent_per_interval=None" in text
    assert "managed_spell_decay_interval_seconds=9.5" in text


def test_scan_replays_the_settings_into_spellbook_bind() -> None:
    """scan_module passes the five declared settings - the declaration's own fields - to Spellbook.bind."""
    target = scan_bind(
        existence=Existence.managed_spell_quantity, permissions="create", managed_spell_limit=64, **SETTINGS,
    )(_fresh_class())
    metadata = target.__dict__["__melder_scan_bind__"]
    assert (metadata.managed_spell_baseline_idle, metadata.spell_metadata) == (4, {})
    book = RecordingBook()
    scanner = Scan(book)
    try:
        scanner.scan_module(_module_with(target))
    finally:
        scanner.cleanup()
    call = book.calls[0]
    assert {name: call[name] for name in RETENTION_NAMES} == SETTINGS


def test_scan_without_settings_replays_none() -> None:
    """A declaration without the settings replays None for each of them."""
    target = scan_bind(existence=Existence.many, permissions="create")(_fresh_class())
    book = RecordingBook()
    scanner = Scan(book)
    try:
        scanner.scan_module(_module_with(target))
    finally:
        scanner.cleanup()
    assert [book.calls[0][name] for name in RETENTION_NAMES] == [None, None, None, None, None]


def test_a_scan_binds_an_elastic_class_with_its_settings_through_a_real_book() -> None:
    """End to end: the scanned Spell carries the normalized settings, seconds as floats."""
    book = _dynamic_book()
    try:
        target = scan_bind(
            existence=Existence.managed_spell_quantity, permissions="create", managed_spell_limit=64, **SETTINGS,
        )(_fresh_class())
        (spell_id,) = book.scan(_module_with(target))
        spell = book.find_spell_by_spell_id(spell_id)
        assert (
            spell.managed_spell_baseline_idle,
            spell.managed_spell_stretch_percent,
            spell.managed_spell_settle_time_seconds,
            spell.managed_spell_decay_percent_per_interval,
            spell.managed_spell_decay_interval_seconds,
        ) == (4, 25, 30.0, 50, 5.0)
        assert type(spell.managed_spell_settle_time_seconds) is float
    finally:
        book.cleanup()


def test_bind_validates_scanned_settings_at_scan_time() -> None:
    """A setting on a limited_quantity declaration is refused by Bind when the module is scanned."""
    book = _dynamic_book()
    try:
        target = scan_bind(
            existence=Existence.managed_spell_quantity, permissions="create", managed_spell_mode="limited_quantity",
            managed_spell_limit=3, managed_spell_baseline_idle=1,
        )(_fresh_class())
        with pytest.raises(ValueError, match="managed_spell_baseline_idle only apply to managed_spell_mode 'elastic'"):
            book.scan(_module_with(target))
    finally:
        book.cleanup()
