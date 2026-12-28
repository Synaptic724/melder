"""
Unit + component tests for the LOCAL crystallizer cache: atomic JSON
storage of checkpoint cached-items, the flush / reload verbs, and history
recovery across PersistenceSystem instances (the cache's whole purpose).

All tests redirect the cache root to a pytest tmp_path - the real root
under src/melder/__melder_cache__ is never touched.
"""
import json
from pathlib import Path

import pytest

from melder.crystallizer.crystals.aether_crystal import AetherCrystal
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.persistence.persistence_system import PersistenceSystem


@pytest.fixture()
def cache_root(tmp_path, monkeypatch):
    """
    Redirect the cache root to an isolated temporary directory.

    Returns:
        Path: The redirected root.
    """
    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        CrystallizerCache,
        "resolve_cache_root_path",
        staticmethod(lambda: root),
    )
    return root


def test_store_load_round_trip_and_listing(cache_root):
    """
    Purpose:
        Verify the cache's basic storage contract.
    Contract:
        A stored cached-item loads back EQUAL; ids list sorted; the root
        directory is created on demand.
    Returns:
        None.
    Raises:
        AssertionError: If the round trip loses or reshapes data.
    """
    cache = CrystallizerCache()
    item = {"checkpoint_id": "01B", "sequence_range": [1, 3], "n": 2}
    cache.store_cached_item("01B", item)
    cache.store_cached_item("01A", {"checkpoint_id": "01A"})
    assert cache.load_cached_item("01B") == item
    assert cache.list_cached_item_ids() == ["01A", "01B"]
    assert cache_root.is_dir()


def test_missing_item_raises_teaching_keyerror(cache_root):
    """
    Purpose:
        Verify the miss contract.
    Contract:
        Loading an unflushed id raises KeyError naming the id; an empty
        cache lists [].
    Returns:
        None.
    Raises:
        AssertionError: If misses are silent.
    """
    cache = CrystallizerCache()
    assert cache.list_cached_item_ids() == []
    with pytest.raises(KeyError, match="ghost"):
        cache.load_cached_item("ghost")


def test_restore_overwrites_and_guards(cache_root):
    """
    Purpose:
        Verify overwrite semantics and input guards.
    Contract:
        Re-storing an id replaces its payload (atomically); an empty id
        raises ValueError; a cleaned cache raises RuntimeError.
    Returns:
        None.
    Raises:
        AssertionError: If overwrite or guard behavior drifts.
    """
    cache = CrystallizerCache()
    cache.store_cached_item("01A", {"v": 1})
    cache.store_cached_item("01A", {"v": 2})
    assert cache.load_cached_item("01A") == {"v": 2}
    with pytest.raises(ValueError, match="non-empty"):
        cache.store_cached_item("", {})
    cache.cleanup()
    with pytest.raises(RuntimeError):
        cache.list_cached_item_ids()


def test_flush_and_reload_recover_history_across_systems(cache_root):
    """
    Purpose:
        Verify the cache's actual job: checkpoint history survives the
        process.
    Contract:
        System A seals + flushes; a FRESH System B (empty ledger) reloads
        the id from cache and describes the identical checkpoint;
        reloading an id already in the ledger keeps the live crystal
        (insert-if-absent).
    Returns:
        None.
    Raises:
        AssertionError: If history fails to survive the instance boundary.
    """
    # RE-HOMED (S-test): the cache lanes live on AssetManagementSystem
    # over a borrowed record since S3.
    from melder.crystallizer.asset_management.asset_management_system import (
        AssetManagementSystem,
    )

    system_a = PersistenceSystem()
    assets_a = AssetManagementSystem(system_a)
    system_a.record(AetherCrystal())
    checkpoint_id = system_a.create_checkpoint(description="durable")
    flushed = assets_a.flush_checkpoint(checkpoint_id)
    assert flushed == [checkpoint_id]
    original = system_a.describe_checkpoint(checkpoint_id)

    system_b = PersistenceSystem()
    assets_b = AssetManagementSystem(system_b)
    assert assets_b.list_cached_checkpoint_ids() == [checkpoint_id]
    with pytest.raises(KeyError):
        system_b.describe_checkpoint(checkpoint_id)
    reloaded = assets_b.reload_checkpoint_from_cache(checkpoint_id)
    assert reloaded == original
    assert system_b.describe_checkpoint(checkpoint_id) == original
    # Insert-if-absent: a second reload returns the LIVE crystal untouched.
    assert assets_b.reload_checkpoint_from_cache(checkpoint_id) == original
    assets_b.cleanup()
    assets_a.cleanup()


