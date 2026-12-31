"""
Each checkpoint holds the whole world, so a program starts again from any one of them (0.2.8356, GitHub #512).

Until 0.2.8355, a checkpoint held only what had changed since the one before it. When one of them was missing, the start
was refused, and nothing that was saved could be loaded. The first tests are the ways in which one went missing.
"folder" starts from the files, and "database" from a database alone, as a new pod does.

`Aether().cleanup()` ends everything, and the next Aether has an empty record, as a new process has.
"""
import json
import shutil
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.bootstrap_loader import CrystallizerBootstrap
from melder.crystallizer.crystallizer import Crystallizer
from tests._older_checkpoints_support import make_the_files_older


class Vault:
    """Bound before the root is conjured."""


class First:
    """Bound before the first save."""


class Second:
    """Bound before the second save."""


class Third:
    """Bound before the third save."""


class Fourth:
    """Bound before the fourth save."""


class Database:
    """
    Stand in for the user's database.

    It keeps text, as a database does, so what comes back is a copy. It can refuse to store, as one that is down does.
    """

    def __init__(self) -> None:
        """Start empty, and answer everything."""
        self.rows: Dict[Tuple[str, str], str] = {}
        self.stored: List[str] = []
        self.fetched: List[str] = []
        self.is_down: bool = False

    def store(self, kind: str, profile_name: str, unit_id: str, payload: Dict[str, object]) -> None:
        """Keep one unit, and replace the one with the same id."""
        if self.is_down:
            raise ConnectionError("The database is down.")
        self.stored.append(unit_id)
        self.rows[(kind, unit_id)] = json.dumps({"profile": profile_name, "payload": payload})

    def fetch(self, kind: str, unit_id: str) -> Optional[Dict[str, object]]:
        """Hand out one unit, or nothing."""
        self.fetched.append(unit_id)
        row = self.rows.get((kind, unit_id))
        return None if row is None else json.loads(row)["payload"]

    def list_units(self, kind: str, profile_name: str) -> List[str]:
        """Name the units of one kind and profile."""
        return [
            unit_id for (unit_kind, unit_id), row in self.rows.items()
            if unit_kind == kind and json.loads(row)["profile"] == profile_name
        ]

    def delete(self, kind: str, unit_id: str) -> None:
        """Delete one unit."""
        del self.rows[(kind, unit_id)]

    def connection(self) -> ExternalPersistenceManagerConfiguration:
        """Describe the database to Melder. Every start needs a new one."""
        return (
            ExternalPersistenceManagerConfiguration()
            .with_store_handler(self.store)
            .with_fetch_handler(self.fetch)
            .with_list_units_handler(self.list_units)
            .with_delete_handler(self.delete)
        )


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


@pytest.fixture(params=["folder", "database"])
def database(request: pytest.FixtureRequest) -> Optional[Database]:
    """Run a test once with the files alone, and once with a database."""
    return Database() if request.param == "database" else None


def _start(
        home: Path,
        database: Optional[Database] = None,
        limit: int = 100,
        automatic: bool = False,
        profile_name: str = "default",
        pull_remote: bool = True,
) -> Dict[str, object]:
    """
    Start as a new process does.

    Args:
        home: The Melder home, with what earlier runs have saved.
        database: The database that this process is connected to, if any.
        limit: How many checkpoints it keeps.
        automatic: Whether the automatic checkpoints are written, too.
        profile_name: The profile that it saves under.
        pull_remote: Whether the start looks into the database, too.

    Returns:
        Dict[str, object]: The report of the start.
    """
    Aether().cleanup()
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(home).activate())
    configuration = CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(limit)
    bootstrap = CrystallizerBootstrap().with_profile(profile_name).with_crystallizer_configuration(
        configuration.with_auto_flush_checkpoints(automatic)
    ).with_pull_remote(pull_remote)
    if database is not None:
        bootstrap.with_external_persistence_manager(database.connection())
    return bootstrap.bootstrap()


def _start_again(home: Path, database: Optional[Database], limit: int = 100) -> Dict[str, object]:
    """Start from the files, or from the database alone when there is one."""
    Aether().cleanup()
    if database is not None:
        shutil.rmtree(home / "data")
    return _start(home, database, limit)


