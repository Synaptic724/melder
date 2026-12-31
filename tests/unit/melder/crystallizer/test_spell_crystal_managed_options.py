"""
Unit: the spell crystal records a managed spell's options (STORY-2026-10-15-managed_bind_options, S2; record 4.2.0;
the elastic retention settings, record 5.1.0, GitHub #351).

The crystal reads the four options only for `Existence.managed_spell_quantity`, so every other crystal and its
`describe()` payload are unchanged; the mode is recorded by name. `SpellCrystal.managed_bind_options(payload)`
turns a recorded payload back into the bind keywords the restore and graft lanes replay.
"""
from collections.abc import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.crystals.spell_crystal import SpellCrystal
from melder.crystallizer.persistence.record_version import RecordVersion
from melder.nexus.nexus import Nexus
from tests.mocks.crystallizer.spell_crystal_harness import DummySpell

MANAGED_KEYS = (
    "managed_spell_mode", "managed_spell_limit", "managed_spell_timeout_seconds", "managed_spell_reset_methods",
    "managed_spell_baseline_idle", "managed_spell_stretch_percent", "managed_spell_settle_time_seconds",
    "managed_spell_decay_percent_per_interval", "managed_spell_decay_interval_seconds",
)
RETENTION_KEYS = MANAGED_KEYS[4:]


@pytest.fixture(autouse=True)
def reset_hosted_runtime() -> Iterator[None]:
    """Fresh hosted singletons around each test."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    yield
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()


def _crystallizer() -> Crystallizer:
    """One activated hosted crystallizer with default policy."""
    crystallizer = Aether()._crystallizer
    configuration = crystallizer.create_configuration().with_defaults().activate()
    crystallizer.activate(configuration)
    return crystallizer


def _managed_dummy() -> DummySpell:
    """A DummySpell bound managed with every option set."""
    spell = DummySpell("managed-spell", type("PooledService", (), {"__module__": __name__}))
    spell.existence = Existence.managed_spell_quantity
    spell.managed_spell_mode = ManagedSpellMode.queue
    spell.managed_spell_limit = 2
    spell.managed_spell_timeout_seconds = 0.5
    spell.managed_spell_reset_methods = ("reset", "clear")
    # The elastic retention settings (record 5.1.0): a queue binding leaves them unset.
    for name in RETENTION_KEYS:
        setattr(spell, name, None)
    return spell


def _elastic_dummy_with_retention() -> DummySpell:
    """An elastic managed DummySpell that sets three of the five retention settings."""
    spell = _managed_dummy()
    spell.managed_spell_mode = ManagedSpellMode.elastic
    spell.managed_spell_limit = 64
    spell.managed_spell_timeout_seconds = None
    spell.managed_spell_baseline_idle = 4
    spell.managed_spell_settle_time_seconds = 30.0
    spell.managed_spell_decay_interval_seconds = 5.0
    return spell


def test_a_managed_crystal_records_the_options_as_plain_values() -> None:
    """describe() carries the mode's name, the limit, the timeout and the reset names in order."""
    crystal = _crystallizer().create_spell_crystal(_managed_dummy())
    try:
        payload = crystal.describe()
        assert payload["existence_name"] == "managed_spell_quantity"
        assert payload["managed_spell_mode"] == "queue"
        assert payload["managed_spell_limit"] == 2
        assert payload["managed_spell_timeout_seconds"] == 0.5
        assert payload["managed_spell_reset_methods"] == ["reset", "clear"]
    finally:
        crystal.cleanup()


def test_other_crystals_carry_no_managed_keys() -> None:
    """A non-managed spell's payload is unchanged: none of the four keys, and no options."""
    crystal = _crystallizer().create_spell_crystal(
        DummySpell("plain-spell", type("PlainService", (), {"__module__": __name__}))
    )
    try:
        payload = crystal.describe()
        assert not any(key in payload for key in MANAGED_KEYS)
        assert crystal.managed_spell_options is None
    finally:
        crystal.cleanup()


def test_managed_spell_options_is_a_detached_copy() -> None:
    """The property returns the recorded options; changing the returned list does not reach the crystal."""
    crystal = _crystallizer().create_spell_crystal(_managed_dummy())
    try:
        options = crystal.managed_spell_options
        assert options == {
            "managed_spell_mode": "queue",
            "managed_spell_limit": 2,
            "managed_spell_timeout_seconds": 0.5,
            "managed_spell_reset_methods": ["reset", "clear"],
            "managed_spell_baseline_idle": None,
            "managed_spell_stretch_percent": None,
            "managed_spell_settle_time_seconds": None,
            "managed_spell_decay_percent_per_interval": None,
            "managed_spell_decay_interval_seconds": None,
        }
        options["managed_spell_reset_methods"].append("extra")
        assert crystal.managed_spell_options["managed_spell_reset_methods"] == ["reset", "clear"]
    finally:
        crystal.cleanup()


def test_managed_spell_options_refuses_a_cleaned_crystal() -> None:
    """Like every focused read, the property raises once the crystal is cleaned."""
    crystal = _crystallizer().create_spell_crystal(_managed_dummy())
    crystal.cleanup()
    with pytest.raises(RuntimeError):
        crystal.managed_spell_options


