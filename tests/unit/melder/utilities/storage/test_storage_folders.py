"""
Where Melder stores things on the disk (0.2.8354, GitHub #488).

Every test names the folders itself, so none of them looks into the user's own ones.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from threading import Barrier, Thread
from typing import Dict, List

import pytest

from melder.__version__ import __version__
from melder.utilities.storage import storage_folders
from melder.utilities.storage.storage_folders import StorageFolders


def test_melder_home_moves_both_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The variable holds one path. The cache and what people saved lie beside each other under it."""
    monkeypatch.setenv("MELDER_HOME", str(tmp_path))

    folders = StorageFolders()

    assert folders.data_folder == tmp_path / "data"
    assert folders.cache_folder.parent == tmp_path / "cache" / "melder-{0}".format(__version__)


def test_a_home_given_in_code_comes_before_the_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A program that names a home means it, also when the variable is wrong. A text and a path both do."""
    monkeypatch.setenv("MELDER_HOME", "somewhere/relative")

    assert StorageFolders(tmp_path / "mine").data_folder == tmp_path / "mine" / "data"
    assert StorageFolders(str(tmp_path / "mine")).data_folder == tmp_path / "mine" / "data"


@pytest.mark.parametrize(("system", "variables", "cache", "data"), [
    ("linux", {}, ".cache/melder", ".local/share/melder"),
    ("linux", {"XDG_CACHE_HOME": "my_cache", "XDG_DATA_HOME": "my_data"}, "my_cache/melder", "my_data/melder"),
    ("darwin", {}, "Library/Caches/melder", "Library/Application Support/melder"),
    ("win32", {"LOCALAPPDATA": "local"}, "local/melder/Cache", "local/melder/Data"),
    ("win32", {}, "AppData/Local/melder/Cache", "AppData/Local/melder/Data"),
])
def test_the_usual_folders_of_each_system(
        system: str,
        variables: Dict[str, str],
        cache: str,
        data: str,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a home of its own, Melder uses the folders that programs use on that system."""
    for name in ("MELDER_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    for name, folder in variables.items():
        monkeypatch.setenv(name, str(tmp_path / folder))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(storage_folders.sys, "platform", system)

    folders = StorageFolders()

    assert folders.cache_folder.parent.parent == tmp_path / cache
    assert folders.data_folder == tmp_path / data


def test_an_empty_melder_home_counts_as_not_set(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Some systems can't unset a variable. An empty one means the same."""
    monkeypatch.setenv("MELDER_HOME", "")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(storage_folders.sys, "platform", "win32")

    assert StorageFolders().data_folder == tmp_path / "melder" / "Data"


def test_a_relative_melder_home_raises_when_somebody_asks_for_a_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    """The object itself can be made, so an import goes on. Whoever needs a folder hears what is wrong, and where."""
    monkeypatch.setenv("MELDER_HOME", "somewhere/relative")
    folders = StorageFolders()

    for ask in (folders.check, folders.open_cache_folder, lambda: folders.data_folder, lambda: folders.cache_folder):
        with pytest.raises(ValueError, match="MELDER_HOME.*somewhere/relative"):
            ask()


def test_two_environments_share_what_was_saved_and_not_their_caches(tmp_path: Path) -> None:
    """
    Two copies of Melder are installed on one computer.

    What people saved is found from both, so a new environment or a moved project loses nothing. Their caches lie apart.
    Each copy here holds only the version and this one class: it needs nothing else of Melder, so the loader that runs
    at import can use it.
    """
    source = Path(storage_folders.__file__).resolve()
    answers: List[List[str]] = []
    for environment in ("one", "two"):
        package = tmp_path / environment / "melder"
        (package / "utilities" / "storage").mkdir(parents=True)
        shutil.copy(source, package / "utilities" / "storage" / source.name)
        shutil.copy(source.parents[2] / "__version__.py", package / "__version__.py")
        (package / "__init__.py").write_text("", encoding="utf-8")
        script = ("from melder.utilities.storage.storage_folders import StorageFolders\n"
                  "folders = StorageFolders()\nprint(folders.cache_folder)\nprint(folders.data_folder)\n")
        surroundings = dict(os.environ, PYTHONPATH=str(package.parent), MELDER_HOME=str(tmp_path / "home"))
        done = subprocess.run(
            [sys.executable, "-B", "-c", script], env=surroundings, capture_output=True, text=True, timeout=60, check=True,
        )
        answers.append(done.stdout.split("\n")[:2])

    assert answers[0][0] != answers[1][0]
    assert Path(answers[0][0]).parent == Path(answers[1][0]).parent, "both are of one version"
    assert answers[0][1] == answers[1][1]


def test_a_new_version_deletes_the_caches_of_older_ones_and_nothing_else(tmp_path: Path) -> None:
    """Only a folder that has the name of a version of Melder goes, and only when that version is older."""
    cache = tmp_path / "cache"
    for name in ("melder-0.0.1", "melder-0.2.8000", "melder-99.0.0", "melder-notes", "0.0.1", "somebody_else"):
        (cache / name / "inside").mkdir(parents=True)
        (cache / name / "inside" / "file.txt").write_text("x", encoding="utf-8")
    (cache / "melder-0.0.2").write_text("a file and no folder", encoding="utf-8")
    (tmp_path / "data" / "default").mkdir(parents=True)

    own = StorageFolders(tmp_path).open_cache_folder()

    assert own.is_dir()
    assert sorted(entry.name for entry in cache.iterdir()) == sorted([
        "melder-{0}".format(__version__), "melder-99.0.0", "melder-notes", "0.0.1", "somebody_else", "melder-0.0.2",
    ])
    assert (tmp_path / "data" / "default").is_dir()


def test_a_version_that_has_its_folder_already_deletes_nothing(tmp_path: Path) -> None:
    """An older program still runs, and has made its cache again. The newer one leaves it alone from then on."""
    folders = StorageFolders(tmp_path)
    folders.open_cache_folder()
    older = tmp_path / "cache" / "melder-0.0.1"
    older.mkdir()

    folders.open_cache_folder()

    assert older.is_dir()


def test_a_deleted_cache_folder_is_made_again(tmp_path: Path) -> None:
    """Whoever wants the space back may delete the cache at any time."""
    folders = StorageFolders(tmp_path)
    shutil.rmtree(folders.open_cache_folder().parents[1])

    assert folders.open_cache_folder().is_dir()


def test_many_first_starts_at_once(tmp_path: Path) -> None:
    """Several processes of a new version start together, and all of them delete the same old folders."""
    for number in range(20):
        old = tmp_path / "cache" / "melder-0.0.{0}".format(number)
        old.mkdir(parents=True)
        (old / "plan.meldercache").write_bytes(b"x")
    together = Barrier(8)
    failures: List[BaseException] = []

    def start() -> None:
        """Open the folder at the same moment as the others."""
        together.wait()
        try:
            StorageFolders(tmp_path).open_cache_folder()
        except BaseException as error:
            failures.append(error)

    threads = [Thread(target=start) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert failures == []
    assert [entry.name for entry in (tmp_path / "cache").iterdir()] == ["melder-{0}".format(__version__)]


def test_a_cache_folder_that_cannot_be_made_is_no_error(tmp_path: Path) -> None:
    """It's only a cache. Whoever writes into the folder meets the error there, and goes on without it."""
    (tmp_path / "cache").write_text("a file where the folder would be", encoding="utf-8")
    folders = StorageFolders(tmp_path)

    assert folders.open_cache_folder() == folders.cache_folder
    assert not folders.cache_folder.exists()
