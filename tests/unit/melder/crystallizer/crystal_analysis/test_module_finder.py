"""
Unit: finding a module without loading it (GitHub #537).

`importlib.util.find_spec("shop.heavy.draw")` loads `shop.heavy`, to learn where its modules lie. `ModuleFinder` gives
the same answer, and runs nothing.
"""
import sys
import types
import zipfile
from importlib.machinery import ModuleSpec
from pathlib import Path
from typing import Iterator, List, Optional, Sequence

import pytest

from melder.crystallizer.crystal_analysis.module_finder import ModuleFinder
from tests._made_up_programs_support import MadeUpProgram
from tests._threads_beside_changes_support import Threads


@pytest.fixture
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpProgram]:
    """A few modules that leave a mark when they run. None of them is loaded yet."""
    made_up = MadeUpProgram(tmp_path, monkeypatch)
    made_up.write({
        "alone.py": "", "shop/__init__.py": "", "shop/heavy/__init__.py": "", "shop/heavy/draw.py": "",
        "plain/a/b/c.py": "",
    })
    yield made_up
    made_up.forget()


class OtherFinder:
    """An import hook of somebody else, such as the one of an editable install."""

    def __init__(self, known: Optional[ModuleSpec] = None, error: Optional[Exception] = None) -> None:
        """
        Set what it knows.

        Args:
            known: The one module that it finds.
            error: What it raises for every module below a package, or None.
        """
        self._known = known
        self._error = error
        self.asked: List[str] = []

    def find_spec(
            self, name: str, path: Optional[Sequence[str]] = None, target: Optional[types.ModuleType] = None,
    ) -> Optional[ModuleSpec]:
        """
        Answer as Python's import asks.

        Args:
            name: The module's name.
            path: Where the modules of its package lie.
            target: Not used.

        Returns:
            Optional[ModuleSpec]: The module that it knows, or None.
        """
        self.asked.append(name)
        if self._error is not None and path is not None:
            raise self._error
        return self._known if self._known is not None and self._known.name == name else None


def _found(name: str) -> ModuleSpec:
    """Find a module that is there."""
    spec = ModuleFinder.find(name)
    assert spec is not None
    return spec


@pytest.mark.parametrize("name, file", [
    ("alone", "alone.py"), ("shop", "shop/__init__.py"), ("shop.heavy", "shop/heavy/__init__.py"),
    ("shop.heavy.draw", "shop/heavy/draw.py"), ("plain.a.b.c", "plain/a/b/c.py"),
])
def test_a_module_is_found_and_nothing_runs(program: MadeUpProgram, name: str, file: str) -> None:
    """However deep it lies, and also below folders without `__init__.py`."""
    before = set(sys.modules)

    spec = _found(name)

    assert (spec.name, spec.origin) == (name, str(program.folder / file))
    assert program.ran() == []
    assert set(sys.modules) == before


@pytest.mark.parametrize("name", [
    "nothing_here", "nothing_here.at.all", "shop.nothing", "shop.nothing.at_all", "alone.thing", "shop.heavy.draw.line",
])
def test_what_is_not_there_is_none_and_nothing_runs(program: MadeUpProgram, name: str) -> None:
    """A name inside a module, such as a function, isn't a module either."""
    assert ModuleFinder.find(name) is None
    assert program.ran() == []