def _build(frame_name: str = "ops") -> Conduit:
    """Build one dynamic world with a root and one spell."""
    book = Spellbook(aetheric_frame=frame_name)
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Vault, existence="unique")
    return book.conjure(name="root")


def _save() -> str:
    """Seal a checkpoint and write it, as the README does."""
    crystallizer = Aether().crystallizer
    saved = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(saved)
    return saved


def _an_hour_passes(crystallizer: Crystallizer) -> None:
    """Let the clock of the automatic checkpoints run out. The next change makes one."""
    crystallizer._last_automatic_checkpoint_monotonic -= 3601


def _assert_the_world_is_back(report: Dict[str, object], *things: type) -> None:
    """The start has built everything, and each thing can be melded."""
    assert report["restore_report"]["status"] == "complete"
    root = Aether().get_conduit_by_name("root", "ops")
    for thing in things:
        assert isinstance(root.meld(thing), thing)


# ----------------------------------------------------------------------------------------------------------------------
# One checkpoint is missing
# ----------------------------------------------------------------------------------------------------------------------


def test_a_start_was_refused_after_more_saves_than_the_limit(tmp_path: Path, database: Optional[Database]) -> None:
    """The limit deletes the oldest file first, and in the database, `apply_external_retention` does. That was the one
    with the world in it."""
    _start(tmp_path, database, limit=2)
    root = _build()
    for thing in (First, Second, Third, Fourth):
        root.bind(spell=thing, existence="unique")
        saved = _save()
    if database is not None:
        Aether().crystallizer.apply_external_retention("default", 2)
        assert len(database.rows) == 2, "the database has to be trimmed, or this shows nothing"

    report = _start_again(tmp_path, database, limit=2)

    assert report["restored_checkpoint_id"] == saved
    _assert_the_world_is_back(report, Vault, First, Second, Third, Fourth)


def test_a_program_that_had_run_for_an_hour_could_not_start_again(tmp_path: Path, database: Optional[Database]) -> None:
    """With the default settings, Melder makes a checkpoint every hour and keeps it in memory. So the next file had a
    gap before it."""
    _start(tmp_path, database)
    root = _build()
    _save()
    _an_hour_passes(Aether().crystallizer)
    root.bind(spell=First, existence="unique")
    assert len(Aether().crystallizer.list_checkpoint_ids()) == 2, "the automatic one has to be there"
    root.bind(spell=Second, existence="unique")
    _save()

    _assert_the_world_is_back(_start_again(tmp_path, database), Vault, First, Second)


def test_a_first_save_after_an_hour_could_not_be_loaded(tmp_path: Path, database: Optional[Database]) -> None:
    """The automatic checkpoint took the whole world with it, and the first file held only the rest."""
    _start(tmp_path, database)
    root = _build()
    _an_hour_passes(Aether().crystallizer)
    root.bind(spell=First, existence="unique")
    root.bind(spell=Second, existence="unique")
    _save()

    _assert_the_world_is_back(_start_again(tmp_path, database), Vault, First, Second)


def test_a_program_that_wrote_only_its_last_checkpoint_could_not_start_again(
        tmp_path: Path,
        database: Optional[Database],
) -> None:
    """Whoever makes several checkpoints and writes the last one expects it to be enough."""
    _start(tmp_path, database)
    root = _build()
    for thing in (First, Second):
        root.bind(spell=thing, existence="unique")
        last = Aether().crystallizer.create_checkpoint()
    Aether().crystallizer.flush_checkpoint(last)

    _assert_the_world_is_back(_start_again(tmp_path, database), Vault, First, Second)


def test_a_start_was_refused_after_somebody_had_deleted_one_old_file(tmp_path: Path) -> None:
    """There is a call for it, and it says that it leaves the others alone."""
    _start(tmp_path)
    root = _build()
    oldest = _save()
    root.bind(spell=First, existence="unique")
    _save()
    Aether().crystallizer.delete_cached_checkpoint(oldest)

    _assert_the_world_is_back(_start(tmp_path), Vault, First)


