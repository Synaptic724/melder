"""
Unit tests for ResolutionRunArtifacts: what one whole-Book resolution run builds for the Book, owned by that run
(GitHub #384; 0.2.8346).
"""
from typing import Tuple

import pytest

from melder.aether.spellbook.spell_compiler.blueprints.root_resolution_blueprint import RootResolutionBlueprint
from melder.aether.spellbook.spell_compiler.dag.directed_acyclic_work_graph import DirectedAcyclicWorkGraph
from melder.aether.spellbook.spell_compiler.system.resolution_run_artifacts import ResolutionRunArtifacts
from melder.aether.spellbook.spell_compiler.system.spell_system_index import SpellSystemIndex


def _blueprint(root_id: str) -> RootResolutionBlueprint:
    """Build a live blueprint rooted at `root_id` over an empty DAG."""
    return RootResolutionBlueprint(root_spell_id=root_id, root_lineage_id=None, dag=DirectedAcyclicWorkGraph())


def _filled_run() -> Tuple[ResolutionRunArtifacts, SpellSystemIndex, RootResolutionBlueprint, RootResolutionBlueprint]:
    """Return a run holding an index and the blueprints of roots "taken" and "kept", with each of the three."""
    run, index = ResolutionRunArtifacts(), SpellSystemIndex()
    taken, kept = _blueprint("taken"), _blueprint("kept")
    run.store(system_index=index, root_blueprints={"taken": taken, "kept": kept})
    return run, index, taken, kept


def test_reading_before_phase5_names_the_missing_phase() -> None:
    """An empty run has nothing to read, and says which phase fills it."""
    run = ResolutionRunArtifacts()

    with pytest.raises(RuntimeError, match="no system index: run Phase 5"):
        run.system_index
    with pytest.raises(RuntimeError, match="no root blueprints: run Phase 5"):
        run.root_blueprints
    assert run.take_blueprint("root") is None


def test_a_book_with_no_root_is_readable() -> None:
    """A Phase 5 that found no root stored its results all the same: the map is empty, not missing."""
    run, index = ResolutionRunArtifacts(), SpellSystemIndex()
    run.store(system_index=index, root_blueprints={})

    assert run.system_index is index
    assert run.root_blueprints == {}


def test_a_taken_blueprint_belongs_to_its_spell() -> None:
    """
    Contract:
        - `take_blueprint` hands a root's blueprint over once; an id that is no root gets None.
        - The map still lists the taken blueprint, for Phases 6 and 7.
        - The run's cleanup ends its index and the blueprint nobody took, and leaves the taken one live.
    """
    run, index, taken, kept = _filled_run()

    assert run.take_blueprint("taken") is taken
    assert run.take_blueprint("taken") is None
    assert run.take_blueprint("no-root") is None
    assert run.root_blueprints == {"taken": taken, "kept": kept}

    run.cleanup()
    assert index.cleaned
    assert kept.cleaned
    assert taken.root_spell_id == "taken"


def test_storing_again_ends_the_earlier_results_first() -> None:
    """A second Phase 5 on one compiler system replaces the first one's results and leaves none of them behind."""
    run, first_index, taken, kept = _filled_run()
    run.take_blueprint("taken")
    second_index, second = SpellSystemIndex(), _blueprint("kept")

    run.store(system_index=second_index, root_blueprints={"kept": second})

    assert first_index.cleaned
    assert kept.cleaned
    assert not taken.cleaned
    assert run.system_index is second_index
    assert run.take_blueprint("kept") is second


def test_an_ended_run_refuses_every_use_and_ends_once() -> None:
    """After `cleanup` every method raises, and a second cleanup does nothing."""
    run, _, _, _ = _filled_run()
    run.cleanup()
    run.cleanup()

    with pytest.raises(RuntimeError, match="already been cleaned"):
        run.system_index
    with pytest.raises(RuntimeError, match="already been cleaned"):
        run.root_blueprints
    with pytest.raises(RuntimeError, match="already been cleaned"):
        run.take_blueprint("kept")
    with pytest.raises(RuntimeError, match="already been cleaned"):
        run.store(system_index=SpellSystemIndex(), root_blueprints={})
