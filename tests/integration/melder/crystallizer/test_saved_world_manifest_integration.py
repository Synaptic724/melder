"""
Integration: every save says what made it, and a load on another Python feature version is refused before anything is
built (GitHub #625).

A save "from another Python" is made by having `platform.python_version` answer that version while it is saved: the
manifest is what a load reads, and the running interpreter stays itself.
"""

import gzip
import json
import platform
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Dict, List, Optional, Tuple, cast

import pytest

from melder.__version__ import __version__
from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.persistence.record_version import RecordVersion
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

SERIES: str = "{0}.{1}".format(*sys.version_info[:2])
OTHER_SERIES: str = "3.13.1" if sys.version_info[:2] != (3, 13) else "3.12.9"


class Tool:
    """The class that the saved world binds."""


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


def _activate(store: Optional[Dict[str, tuple]] = None) -> Crystallizer:
    """
    Activate the crystallizer, with a dictionary as its external store when one is given.

    Args:
        store: checkpoint id -> (profile name, item), or None for the folder alone.

    Returns:
        Crystallizer: The activated crystallizer.
    """
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    if store is not None:
        def upload(profile_name: str, checkpoint_id: str, cached_item: Dict[str, object]) -> None:
            """Keep the item as a database would: as JSON."""
            store[checkpoint_id] = (profile_name, json.loads(json.dumps(cached_item)))

        def download(checkpoint_id: str) -> Optional[Dict[str, object]]:
            """Give back the stored item."""
            entry = store.get(checkpoint_id)
            return None if entry is None else entry[1]

        def list_ids(profile_name: str) -> List[str]:
            """List the ids of one profile."""
            return [key for key, entry in store.items() if entry[0] == profile_name]

        crystallizer.configure_external_persistence_manager(
            ExternalPersistenceManagerConfiguration()
            .with_upload_handler(upload)
            .with_download_handler(download)
            .with_list_handler(list_ids)
        )
    return crystallizer


def _book(frame: str = "default") -> Spellbook:
    """A dynamic Book in `frame`, its configuration finalized before any bind."""
    configuration = SpellbookConfiguration(aether_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _world() -> Tuple[Conduit, str]:
    """Build the world that is saved: a root "root" that binds Tool. Returns it and Tool's spell id."""
    book = _book()
    spell_id = book.bind(spell=Tool, existence=Existence.unique, permissions="create")
    return book.conjure(dynamic=True, name="root"), spell_id


def _saved_checkpoint() -> str:
    """Seal and flush the live world."""
    recorder = Aether().crystallizer
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)
    return checkpoint


def _checkpoint_file(cache_root: Path, checkpoint: str) -> Path:
    """The folder's file of one checkpoint of the default profile."""
    return cache_root / "default" / (checkpoint + ".json.gz")


def _read(path: Path) -> Dict[str, object]:
    """Read one saved file, packed or plain."""
    content = path.read_bytes()
    return json.loads(gzip.decompress(content) if path.name.endswith(".gz") else content)


def _write(path: Path, item: Dict[str, object]) -> None:
    """Write one saved file back the way it was kept."""
    content = json.dumps(item).encode("utf-8")
    path.write_bytes(gzip.compress(content) if path.name.endswith(".gz") else content)


def _load_checkpoint(checkpoint: str, store: Optional[Dict[str, tuple]] = None) -> Dict[str, object]:
    """Load the checkpoint in a new world, from the folder or from the external store."""
    _fresh_world()
    loader = _activate(store)
    if store is None:
        loader.reload_cached_checkpoint(checkpoint)
    else:
        loader.reload_profile_from_external("default")
    return loader.load_checkpoint(checkpoint)


def _reasons(report: Dict[str, object]) -> List[str]:
    """The reasons of a load report's shortfalls."""
    return [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]


def _nothing_was_built() -> bool:
    """True when the load left no frame behind."""
    return Aether().list_frame_names() == ()


def _assert_manifest(item: Dict[str, object]) -> None:
    """The item says what runs now."""
    manifest = cast(Dict[str, str], item["manifest"])
    assert manifest["python"] == platform.python_version()
    assert manifest["melder"] == __version__
    assert manifest["record_version"] == RecordVersion.CURRENT


def test_a_checkpoint_keeps_its_manifest_through_a_reload_and_a_second_flush(cache_root: Path) -> None:
    """The file says what made it, and so does the same checkpoint sent to a database after a reload."""
    _activate()
    _world()
    checkpoint = _saved_checkpoint()
    original = _read(_checkpoint_file(cache_root, checkpoint))
    _assert_manifest(original)

    _fresh_world()
    store: Dict[str, tuple] = {}
    loader = _activate(store)
    loader.reload_cached_checkpoint(checkpoint)
    loader.flush_checkpoint(checkpoint)

    assert store[checkpoint][1]["manifest"] == original["manifest"]