def test_a_start_was_refused_after_one_automatic_checkpoint_could_not_be_written(tmp_path: Path) -> None:
    """The disk refused one file for a moment. The program went on, and so did its later saves."""
    _start(tmp_path, automatic=True)
    root = _build()
    _save()
    folder, aside = tmp_path / "data" / "default", tmp_path / "aside"
    folder.rename(aside)
    folder.write_text("a file where the folder was", encoding="utf-8")
    _an_hour_passes(Aether().crystallizer)
    root.bind(spell=First, existence="unique")
    folder.unlink()
    aside.rename(folder)
    root.bind(spell=Second, existence="unique")
    _save()
    assert len(Aether().crystallizer.list_cached_checkpoint_ids()) == 2, "one of three has to be missing"

    _assert_the_world_is_back(_start(tmp_path), Vault, First, Second)


def test_a_start_from_the_database_was_refused_after_one_upload_had_failed(tmp_path: Path) -> None:
    """The database was down for a moment. By default, that is counted, and the program goes on."""
    database = Database()
    _start(tmp_path, database)
    root = _build()
    database.is_down = True
    _save()
    database.is_down = False
    root.bind(spell=First, existence="unique")
    _save()
    assert len(database.rows) == 1, "one of two has to be missing"

    _assert_the_world_is_back(_start_again(tmp_path, database), Vault, First)


# ----------------------------------------------------------------------------------------------------------------------
# A start reads one checkpoint
# ----------------------------------------------------------------------------------------------------------------------


def test_a_start_needed_every_file_of_the_profile(tmp_path: Path) -> None:
    """Now it opens the newest one. The others may be damaged, and nobody notices."""
    _start(tmp_path)
    root = _build()
    for thing in (First, Second):
        root.bind(spell=thing, existence="unique")
        newest = _save()
    folder = tmp_path / "data" / "default"
    older = [path for path in folder.iterdir() if not path.name.startswith(newest)]
    assert len(older) == 1
    for path in older:
        path.write_bytes(b"not a checkpoint")

    report = _start(tmp_path)

    assert report["cache_reload"]["inserted"] == [newest]
    _assert_the_world_is_back(report, Vault, First, Second)
    assert newest in Aether().crystallizer.list_checkpoint_ids()


def test_a_start_from_a_database_fetched_every_checkpoint(tmp_path: Path) -> None:
    """Now it fetches the newest one, and writes it into the folder. The database gets nothing back."""
    database = Database()
    _start(tmp_path, database)
    root = _build()
    for thing in (First, Second):
        root.bind(spell=thing, existence="unique")
        newest = _save()
    database.stored.clear()

    report = _start_again(tmp_path, database)

    assert database.fetched == [newest]
    assert database.stored == []
    assert report["cache_reload"] is None
    assert report["remote_reload"]["inserted"] == [newest]
    assert Aether().crystallizer.list_cached_checkpoint_ids() == [newest]
    _assert_the_world_is_back(report, Vault, First, Second)


@pytest.mark.parametrize("newest_in", ["folder", "database"])
def test_the_newest_checkpoint_is_taken_wherever_it_lies(tmp_path: Path, newest_in: str) -> None:
    """The folder and the database don't have the same ones. Only the newest of all is read."""
    database = Database()
    _start(tmp_path, database)
    root = _build()
    _save()
    root.bind(spell=First, existence="unique")
    if newest_in == "folder":
        database.is_down = True
        newest = _save()
        database.is_down = False
    else:
        newest = _save()
        Aether().crystallizer.delete_cached_checkpoint(newest)

    report = _start(tmp_path, database)

    assert report["restored_checkpoint_id"] == newest
    assert database.fetched == ([] if newest_in == "folder" else [newest])
    _assert_the_world_is_back(report, Vault, First)


def test_a_start_that_does_not_pull_takes_the_newest_of_the_folder(tmp_path: Path) -> None:
    """`with_pull_remote(False)`: the database has a newer one, and nobody asks it. It still gets what is saved."""
    database = Database()
    _start(tmp_path, database)
    root = _build()
    older = _save()
    root.bind(spell=First, existence="unique")
    Aether().crystallizer.delete_cached_checkpoint(_save())

    report = _start(tmp_path, database, pull_remote=False)

    assert (report["restored_checkpoint_id"], report["remote_reload"], database.fetched) == (older, None, [])
    _assert_the_world_is_back(report, Vault)
    assert _save() in database.stored


