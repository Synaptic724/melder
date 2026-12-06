"""
Integration: a managed spell's options survive a crystallizer record and restore, and a spell-index graft
(STORY-2026-10-15-managed_bind_options, S2; record 4.2.0; the elastic retention settings, 0.2.8322, GitHub #351,
record 5.1.0).

The crystal records the four options of a managed spell; the restore engine and the graft runner replay them
through bind, so each rebuilt version gets the same normalized options, and the same spell id, as the recorded one.
An active member and a parked member are covered on both lanes; the parked member is a second version's class
(RecordedPoolNext): one object is one spell (S1 of EPIC-2026-10-18-spell_identity_is_the_code), so a version is new
code, and its options, settings and disposal names are its binding. Both versions sit under the string category
"RecordedPool" - the address a bare bind of RecordedPool has - because every version of an index is bound the way its
first version was (2026-10-25). Managed spells are not melded here: dispensing arrives with
STORY-2026-10-15-managed_dispense_codegen (S5). An elastic spell bound with its five retention settings
(RecordedElastic) is recorded with them, and a restore and a graft rebind it with them, so its rebuilt pool runs with
the settings the recorded one did.

Runs only on 3.14t (melder package root import chain).
"""
from collections.abc import Iterator
from typing import Any, Dict

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration


class RecordedPool:
    """Managed target; module-scoped so a restore can import it by qualname."""

    def reset(self) -> None:
        """Clear per-holder state."""

    def flush(self) -> None:
        """Write out buffered lines."""


class RecordedPoolNext(RecordedPool):
    """The parked second version: new code, module-scoped so a restore and a graft import it by qualname."""

    version = 2


class RecordedAnchor:
    """A plain unique spell so the recorded root has an ordinary member too."""


class RecordedElastic:
    """An elastic managed target bound with its retention settings; module-scoped so a restore imports it."""

    def reset(self) -> None:
        """Clear per-holder state."""


ACTIVE_OPTIONS: Dict[str, Any] = {
    "managed_spell_mode": "queue",
    "managed_spell_limit": 3,
    "managed_spell_timeout_seconds": 0.75,
    "managed_spell_reset_methods": ["reset", "flush"],
    # The elastic retention settings (record 5.1.0): unset here, so recorded as None.
    "managed_spell_baseline_idle": None,
    "managed_spell_stretch_percent": None,
    "managed_spell_settle_time_seconds": None,
    "managed_spell_decay_percent_per_interval": None,
    "managed_spell_decay_interval_seconds": None,
}
PARKED_OPTIONS: Dict[str, Any] = {
    "managed_spell_mode": "limited_quantity",
    "managed_spell_limit": 5,
    "managed_spell_timeout_seconds": None,
    "managed_spell_reset_methods": ["flush"],
    "managed_spell_baseline_idle": None,
    "managed_spell_stretch_percent": None,
    "managed_spell_settle_time_seconds": None,
    "managed_spell_decay_percent_per_interval": None,
    "managed_spell_decay_interval_seconds": None,
}


ELASTIC_OPTIONS: Dict[str, Any] = {
    "managed_spell_mode": "elastic",
    "managed_spell_limit": 64,
    "managed_spell_timeout_seconds": None,
    "managed_spell_reset_methods": ["reset"],
    "managed_spell_baseline_idle": 4,
    "managed_spell_stretch_percent": 25,
    "managed_spell_settle_time_seconds": 30.0,
    "managed_spell_decay_percent_per_interval": 50,
    "managed_spell_decay_interval_seconds": 5.0,
}
RETENTION_NAMES = (
    "managed_spell_baseline_idle",
    "managed_spell_stretch_percent",
    "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval",
    "managed_spell_decay_interval_seconds",
)


def _reset_world() -> None:
    """Fresh Aether, utility system, Nexus and Crystallizer singletons."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture()
def cache_root(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Route the crystallizer cache into a per-test directory."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _activate_crystallizer() -> Crystallizer:
    """Activate the Aether-hosted crystallizer with default knobs."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _dynamic_book(frame: str = "default") -> Spellbook:
    """One dynamic-posture Spellbook with its configuration finalized first."""
    configuration = SpellbookConfiguration(aether_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _record_world() -> tuple:
    """Bind an anchor and an active managed spell, conjure, park a second managed version; return the ids."""
    book = _dynamic_book()
    book.bind(spell=RecordedAnchor, existence=Existence.unique)
    active_id = book.bind(
        spell=RecordedPool, existence=Existence.managed_spell_quantity, spellframe="RecordedPool", **ACTIVE_OPTIONS,
    )
    root = book.conjure(dynamic=True, name="root")
    parked_id = root.bind_inactive(
        spell=RecordedPoolNext, spell_index=book.find_spell_by_spell_id(active_id).spell_index,
        existence=Existence.managed_spell_quantity, disposal_method_names=["flush"], spellframe="RecordedPool",
        **PARKED_OPTIONS,
    )
    return book, root, active_id, parked_id


def _assert_options(spell: Any, options: Dict[str, Any]) -> None:
    """The live Spell carries exactly the recorded options."""
    assert spell.existence is Existence.managed_spell_quantity
    assert spell.managed_spell_mode is ManagedSpellMode[options["managed_spell_mode"]]
    assert spell.managed_spell_limit == options["managed_spell_limit"]
    assert spell.managed_spell_timeout_seconds == options["managed_spell_timeout_seconds"]
    assert spell.managed_spell_reset_methods == tuple(options["managed_spell_reset_methods"])


def test_the_crystal_records_both_versions_options(cache_root: Any) -> None:
    """The active and the parked versions each carry their own recorded options."""
    crystallizer = _activate_crystallizer()
    _book, _root, active_id, parked_id = _record_world()
    assert crystallizer.get_spell_crystal(active_id).managed_spell_options == ACTIVE_OPTIONS
    assert crystallizer.get_spell_crystal(parked_id).managed_spell_options == PARKED_OPTIONS


def test_a_restore_rebinds_both_versions_with_their_options(cache_root: Any) -> None:
    """After a restart the rebuilt active and parked versions keep their options and their spell ids."""
    crystallizer = _activate_crystallizer()
    _book, _root, active_id, parked_id = _record_world()
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)

    _reset_world()
    rebooted = _activate_crystallizer()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    report = rebooted.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    assert [entry for entry in report["shortfalls"] if entry["kind"] == "spell_crystal"] == []
    book = Aether().get_root_conduit_by_name("root").spellbook
    _assert_options(book.find_spell_by_spell_id(active_id), ACTIVE_OPTIONS)
    _assert_options(book._get_owned_spell(parked_id), PARKED_OPTIONS)


