"""
Real processes, and the folders that they write into (0.2.8354, GitHub #488 and #506).

Each program here is a process of its own, with a `MELDER_HOME` that only it and its siblings use.
"""
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Set

import pytest

import melder

PROGRAM = '''
"""A program that binds, conjures, melds, and saves a checkpoint and a formation."""
from melder import Aether, CrystallizerConfigurationBuilder, Spellbook


class Thing:
    """Something to build."""


crystallizer = Aether().crystallizer
crystallizer.activate(CrystallizerConfigurationBuilder().with_defaults().activate())
book = Spellbook(aetheric_frame="ops")
book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
book.bind(spell=Thing, existence="unique")
assert isinstance(book.conjure(name="root").meld(Thing), Thing)
saved = crystallizer.create_checkpoint()
try:
    crystallizer.flush_checkpoint(saved)
    crystallizer.save_formation("nightly", frame_name="ops")
    print("saved")
except OSError as error:
    print("refused:", error)
'''


def _start(code: str, home: str, folder: Path, *flags: str) -> subprocess.Popen:
    """
    Start one program.

    Args:
        code: What it does.
        home: The `MELDER_HOME` that it gets.
        folder: The folder that it runs in.
        flags: More flags for Python.

    Returns:
        subprocess.Popen: The running program.
    """
    surroundings = dict(os.environ, MELDER_HOME=home, PYTHONPATH=str(Path(melder.__file__).resolve().parents[1]))
    return subprocess.Popen(
        [sys.executable, "-B", *flags, "-c", code], cwd=folder, env=surroundings,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def _finish(program: subprocess.Popen) -> List[str]:
    """Wait for a program that has to succeed, and return what it printed and what it complained about."""
    printed, complained = program.communicate(timeout=120)
    assert program.returncode == 0, complained
    return [printed, complained]


def _package_files() -> Set[Path]:
    """List the files of the installed package, without those that Python itself writes."""
    package = Path(melder.__file__).resolve().parent
    return {path for path in package.rglob("*") if path.is_file() and "__pycache__" not in path.parts}


def test_melder_wrote_into_its_installed_package(tmp_path: Path) -> None:
    """A read-only `site-packages` is enough now. Everything that a program stores lies under its home."""
    before = _package_files()

    printed, _ = _finish(_start(PROGRAM, str(tmp_path / "home"), tmp_path))

    assert printed.strip() == "saved"
    assert _package_files() - before == set()
    files = [path.relative_to(tmp_path / "home") for path in (tmp_path / "home").rglob("*") if path.is_file()]
    assert sorted({path.parts[0] for path in files}) == ["cache", "data"]
    assert {path.name for path in files if path.parts[0] == "cache"} == {
        "bind_guard.meldercache", "agent_documentation.meldercache", "ops__root.meldercache",
    }
    assert Path("data", "default", "__formations__", "nightly.json") in files


def test_an_import_left_its_cache_files_open(tmp_path: Path) -> None:
    """The second import reads the caches that the first one has written, and closes them (GitHub #506)."""
    home = str(tmp_path / "home")
    _finish(_start("import melder", home, tmp_path))

    _, complained = _finish(_start("import melder", home, tmp_path, "-W", "always::ResourceWarning"))

    assert "ResourceWarning" not in complained


def test_a_relative_home_stops_the_first_world_and_not_the_import(tmp_path: Path) -> None:
    """The error names the variable. Nothing is written into the folder that the program happens to run in."""
    code = "import melder\ntry:\n    melder.Spellbook()\nexcept ValueError as error:\n    print(error)\n"

    printed, _ = _finish(_start(code, "relative", tmp_path))

    assert "MELDER_HOME" in printed and "'relative'" in printed
    assert list(tmp_path.iterdir()) == []


def test_a_home_that_cannot_be_written_only_stops_the_saves(tmp_path: Path) -> None:
    """The program runs without its caches. What it saves on purpose is refused, with the folder and the way out."""
    blocked = tmp_path / "blocked"
    blocked.write_text("a file where the home would be", encoding="utf-8")

    printed, _ = _finish(_start(PROGRAM, str(blocked), tmp_path))

    assert printed.startswith("refused:")
    assert str(blocked / "data") in printed and "MELDER_HOME" in printed


def test_a_new_version_starts_in_several_processes_at_once(tmp_path: Path) -> None:
    """All of them delete the caches of the older version. What was saved stays, and none of them fails."""
    older = tmp_path / "home" / "cache" / "melder-0.2.1" / "copy"
    older.mkdir(parents=True)
    for number in range(50):
        (older / "{0}.meldercache".format(number)).write_bytes(b"x")
    kept = tmp_path / "home" / "data" / "default" / "01M59YRC0A0000000000000000.json"
    kept.parent.mkdir(parents=True)
    kept.write_text("{}", encoding="utf-8")

    programs = [_start("import melder", str(tmp_path / "home"), tmp_path) for _ in range(4)]
    for program in programs:
        _finish(program)

    assert not older.parent.exists()
    assert kept.is_file()


@pytest.mark.parametrize("name", ["__melder_cache__"])
def test_the_package_ships_no_folder_for_its_caches(name: str) -> None:
    """The empty module that held the folder is gone. A checkout can still have old files there, and nobody reads them."""
    folder = Path(melder.__file__).resolve().parent / name

    assert not list(folder.glob("*.py"))