def test_a_folder_without_init_is_a_package_that_can_lie_in_several_places(
        program: MadeUpProgram, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Python puts the folders of one name together, and the modules of each are found.

    It names a folder twice when the search path leads there twice, such as by the working directory. So does this.
    """
    more = tmp_path / "more"
    (more / "plain" / "a").mkdir(parents=True)
    (more / "plain" / "a" / "other.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(more))

    package = _found("plain.a")

    assert package.loader is None and package.origin is None
    folders = list(dict.fromkeys(package.submodule_search_locations or ()))
    assert folders == [str(more / "plain" / "a"), str(program.folder / "plain" / "a")]
    assert _found("plain.a.other").origin == str(more / "plain" / "a" / "other.py")
    assert _found("plain.a.b.c").origin == str(program.folder / "plain" / "a" / "b" / "c.py")


def test_a_loaded_package_says_itself_where_its_modules_lie(program: MadeUpProgram) -> None:
    """A package can change its `__path__` when it's loaded. Then the folder that it was found in doesn't count."""
    program.write({
        "moved/__init__.py": "import pathlib\n__path__ = [str(pathlib.Path(__file__).parent.parent / 'elsewhere')]\n",
        "elsewhere/part.py": "",
    })
    assert ModuleFinder.find("moved.part") is None

    program.load("moved")

    assert _found("moved.part").origin == str(program.folder / "elsewhere" / "part.py")


def test_a_loaded_module_that_answers_to_every_name_is_not_asked(program: MadeUpProgram) -> None:
    """A module can have a `__getattr__` that loads what somebody asks for. Asking for its `__path__` would run that."""
    program.write({
        "eager.py": "asked = []\ndef __getattr__(name):\n    asked.append(name)\n    raise AttributeError(name)\n",
    })
    eager = program.load("eager")

    assert ModuleFinder.find("eager.anything") is None
    assert eager.asked == []


def test_a_module_in_a_zip_file_is_found(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Python imports from zip files, too."""
    archive = tmp_path / "packed.zip"
    with zipfile.ZipFile(archive, "w") as packed:
        for name in ("packed/__init__.py", "packed/deep/__init__.py", "packed/deep/end.py"):
            packed.writestr(name, "raise AssertionError('it ran')\n")
    monkeypatch.syspath_prepend(str(archive))

    assert _found("packed.deep.end").origin == str(archive / "packed" / "deep" / "end.py")
    assert ModuleFinder.find("packed.deep.nothing") is None


def test_a_module_that_only_another_import_hook_knows_is_found(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hooks are asked in their order, as Python does it."""
    known = ModuleSpec("shop.generated", None, origin="made by a hook")
    hook = OtherFinder(known)
    monkeypatch.setattr(sys, "meta_path", [hook, *sys.meta_path])

    assert ModuleFinder.find("shop.generated") is known
    assert _found("shop.heavy.draw").origin == str(program.folder / "shop" / "heavy" / "draw.py")
    assert "shop.heavy.draw" in hook.asked


def test_a_hook_that_misses_the_loaded_parent_does_not_end_the_search(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Some hooks ask Python's own finder, and that one looks for the parent of a folder in `sys.modules`."""
    monkeypatch.setattr(sys, "meta_path", [OtherFinder(error=KeyError("plain.a")), *sys.meta_path])

    assert _found("plain.a.b.c").origin == str(program.folder / "plain" / "a" / "b" / "c.py")


def test_a_hook_for_old_versions_of_python_is_passed_over(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It has no `find_spec`, and Python's import passes over it, too."""
    monkeypatch.setattr(sys, "meta_path", [types.SimpleNamespace(find_module=None), *sys.meta_path])

    assert _found("shop.heavy.draw").origin == str(program.folder / "shop" / "heavy" / "draw.py")


@pytest.mark.parametrize("error", [
    ImportError("this module isn't allowed here"), OSError("the network folder is gone"), ValueError("a broken name"),
])
def test_what_cannot_be_looked_up_is_none(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch, error: Exception,
) -> None:
    """An import of it would fail, too. The class that needs it can still be saved."""
    monkeypatch.setattr(sys, "meta_path", [OtherFinder(error=error), *sys.meta_path])

    assert ModuleFinder.find("shop.heavy.draw") is None


def test_a_loaded_module_answers_with_what_it_was_loaded_from(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without that, such as for the file that was started, there is no answer."""
    loaded = program.load("shop.heavy.draw")
    monkeypatch.setitem(sys.modules, "shop.by_hand", types.ModuleType("shop.by_hand"))

    assert ModuleFinder.find("shop.heavy.draw") is loaded.__spec__
    assert ModuleFinder.find("shop.by_hand") is None


def test_a_module_that_another_thread_is_loading_is_not_waited_for(program: MadeUpProgram) -> None:
    """Python's `find_spec` waits until that thread has finished, and it may wait for us."""
    program.write({
        "slow/__init__.py": "import slow_events\nslow_events.started.set()\nassert slow_events.go_on.wait(20)\n",
        "slow/part.py": "",
        "slow_events.py": "import threading\nstarted, go_on = threading.Event(), threading.Event()\n",
    })
    events, found = program.load("slow_events"), []
    with Threads() as threads:
        threads.start(lambda: program.load("slow"), "the import")
        assert events.started.wait(20)
        asking = threads.start(lambda: found.append(ModuleFinder.find("slow.part")), "the search")
        asking.join(10)
        waited = asking.is_alive()
        events.go_on.set()

    assert not waited
    assert [spec.origin for spec in found] == [str(program.folder / "slow" / "part.py")]
