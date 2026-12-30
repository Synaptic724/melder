"""
Component: a whole-Book resolution run ends what it built for the Book (GitHub #384; 0.2.8346).

Phase 5 of such a run - conjure's, or `validate_resolution()`'s - builds the blueprint of every root and one
SpellSystemIndex. A spell takes its own blueprint and keeps it; the index and the blueprints no spell keeps one for (an
existing object's) belong to the run, which cleans them when it ends, whether it passed or failed. Until 0.2.8346 both
stayed on spells, and nothing cleaned them until one of those spells was cleaned up.

The world: one dynamic frame with caching off, holding Report, which needs Printer, and Settings, an existing object.
"""
from typing import Any, Dict, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell_compiler.blueprints.root_resolution_blueprint import RootResolutionBlueprint
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_6 import CompilerPhase6
from melder.aether.spellbook.spell_compiler.system.spell_system_index import SpellSystemIndex
from melder.aether.spellbook.spell_compiler.system.spell_system_root_blueprint_builder import (
    SpellSystemRootBlueprintBuilder,
)
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError


class Printer:
    """What Report needs."""


class Report:
    """Needs a Printer."""

    def __init__(self, printer: Printer) -> None:
        """
        Keep the printer it is built with.

        Args:
            printer: The Printer the Book resolves.
        """
        self.printer = printer


class Settings:
    """Bound as an existing object, so no spell keeps a blueprint for it."""


class BuiltByPhaseFive:
    """Records every index and every root map Phase 5 builds, in the order it builds them."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Start recording.

        Args:
            monkeypatch: The test's patcher; recording ends with the test.
        """
        self.indexes: List[SpellSystemIndex] = []
        self.root_maps: List[Dict[str, RootResolutionBlueprint]] = []
        make_index = SpellSystemIndex.__init__
        build_roots = SpellSystemRootBlueprintBuilder.build_root_blueprints

        def _record_index(index: SpellSystemIndex) -> None:
            make_index(index)
            self.indexes.append(index)

        def _record_roots(builder: SpellSystemRootBlueprintBuilder, *args: Any, **kwargs: Any) -> Dict[str, Any]:
            built = build_roots(builder, *args, **kwargs)
            self.root_maps.append(dict(built))
            return built

        monkeypatch.setattr(SpellSystemIndex, "__init__", _record_index)
        monkeypatch.setattr(SpellSystemRootBlueprintBuilder, "build_root_blueprints", _record_roots)


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


def _bound_report_book(frame: str) -> Tuple[Spellbook, str, str]:
    """
    Bind Report, Printer and a Settings object in a dynamic Book, not conjured.

    Args:
        frame: The frame's name; the Book sets it dynamic with caching off.

    Returns:
        Tuple[Spellbook, str, str]: The Book, and the spell ids of Report and of the object.
    """
    book = Spellbook(aetheric_frame=frame)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    report_id = book.bind(spell=Report, existence=Existence.many)
    book.bind(spell=Printer, existence=Existence.many)
    settings_id = book.bind(spell=Settings(), existence=Existence.unique)
    return book, report_id, settings_id


def _conjure_report_world(frame: str) -> Tuple[Spellbook, Conduit, str, str]:
    """
    Bind Report, Printer and a Settings object in a dynamic Book, and conjure it.

    Args:
        frame: The frame's name; the Book sets it dynamic with caching off.

    Returns:
        Tuple[Spellbook, Conduit, str, str]: The Book, its root, and the spell ids of Report and of the object.
    """
    book, report_id, settings_id = _bound_report_book(frame)
    return book, book.conjure(dynamic=True, name=f"{frame}-root"), report_id, settings_id


def test_a_finished_run_cleans_its_index_and_the_blueprints_no_spell_keeps(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Regression (#384): the index and an existing object's blueprint outlived the run that built them.

    Contract:
        - After conjure, the run's index is cleaned, and so is the blueprint of the existing object, a root no spell
          keeps a blueprint for.
        - Report's blueprint, which its spell took, is live and is the one its spell holds.
        - Conjure is the whole-Book run: since GitHub #531 `validate_resolution()` checks class by class,
          as a meld does.
    """
    built = BuiltByPhaseFive(monkeypatch)
    book, root, report_id, settings_id = _conjure_report_world("a_finished_run")

    assert len(built.indexes) == 1
    assert [index.cleaned for index in built.indexes] == [True]
    assert [roots[settings_id].cleaned for roots in built.root_maps] == [True]
    kept = book._spells_by_id[report_id]._compiler_artifact._root_blueprint_phase5
    assert kept is built.root_maps[-1][report_id]
    assert not kept.cleaned
    root.cleanup()
    assert kept.cleaned


def test_a_failed_run_cleans_what_it_built_and_leaves_the_spells_working(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Contract:
        - When Phase 6 raises in conjure's run, its index and the blueprint no spell keeps are cleaned all the same.
        - A spell keeps the blueprint the failed run gave it, live.
    """
    book, report_id, settings_id = _bound_report_book("a_failed_run")
    built = BuiltByPhaseFive(monkeypatch)

    def _fail(phase: CompilerPhase6, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("phase 6 failed")

    monkeypatch.setattr(CompilerPhase6, "run_frame_wide", _fail)
    with pytest.raises(PhaseExecutionError, match="phase 6 failed"):
        book.conjure(dynamic=True, name="a_failed_run-root")

    assert [index.cleaned for index in built.indexes] == [True]
    assert built.root_maps[0][settings_id].cleaned
    assert not book._spells_by_id[report_id]._compiler_artifact._root_blueprint_phase5.cleaned
    book.cleanup()
