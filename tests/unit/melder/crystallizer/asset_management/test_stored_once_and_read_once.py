"""
A flush stores what isn't stored yet, and a start reads the newest checkpoint alone (0.2.8356, GitHub #512).

Each checkpoint holds the whole world, so writing all of them again costs too much, and reading more than one isn't
needed. These tests drive the asset system over a real record, real files in a folder of the test, and a stand-in for
the database.
"""
import json
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import pytest

from melder.crystallizer.asset_management.asset_management_system import AssetManagementSystem
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.crystals.spellbook_crystal import SpellbookCrystal
from melder.crystallizer.persistence.persistence_system import PersistenceSystem
from melder.utilities.storage.storage_folders import StorageFolders
from tests._older_checkpoints_support import as_an_older_version_wrote_them


class Database:
    """Stand in for the user's database. It keeps text, so what comes back is a copy."""

    def __init__(self) -> None:
        """Start empty, and answer everything."""
        self.rows: Dict[str, str] = {}
        self.stored: List[str] = []
        self.fetched: List[str] = []
        self.refused: List[str] = []

    def store(self, profile_name: str, checkpoint_id: str, item: Dict[str, object]) -> None:
        """Keep one checkpoint, or refuse it when the test says so."""
        if checkpoint_id in self.refused:
            raise ConnectionError("The database refused {0}.".format(checkpoint_id))
        self.stored.append(checkpoint_id)
        self.rows[checkpoint_id] = json.dumps(item)

    def fetch(self, checkpoint_id: str) -> Optional[Dict[str, object]]:
        """Hand out one checkpoint, or nothing."""
        self.fetched.append(checkpoint_id)
        row = self.rows.get(checkpoint_id)
        return None if row is None else json.loads(row)

    def connection(self, strict: bool = False) -> ExternalPersistenceManagerConfiguration:
        """Describe the database to Melder."""
        return (
            ExternalPersistenceManagerConfiguration()
            .with_upload_handler(self.store)
            .with_download_handler(self.fetch)
            .with_list_handler(lambda profile_name: list(self.rows))
            .with_strict_uploads(strict)
        )


@pytest.fixture()
def folder(tmp_path: Path) -> Path:
    """Name the folder of the profile `default`."""
    return tmp_path / "data" / "default"


@pytest.fixture()
def program(tmp_path: Path) -> Iterator[Tuple[PersistenceSystem, AssetManagementSystem]]:
    """Run one program: its record, and what stores it. It saves into the test's own folder."""
    record = PersistenceSystem()
    assets = AssetManagementSystem(record, StorageFolders(home=tmp_path))
    yield record, assets
    assets.cleanup()
    record.cleanup()


@pytest.fixture()
def next_program(tmp_path: Path) -> Iterator[Tuple[PersistenceSystem, AssetManagementSystem]]:
    """Run another program with the same folder, as after a restart."""
    record = PersistenceSystem()
    assets = AssetManagementSystem(record, StorageFolders(home=tmp_path))
    yield record, assets
    assets.cleanup()
    record.cleanup()


def _item(checkpoint_id: str, created_at: str, book: str, number: int = 1) -> Dict[str, object]:
    """Describe one saved checkpoint with an id, a time and a number of the test's choice."""
    record = PersistenceSystem()
    record.record(SpellbookCrystal(spellbook_id=book, frame_name="ops"))
    item = record.cached_item_form(record.create_checkpoint())
    record.cleanup()
    item.update(checkpoint_id=checkpoint_id, created_at=created_at, checkpoint_number=number)
    return item


def _write(tmp_path: Path, *items: Dict[str, object]) -> None:
    """Put checkpoints into the folder, as another program would."""
    cache = CrystallizerCache(StorageFolders(home=tmp_path))
    for item in items:
        cache.store_cached_item(str(item["checkpoint_id"]), item)
    cache.cleanup()


# ----------------------------------------------------------------------------------------------------------------------
# What a flush stores
# ----------------------------------------------------------------------------------------------------------------------


