"""
The check before a load, for classes that were saved from the file of a started program (GitHub #515).

Python calls such a file `__main__`, whatever its name is. Here, a module takes that place, as if it were the started
file of the running program.
"""

import sys
from pathlib import Path
from types import ModuleType
from typing import Dict, List, Optional

import pytest

from melder.crystallizer.crystal_analysis.preflight.hydration_strategy import HydrationStrategy


def _run_as(monkeypatch: pytest.MonkeyPatch, path: Optional[str], source: str = "") -> ModuleType:
    """
    Put a module into the place of the started file.

    Args:
        monkeypatch: Takes it back after the test.
        path: Where the file of the running program is, or None for a program without one, such as a notebook.
        source: What the program has defined so far.

    Returns:
        ModuleType: The module.
    """
    module = ModuleType("__main__")
    if path is not None:
        module.__file__ = path
    exec(source, module.__dict__)
    monkeypatch.setitem(sys.modules, "__main__", module)
    return module


def _saved(qualname: str, path: Optional[str], **more: object) -> Dict[str, object]:
    """Return the record of one class that was saved from a started file."""
    record: Dict[str, object] = {
        "id": qualname, "spellbook_id": "book", "rebindability": "hydratable", "root_module_kind": "user_source",
        "root_module_name": "__main__", "root_module_path": path, "root_target_qualname": qualname,
        "root_target_kind": "class",
    }
    record.update(more)
    return record


def _findings(*records: Dict[str, object]) -> List[Dict[str, object]]:
    """Check these records, which lie in one Spellbook."""
    return HydrationStrategy().analyze({
        "spellbook": {"book": {"spellbook_id": "book"}},
        "spell_crystal": {str(record["id"]): record for record in records},
    })


@pytest.mark.parametrize(
    ("saved", "running"),
    [
        ("/apps/shop.py", "/apps/shop.py"),
        ("/apps/shop.py", "/moved/to/shop.py"),
        ("C:\\apps\\shop.py", "/srv/shop.py"),
        ("/srv/shop.py", "C:\\apps\\shop.py"),
        ("/apps/crew/__main__.py", "/moved/crew/__main__.py"),
        ("/apps/shop.py", None),
        (None, "/apps/shop.py"),
        (None, None),
    ],
    ids=["the same file", "moved", "from Windows", "to Windows", "a package", "now without a file",
         "saved without a file", "both without a file"],
)
def test_a_program_was_refused_what_it_had_saved_itself(
        monkeypatch: pytest.MonkeyPatch, saved: Optional[str], running: Optional[str],
) -> None:
    """A class loads when the program has the same name, or when one of the two has no file to take it from."""
    _run_as(monkeypatch, running, "class Shelf: pass")

    assert _findings(_saved("Shelf", saved)) == []


@pytest.mark.parametrize(
    ("saved", "running", "names"),
    [
        ("/apps/shop.py", "/apps/bank.py", ("shop", "bank")),
        ("/apps/crew/__main__.py", "/apps/gang/__main__.py", ("crew", "gang")),
        ("/apps/crew/__main__.py", "/apps/shop.py", ("crew", "shop")),
    ],
    ids=["another file", "another package", "a file instead of a package"],
)
def test_another_program_was_given_a_world_with_its_own_classes_in_it(
        monkeypatch: pytest.MonkeyPatch, saved: str, running: str, names: List[str],
) -> None:
    """It has a class of the same name, and that isn't enough. The refusal names both programs."""
    _run_as(monkeypatch, running, "class Shelf: pass")

    assert _findings(_saved("Shelf", saved)) == [{
        "strategy": "hydration", "severity": "blocker", "kind": "spell_crystal", "key": "Shelf",
        "detail": "'Shelf' was saved by the program {0!r}, and the program {1!r} runs now".format(*names),
    }]