def test_a_graft_rebinds_the_selected_and_parked_versions_with_their_options(cache_root: Any) -> None:
    """The spell-index graft carries the options of both members into a host Book in another frame."""
    crystallizer = _activate_crystallizer()
    source_book, source_root, active_id, parked_id = _record_world()
    record = crystallizer.capture_index_graft(source_book.find_spell_by_spell_id(active_id).spell_index.id)
    assert record["members"][active_id]["payload"]["managed_spell_mode"] == "queue"
    assert record["members"][parked_id]["payload"]["managed_spell_mode"] == "limited_quantity"
    # Process-wide spell ids: release the source's claim before grafting the same ids into another frame.
    source_root.cleanup()
    source_book.cleanup()

    host_book = _dynamic_book("managed-graft-host")
    host_book.conjure(dynamic=True, name="graft-host")
    report = crystallizer.graft_index(record, host_book)

    # A fresh-index graft binds the selected member and parks the rest (GraftRunner.run's report contract).
    assert report["status"] == "complete"
    assert report["members_bound"] == 1
    assert report["members_parked"] == 1
    assert report["shortfalls"] == []
    _assert_options(host_book.find_spell_by_spell_id(active_id), ACTIVE_OPTIONS)
    _assert_options(host_book._get_owned_spell(parked_id), PARKED_OPTIONS)


def _record_elastic_world() -> tuple:
    """Bind an anchor and an elastic managed spell with its five retention settings, conjure; return the ids."""
    book = _dynamic_book()
    book.bind(spell=RecordedAnchor, existence=Existence.unique)
    elastic_id = book.bind(spell=RecordedElastic, existence=Existence.managed_spell_quantity, **ELASTIC_OPTIONS)
    root = book.conjure(dynamic=True, name="elastic-root")
    return book, root, elastic_id


def _assert_retention(spell: Any, root: Any) -> None:
    """The live Spell carries the recorded retention settings, and the root's pool for it runs with them."""
    assert (
        spell.managed_spell_baseline_idle,
        spell.managed_spell_stretch_percent,
        spell.managed_spell_settle_time_seconds,
        spell.managed_spell_decay_percent_per_interval,
        spell.managed_spell_decay_interval_seconds,
    ) == tuple(ELASTIC_OPTIONS[name] for name in RETENTION_NAMES)
    snapshot = root._creations.get_managed_quantity(spell.spell_id).describe()
    assert (
        snapshot["baseline_idle"], snapshot["max_idle"], snapshot["stretch_percent"], snapshot["settle_time_seconds"],
        snapshot["decay_percent_per_interval"], snapshot["decay_interval_seconds"],
    ) == (4, 64, 25, 30.0, 50, 5.0)


def test_the_crystal_records_the_elastic_settings(cache_root: Any) -> None:
    """The crystal of an elastic spell bound with the five settings records all nine options."""
    crystallizer = _activate_crystallizer()
    _book, _root, elastic_id = _record_elastic_world()
    assert crystallizer.get_spell_crystal(elastic_id).managed_spell_options == ELASTIC_OPTIONS


def test_a_restore_rebinds_the_elastic_settings_and_its_pool_runs_with_them(cache_root: Any) -> None:
    """After a restart the rebuilt elastic spell keeps its spell id and settings, and its new pool is sized by them."""
    crystallizer = _activate_crystallizer()
    _book, _root, elastic_id = _record_elastic_world()
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)

    _reset_world()
    rebooted = _activate_crystallizer()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    report = rebooted.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    assert [entry for entry in report["shortfalls"] if entry["kind"] == "spell_crystal"] == []
    root = Aether().get_root_conduit_by_name("elastic-root")
    _assert_retention(root.spellbook.find_spell_by_spell_id(elastic_id), root)


def test_a_graft_rebinds_the_elastic_settings(cache_root: Any) -> None:
    """The spell-index graft carries the five settings into a host Book in another frame."""
    crystallizer = _activate_crystallizer()
    source_book, source_root, elastic_id = _record_elastic_world()
    record = crystallizer.capture_index_graft(source_book.find_spell_by_spell_id(elastic_id).spell_index.id)
    payload = record["members"][elastic_id]["payload"]
    recorded = {name: payload[name] for name in RETENTION_NAMES}
    assert recorded == {name: ELASTIC_OPTIONS[name] for name in RETENTION_NAMES}
    # Process-wide spell ids: release the source's claim before grafting the same ids into another frame.
    source_root.cleanup()
    source_book.cleanup()

    host_book = _dynamic_book("elastic-graft-host")
    host_root = host_book.conjure(dynamic=True, name="elastic-graft-host")
    report = crystallizer.graft_index(record, host_book)

    assert report["status"] == "complete"
    assert report["shortfalls"] == []
    _assert_retention(host_book.find_spell_by_spell_id(elastic_id), host_root)
