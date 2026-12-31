"""
Integration: a module dossier's `export_surface` names what the module exports (#586).

Real modules are written to disk, bound into a dynamic world and recorded by the crystallizer; a room then asks
`research_module`, as an agent would, and the research root's `module_view` answers the same.
"""
import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from tests._codegen_system_support import reset_runtime_singletons
from tests._linked_roots_support import spell_id_of
from tests._rooms_support import Rooms


class ExportModules:
    """The scratch modules, each with a different way of saying what it exports."""

    SOURCES: ClassVar[Dict[str, str]] = {
        "exports_declared": '''__all__ = ["Declared", "helper_name"]

import os

helper_name = "h"


class Declared:
    """The bound class."""


class Unlisted:
    """Public by name, but not in `__all__`."""
''',
        "exports_plain": '''import os

MARKER = "m"
_hidden = 1


class Plain:
    """The bound class."""


def make_plain() -> Plain:
    """A public function."""
    return Plain()
''',
        "exports_computed": '''__all__ = [name for name in ("Computed",)]


class Computed:
    """The bound class."""


class Extra:
    """Public by name."""
''',
        "exports_annotated": '''__all__: list = ["Annotated"]


class Annotated:
    """The bound class."""


class Other:
    """Public by name."""
''',
        "exports_empty": '''__all__: list = []


class Empty:
    """The bound class."""
''',
    }
    BOUND: ClassVar[Dict[str, str]] = {
        "exports_declared": "Declared", "exports_plain": "Plain", "exports_computed": "Computed",
        "exports_annotated": "Annotated", "exports_empty": "Empty",
    }
    EXPECTED: ClassVar[List[Tuple[str, List[str]]]] = [
        ("exports_declared", ["Declared", "helper_name"]),
        ("exports_plain", ["MARKER", "Plain", "make_plain"]),
        ("exports_computed", ["Computed", "Extra"]),
        ("exports_annotated", ["Annotated"]),
        ("exports_empty", ["Empty"]),
    ]


@pytest.fixture(autouse=True)
def fresh_runtime(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Give each test an Aether, a Nexus and a crystallizer cache of its own."""
    monkeypatch.setattr(
        CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: tmp_path / "__crystallizer_cache__"),
    )
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


@pytest.fixture()
def room(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Tuple[Any, Dict[str, str]]]:
    """
    Record the scratch modules and open a capability room on a world that holds one class of each.

    Args:
        tmp_path: The test's own directory.
        monkeypatch: Puts the sources on `sys.path` for the test only.

    Yields:
        Tuple[Any, Dict[str, str]]: The room's command system, and module name to the bound class's spell_id.
    """
    root = tmp_path / "exports_src"
    root.mkdir()
    for name, text in ExportModules.SOURCES.items():
        (root / f"{name}.py").write_text(text, encoding="utf-8")
        sys.modules.pop(name, None)
    monkeypatch.syspath_prepend(str(root))
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.with_user_source_root_paths((root,))
    configuration.activate()
    Crystallizer().activate(configuration)
    research = Aether().mutation_research
    research.configure(research.create_configuration().with_defaults().activate())
    research.activate(hydrate_from_record=False)
    importlib.invalidate_caches()
    rooms = Rooms("exports")
    conduit = rooms.roots["exports"]
    ids: Dict[str, str] = {}
    for name, class_name in ExportModules.BOUND.items():
        conduit.bind(spell=getattr(importlib.import_module(name), class_name), existence="unique")
        ids[name] = spell_id_of(conduit, class_name)
    yield rooms.open("reader", "exports", kind="capability").space.command_system, ids
    for name in ExportModules.SOURCES:
        sys.modules.pop(name, None)


@pytest.mark.parametrize(("module", "names"), ExportModules.EXPECTED)
def test_a_room_is_told_the_exported_names(
        room: Tuple[Any, Dict[str, str]],
        module: str,
        names: List[str],
) -> None:
    """A declared static `__all__`, else the module's own public names: never the stored record's keys."""
    commands, ids = room
    dossier = commands.research_module(ids[module], module)
    assert dossier["export_surface"] == names


def test_a_module_outside_the_version_answers_unknown(room: Tuple[Any, Dict[str, str]]) -> None:
    """An unknown module answers as before, without an export surface."""
    commands, ids = room
    dossier = commands.research_module(ids["exports_plain"], "exports_nowhere")
    assert dossier["unknown_module"] is True
    assert "export_surface" not in dossier


def test_the_research_root_answers_the_same_names(room: Tuple[Any, Dict[str, str]]) -> None:
    """`module_view` itself names the exports, and each call answers a new list."""
    _, ids = room
    research = Aether().mutation_research
    first = research.module_view(ids["exports_declared"], "exports_declared")["export_surface"]
    assert first == ["Declared", "helper_name"]
    first.append("mine")
    assert research.module_view(ids["exports_declared"], "exports_declared")["export_surface"] == first[:-1]