def test_managed_bind_options_replays_a_recorded_payload() -> None:
    """A managed payload becomes the four bind keywords; the mode stays a name for bind to convert."""
    assert SpellCrystal.managed_bind_options({
        "existence_name": "managed_spell_quantity",
        "managed_spell_mode": "queue",
        "managed_spell_limit": 2,
        "managed_spell_timeout_seconds": 0.5,
        "managed_spell_reset_methods": ["reset"],
    }) == {
        "managed_spell_mode": "queue",
        "managed_spell_limit": 2,
        "managed_spell_timeout_seconds": 0.5,
        "managed_spell_reset_methods": ["reset"],
        "managed_spell_baseline_idle": None,
        "managed_spell_stretch_percent": None,
        "managed_spell_settle_time_seconds": None,
        "managed_spell_decay_percent_per_interval": None,
        "managed_spell_decay_interval_seconds": None,
    }


def test_managed_bind_options_passes_no_resets_as_none() -> None:
    """An empty recorded reset list replays as None (no resets), like disposal names."""
    options = SpellCrystal.managed_bind_options({
        "managed_spell_mode": "elastic", "managed_spell_limit": 256, "managed_spell_timeout_seconds": None,
        "managed_spell_reset_methods": [],
    })
    assert options["managed_spell_reset_methods"] is None
    assert options["managed_spell_mode"] == "elastic"


def test_managed_bind_options_is_empty_without_a_recorded_mode() -> None:
    """A payload of another existence, or a 4.1 record, replays no managed keyword at all."""
    assert SpellCrystal.managed_bind_options({"existence_name": "unique"}) == {}
    assert SpellCrystal.managed_bind_options({}) == {}


def test_record_version_is_6_0_and_refuses_the_4_x_records_that_carried_the_options() -> None:
    """
    4.2.0 added the managed options and 4.3.0 the binding hash (minors). 5.0.0 refuses every 4.x record (the owner's
    call, 2026-10-25: a record made before every version of an index shared its binding cannot promise it), so the
    options are read from 5.x records on. 5.0.1 (a patch, #327) notes the custody change of 2026-11-16, 5.1.0
    (a minor, #351) adds the elastic retention settings, and 5.2.0 (a minor, #510) a checkpoint's line of saves.
    6.0.0 (#512) lets a checkpoint hold the whole world; all 5.x records stay readable. 6.1.0 (a minor, #408) adds
    a spell index's served classes, 6.3.0 (a minor, #579) a contract's pull mark, 6.4.0 (a minor, #584) a
    cluster's kind and the cluster that made a link, 6.5.0 (a minor, #599) how a cluster shares and what was
    shared by hand, and 6.6.0 (a minor, #625) a save's manifest.
    """
    assert RecordVersion.CURRENT == "6.6.0"
    for older in ("4.1.0", "4.2.0", "4.3.0"):
        with pytest.raises(ValueError, match=r"older than the oldest this melder reads \(5\.0\.0\)"):
            RecordVersion.check_readable({RecordVersion.KEY: older}, "older record")
    RecordVersion.check_readable({RecordVersion.KEY: "5.0.0"}, "record from before the custody note")
    RecordVersion.check_readable({RecordVersion.KEY: "5.0.1"}, "record from before the retention settings")
    RecordVersion.check_readable({RecordVersion.KEY: "5.1.0"}, "record from before the line of saves")
    RecordVersion.check_readable({RecordVersion.KEY: "5.2.0"}, "record from before whole checkpoints")
    RecordVersion.check_readable({RecordVersion.KEY: "6.0.0"}, "current record")
    with pytest.raises(ValueError, match="newer than this code's 6.6.0"):
        RecordVersion.check_readable({RecordVersion.KEY: "7.0.0"}, "future record")


def test_an_elastic_crystal_records_only_the_retention_settings_its_binding_set() -> None:
    """
    Record 5.1.0: a set retention setting joins the payload under its bind name; an unset one stays out, so a managed
    payload that sets none is the one 5.0 wrote.
    """
    crystal = _crystallizer().create_spell_crystal(_elastic_dummy_with_retention())
    try:
        payload = crystal.describe()
        assert payload["managed_spell_baseline_idle"] == 4
        assert payload["managed_spell_settle_time_seconds"] == 30.0
        assert payload["managed_spell_decay_interval_seconds"] == 5.0
        assert "managed_spell_stretch_percent" not in payload
        assert "managed_spell_decay_percent_per_interval" not in payload
        assert crystal.managed_spell_options["managed_spell_baseline_idle"] == 4
        assert crystal.managed_spell_options["managed_spell_stretch_percent"] is None
    finally:
        crystal.cleanup()


def test_a_managed_payload_without_retention_settings_is_unchanged() -> None:
    """A queue binding records none of the five keys, as before record 5.1.0."""
    crystal = _crystallizer().create_spell_crystal(_managed_dummy())
    try:
        payload = crystal.describe()
        assert not any(key in payload for key in RETENTION_KEYS)
    finally:
        crystal.cleanup()


def test_managed_bind_options_replays_recorded_retention_settings() -> None:
    """The replay passes each recorded setting under its bind name and None for one the payload does not hold."""
    options = SpellCrystal.managed_bind_options({
        "managed_spell_mode": "elastic", "managed_spell_limit": 64, "managed_spell_timeout_seconds": None,
        "managed_spell_reset_methods": [], "managed_spell_baseline_idle": 4, "managed_spell_settle_time_seconds": 30.0,
    })
    assert options["managed_spell_baseline_idle"] == 4
    assert options["managed_spell_settle_time_seconds"] == 30.0
    assert options["managed_spell_stretch_percent"] is None
    assert options["managed_spell_decay_percent_per_interval"] is None
    assert options["managed_spell_decay_interval_seconds"] is None
