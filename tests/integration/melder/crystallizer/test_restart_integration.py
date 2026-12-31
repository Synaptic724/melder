"""
A program saves its world, ends, and starts again, several times (0.2.8354, GitHub #510 and #511).

`Aether().cleanup()` ends everything, and the next Aether has an empty record, as a new process has. So each start here
is what a program does with `CrystallizerBootstrap` after a restart.
"""
import gzip
from pathlib import Path
from typing import Dict, Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.bootstrap_loader import CrystallizerBootstrap


class Vault:
    """Bound in the first run."""


class Ledger:
    """Bound in the second run."""


class Second:
    """Bound before the second save."""


class Third:
    """Bound before the third save."""


class Fourth:
    """Bound before the last save."""


@pytest.fixture(autouse=True)
def an_aether_of_its_own(tmp_path: Path) -> Iterator[None]:
    """Each test has a home of its own. Whatever is left ends by the public call alone."""
    _new_process(tmp_path)
    yield
    Aether().cleanup()


def _new_process(home: Path) -> None:
    """End everything, and begin again with the same files."""
    Aether().cleanup()
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(home).activate())


def _configuration(limit: int = 100) -> CrystallizerConfiguration:
    """Keep this many checkpoints, in memory and in the folder."""
    return CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(limit)


def _save() -> str:
    """Seal a checkpoint and write it."""
    crystallizer = Aether().crystallizer
    saved = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(saved)
    return saved


def _build(frame_name: str) -> None:
    """Build one dynamic world with a root and one spell."""
    book = Spellbook(aetheric_frame=frame_name)
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Vault, existence="unique")
    book.conjure(name="root")


def test_the_third_start_was_refused(tmp_path: Path) -> None:
    """
    A program saves in every run. Its own second save made its record count as broken, so the third start raised.

    Every start brings back what the runs before have built, also what the second one added.
    """
    CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).bootstrap()
    _build("ops")
    _save()

    for start in range(2, 6):
        _new_process(tmp_path)
        report = CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).bootstrap()

        assert report["chain_report"]["verdict"] == "intact"
        assert report["restore_report"]["status"] == "complete"
        root = Aether().get_conduit_by_name("root", "ops")
        assert isinstance(root.meld(Vault), Vault)
        if start == 2:
            root.bind(spell=Ledger, existence="unique")
        assert isinstance(root.meld(Ledger), Ledger)
        _save()


def test_a_restart_with_a_database_loaded_an_older_world(tmp_path: Path) -> None:
    """
    The database keeps every checkpoint, and the folder only two. The start took the last one that it had read.

    That was an old one, because those that the folder no longer has are read last. It said "complete" all the same.
    """
    database: Dict[str, Dict[str, object]] = {}

    def manager() -> ExternalPersistenceManagerConfiguration:
        """Connect the database, as every start has to."""
        return (
            ExternalPersistenceManagerConfiguration()
            .with_upload_handler(lambda profile, checkpoint_id, item: database.__setitem__(checkpoint_id, item))
            .with_download_handler(lambda checkpoint_id: database[checkpoint_id])
            .with_list_handler(lambda profile: sorted(database))
        )

    def start() -> Dict[str, object]:
        """Start as a pod does."""
        bootstrap = CrystallizerBootstrap().with_crystallizer_configuration(_configuration(limit=2))
        return bootstrap.with_external_persistence_manager(manager()).bootstrap()

    start()
    _build("ops")
    saved: List[str] = [_save()]
    for addition in (Second, Third, Fourth):
        Aether().get_conduit_by_name("root", "ops").bind(spell=addition, existence="unique")
        saved.append(_save())
    assert sorted(database) == sorted(saved)

    _new_process(tmp_path)
    report = start()

    assert report["restored_checkpoint_id"] == saved[-1]
    assert isinstance(Aether().get_conduit_by_name("root", "ops").meld(Fourth), Fourth)


def test_two_programs_share_a_profile_and_each_loads_its_own_world(tmp_path: Path) -> None:
    """Both save into `default`. A load of one program's checkpoint builds that program's world, and not the other's."""
    saved = {}
    for frame_name in ("shop", "game"):
        _new_process(tmp_path)
        Aether().crystallizer.activate(_configuration().activate())
        _build(frame_name)
        _save()
        saved[frame_name] = _save()

    for frame_name, checkpoint_id in saved.items():
        _new_process(tmp_path)
        crystallizer = Aether().crystallizer
        crystallizer.activate(_configuration().activate())
        crystallizer.reload_profile_from_cache("default")

        assert crystallizer.load_checkpoint(checkpoint_id)["status"] == "complete"
        assert list(Aether().list_frame_names()) == [frame_name]


def test_a_restart_came_up_empty_when_another_program_deleted_an_old_checkpoint_meanwhile(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Two programs share a full profile. One starts and has listed the files, when the other one saves and deletes the
    oldest. The start took that for a profile without any checkpoint, and began an empty world without a word. Now it
    doesn't open that file at all, because the newest checkpoint is enough.
    """
    saved: List[str] = []
    for _ in range(2):
        _new_process(tmp_path)
        CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).bootstrap()
        if not saved:
            _build("ops")
        saved.append(_save())
    _new_process(tmp_path)
    list_the_files = CrystallizerCache.list_cached_item_ids_for_profile

    def and_then_lose_one(cache: CrystallizerCache, profile_name: str) -> List[str]:
        """List the files, and let the other program delete the oldest right afterward."""
        listed = list_the_files(cache, profile_name)
        (tmp_path / "data" / "default" / "{0}.json.gz".format(saved[0])).unlink()
        return listed

    monkeypatch.setattr(CrystallizerCache, "list_cached_item_ids_for_profile", and_then_lose_one)
    report = CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).bootstrap()

    assert report["restored_checkpoint_id"] == saved[1]
    assert report["restore_report"]["status"] == "complete"


def test_a_restart_under_a_named_profile_failed(tmp_path: Path) -> None:
    """
    A program names a profile, because it isn't the only one that saves. Its second start raised a KeyError.

    A new process knew only `default`. Now the start makes the profile its own, so what the program saves goes there.
    """
    for start in range(1, 4):
        _new_process(tmp_path)
        boot = CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).with_profile("shop")

        report = boot.bootstrap()

        assert (report["restored_checkpoint_id"] is None) == (start == 1)
        if start == 1:
            _build("ops")
        assert isinstance(Aether().get_conduit_by_name("root", "ops").meld(Vault), Vault)
        saved = _save()
        assert (tmp_path / "data" / "shop" / "{0}.json.gz".format(saved)).is_file()

    assert not (tmp_path / "data" / "default").exists()


def test_a_start_that_meets_the_world_of_another_program_says_what_to_do(tmp_path: Path) -> None:
    """
    Two programs share `default`, and the other one has saved last. Its classes don't exist here, so the start is
    refused.
    """
    Aether().crystallizer.activate(_configuration().activate())
    _build("ops")
    path = tmp_path / "data" / "default" / "{0}.json.gz".format(_save())
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    path.write_bytes(gzip.compress(text.replace(__name__, "a_module_of_another_program").encode("utf-8")))
    _new_process(tmp_path)

    with pytest.raises(RuntimeError, match="with_profile.*MELDER_HOME"):
        CrystallizerBootstrap().with_crystallizer_configuration(_configuration()).bootstrap()

    assert list(Aether().list_frame_names()) == []
