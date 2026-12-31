"""
Integration: a saved record says that a Nexus token was set, and never holds the token (GitHub #625's record 6.6.0).

A load of such a record leaves the token unset and says so, so the requirement refuses every call until the program
supplies it again. A record saved before 6.6.0 holds the values and applies them as before.
"""

import gzip
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Dict, List, Tuple, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.configuration.nexus_configuration import NexusConfiguration
from melder.nexus.nexus import Nexus

CREATION: str = "creation-value-not-for-the-record"
ACCESS: str = "access-value-not-for-the-record"
SUPPLY_AGAIN: str = "nexus_token_must_be_supplied_again: "


def _fresh_world() -> None:
    """Reset the runtime's singletons, as a new process would."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Give each test fresh singletons and a checkpoint folder of its own."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    _fresh_world()
    yield root
    _fresh_world()


def _activate() -> Crystallizer:
    """Activate the Aether-hosted crystallizer with its defaults."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _policy(creation: str, access: str) -> NexusConfiguration:
    """A Nexus policy that requires both tokens and sets them to the given values."""
    configuration = NexusConfiguration().with_defaults()
    configuration.with_rift_creation_enabled(True)
    configuration.with_creation_token_required(True)
    configuration.with_creation_token(creation)
    configuration.with_rift_access_token_required(True)
    configuration.with_rift_access_token(access)
    return configuration


def _saved_world() -> Tuple[str, List[Dict[str, object]]]:
    """
    Record a world whose Nexus requires both tokens.

    Returns:
        Tuple[str, List[Dict[str, object]]]: The checkpoint id and every payload that the emission tap was given.
    """
    emitted: List[Dict[str, object]] = []

    def store(kind: str, profile_name: str, unit_id: str, payload: Dict[str, object]) -> None:
        """Keep what is streamed, as a database would."""
        emitted.append(json.loads(json.dumps(payload)))

    recorder = _activate()
    recorder.configure_external_persistence_manager(
        ExternalPersistenceManagerConfiguration().with_store_handler(store).with_stream_emissions(True)
    )
    book = Spellbook()
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.conjure(dynamic=True, name="gate-root")
    Nexus().activate(_policy(CREATION, ACCESS))
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)
    return checkpoint, emitted


def _file_text(cache_root: Path, checkpoint: str) -> str:
    """The whole text of one saved checkpoint."""
    return gzip.decompress((cache_root / "default" / (checkpoint + ".json.gz")).read_bytes()).decode("utf-8")


def _loaded(checkpoint: str) -> Dict[str, object]:
    """Load the checkpoint in a new world."""
    _fresh_world()
    loader = _activate()
    loader.reload_cached_checkpoint(checkpoint)
    return loader.load_checkpoint(checkpoint)


def _supply_again(report: Dict[str, object]) -> List[str]:
    """The token names that the report says must be supplied again."""
    rows = cast(List[Dict[str, str]], report["shortfalls"])
    return sorted(row["reason"][len(SUPPLY_AGAIN):] for row in rows if row["reason"].startswith(SUPPLY_AGAIN))


def test_no_saved_or_streamed_record_holds_a_token_value(cache_root: Path) -> None:
    """The checkpoint and the emission stream say that both were set, and hold neither."""
    checkpoint, emitted = _saved_world()

    text = _file_text(cache_root, checkpoint)
    streamed = json.dumps(emitted)

    assert CREATION not in text and ACCESS not in text
    assert CREATION not in streamed and ACCESS not in streamed
    assert '"creation_token_value_set": true' in text
    assert '"rift_access_token_value_set": true' in text
    assert any("creation_token_value_set" in json.dumps(payload) for payload in emitted)


def test_a_load_refuses_until_the_program_supplies_the_token_again() -> None:
    """The report names both; creation stays closed; a reconfigure with the value opens it."""
    checkpoint, _ = _saved_world()

    report = _loaded(checkpoint)

    assert report["status"] == "complete"
    assert _supply_again(report) == ["creation_token_value", "rift_access_token_value"]
    nexus = Nexus()
    with pytest.raises(ValueError, match="requires a token, but none is set"):
        nexus.create_rift(creation_token=CREATION)

    nexus.deactivate()
    nexus.activate(_policy(CREATION, ACCESS))

    assert nexus.create_rift(rift_name="again", creation_token=CREATION) is not None


def test_a_record_that_holds_the_values_loads_and_applies_them(cache_root: Path) -> None:
    """A record from before 6.6.0 keeps its values, and a load sets them as before."""
    checkpoint, _ = _saved_world()
    item = json.loads(_file_text(cache_root, checkpoint))
    for payload in item["captured_payloads"]["nexus"].values():
        configuration = payload["configuration_payload"]
        for name, value in (("creation_token_value", CREATION), ("rift_access_token_value", ACCESS)):
            del configuration[name + "_set"]
            configuration[name] = value
    path = cache_root / "default" / (checkpoint + ".json.gz")
    path.write_bytes(gzip.compress(json.dumps(item).encode("utf-8")))

    report = _loaded(checkpoint)

    assert _supply_again(report) == []
    assert Nexus().create_rift(rift_name="old", creation_token=CREATION) is not None


def test_the_reload_lane_returns_what_a_record_does_not_hold() -> None:
    """A marked token stays unset and is returned; one that was never set is neither returned nor backfilled."""
    configuration = NexusConfiguration()

    outcome = configuration.load_recorded_dictionary({"creation_token_value_set": True})

    assert outcome["unrecorded"] == ["creation_token_value"]
    assert configuration.get_property("creation_token_value") is None
    assert outcome["rejected"] == []
    assert not {"creation_token_value", "rift_access_token_value"} & set(outcome["backfilled"])