def test_a_flush_of_everything_leaves_out_what_was_flushed_by_its_id(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """It returns what it has stored now, in the order in which the checkpoints were made."""
    record, assets = program
    first, second, third = (record.create_checkpoint() for _ in range(3))
    assert assets.flush_checkpoint(second) == [second]

    assert assets.flush_checkpoint() == [first, third]
    assert assets.flush_checkpoint() == []
    assert assets.flush_checkpoint(second) == [second], "with its id, it's stored again"


def test_a_deleted_checkpoint_does_not_come_back_by_a_flush_of_everything(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """Somebody has deleted it on purpose. Whoever wants it back names it."""
    record, assets = program
    first, second = record.create_checkpoint(), record.create_checkpoint()
    assets.flush_checkpoint()
    assets.delete_cached_checkpoint(first)

    assert assets.flush_checkpoint() == []
    assert assets.list_cached_checkpoint_ids() == [second]
    assert assets.flush_checkpoint(first) == [first]
    assert assets.list_cached_checkpoint_ids() == sorted([first, second])


def test_what_was_read_from_the_folder_is_not_written_again(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
        next_program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """The next program has two checkpoints in memory that lie in the folder, and one of its own."""
    record, assets = program
    saved = [record.create_checkpoint(), record.create_checkpoint()]
    assets.flush_checkpoint()
    next_record, next_assets = next_program
    next_assets.reload_checkpoint_from_cache(saved[0])
    next_assets.reload_profile_from_cache("default")
    own = next_record.create_checkpoint()

    assert next_assets.flush_checkpoint() == [own]


def test_what_came_from_the_database_is_written_and_not_sent_back(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
        next_program: Tuple[PersistenceSystem, AssetManagementSystem],
        folder: Path,
) -> None:
    """The folder is empty, as in a new pod."""
    database = Database()
    record, assets = program
    assets.configure_external_persistence_manager(database.connection())
    saved = record.create_checkpoint()
    assets.flush_checkpoint(saved)
    assets.delete_cached_checkpoint(saved)
    database.stored.clear()
    _next_record, next_assets = next_program
    next_assets.configure_external_persistence_manager(database.connection())
    next_assets.reload_profile_from_external("default")

    assert next_assets.flush_checkpoint() == [saved]
    assert database.stored == []
    assert [path.name for path in folder.iterdir()] == [saved + ".json.gz"]


def test_a_strict_database_that_refuses_one_gets_the_rest_the_next_time(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """The error reaches the caller. What was stored before it isn't stored twice."""
    database = Database()
    record, assets = program
    assets.configure_external_persistence_manager(database.connection(strict=True))
    first, second, third = (record.create_checkpoint() for _ in range(3))
    database.refused.append(second)

    with pytest.raises(ConnectionError):
        assets.flush_checkpoint()
    assert (assets.list_cached_checkpoint_ids(), database.stored) == (sorted([first, second, third]), [first])

    database.refused.clear()
    assert assets.flush_checkpoint() == [second, third]
    assert database.stored == [first, second, third]


def test_an_upload_handler_could_change_other_checkpoints(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """Checkpoints share what hasn't changed, and the handler is user code. So it gets a copy."""
    record, assets = program
    record.record(SpellbookCrystal(spellbook_id="book", frame_name="ops", bind_order=["first"]))
    first = record.create_checkpoint()

    def spoil(
            profile_name: str,
            checkpoint_id: str,
            item: Dict[str, Dict[str, Dict[str, Dict[str, List[str]]]]],
    ) -> None:
        """Change what it was given, down to the innermost list."""
        item["captured_payloads"]["spellbook"]["book"]["bind_order"].append("intruder")

    assets.configure_external_persistence_manager(ExternalPersistenceManagerConfiguration().with_upload_handler(spoil))
    assets.flush_checkpoint()
    second = record.create_checkpoint()

    for checkpoint_id in (first, second):
        held = record.checkpoint_replay_data(checkpoint_id)["payloads"]
        assert held["spellbook"]["book"]["bind_order"] == ["first"]


def test_the_notes_on_stored_checkpoints_do_not_pile_up(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """A program can save for months. Nobody outside sees these notes, so this looks at them itself."""
    database = Database()
    record, assets = program
    assets.configure_external_persistence_manager(database.connection())
    record.set_checkpoint_retention(2)
    for _ in range(10):
        assets.flush_checkpoint(record.create_checkpoint())

    assert len(assets._written_ids) <= 3
    assert len(assets._uploaded_ids) <= 3


# ----------------------------------------------------------------------------------------------------------------------
# What a start reads
# ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("later", ["01M59YRC0AAAAAAAAAAAAAAAAA", "01M59YRC0AZZZZZZZZZZZZZZZZ"])
@pytest.mark.parametrize(
    ("time_before", "number_before", "time", "number"),
    [
        ("2026-12-29T09:00:00.000100+00:00", 7, "2026-12-29T09:00:00.000900+00:00", 2),
        ("2026-12-29T09:00:00.000100+00:00", 2, "2026-12-29T09:00:00.000100+00:00", 3),
    ],
    ids=["by-the-time-inside", "by-the-number-when-the-clock-stood-still"],
)
def test_of_two_checkpoints_from_one_millisecond_the_later_one_is_taken(
        tmp_path: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
        later: str,
        time_before: str,
        number_before: int,
        time: str,
        number: int,
) -> None:
    """An id begins with the millisecond, and the rest of it is random. So its order says nothing here."""
    record, assets = program
    earlier = {"01M59YRC0AAAAAAAAAAAAAAAAA", "01M59YRC0AZZZZZZZZZZZZZZZZ"}.difference([later]).pop()
    _write(
        tmp_path,
        _item(earlier, time_before, "earlier", number_before),
        _item(later, time, "later", number),
        _item("01M59YRC00ZZZZZZZZZZZZZZZZ", "2026-12-29T08:00:00.000000+00:00", "older", 9),
    )

    assert assets.reload_newest_checkpoint("default")["cache_reload"]["inserted"] == [later]
    assert record.list_checkpoint_ids() == [later]


def test_the_one_before_is_taken_when_another_program_has_just_deleted_the_newest(
        tmp_path: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It was there when this program listed the files, and is gone when it opens it."""
    _record, assets = program
    _write(
        tmp_path,
        _item("01M59YRC0A0000000000000000", "2026-12-29T08:00:00+00:00", "before"),
        _item("01M59YRC0B0000000000000000", "2026-12-29T09:00:00+00:00", "newest"),
    )
    list_the_files = CrystallizerCache.list_cached_item_ids_for_profile

    def and_then_lose_the_newest(cache: CrystallizerCache, profile_name: str) -> List[str]:
        """List the files, and let the other program delete the newest right afterward."""
        listed = list_the_files(cache, profile_name)
        cache.delete_cached_item(listed[-1])
        return listed

    monkeypatch.setattr(CrystallizerCache, "list_cached_item_ids_for_profile", and_then_lose_the_newest)

    assert assets.reload_newest_checkpoint("default")["cache_reload"]["inserted"] == ["01M59YRC0A0000000000000000"]


def test_a_deleted_file_is_taken_from_the_database(
        tmp_path: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same, with a database that has the newest one, too."""
    database = Database()
    newest = _item("01M59YRC0B0000000000000000", "2026-12-29T09:00:00+00:00", "newest")
    database.rows["01M59YRC0B0000000000000000"] = json.dumps(newest)
    _record, assets = program
    assets.configure_external_persistence_manager(database.connection())
    monkeypatch.setattr(CrystallizerCache, "list_cached_item_ids_for_profile", lambda cache, name: list(database.rows))

    report = assets.reload_newest_checkpoint("default")

    assert report["cache_reload"]["inserted"] == []
    assert report["remote_reload"]["inserted"] == ["01M59YRC0B0000000000000000"]


def test_one_that_lies_in_both_places_is_read_from_the_folder(
        tmp_path: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """The database is asked for its list, and for nothing else."""
    database = Database()
    newest = _item("01M59YRC0B0000000000000000", "2026-12-29T09:00:00+00:00", "newest")
    database.rows["01M59YRC0B0000000000000000"] = json.dumps(newest)
    _write(tmp_path, newest)
    _record, assets = program
    assets.configure_external_persistence_manager(database.connection())

    report = assets.reload_newest_checkpoint("default")

    assert report["cache_reload"]["inserted"] == ["01M59YRC0B0000000000000000"]
    assert (report["remote_reload"]["inserted"], database.fetched) == ([], [])


def test_parts_of_an_older_version_stay_the_files_that_they_are(
        tmp_path: Path,
        folder: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """The folder has the first two, and the database all three. The start needs all of them, and writes the third."""
    ids = ["01M59YRC0{0}0000000000000000".format(letter) for letter in "ABC"]
    parts = as_an_older_version_wrote_them(
        [_item(item_id, "2026-12-29T0{0}:00:00+00:00".format(hour), "book") for hour, item_id in enumerate(ids)]
    )
    folder.mkdir(parents=True)
    database = Database()
    for part in parts:
        database.rows[str(part["checkpoint_id"])] = json.dumps(part)
        if part is not parts[2]:
            (folder / "{0}.json".format(part["checkpoint_id"])).write_text(json.dumps(part), encoding="utf-8")
    _record, assets = program
    assets.configure_external_persistence_manager(database.connection())

    report = assets.reload_newest_checkpoint("default")

    assert (report["cache_reload"]["inserted"], report["remote_reload"]["inserted"]) == (ids[:2], ids[2:])
    names = sorted(path.name for path in folder.iterdir())
    assert names == [ids[0] + ".json", ids[1] + ".json", ids[2] + ".json.gz"]


def test_the_database_may_name_its_checkpoints_in_any_order(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """Whoever reads all of them gets them oldest first."""
    database = Database()
    ids = ["01M59YRC0{0}0000000000000000".format(letter) for letter in "ABC"]
    for item_id in (ids[1], ids[2], ids[0]):
        database.rows[item_id] = json.dumps(_item(item_id, "2026-12-29T09:00:00+00:00", "book"))
    record, assets = program
    assets.configure_external_persistence_manager(database.connection())

    assert assets.reload_profile_from_external("default")["inserted"] == ids
    assert record.list_checkpoint_ids() == ids


def test_the_database_is_left_alone_when_nobody_asks_for_it(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """A start that doesn't pull from the database goes by the folder, and here that one is empty."""
    database = Database()
    database.rows["01M59YRC0B0000000000000000"] = json.dumps(_item("01M59YRC0B0000000000000000", "2026", "newest"))
    _record, assets = program
    assets.configure_external_persistence_manager(database.connection())

    report = assets.reload_newest_checkpoint("default", include_external=False)

    assert report == {"profile_name": "default", "cache_reload": None, "remote_reload": None}


def test_a_damaged_newest_file_stops_the_start(
        tmp_path: Path,
        folder: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """It doesn't take an older world without a word. The error names the file."""
    record, assets = program
    _write(tmp_path, _item("01M59YRC0A0000000000000000", "2026-12-29T08:00:00+00:00", "before"))
    damaged = folder / "01M59YRC0B0000000000000000.json.gz"
    damaged.write_bytes(b"not a checkpoint")

    with pytest.raises(ValueError, match="01M59YRC0B0000000000000000.json.gz is damaged"):
        assets.reload_newest_checkpoint("default")
    assert record.list_checkpoint_ids() == []


def test_a_database_that_lists_what_it_does_not_have_stops_the_start(
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """It contradicts itself, so nobody knows what it has lost."""
    database = Database()
    _record, assets = program
    connection = database.connection().with_list_handler(lambda profile_name: ["01M59YRC0B0000000000000000"])
    assets.configure_external_persistence_manager(connection)

    with pytest.raises(ValueError, match="inconsistent"):
        assets.reload_newest_checkpoint("default")


def test_a_checkpoint_of_a_later_version_stops_the_start(
        tmp_path: Path,
        program: Tuple[PersistenceSystem, AssetManagementSystem],
) -> None:
    """Another program runs a newer Melder already. The error says to upgrade."""
    _record, assets = program
    later = _item("01M59YRC0B0000000000000000", "2026-12-29T09:00:00+00:00", "newest")
    later["record_version"] = "7.0.0"
    _write(tmp_path, later)

    with pytest.raises(ValueError, match="upgrade melder"):
        assets.reload_newest_checkpoint("default")