def test_an_older_checkpoint_is_loaded_by_its_id(tmp_path: Path) -> None:
    """After a start, only the newest one is in memory. An older one is read from the folder first, and it's a whole
    world, too."""
    _start(tmp_path)
    root = _build()
    root.bind(spell=First, existence="unique")
    older = _save()
    root.bind(spell=Second, existence="unique")
    _save()
    Aether().cleanup()
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(tmp_path).activate())
    crystallizer = Aether().crystallizer
    crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())

    crystallizer.reload_cached_checkpoint(older)
    report = crystallizer.load_checkpoint(older)

    assert report["status"] == "complete"
    root = Aether().get_conduit_by_name("root", "ops")
    assert isinstance(root.meld(First), First)
    assert root.check_if_bound(Second) is False


def test_a_removed_spell_came_back_with_nothing_but_the_newest_file(tmp_path: Path) -> None:
    """What was removed isn't in the checkpoint any more, so it needs no other one that says so."""
    _start(tmp_path)
    root = _build()
    removed = root.bind(spell=First, existence="unique")
    _save()
    root.cleanup_spell(spell_id=removed)
    _save()

    report = _start(tmp_path)

    _assert_the_world_is_back(report, Vault)
    assert Aether().get_conduit_by_name("root", "ops").check_if_bound(First) is False


def test_a_program_without_anything_saved_starts_empty(tmp_path: Path, database: Optional[Database]) -> None:
    """That is no error. It begins to record. The report says whether the database was asked."""
    report = _start(tmp_path, database)

    assert (report["restored_checkpoint_id"], report["cache_reload"], report["chain_report"]) == (None, None, None)
    asked = {"profile_name": "default", "inserted": [], "skipped_existing": []}
    assert report["remote_reload"] == (None if database is None else asked)
    assert list(Aether().list_frame_names()) == []


# ----------------------------------------------------------------------------------------------------------------------
# Checkpoints of older versions
# ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("version", "line_id"), [("5.1.0", None), ("5.2.0", "01OLDERLINEOFSAVES00000000")])
def test_the_files_of_an_older_version_still_load(tmp_path: Path, version: str, line_id: Optional[str]) -> None:
    """They hold only what changed, so the start reads all of them. What it saves then is whole, and the next start
    reads that one alone."""
    _start(tmp_path)
    root = _build()
    saved = [_save()]
    for thing in (First, Second):
        root.bind(spell=thing, existence="unique")
        saved.append(_save())
    folder = tmp_path / "data" / "default"
    assert make_the_files_older(folder, version, line_id) == saved

    report = _start(tmp_path)

    assert report["cache_reload"]["inserted"] == saved
    assert report["restored_checkpoint_id"] == saved[-1]
    _assert_the_world_is_back(report, Vault, First, Second)
    Aether().get_conduit_by_name("root", "ops").bind(spell=Third, existence="unique")
    whole = _save()
    for path in folder.glob("*.json"):
        path.write_text("not a checkpoint", encoding="utf-8")

    report = _start(tmp_path)

    assert report["cache_reload"]["inserted"] == [whole]
    _assert_the_world_is_back(report, Vault, First, Second, Third)


def test_the_checkpoints_of_an_older_version_still_load_from_a_database(tmp_path: Path) -> None:
    """The start fetches all of them, and writes them into the folder as they were. It sends nothing back."""
    database = Database()
    _start(tmp_path)
    root = _build()
    _save()
    root.bind(spell=First, existence="unique")
    _save()
    folder = tmp_path / "data" / "default"
    saved = make_the_files_older(folder)
    for checkpoint_id in saved:
        item = json.loads((folder / "{0}.json".format(checkpoint_id)).read_text(encoding="utf-8"))
        database.store("checkpoint", "default", checkpoint_id, item)
    database.stored.clear()

    report = _start_again(tmp_path, database)

    assert report["remote_reload"]["inserted"] == saved
    assert database.stored == []
    _assert_the_world_is_back(report, Vault, First)
    assert Aether().crystallizer.list_cached_checkpoint_ids() == saved
    _assert_the_world_is_back(_start(tmp_path), Vault, First)