def test_a_program_that_was_started_by_another_spelling_of_its_file_is_the_same(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """
    The record holds the path as the system knows the file, and the running program is looked up in the same way.

    On Windows, `python SHOP.PY` starts `shop.py`. Elsewhere, a link with another name does.
    """
    file = tmp_path / "shop.py"
    file.write_text("", encoding="utf-8")
    started = tmp_path / ("SHOP.PY" if sys.platform == "win32" else "start_here.py")
    if sys.platform != "win32":
        started.symlink_to(file)
    _run_as(monkeypatch, str(started), "class Shelf: pass")

    assert _findings(_saved("Shelf", str(file.resolve()))) == []


def test_each_class_of_another_program_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    """A world of three classes gives three rows, whether the running program has them or not."""
    _run_as(monkeypatch, "/apps/bank.py", "class Shelf: pass")

    rows = _findings(*(_saved(name, "/apps/shop.py") for name in ("Shelf", "Order", "Outer.Inner")))

    assert [row["key"] for row in rows] == ["Shelf", "Order", "Outer.Inner"]
    assert {row["severity"] for row in rows} == {"blocker"}


def test_the_text_that_was_kept_of_another_program_does_not_let_its_world_in(monkeypatch: pytest.MonkeyPatch) -> None:
    """With `with_retain_user_sources(True)`, the text is in the record. It can't be built: `__main__` is taken."""
    _run_as(monkeypatch, "/apps/bank.py")
    kept = {"__main__": {"source_text": "class Shelf: pass", "module_path": "/apps/shop.py"}}

    rows = _findings(_saved("Shelf", "/apps/shop.py", user_module_sources=kept))

    assert [row["severity"] for row in rows] == ["blocker"]


def test_a_class_in_a_class_and_a_function_are_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both are looked up as the load does it, by their qualified names."""
    _run_as(monkeypatch, "/apps/shop.py", "class Outer:\n    class Inner: pass\ndef seven(): return 7")

    assert _findings(_saved("Outer.Inner", "/apps/shop.py"), _saved("seven", "/apps/shop.py")) == []


@pytest.mark.parametrize(
    ("running", "said"), [("/apps/shop.py", "the program 'shop'"), (None, "the running program")],
    ids=["with a file", "without a file"],
)
def test_a_class_that_is_not_there_is_named_with_what_to_do(
        monkeypatch: pytest.MonkeyPatch, running: Optional[str], said: str,
) -> None:
    """The program loads before it defines the class, or no longer has it. The error says what helps in each case."""
    _run_as(monkeypatch, running)

    assert _findings(_saved("Shelf", "/apps/shop.py")) == [{
        "strategy": "hydration", "severity": "blocker", "kind": "spell_crystal", "key": "Shelf",
        "detail": (
            f"{said} has no 'Shelf'. Load after its classes are defined, or start under a new profile when it's gone "
            "for good"
        ),
    }]


def test_the_check_imports_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The file of the program is there, and stays closed. It would run a second time."""
    (tmp_path / "shop.py").write_text("raise AssertionError('the check ran the program')", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    _run_as(monkeypatch, str(tmp_path / "shop.py"), "class Shelf: pass")
    before = set(sys.modules)

    assert _findings(_saved("Shelf", str(tmp_path / "shop.py")), _saved("Gone", str(tmp_path / "shop.py"))) != []

    assert set(sys.modules) == before


def test_a_class_in_a_module_is_checked_as_before(monkeypatch: pytest.MonkeyPatch) -> None:
    """A module that can be found is enough. Whether it still has the class shows when it's loaded."""
    _run_as(monkeypatch, "/apps/shop.py")

    rows = _findings(
        _saved("Path", None, root_module_name="pathlib"), _saved("NoSuchClass", None, root_module_name="pathlib"),
        _saved("Shelf", None, root_module_name="no_such_module_anywhere"),
    )

    assert [(row["key"], row["severity"]) for row in rows] == [("Shelf", "blocker")]
    assert "root module 'no_such_module_anywhere' is not importable" in str(rows[0]["detail"])