def test_a_formation_record_and_a_graft_record_carry_a_manifest(cache_root: Path) -> None:
    """Every kind of save that a load reads says what made it."""
    _activate()
    root, tool_id = _world()
    recorder = Aether().crystallizer
    recorder.save_formation("saved", conduit_id=root.id)
    index_id = root.get_spell_by_spell_id(tool_id).spell_index.id

    record = recorder.capture_index_graft(index_id)

    _assert_manifest(_read(cache_root / "default" / "__formations__" / "saved.json"))
    _assert_manifest(record)


@pytest.mark.parametrize("from_store", [False, True], ids=["from the folder", "from an external store"])
def test_a_checkpoint_of_another_series_is_refused_and_builds_nothing(
        monkeypatch: pytest.MonkeyPatch, from_store: bool,
) -> None:
    """The load names both versions and leaves no frame behind."""
    store: Optional[Dict[str, tuple]] = {} if from_store else None
    _activate(store)
    _world()
    with monkeypatch.context() as other:
        other.setattr(platform, "python_version", lambda: OTHER_SERIES)
        checkpoint = _saved_checkpoint()

    with pytest.raises(RuntimeError, match=OTHER_SERIES) as refused:
        _load_checkpoint(checkpoint, store)

    assert platform.python_version() in str(refused.value)
    assert _nothing_was_built()


def test_a_formation_of_another_series_is_refused_and_builds_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """A formation load refuses it too."""
    _activate()
    root, _ = _world()
    with monkeypatch.context() as other:
        other.setattr(platform, "python_version", lambda: OTHER_SERIES)
        Aether().crystallizer.save_formation("saved", conduit_id=root.id)
    _fresh_world()
    loader = _activate()

    with pytest.raises(RuntimeError, match=OTHER_SERIES):
        loader.restore_formation("saved")

    assert _nothing_was_built()


def test_a_graft_of_another_series_is_refused_before_anything_is_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    """The host Book gets nothing from a record that this Python can't rebuild."""
    _activate()
    root, tool_id = _world()
    index_id = root.get_spell_by_spell_id(tool_id).spell_index.id
    with monkeypatch.context() as other:
        other.setattr(platform, "python_version", lambda: OTHER_SERIES)
        record = json.loads(json.dumps(Aether().crystallizer.capture_index_graft(index_id)))
    root.cleanup()
    host = _book("host")
    host.conjure(dynamic=True, name="host")

    with pytest.raises(RuntimeError, match=OTHER_SERIES):
        Aether().crystallizer.graft_index(record, host)

    assert host.check_if_bound(Tool) is False


def test_another_release_of_the_series_loads_and_says_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the series matters."""
    _activate()
    _world()
    with monkeypatch.context() as other:
        other.setattr(platform, "python_version", lambda: f"{SERIES}.99")
        checkpoint = _saved_checkpoint()

    report = _load_checkpoint(checkpoint)

    assert report["status"] == "complete"
    assert "save_names_no_python_version" not in _reasons(report)
    assert Aether().get_conduit_by_name("root") is not None


@pytest.mark.parametrize("kind", ["checkpoint", "formation", "graft"])
def test_a_save_without_a_manifest_loads_and_says_that_it_names_none(cache_root: Path, kind: str) -> None:
    """A save from before 6.6.0 loads as before; the report says it names no Python."""
    _activate()
    root, tool_id = _world()
    recorder = Aether().crystallizer
    index_id = root.get_spell_by_spell_id(tool_id).spell_index.id
    checkpoint = _saved_checkpoint()
    recorder.save_formation("saved", conduit_id=root.id)
    record = json.loads(json.dumps(recorder.capture_index_graft(index_id)))
    for path in (_checkpoint_file(cache_root, checkpoint), cache_root / "default" / "__formations__" / "saved.json"):
        item = _read(path)
        del item["manifest"]
        _write(path, item)
    del record["manifest"]

    if kind == "graft":
        root.cleanup()
        host = _book("host")
        host.conjure(dynamic=True, name="host")
        report = Aether().crystallizer.graft_index(record, host)
        assert "save_names_no_python_version" in [row["reason"] for row in report["shortfalls"]]
        return
    if kind == "checkpoint":
        report = _load_checkpoint(checkpoint)
    else:
        _fresh_world()
        report = _activate().restore_formation("saved")

    assert report["status"] == "complete"
    rows = [row for row in cast(List[Dict[str, str]], report["shortfalls"])
            if row["reason"] == "save_names_no_python_version"]
    assert [row["kind"] for row in rows] == [kind]
