"""
A program that is one file starts again from what it saved (GitHub #515).

Python calls the file that was started `__main__`, whatever its name is, and can't look it up. So a program with its
classes in its only file was refused by the check before each load: "root module '__main__' is not importable". Now the
check knows such a program by the name of its file.

Every start here is a real program in a process of its own, because a test can't be the started file itself.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

import pytest

import melder


class Sources:
    """The programs that the tests start. Each prints one line of JSON at its end."""

    # What every program does: load the newest checkpoint, or build the world and save it.
    ACTIONS: str = '''

def save() -> dict:
    """Build the world and save it, as a checkpoint and as one piece."""
    aether = md.Aether()
    aether.crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    for spell, options in BOUND:
        book.bind(spell=spell, existence="unique", **options)
    root = book.conjure(name="shop")
    aether.crystallizer.flush_checkpoint(aether.crystallizer.create_checkpoint(description="a test"))
    aether.crystallizer.save_formation("piece", conduit_id=root.id)
    return {"did": "saved", "words": root.meld(Service).words()}


def load() -> dict:
    """Start from the newest checkpoint."""
    report = md.CrystallizerBootstrap().bootstrap()
    if report["restored_checkpoint_id"] is None:
        return {"did": "found nothing"}
    return found(report["restore_report"])


def load_piece() -> dict:
    """Load the saved piece into a frame that is there."""
    crystallizer = md.Aether().crystallizer
    crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    return found(crystallizer.restore_formation("piece"))


def found(report: dict) -> dict:
    """Say what a load brought."""
    gone = [row["reason"] for row in report["shortfalls"] if row["kind"] == "spell_crystal"]
    root = md.Aether().get_conduit_by_name("shop", aetheric_frame_name="ops")
    words = root.meld(Service).words() if "Service" in globals() else None
    return {"did": "loaded", "status": report["status"], "gone": gone, "words": words}


def do(action: str) -> None:
    """Do one thing, and print what came of it, or the error."""
    try:
        answer = {"save": save, "load": load, "piece": load_piece}[action]()
    except RuntimeError as error:
        answer = {"did": "refused", "error": str(error)}
    print(json.dumps(dict(answer, name=__name__)), flush=True)


if __name__ == "__main__":
    if sys.argv[-1] == "worker":
        worker = multiprocessing.get_context("spawn").Process(target=do, args=(sys.argv[-2],))
        worker.start()
        worker.join()
    else:
        do(sys.argv[-1])
'''

    HEAD: str = '''"""A program in one file."""
import json
import multiprocessing
import sys
import typing

import melder as md

if sys.argv[-1] == "early":
    try:
        md.CrystallizerBootstrap().bootstrap()
    except RuntimeError as error:
        print(json.dumps({"did": "refused", "error": str(error)}))
        sys.exit()
'''

    # A Protocol, a class under it, a consumer of one and of a list, a class in a class, and a function.
    SHOP: str = '''

class Store(typing.Protocol):
    """What the shop stores in."""


class Shelf:
    """The storage of the shop."""

    words = "a shelf of the shop"


class Outer:
    """Holds a class."""

    class Inner:
        """A class in a class."""

        words = "from inside"


def seven() -> int:
    """Return a number."""
    return 7


class Service:
    """Asks for everything."""

    def __init__(self, store: Store, stores: list[Store], inner: Outer.Inner) -> None:
        self.parts = [store, *stores, inner]

    def words(self) -> str:
        """Say what it got."""
        return ", ".join(part.words for part in self.parts)


BOUND = [(Shelf, {"spellframe": Store}), (Outer.Inner, {}), (seven, {}), (Service, {})]
'''

    # Classes of the same names, as two small programs often have them.
    BANK: str = SHOP.replace("a shelf of the shop", "a safe of the bank")

    # A program that has none of these classes.
    TOOL: str = "\nBOUND = []\n"

    WORDS: str = "a shelf of the shop, a shelf of the shop, from inside"

    @staticmethod
    def loaded(words: str = WORDS, name: str = "__main__") -> Dict[str, object]:
        """Return what a start prints that has brought the whole world back."""
        return {"did": "loaded", "status": "complete", "gone": [], "words": words, "name": name}

    @staticmethod
    def of(classes: str) -> str:
        """Return the text of a program with these classes."""
        return Sources.HEAD + classes + Sources.ACTIONS


class Computer:
    """A computer with a Melder folder of its own, and the programs on it."""

    def __init__(self, folder: Path) -> None:
        """
        Set up an empty computer.

        Args:
            folder: Holds the programs and Melder's folder.
        """
        self.folder: Path = folder

    def write(self, path: str, source: str) -> None:
        """Write a program, or write it anew."""
        file = self.folder / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source, encoding="utf-8")

    def start(self, *command: str, folder: Optional[str] = None) -> Dict[str, object]:
        """
        Start a program, and wait for its end.

        Args:
            command: What Python is told, such as `shop.py`, `load`.
            folder: The folder that it is started in. Without one, it's the folder of the computer.

        Returns:
            Dict[str, object]: What the program printed.
        """
        surroundings = dict(
            os.environ, MELDER_HOME=str(self.folder / "home"), PYTHONPATH=str(Path(melder.__file__).resolve().parents[1]),
        )
        ended = subprocess.run(
            [sys.executable, "-B", *command], cwd=self.folder / (folder or ""), env=surroundings, timeout=120,
            capture_output=True, text=True, encoding="utf-8",
        )
        assert ended.returncode == 0, ended.stderr
        return json.loads(ended.stdout)


@pytest.fixture()
def computer(tmp_path: Path) -> Computer:
    """Lend a computer that has the shop on it, `shop.py`."""
    computer = Computer(tmp_path)
    computer.write("shop.py", Sources.of(Sources.SHOP))
    return computer


@pytest.mark.parametrize("load", [("shop.py",), ("-m", "shop")], ids=["as a script", "with -m"])
@pytest.mark.parametrize("save", [("shop.py",), ("-m", "shop")], ids=["saved as a script", "saved with -m"])
def test_the_second_start_was_refused(computer: Computer, save: Tuple[str, ...], load: Tuple[str, ...]) -> None:
    """The program is known by the name of its file, whichever of the two ways it's started in."""
    assert computer.start(*save, "save")["did"] == "saved"

    answer = computer.start(*load, "load")

    assert answer == Sources.loaded()


