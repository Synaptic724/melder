"""
What happens when a checkpoint or a formation can't be written (0.2.8354, GitHub #488).

A read-only install or a full disk refuses the file. Whoever saves on purpose hears of it, with the folder and the way
out. A change that only set off an automatic checkpoint goes through.
"""
import json
import logging
import time
from pathlib import Path
from threading import Barrier, Thread
from typing import Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.utilities.storage.storage_folders import StorageFolders


class Thing:
    """Bound before the root is conjured."""


class Late:
    """Bound afterward. This change sets off the automatic checkpoint."""


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


@pytest.fixture()
def blocked_home(tmp_path: Path) -> Path:
    """Name a home in which no data folder can be made, because a file is in its place. Melder's logging is on."""
    (tmp_path / "data").write_text("a file where the folder would be", encoding="utf-8")
    configuration = AetherConfiguration().with_defaults().with_melder_home(tmp_path)
    configuration.with_channel_logger_activation_enabled(True).with_default_logger(logging.getLogger("melder.test"))
    Aether().activate(configuration.activate())
    return tmp_path


def _recording_crystallizer(automatic: bool = False) -> Crystallizer:
    """Switch on the Crystallizer of the live Aether, with or without automatic files."""
    configuration = CrystallizerConfiguration().with_defaults().with_auto_flush_checkpoints(automatic)
    configuration.activate()
    crystallizer = Aether().crystallizer
    crystallizer.activate(configuration)
    return crystallizer


def _world() -> Conduit:
    """Build one dynamic world."""
    book = Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Thing, existence="unique")
    return book.conjure(name="root")


def test_a_refused_save_names_the_folder_and_the_way_out(blocked_home: Path) -> None:
    """The error says which folder it is, and that `MELDER_HOME` moves it. It's still an `OSError`."""
    crystallizer = _recording_crystallizer()
    _world()
    saved = crystallizer.create_checkpoint()

    for save in (
            lambda: crystallizer.flush_checkpoint(saved),
            lambda: crystallizer.save_formation("mine", frame_name="ops"),
    ):
        with pytest.raises(OSError) as refused:
            save()
        assert str(blocked_home / "data") in str(refused.value)
        assert "MELDER_HOME" in str(refused.value)


def test_a_late_bind_raised_because_its_automatic_checkpoint_could_not_be_written(
        blocked_home: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
) -> None:
    """
    The bind had done its work, and raised the error of a folder that it knows nothing about.

    Now it goes through, and the failure is logged. The clock of the automatic checkpoints runs out at once here,
    instead of after an hour.
    """
    crystallizer = _recording_crystallizer(automatic=True)
    root = _world()
    monkeypatch.setattr(crystallizer, "_checkpoint_interval_seconds", 0.0)

    with caplog.at_level(logging.WARNING):
        root.bind(spell=Late, existence="unique")

    assert isinstance(root.meld(Late), Late)
    assert "MELDER_HOME" in caplog.text


def test_a_save_raised_because_another_program_was_reading_the_oldest_checkpoint(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Above the limit, a save deletes the oldest file. Windows refuses that while another program reads it.

    The new checkpoint is written, so the save has worked. The old one goes with the next save.
    """
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(tmp_path).activate())
    crystallizer = Aether().crystallizer
    crystallizer.activate(CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(1).activate())
    oldest = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(oldest)
    delete = Path.unlink

    def refuse(path: Path, missing_ok: bool = False) -> None:
        """Answer as Windows does for a file that is open elsewhere."""
        if path.name.startswith(oldest):
            raise PermissionError(13, "The file is used by another process", str(path))
        delete(path, missing_ok=missing_ok)

    with monkeypatch.context() as system:
        system.setattr(Path, "unlink", refuse)
        # Names order by their millisecond; two made in the same one have no order.
        time.sleep(0.005)
        second = crystallizer.create_checkpoint()
        crystallizer.flush_checkpoint(second)
    assert crystallizer.list_cached_checkpoint_ids() == sorted([oldest, second])

    time.sleep(0.005)
    third = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(third)
    assert crystallizer.list_cached_checkpoint_ids() == [third]


def test_two_programs_save_one_formation_at_the_same_moment(tmp_path: Path) -> None:
    """Each writes a file of its own and then renames it, so the last one wins, and the file is always whole."""
    together = Barrier(4)
    failures: List[BaseException] = []

    def program(name: int) -> None:
        """Save the same name again and again, beside the others."""
        cache = CrystallizerCache(StorageFolders(tmp_path))
        together.wait()
        try:
            for turn in range(40):
                cache.store_formation("default", "nightly", {"from": name, "turn": turn, "filler": "x" * 20000})
        except BaseException as error:
            failures.append(error)
        cache.cleanup()

    threads = [Thread(target=program, args=(name,)) for name in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    folder = tmp_path / "data" / "default" / "__formations__"
    assert [entry.name for entry in folder.iterdir()] == ["nightly.json"], "no unfinished file is left"
    assert json.loads((folder / "nightly.json").read_text(encoding="utf-8"))["turn"] in range(40)
