from typing import TYPE_CHECKING, Dict, Optional

# Melder imports
from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.aether.spellbook.spell_compiler.blueprints.root_resolution_blueprint import (
        RootResolutionBlueprint,
    )
    from melder.aether.spellbook.spell_compiler.system.spell_system_index import (
        SpellSystemIndex,
    )


class ResolutionRunArtifacts(Cleanable):
    """
    What Phase 5 of one whole-Book resolution run builds for the Book, owned by that run.

    Purpose:
        Carry the blueprint of every root and the SpellSystemIndex from Phase 5 to Phases 6 and 7 of the same run, and
        end them with it (0.2.8346, patch resolution_run_owns_its_results_2026_12_22; GitHub #384). Until then both
        were left on spells, and a spell's cleanup cleaned them as its own, so cleaning up one spell destroyed
        blueprints other spells still used. A spell owns its own parts only; what serves the whole Book belongs to
        the run that built it.

    Contract:
        - `store` takes both from Phase 5. Reading either one before that raises RuntimeError.
        - `take_blueprint` hands a root's blueprint to its spell, which owns it from then on. The map still lists it,
          for Phases 6 and 7 to read.
        - The run owns the rest: the index, and the blueprint of each root no spell keeps one for (an existing
          object, a borrowed spell).
        - Every method but `cleanup` raises RuntimeError once the run has ended.

    Owned State:
        - `_system_index`: the index of the spells the run covers, or None before `store`.
        - `_root_blueprints`: every root's blueprint by spell id, the ones spells took included (borrowed then).
        - `_untaken_blueprints`: the blueprints no spell has taken, by spell id.

    Threading:
        Holds no lock. Each run has its own instance, and the phase scheduler runs Phases 5, 6 and 7 one after
        another. A phase that timed out can still be running when its run is cleaned, so `take_blueprint` and
        `cleanup` each remove a blueprint with one `dict.pop`: exactly one of them gets it, and a spell is never
        given a blueprint the run cleans.

    Lifecycle / Cleanup:
        Created and cleaned by the run's `SpellCompilerSystem`. `cleanup()` is idempotent: it cleans the index and
        every blueprint no spell took, and deletes the three fields. On a system that runs Phase 5 again, `store`
        ends the earlier results first.

    Registration:
        MELDER KERNEL - guarded. Compiler-internal bookkeeping; never constructed by users.

    Subsystem Context:
        The hand-over between the whole-Book entries of `CompilerPhase5`, `CompilerPhase6` and `CompilerPhase7`. A
        target-local run needs none: its index and map cover its target alone and stay on that spell's
        `SpellCompilerArtifact`.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The root blueprints and system index one whole-Book resolution run builds and owns. Melder
        kernel machinery: read it to understand the runtime, do not drive it directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_system_index",
        "_root_blueprints",
        "_untaken_blueprints",
    ]

    def __init__(self) -> None:
        """
        Start empty, for a run whose Phase 5 has not finished building.

        Contract:
            - `_system_index` is None and the root map is empty until `store`.
        """
        super().__init__()
        self._system_index: Optional[SpellSystemIndex] = None
        self._root_blueprints: Dict[str, RootResolutionBlueprint] = {}
        self._untaken_blueprints: Dict[str, RootResolutionBlueprint] = {}

    def cleanup(self) -> None:
        """
        End the run's results.

        Contract:
            - Idempotent.
            - Cleans the index and every blueprint no spell took, then drops the references. A blueprint a spell took is
              left to that spell.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self._end_results()
        del self._system_index
        del self._root_blueprints
        del self._untaken_blueprints

    @property
    def system_index(self) -> SpellSystemIndex:
        """
        Return the index of the spells this run covers.

        Returns:
            SpellSystemIndex: The index Phase 5 stored.

        Raises:
            RuntimeError: If Phase 5 has stored no results on this run yet, or the run has ended.
        """
        self.check_cleaned()
        if self._system_index is None:
            raise RuntimeError(
                "This resolution run has no system index: run Phase 5 (root blueprints) on the same "
                "SpellCompilerSystem before Phases 6 and 7."
            )
        return self._system_index

    @property
    def root_blueprints(self) -> Dict[str, RootResolutionBlueprint]:
        """
        Return the blueprint of every root, the ones spells took included.

        Contract:
            - The run's own map, not a copy: callers read it and never change it.

        Returns:
            Dict[str, RootResolutionBlueprint]: The map Phase 5 stored, by the root's spell id.

        Raises:
            RuntimeError: If Phase 5 has stored no results on this run yet, or the run has ended.
        """
        self.check_cleaned()
        if self._system_index is None:
            raise RuntimeError(
                "This resolution run has no root blueprints: run Phase 5 (root blueprints) on the same "
                "SpellCompilerSystem before Phases 6 and 7."
            )
        return self._root_blueprints

    def store(
            self,
            *,
            system_index: SpellSystemIndex,
            root_blueprints: Dict[str, RootResolutionBlueprint],
    ) -> None:
        """
        Take ownership of what Phase 5 built for the Book.

        Contract:
            - Ends the results of an earlier Phase 5 on the same system first.
            - From here on the run owns the index and every blueprint in the map, until a spell takes one.

        Args:
            system_index: The index of the spells the run covers.
            root_blueprints: Every root's blueprint, keyed by its spell id. Kept, not copied: the caller hands it over.

        Returns:
            None.

        Raises:
            RuntimeError: If the run has ended.
        """
        self.check_cleaned()
        self._end_results()
        self._system_index = system_index
        self._root_blueprints = root_blueprints
        self._untaken_blueprints = dict(root_blueprints)

    def take_blueprint(self, root_id: str) -> Optional[RootResolutionBlueprint]:
        """
        Hand a root's blueprint over to its spell.

        Contract:
            - The run stops owning the blueprint: the spell it is given to cleans it. The root map still lists it.
            - A blueprint is handed over once; a second call for the same id returns None.

        Args:
            root_id: The spell id the blueprint is for.

        Returns:
            Optional[RootResolutionBlueprint]: The blueprint, or None when the id is no root of this run, so the run
                built none for it.

        Raises:
            RuntimeError: If the run has ended.
        """
        self.check_cleaned()
        return self._untaken_blueprints.pop(root_id, None)

    def _end_results(self) -> None:
        """
        Clean the index and every blueprint no spell took; a no-op while the run is empty.

        Returns:
            None.
        """
        if self._system_index is not None:
            self._system_index.cleanup()
        # One pop per blueprint: a Phase 5 that outlived its run's timeout may be taking them at the same time.
        for root_id in list(self._untaken_blueprints):
            blueprint = self._untaken_blueprints.pop(root_id, None)
            if blueprint is not None:
                blueprint.cleanup()