def test_flush_all_ships_the_whole_ledger(cache_root):
    """
    Purpose:
        Verify the flush-everything convenience.
    Contract:
        flush_checkpoint(None) ships every ledger crystal and returns
        their ids; the cache lists all of them. (RE-HOMED: asset verb.)
    Returns:
        None.
    Raises:
        AssertionError: If any ledger crystal is skipped.
    """
    from melder.crystallizer.asset_management.asset_management_system import (
        AssetManagementSystem,
    )

    system = PersistenceSystem()
    assets = AssetManagementSystem(system)
    first = system.create_checkpoint()
    second = system.create_checkpoint()
    flushed = assets.flush_checkpoint(None)
    assert set(flushed) == {first, second}
    assert set(assets.list_cached_checkpoint_ids()) == {first, second}
    assets.cleanup()


def _save(profile_directory: Path, checkpoint_id: str, number: int) -> None:
    """
    Write one checkpoint file under the name that a flush gives it.

    Args:
        profile_directory: The folder of the profile.
        checkpoint_id: A ULID. Its first ten characters are the time.
        number: The number that the process which saved it had counted to.
    """
    (profile_directory / "{0}.json".format(checkpoint_id)).write_text(
        json.dumps({"checkpoint_id": checkpoint_id, "checkpoint_number": number}), encoding="utf-8",
    )


def test_bug160_non_object_json_does_not_crash_retention(cache_root: Path) -> None:
    """
    BUG-160 regression: a parseable JSON file that isn't an object (a list, null or a scalar) used to crash retention
    with AttributeError on `.get()`, and blocked the cleanup of its profile for good. Retention opens no file since
    0.2.8353 (GitHub #508), so such a file goes when its turn comes, as every other one.
    """
    profile_directory = cache_root / "prof"
    profile_directory.mkdir(parents=True)
    (profile_directory / "01M59YRC0A0000000000000000.json").write_text("[]", encoding="utf-8")
    _save(profile_directory, "01M59YRC0B0000000000000000", 1)

    cache = CrystallizerCache()
    removed = cache.enforce_cache_retention("prof", 1)
    cache.cleanup()

    assert removed == ["01M59YRC0A0000000000000000"]
    assert [path.stem for path in profile_directory.glob("*.json")] == ["01M59YRC0B0000000000000000"]


def test_a_new_process_lost_its_first_checkpoint_in_a_full_folder(cache_root: Path) -> None:
    """
    The checkpoint that was saved first goes, whichever process has saved it (0.2.8353, GitHub #508).

    Every process counts its checkpoints from 1. Retention went by that number. So in a folder full of higher ones, a
    new process lost its first checkpoint as soon as it had saved it.
    """
    profile_directory = cache_root / "prof"
    profile_directory.mkdir(parents=True)
    _save(profile_directory, "01M59YRC0A0000000000000000", 4)
    _save(profile_directory, "01M59YRC0B0000000000000000", 5)
    _save(profile_directory, "01M59YRC0C0000000000000000", 1)

    cache = CrystallizerCache()
    removed = cache.enforce_cache_retention("prof", 2)
    cache.cleanup()

    assert removed == ["01M59YRC0A0000000000000000"]


def test_two_processes_that_delete_the_same_checkpoint_raised_file_not_found(
        cache_root: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two processes save into a full folder at the same time, and both want to delete its oldest file."""
    profile_directory = cache_root / "prof"
    profile_directory.mkdir(parents=True)
    _save(profile_directory, "01M59YRC0A0000000000000000", 1)
    _save(profile_directory, "01M59YRC0B0000000000000000", 2)
    real_unlink = Path.unlink

    def unlink_after_the_other_process(path: Path, missing_ok: bool = False) -> None:
        """Let the other process be faster, and then do what was asked."""
        real_unlink(path)
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink_after_the_other_process)
    cache = CrystallizerCache()
    removed = cache.enforce_cache_retention("prof", 1)
    cache.cleanup()

    assert removed == ["01M59YRC0A0000000000000000"]
    assert [path.stem for path in profile_directory.glob("*.json")] == ["01M59YRC0B0000000000000000"]