def test_the_older_files_of_two_runs_in_one_folder_stay_apart(tmp_path: Path) -> None:
    """Two programs of 0.2.8355 have saved under one profile. Each of their checkpoints still loads its own world."""
    saved: Dict[str, List[str]] = {}
    for frame_name in ("shop", "game"):
        profile_folder = tmp_path / frame_name / "data" / "default"
        _start(tmp_path / frame_name)
        root = _build(frame_name)
        _save()
        root.bind(spell=First, existence="unique")
        _save()
        saved[frame_name] = make_the_files_older(profile_folder, line_id="01{0:0<24}".format(frame_name.upper()))
        shutil.copytree(profile_folder, tmp_path / "both" / "data" / "default", dirs_exist_ok=True)

    for frame_name, checkpoint_ids in saved.items():
        Aether().cleanup()
        Aether().activate(AetherConfiguration().with_defaults().with_melder_home(tmp_path / "both").activate())
        crystallizer = Aether().crystallizer
        crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())
        crystallizer.reload_profile_from_cache("default")

        assert crystallizer.load_checkpoint(checkpoint_ids[-1])["status"] == "complete"
        assert list(Aether().list_frame_names()) == [frame_name]
        assert isinstance(Aether().get_conduit_by_name("root", frame_name).meld(First), First)


@pytest.mark.parametrize("saved_last", ["the older version", "this version"])
def test_older_and_newer_files_lie_in_one_folder(tmp_path: Path, saved_last: str) -> None:
    """A program was upgraded, and another one wasn't yet. The newest checkpoint decides what a start reads, and the
    parts of the older version never mix with a whole one."""
    order = [("older", "5.1.0"), ("newer", "")] if saved_last == "this version" else [("newer", ""), ("older", "5.1.0")]
    folder = tmp_path / "both" / "data" / "default"
    for name, version in order:
        _start(tmp_path / name)
        root = _build()
        _save()
        root.bind(spell=First if name == "older" else Second, existence="unique")
        newest = _save()
        if version:
            make_the_files_older(tmp_path / name / "data" / "default", version, line_id=None)
        shutil.copytree(tmp_path / name / "data" / "default", folder, dirs_exist_ok=True)

    report = _start(tmp_path / "both")

    assert report["restored_checkpoint_id"] == newest
    assert len(report["cache_reload"]["inserted"]) == (4 if saved_last == "the older version" else 1)
    _assert_the_world_is_back(report, Vault, First if saved_last == "the older version" else Second)
    root = Aether().get_conduit_by_name("root", "ops")
    assert root.check_if_bound(Second if saved_last == "the older version" else First) is False


# ----------------------------------------------------------------------------------------------------------------------
# What `flush_checkpoint()` writes
# ----------------------------------------------------------------------------------------------------------------------


def test_every_flush_wrote_and_sent_all_checkpoints_again(tmp_path: Path) -> None:
    """Without an id, it takes what isn't there yet. With one, it writes and sends that one again."""
    database = Database()
    _start(tmp_path, database)
    _build()
    crystallizer = Aether().crystallizer
    first, second = crystallizer.create_checkpoint(), crystallizer.create_checkpoint()

    assert crystallizer.flush_checkpoint() == [first, second]
    assert crystallizer.flush_checkpoint() == []
    third = crystallizer.create_checkpoint()
    assert crystallizer.flush_checkpoint() == [third]
    assert database.stored == [first, second, third]

    assert crystallizer.flush_checkpoint(first) == [first]
    assert database.stored == [first, second, third, first]


def test_an_upload_that_failed_is_sent_by_the_next_flush(tmp_path: Path) -> None:
    """The file is there already, and isn't written again."""
    database = Database()
    _start(tmp_path, database)
    _build()
    crystallizer = Aether().crystallizer
    database.is_down = True
    saved = _save()
    database.is_down = False
    written = next((tmp_path / "data" / "default").iterdir()).stat().st_mtime_ns

    assert crystallizer.flush_checkpoint() == [saved]

    assert database.stored == [saved]
    assert next((tmp_path / "data" / "default").iterdir()).stat().st_mtime_ns == written


def test_another_database_gets_everything_once(tmp_path: Path) -> None:
    """What the first one has doesn't count for the second one."""
    first, second = Database(), Database()
    _start(tmp_path, first)
    _build()
    crystallizer = Aether().crystallizer
    saved = [_save(), _save()]

    crystallizer.configure_external_persistence_manager(second.connection())

    assert crystallizer.flush_checkpoint() == saved
    assert crystallizer.flush_checkpoint() == []
    assert (first.stored, second.stored) == (saved, saved)
