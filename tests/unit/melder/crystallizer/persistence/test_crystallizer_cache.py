"""
Unit + component tests for the LOCAL crystallizer cache: atomic JSON
storage of checkpoint cached-items, the flush / reload verbs, and history
recovery across PersistenceSystem instances (the cache's whole purpose).

All tests redirect the cache root to a pytest tmp_path - the user's own
data folder is never touched.
"""
import gzip
import json
from pathlib import Path
from typing import List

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
    Write one checkpoint file under the name that a flush of an older version gave it.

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


# ----------------------------------------------------------------------------------------------------------------------
# Packed files, and the plain ones of older versions (0.2.8356, GitHub #512)
# ----------------------------------------------------------------------------------------------------------------------


def _names(folder: Path) -> List[str]:
    """Name what lies in a folder."""
    return sorted(path.name for path in folder.iterdir())


def test_a_checkpoint_is_packed_and_keeps_the_order_of_its_units(cache_root: Path) -> None:
    """Any program can unpack it. A load builds the units in the order of the file, so it isn't sorted by name."""
    units = {"frame": {"z": {"n": 1}, "a": {"n": 2}}}
    cache = CrystallizerCache()
    cache.store_cached_item("01A", {"checkpoint_id": "01A", "profile_name": "shop", "captured_payloads": units})

    assert _names(cache_root / "shop") == ["01A.json.gz"]
    saved = json.loads(gzip.decompress((cache_root / "shop" / "01A.json.gz").read_bytes()))
    assert list(saved["captured_payloads"]["frame"]) == ["z", "a"]
    assert list(cache.load_cached_item("01A")["captured_payloads"]["frame"]) == ["z", "a"]
    cache.cleanup()


def test_the_plain_file_of_an_older_version_is_read_listed_and_deleted(cache_root: Path) -> None:
    """It stays as it is until somebody deletes it, or the limit does."""
    folder = cache_root / "shop"
    folder.mkdir(parents=True)
    _save(folder, "01OLD", 7)
    cache = CrystallizerCache()
    cache.store_cached_item("01NEW", {"checkpoint_id": "01NEW", "profile_name": "shop"})

    assert cache.load_cached_item("01OLD") == {"checkpoint_id": "01OLD", "checkpoint_number": 7}
    assert cache.list_cached_item_ids() == cache.list_cached_item_ids_for_profile("shop") == ["01NEW", "01OLD"]
    assert cache.delete_cached_item("01OLD").endswith("01OLD.json")
    assert _names(folder) == ["01NEW.json.gz"]
    cache.cleanup()


def test_the_limit_counts_checkpoints_of_both_kinds_and_not_files(cache_root: Path) -> None:
    """Plain and packed ones count together. One that somebody has written again has both files, counts once, and goes
    with both."""
    folder = cache_root / "shop"
    folder.mkdir(parents=True)
    cache = CrystallizerCache()
    for checkpoint_id in ("01A", "01B"):
        _save(folder, checkpoint_id, 1)
    for checkpoint_id in ("01A", "01C"):
        cache.store_cached_item(checkpoint_id, {"checkpoint_id": checkpoint_id, "profile_name": "shop"})
    assert _names(folder) == ["01A.json", "01A.json.gz", "01B.json", "01C.json.gz"]

    assert cache.enforce_cache_retention("shop", 3) == []
    assert cache.enforce_cache_retention("shop", 2) == ["01A"]
    assert _names(folder) == ["01B.json", "01C.json.gz"]
    assert cache.enforce_cache_retention("shop", 1) == ["01B"]
    cache.cleanup()


def test_the_packed_file_counts_when_an_id_has_both(cache_root: Path) -> None:
    """It was written later. Deleting the checkpoint deletes both, so the plain one doesn't come back in its place."""
    folder = cache_root / "shop"
    folder.mkdir(parents=True)
    _save(folder, "01A", 1)
    cache = CrystallizerCache()
    cache.store_cached_item("01A", {"checkpoint_id": "01A", "profile_name": "shop", "checkpoint_number": 2})

    assert cache.load_cached_item("01A")["checkpoint_number"] == 2
    assert cache.delete_cached_item("01A").endswith("01A.json.gz")
    assert _names(folder) == []
    cache.cleanup()


def test_a_file_that_vanishes_before_it_is_read_counts_as_gone(
        cache_root: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another program can delete it after this one has found it. The plain file of the same id is then read."""
    folder = cache_root / "shop"
    folder.mkdir(parents=True)
    cache = CrystallizerCache()
    cache.store_cached_item("01A", {"checkpoint_id": "01A", "profile_name": "shop", "checkpoint_number": 2})
    _save(folder, "01A", 1)
    read_the_file = Path.read_bytes

    def and_somebody_was_faster(path: Path) -> bytes:
        """Delete the packed file right before it's opened."""
        if path.name == "01A.json.gz":
            path.unlink()
        return read_the_file(path)

    monkeypatch.setattr(Path, "read_bytes", and_somebody_was_faster)

    assert cache.load_cached_item("01A")["checkpoint_number"] == 1
    (folder / "01A.json").unlink()
    with pytest.raises(KeyError, match="No cached checkpoint item"):
        cache.load_cached_item("01A")
    cache.cleanup()


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("01A.json.gz", b"not packed at all"),
        ("01A.json.gz", gzip.compress(b"{}" * 5000)[:30]),
        ("01A.json.gz", gzip.compress(b"{\"half\": ")),
        ("01A.json.gz", gzip.compress(b"{}")[:-6] + b"XXXXXX"),
        ("01A.json.gz", gzip.compress(b"{}")[:10] + b"XXXXXX"),
        ("01A.json", b"{\"half\": "),
        ("01A.json", b"\xff\xfe"),
    ],
    ids=["no-gzip", "cut-off", "packed-half", "wrong-checksum", "wrong-bytes", "plain-half", "no-text"],
)
def test_a_damaged_file_is_named(cache_root: Path, name: str, content: bytes) -> None:
    """Whoever can't start because of it learns which file it is, and what to do."""
    (cache_root / "shop").mkdir(parents=True)
    path = cache_root / "shop" / name
    path.write_bytes(content)
    cache = CrystallizerCache()

    with pytest.raises(ValueError) as refused:
        cache.load_cached_item("01A")

    assert str(path) in str(refused.value)
    assert "damaged" in str(refused.value)
    assert path.exists()
    cache.cleanup()
