"""
Purpose:
    Provide component-test helpers for running spell compiler phases after the
    hard `Spell` seam removal.

Contract:
    - Uses `SpellCompilerSystem` as the only phase-execution surface.
    - Creates a short-lived compiler-system instance per helper call.
    - Phases 6 and 7 of a whole-Book run read what phase 5 of the same run built
      (0.2.8346), so they run inside `whole_book_run`, never on their own.
    - Never restores removed `Spell` methods or `_crafter`.
"""

from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional

from melder.aether.spellbook.spell_compiler.blueprints.root_resolution_blueprint import (
    RootResolutionBlueprint,
)
from melder.aether.spellbook.spell_compiler.spell_compiler_system import (
    SpellCompilerSystem,
)
from melder.aether.spellbook.spell_compiler.system.spell_system_index import (
    SpellSystemIndex,
)


class WholeBookRun:
    """
    Purpose:
        One open whole-Book run of compiler phases 5 to 7: phase 5 has run, and the test decides which phase follows.

    Contract:
        - Made by `whole_book_run`, which ends it with its block.
        - `system_index` and `root_blueprints` are the run's own results, readable while the run is open.
    """

    def __init__(self, compiler_system: SpellCompilerSystem, spell: Any, conduit_id: str) -> None:
        """
        Keep the run's compiler system and the inputs its phases share.

        Args:
            compiler_system: The system phase 5 ran on; `whole_book_run` cleans it.
            spell: The spell the run was started with.
            conduit_id: The conduit the run is scoped to.
        """
        self._compiler_system = compiler_system
        self._spell = spell
        self._conduit_id = conduit_id

    @property
    def system_index(self) -> SpellSystemIndex:
        """Return the index phase 5 built for the Book."""
        return self._compiler_system._run_artifacts.system_index

    @property
    def root_blueprints(self) -> Dict[str, RootResolutionBlueprint]:
        """Return every root's blueprint, by spell id."""
        return self._compiler_system._run_artifacts.root_blueprints

    def system_validation(self, cancel_event: Optional[Any] = None) -> None:
        """
        Run phase 6 over the run's results.

        Args:
            cancel_event: Optional cancellation event passed to the phase.
        """
        self._compiler_system.run_phase_system_validation(
            self._spell._spellbook, self._spell, self._conduit_id, cancel_event=cancel_event,
        )

    def change_control(self) -> None:
        """Run phase 7 over the run's results."""
        self._compiler_system.run_phase_change_control(self._spell._spellbook, self._spell, self._conduit_id)


@contextmanager
def whole_book_run(spell: Any, conduit_id: str, cancel_event: Optional[Any] = None) -> Iterator[WholeBookRun]:
    """
    Run phase 5 for the spell's whole Book and keep the run open for the block.

    Contract:
        - Leaving the block cleans the run's compiler system, as `run_resolution_phases_for_conduit` does: the index and
          the blueprints no spell took end with it, and each spell keeps its own blueprint.

    Args:
        spell: The spell the run is started with.
        conduit_id: The conduit the run is scoped to.
        cancel_event: Optional cancellation event passed to phase 5.

    Yields:
        WholeBookRun: The open run.
    """
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_root_blueprints(spell._spellbook, spell, conduit_id, cancel_event=cancel_event)
        yield WholeBookRun(compiler_system, spell, conduit_id)
    finally:
        compiler_system.cleanup()


def run_phase_requirements(spell: Any, cancel_event: Optional[Any] = None) -> None:
    """Run compiler phase 1 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_requirements(spell, cancel_event=cancel_event)
    finally:
        compiler_system.cleanup()


def run_phase_symbolic_graph(spell: Any, cancel_event: Optional[Any] = None) -> None:
    """Run compiler phase 2 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_symbolic_graph(spell, cancel_event=cancel_event)
    finally:
        compiler_system.cleanup()


def run_phase_local_frame(spell: Any, cancel_event: Optional[Any] = None) -> None:
    """Run compiler phase 3 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_local_frame(
            spell._spellbook,
            spell,
            cancel_event=cancel_event,
        )
    finally:
        compiler_system.cleanup()


def run_phase_validation(
        spell: Any,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 4 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_validation(
            spell._spellbook,
            spell,
            cancel_event=cancel_event,
        )
    finally:
        compiler_system.cleanup()


def run_phase_root_blueprints(
        spell: Any,
        conduit_id: str,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 5 frame-wide for one spell; only the spells' own blueprints outlive the call."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_root_blueprints(
            spell._spellbook,
            spell,
            conduit_id,
            cancel_event=cancel_event,
        )
    finally:
        compiler_system.cleanup()


def run_phase_root_blueprints_local(
        spell: Any,
        conduit_id: str,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 5 local for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_root_blueprints_local(
            spell._spellbook,
            spell,
            conduit_id,
            cancel_event=cancel_event,
        )
    finally:
        compiler_system.cleanup()


def run_phase_system_validation_local(
        spell: Any,
        conduit_id: str,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 6 local for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_system_validation_local(
            spell._spellbook,
            spell,
            conduit_id,
            cancel_event=cancel_event,
        )
    finally:
        compiler_system.cleanup()


def run_phase_change_control_local(
        spell: Any,
        conduit_id: str,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 7 local for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_change_control_local(
            spell._spellbook,
            spell,
            conduit_id,
        )
    finally:
        compiler_system.cleanup()


def run_phase_occurrence_plan(
        spell: Any,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 8 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_occurrence_plan(spell._spellbook, spell)
    finally:
        compiler_system.cleanup()


def run_phase_injection_plan(
        spell: Any,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 9 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_injection_plan(spell)
    finally:
        compiler_system.cleanup()


def run_phase_patch_maps(
        spell: Any,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phase 10 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_patch_maps(spell)
    finally:
        compiler_system.cleanup()


def run_phase_execution_plan(
        spell: Any,
        cancel_event: Optional[Any] = None,
) -> None:
    """Run compiler phases 11-12 for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.run_phase_execution_plan(spell._spellbook, spell)
    finally:
        compiler_system.cleanup()


def cleanup_phase_artifacts(spell: Any) -> None:
    """Cleanup structural phase artifacts for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.cleanup_phase_artifacts(spell)
    finally:
        compiler_system.cleanup()


def clear_phase5_artifacts(spell: Any) -> None:
    """Cleanup phase 5+ artifacts for one spell."""
    compiler_system = SpellCompilerSystem()
    try:
        compiler_system.clear_phase5_artifacts(spell)
    finally:
        compiler_system.cleanup()