def test_a_program_without_a_file_was_refused(computer: Computer) -> None:
    """A console and a notebook have no file, so the class alone counts there. That goes for either side."""
    text = Sources.of(Sources.SHOP)

    assert computer.start("-c", text, "save")["did"] == "saved"
    assert computer.start("-c", text, "load") == Sources.loaded()
    assert computer.start("shop.py", "load") == Sources.loaded()

    assert computer.start("shop.py", "save")["did"] == "saved"
    assert computer.start("-c", text, "load") == Sources.loaded()


def test_a_saved_piece_of_a_one_file_program_was_refused(computer: Computer) -> None:
    """`restore_formation` goes through the same check."""
    computer.start("shop.py", "save")

    assert computer.start("shop.py", "piece") == Sources.loaded()


@pytest.mark.parametrize(
    ("saver", "loader"), [((), ("worker",)), (("worker",), ("worker",)), (("worker",), ())],
    ids=["the program saves, its worker loads", "a worker saves, another loads", "a worker saves, the program loads"],
)
def test_a_worker_process_was_refused(computer: Computer, saver: Tuple[str, ...], loader: Tuple[str, ...]) -> None:
    """`multiprocessing` runs the started file again in each worker, as `__mp_main__`. It counts as the program."""
    saved = computer.start("shop.py", "save", *saver)
    loaded = computer.start("shop.py", "load", *loader)

    names = {(): "__main__", ("worker",): "__mp_main__"}
    assert (saved["did"], saved["name"]) == ("saved", names[saver])
    assert loaded == Sources.loaded(name=names[loader])


@pytest.mark.parametrize("path", ["shop.py", "elsewhere/shop.py"], ids=["changed", "moved and changed"])
def test_a_changed_file_was_refused(computer: Computer, path: str) -> None:
    """The world comes back with the classes as they are now, as with classes in a module."""
    computer.start("shop.py", "save")
    computer.write(path, Sources.of(Sources.SHOP.replace("a shelf of the shop", "a new shelf")))

    assert computer.start(path, "load") == Sources.loaded(words="a new shelf, a new shelf, from inside")


def test_a_load_before_the_classes_says_so(computer: Computer) -> None:
    """The program loads at its top. Its classes aren't defined yet, so nothing is built, and the error says why."""
    computer.start("shop.py", "save")

    answer = computer.start("shop.py", "early")

    assert answer["did"] == "refused"
    for name in ("Shelf", "Outer.Inner", "seven", "Service"):
        assert "the program 'shop' has no '{0}'".format(name) in answer["error"]
    assert "Load after its classes are defined" in answer["error"]
    assert "nothing was built" in answer["error"]


@pytest.mark.parametrize("command", [("shop.py",), ("-m", "shop")], ids=["as a script", "with -m"])
def test_a_program_that_lost_a_class_got_a_world_without_it(computer: Computer, command: Tuple[str, ...]) -> None:
    """
    The program saves, and then one of its classes is renamed.

    With `-m`, the start said "complete", and only the list of shortfalls named the class that was missing. Now it's
    refused, as everything else that a program of one file no longer has, and the error says what to do.
    """
    computer.start("shop.py", "save")
    computer.write("shop.py", Sources.of(Sources.SHOP.replace("seven", "eight")))

    answer = computer.start(*command, "load")

    assert answer["did"] == "refused"
    assert "the program 'shop' has no 'seven'" in answer["error"]
    assert "start under a new profile" in answer["error"]
    assert "with 1 blocker finding(s)" in answer["error"]


@pytest.mark.parametrize("command", [("bank.py",), ("-m", "bank")], ids=["as a script", "with -m"])
@pytest.mark.parametrize(
    "classes", [Sources.TOOL, Sources.BANK], ids=["without these classes", "with classes of the same names"],
)
def test_another_program_got_the_world_of_the_shop(computer: Computer, command: Tuple[str, ...], classes: str) -> None:
    """
    Two programs share a profile, and the shop has saved last.

    With `-m`, the other one got an empty world, or the shop's world filled with its own classes, and the report said
    "complete".
    """
    computer.write("bank.py", Sources.of(classes))
    computer.start("shop.py", "save")

    answer = computer.start(*command, "load")

    assert answer["did"] == "refused"
    for name in ("Shelf", "Outer.Inner", "seven", "Service"):
        said = "'{0}' was saved by the program 'shop', and the program 'bank' runs now".format(name)
        assert said in answer["error"]
    assert "with_profile" in answer["error"] and "MELDER_HOME" in answer["error"]


def test_a_package_is_known_by_its_folder(computer: Computer) -> None:
    """The file of every package that is started with `-m` is called `__main__.py`. So the folder's name counts."""
    computer.write("crew/__main__.py", Sources.of(Sources.SHOP))
    computer.write("gang/__main__.py", Sources.of(Sources.BANK))
    computer.start("-m", "crew", "save")

    assert computer.start("-m", "crew", "load") == Sources.loaded()
    answer = computer.start("-m", "gang", "load")

    assert answer["did"] == "refused"
    assert "'Shelf' was saved by the program 'crew', and the program 'gang' runs now" in answer["error"]
