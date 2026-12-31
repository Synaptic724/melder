from typing import TYPE_CHECKING, Callable, Collection, Dict, List, Mapping, Optional, Set
from melder.aether.spellbook.spell_compiler.phases.shared_compiler_executions import (
    SharedCompilerExecutions,
)
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell_compiler.system.spell_system_adjacency_builder import (
    SpellSystemAdjacencyBuilder,
)
from melder.aether.spellbook.spell_compiler.system.spell_system_adjacency_snapshot import (
    SpellSystemAdjacencySnapshot,
)
from melder.aether.spellbook.spell_compiler.system.spell_system_index import (
    SpellSystemIndex,
)
from melder.aether.spellbook.spell_compiler.system.spell_system_node import (
    SpellSystemNode,
)
from melder.aether.spellbook.spell_compiler.system.spell_system_root_blueprint_builder import (
    SpellSystemRootBlueprintBuilder,
)

if TYPE_CHECKING:
    from melder.aether.spellbook.spell_compiler.blueprints.root_resolution_blueprint import (
        RootResolutionBlueprint,
    )
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import (
        SpellSystemState,
    )
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import (
        SpellSystemStates,
    )
    from melder.aether.spellbook.spell_compiler.spell_compiler_artifact import (
        SpellCompilerArtifact,
    )
    from melder.aether.spellbook.spell_compiler.system.resolution_run_artifacts import (
        ResolutionRunArtifacts,
    )
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import (
        SpellLocalTopology,
    )
    from melder.utilities.synchronization.cancellation_event_signal import (
        CancellationEvent,
    )






class CompilerPhase5:
    """
    Compiler phase 5 surface.

    Purpose:
        Expose the current rooted-blueprint build behaviour through a compiler-
        owned phase class.

    Contract:
        - Slot-only phase surface with no explicit `__init__`.
        - Directly ports the canonical `SpellCrafter` phase-5 behaviour.
        - Does not own spell, artifact, spellbook, or runtime collaborator
          lifecycle.
        - Dependency visibility does not grant artifact publication authority:
          publish only for spells included in the pass's own compilation scope.
        - A spell gets its own blueprint and nothing that serves the whole Book:
          a whole-Book pass stores its root map and system index in the run's
          `ResolutionRunArtifacts`, which ends them with the run (0.2.8346). A
          target-local pass leaves its map and index, which cover its target
          alone, on that target's artifact.
        - Executable snapshots exclude non-resolvable definitions; their registration
          and local topology remain available through their original owners.
        - Each pass reads one copy of the Spellbook's spell pool and admits only
          ids with a registered SpellSystemState; it never takes the Spellbook
          lock, and a concurrent bind cannot change the pool under it.
    """

    __slots__ = ()

    def _get_required_spellbook_frame_name(self, spellbook: Spellbook) -> str:
        """
            Return the non-empty owning frame name for one spellbook or raise.
            
            Args:
                spellbook:
                    Owning a spellbook whose frame name is required.
            
            Returns:
                str: Concrete-owning frame name.
            
            Raises:
                RuntimeError:
                    If the spellbook does not currently expose a concrete frame
                    name.
        """
        frame_name = spellbook._aetheric_frame_name
        if frame_name is None:
            raise RuntimeError("SpellCrafter requires a concrete owning frame name.")
        return frame_name

    def _get_required_current_spell_id(self, spell: Spell) -> str:
        """
        Resolve the current spell_id for the bound spell.

        Args:
            spell:
                Spell expected to have a current spell_id.

        Returns:
            str: Current spell id.

        Raises:
            RuntimeError:
                If the spell has no current spell_id.
        """
        current_spell_id = spell.spell_index.selected_spell_id
        if current_spell_id is None:
            raise RuntimeError("SpellCrafter requires a bound spell current id.")
        return current_spell_id

    def _get_required_spell_system_states(
            self,
            spell_system_states: SpellSystemStates,
    ) -> SpellSystemStates:
        """
        Require a live SpellSystemStates collaborator.

        Args:
            spell_system_states:
                Candidate collaborator.

        Returns:
            SpellSystemStates: Validated SpellSystemStates.

        Raises:
            RuntimeError:
                If the state registry is missing.
        """
        if spell_system_states is None:
            raise RuntimeError(
                "SpellCrafter requires a live SpellSystemStates surface."
            )
        return spell_system_states

    def _get_required_spell_state_by_spell_id(
            self,
            spell_system_states: SpellSystemStates,
            spell_id: str,
    ) -> SpellSystemState:
        """
        Resolve the spell-system state for a given spell id.

        Args:
            spell_system_states:
                Validated SpellSystemStates view.
            spell_id:
                Spell id to resolve.

        Returns:
            SpellSystemState: Resolved state for the requested spell id.

        Raises:
            RuntimeError:
                If no spell state exists for `spell_id`.
        """
        state = self._get_required_spell_system_states(
            spell_system_states
        ).get_by_spell_id(spell_id)
        if state is None:
            raise RuntimeError(
                "SpellCrafter requires a live SpellSystemState for spell id "
                f"'{spell_id}'."
            )
        return state

    def _set_root_blueprint_phase5(
            self,
            spell: Spell,
            artifact: SpellCompilerArtifact,
            blueprint: RootResolutionBlueprint,
    ) -> None:
        """
        Give a spell its Phase 5 blueprint.

        Contract:
            - Stores the blueprint the spell's validation and plan phases
              consume. The spell owns it from here on and cleans it
              (`SpellCompilerArtifact.cleanup`); a blueprint it replaces is
              dropped uncleaned, because another thread may still read it.
            - Records on the artifact and the spell whether the blueprint
              needs a spellspace request.
            - Invalidates what Phases 8-11 built over the earlier blueprint.

        Args:
            spell:
                Spell the blueprint is rooted at.
            artifact:
                The spell's compiler artifact.
            blueprint:
                Blueprint handed over to the spell.

        Returns:
            None.

        Raises:
            ValueError:
                If `blueprint` is None.
            RuntimeError:
                If the artifact has been cleaned.
        """
        artifact.check_cleaned()
        if blueprint is None:
            raise ValueError("blueprint must not be None.")
        artifact._root_blueprint_phase5 = blueprint
        artifact._requires_spellspace_request_phase5 = blueprint.requires_spellspace_request
        spell.requires_spellspace_request = blueprint.requires_spellspace_request
        self._invalidate_later_phases(spell, artifact)

    def _invalidate_later_phases(
            self,
            spell: Spell,
            artifact: SpellCompilerArtifact,
    ) -> None:
        """
        Drop what Phases 8-11 built for a spell before this pass.

        Contract:
            - Cleans the spell's occurrence analyses, codegen outputs and
              CreationContext, so its next compile or meld builds them again.
            - A no-op for the parts the spell does not have: an existing object
              never plans, but it can hold a CreationContext.

        Args:
            spell:
                Spell whose later phases are out of date.
            artifact:
                The spell's compiler artifact.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the artifact has been cleaned.
        """
        artifact.check_cleaned()
        # Eager phase2_5 IR capture removed (write-only; see compiler_phase_2).
        # The downstream invalidations below are real state transitions and
        # must stay.
        artifact._cleanup_occurrence_analysis_artifacts()
        artifact._cleanup_codegen_outputs()
        spell._cleanup_creation_context()

    def _collect_local_scope_spell_ids(
            self,
            *,
            root_spell_id: str,
            snapshot: SpellSystemAdjacencySnapshot,
    ) -> Set[str]:
        """
        Collect dependency-closure spell ids for local Phase 5-7 execution.

        Purpose:
            Limit local Phase 5-7 execution to the target spell and all spells
            it depends on directly or transitively.
        Contract:
            - Traverses dependency edges from root to leaves.
            - Returns only ids present in the provided snapshot.
            - Never mutates the snapshot.
        Args:
            root_spell_id:
                Target spell id whose dependency closure should be resolved.
            snapshot:
                Visibility-filtered adjacency snapshot.
        Returns:
            Set[str]:
                Target spell id plus dependency closure.
        """
        if root_spell_id not in snapshot.all_spell_ids:
            return set()

        scoped_spell_ids: Set[str] = set()
        pending: List[str] = [root_spell_id]

        while pending:
            spell_id = pending.pop()
            if spell_id in scoped_spell_ids:
                continue
            if spell_id not in snapshot.all_spell_ids:
                continue
            scoped_spell_ids.add(spell_id)
            for dependency_id in snapshot.dependencies.get(spell_id, ()):
                if dependency_id not in scoped_spell_ids:
                    pending.append(dependency_id)

        return scoped_spell_ids

    def _build_system_index_for_snapshot(
            self,
            *,
            snapshot: SpellSystemAdjacencySnapshot,
            spell_lookup: Dict[str, Spell],
            spell_system_states: SpellSystemStates,
    ) -> tuple[SpellSystemIndex, Set[str]]:
        """
        Build a SpellSystemIndex for a pre-filtered adjacency snapshot.

        Purpose:
            Share index construction between frame-wide and local Phase 5 paths.
        Contract:
            - Requires every snapshot spell id to be present in "spell_lookup".
            - Resolves each spell's SpellIndex id from SpellSystemStates.
            - Does not mutate snapshot or spell_lookup.
        Args:
            snapshot:
                Snapshot to materialize into an index.
            spell_lookup:
                Visible spell_id -> spell map.
            spell_system_states:
                Borrowed SpellSystemStates surface.
        Returns:
            SpellSystemIndex:
                Index populated for all snapshot spell ids.
        """
        system_index = SpellSystemIndex()
        spellspace_scoped_spell_ids: Set[str] = set()
        for spell_id, deps in snapshot.dependencies.items():
            lineage_id = self._get_required_spell_state_by_spell_id(
                spell_system_states,
                spell_id,
            ).spell_index_id
            spell_instance = spell_lookup[spell_id]
            if spell_instance.existence is Existence.unique_per_spell_space:
                spellspace_scoped_spell_ids.add(spell_id)

            node = SpellSystemNode(
                spell_id=spell_id,
                lineage_id=lineage_id,
                dependencies=deps,
                existence=spell_instance.existence,
                spell_type=spell_instance.spell_type,
                conduit_id=spell_instance._owner_conduit_id,
                ward_id=None,
                is_root=spell_id in snapshot.root_spell_ids,
            )
            system_index.upsert_node(node)

        return system_index, spellspace_scoped_spell_ids

    def _attach_phase5_artifacts_for_snapshot(
            self,
            *,
            snapshot: SpellSystemAdjacencySnapshot,
            take_root_blueprint: Callable[[str], Optional[RootResolutionBlueprint]],
            spell_lookup: Dict[str, Spell],
            root_builder: SpellSystemRootBlueprintBuilder,
            spellspace_scoped_spell_ids: Set[str],
            publication_spell_ids: Collection[str],
    ) -> None:
        """
        Attach Phase 5 artifacts only to the pass's publication targets.

        Purpose:
            Prepare canonical artifacts for spells this pass will compile,
            preserving other visible providers' executable state and contexts.
        Contract:
            - Updates only snapshot IDs also in publication_spell_ids.
            - Keeps the complete visible snapshot for dependency analysis.
            - Does not invalidate artifacts on excluded dependency spells.
            - Each constructed spell gets its own blueprint, a root's from
              `take_root_blueprint` and any other built for it, and owns it.
              Both kinds know whether the spell needs a spell space (until
              0.2.8362 only a root's did, GitHub #413).
            - Existing-creation spells get no blueprint; their later-phase
              state is invalidated like any other target's.
        Args:
            snapshot:
                Scoped adjacency snapshot.
            take_root_blueprint:
                Hands over the blueprint this pass built for a root, or None
                for an id that is no root of the snapshot.
            spell_lookup:
                Visible spell_id -> spell map.
            root_builder:
                Builder used for per-spell fallback blueprints.
            spellspace_scoped_spell_ids:
                The snapshot's spells that live as long as a spell space.
            publication_spell_ids:
                Canonical publication scope: owned IDs for a conduit-wide pass,
                or the selected target ID for a target-local pass. The caller
                supplies this separately from dependency visibility.
        Returns:
            None.
        """
        for spell_id in snapshot.all_spell_ids:
            if spell_id not in publication_spell_ids:
                continue
            spell_instance = spell_lookup[spell_id]
            target_artifact = spell_instance._compiler_artifact

            if spell_instance.is_existing_creation:
                self._invalidate_later_phases(spell_instance, target_artifact)
                continue

            blueprint = take_root_blueprint(spell_id)
            if blueprint is None:
                blueprint = root_builder.build_blueprint_for_spell_id(
                    root_spell_id=spell_id,
                    snapshot=snapshot,
                    spellspace_scoped_spell_ids=spellspace_scoped_spell_ids,
                )
            self._set_root_blueprint_phase5(
                spell_instance,
                target_artifact,
                blueprint,
            )

    def _filter_snapshot_to_visible_spells(
            self,
            *,
            snapshot: SpellSystemAdjacencySnapshot,
            visible_spell_ids: Collection[str],
    ) -> SpellSystemAdjacencySnapshot:
        """
            Internal
            
            Filter a frame-wide adjacency snapshot to spells visible in this Spellbook.
            
            Purpose:
                Ensure Phase-5/6 validation only considers spells that the current
                Spellbook can resolve (local + contracted).
            Contract:
                - Dependency sets are referenced directly from the adjacency view.
                - Reverse edges and root spell ids are recomputed using visible spell ids.
                - Topologies are retained only for visible spell ids.
            Args:
                snapshot:
                    Frame-wide SpellSystemAdjacencySnapshot to filter.
                visible_spell_ids:
                    The spell_ids visible to this Spellbook. This collection is treated
                    as a live view and is not copied.
            Returns:
                SpellSystemAdjacencySnapshot:
                    A filtered snapshot scoped to the provided spell ids.
        """
        all_spell_ids: Collection[str] = visible_spell_ids
        dependencies: Dict[str, Set[str]] = {}
        reverse_dependencies: Dict[str, Set[str]] = {}
        topologies: Optional[Dict[str, Optional[SpellLocalTopology]]] = None
        snapshot_topologies = snapshot.topologies
        if snapshot_topologies is not None:
            topologies = {}

        for spell_id in all_spell_ids:
            deps = snapshot.dependencies.get(spell_id, set())
            filtered_deps = {dep_id for dep_id in deps if dep_id in all_spell_ids}
            dependencies[spell_id] = filtered_deps
            for dep_id in filtered_deps:
                reverse_dependencies.setdefault(dep_id, set()).add(spell_id)

            if (
                topologies is not None
                and snapshot_topologies is not None
                and spell_id in snapshot_topologies
            ):
                topologies[spell_id] = snapshot_topologies.get(spell_id)

        root_spell_ids = {spell_id for spell_id in all_spell_ids if spell_id not in reverse_dependencies}

        return SpellSystemAdjacencySnapshot(
            dependencies=dependencies,
            reverse_dependencies=reverse_dependencies,
            all_spell_ids=all_spell_ids,
            root_spell_ids=root_spell_ids,
            topologies=topologies,
        )

    def _filter_root_blueprints_to_owned(
            self,
            spellbook: Spellbook,
            root_blueprints: Mapping[str, RootResolutionBlueprint],
    ) -> Dict[str, RootResolutionBlueprint]:
        """
            Internal
            
            Filter root blueprints to owned spell ids only.
            
            Purpose:
                Limit component-of rebuilds to spell ids owned by this Spellbook
                while still allowing contracted spells to appear as dependencies
                under owned roots.
            Contract:
                - Returns a new mapping containing only roots present in
                  `spellbook._spells_by_id`.
                - Does not mutate the provided root_blueprints mapping.
            Args:
                root_blueprints:
                    Mapping of root spell_id to RootResolutionBlueprint.
            Returns:
                Dict[str, RootResolutionBlueprint]:
                    Filtered mapping containing only owned roots.
        """
        owned_spell_ids = spellbook._spells_by_id.keys()
        return {
            root_id: blueprint
            for root_id, blueprint in root_blueprints.items()
            if root_id in owned_spell_ids
        }

    def run_frame_wide(
            self,
            spell: Spell,
            artifact: SpellCompilerArtifact,
            spellbook: Spellbook,
            spell_system_states: SpellSystemStates,
            conduit_id: str,
            cancel_event: Optional[CancellationEvent] = None,
            *,
            run_artifacts: ResolutionRunArtifacts,
    ) -> None:
        """
        Phase 5 entrypoint.

        Builds deep DAG blueprints (RootResolutionBlueprints) and a frame-level
        SpellSystemIndex. This step uses only existing Phase 1-4 artifacts; no
        new discovery occurs. The resulting DAGs and index are scoped to spells
        visible to the current Spellbook (local + contracted).

        Phase 5 produces:
            - For the run: the map of every root's blueprint and the system
              index, stored in `run_artifacts` for Phases 6 and 7. No spell
              holds the map or the index (0.2.8346).
            - For each owned constructed spell: its own blueprint, so its
              Phase 8-11 compilation can proceed. A root's is the one in the
              map, which its spell owns from then on. Contracted dependencies
              stay visible without replacing their provider-owned artifacts.
            - The change-control component of the map is rebuilt from owned roots
              only, so contracted roots are not revalidated by this conduit.

        Args:
            spell:
                Spell the run was started with; its later phases are
                invalidated like a published spell's.
            artifact:
                That spell's compiler artifact, which must be live.
            spellbook:
                Spellbook providing visibility and ownership boundaries.
            spell_system_states:
                Required SpellSystemStates dependency.
            conduit_id:
                Conduit identifier used to scope resolution artifacts.
            cancel_event:
                Optional cancellation handle.
            run_artifacts:
                The run's holder; receives the root map and the index before
                any spell is given its blueprint.

        Returns:
            None.

        Raises:
            RuntimeError:
                If the artifact or the run has been cleaned, a visible spell has
                no registered state, or the Spellbook has no frame name.
        """
        artifact.check_cleaned()

        # --- 1. Build adjacency snapshot from system states ----------------
        adjacency_builder = SpellSystemAdjacencyBuilder()
        required_spell_system_states = self._get_required_spell_system_states(
            spell_system_states
        )
        snapshot = adjacency_builder.build(required_spell_system_states)

        # --- 2. Filter to spellbook-visible spells -------------------------
        # One copy of the pool serves the whole pass: binds, notches, contract grants and
        # transfers change the live dict under the Spellbook lock, which this pass does not
        # hold. Only ids in the adjacency snapshot (registered SpellSystemState) are visible:
        # bind publishes its pool entry before registering the state, and such a spell is
        # left to the revalidation its bind schedules.
        spell_lookup = spellbook._spell_id_pool.copy()
        visible_spell_ids = {
            spell_id
            for spell_id, candidate in spell_lookup.items()
            if candidate.resolvable and spell_id in snapshot.all_spell_ids
        }
        filtered_snapshot = self._filter_snapshot_to_visible_spells(
            snapshot=snapshot,
            visible_spell_ids=visible_spell_ids,
        )

        # --- 3. Build deep DAGs for visible roots --------------------------
        root_builder = SpellSystemRootBlueprintBuilder()
        system_index, spellspace_scoped_spell_ids = self._build_system_index_for_snapshot(
            snapshot=filtered_snapshot,
            spell_lookup=spell_lookup,
            spell_system_states=required_spell_system_states,
        )
        root_blueprints = root_builder.build_root_blueprints(
            filtered_snapshot,
            spellspace_scoped_spell_ids=spellspace_scoped_spell_ids,
        )

        # The run owns both before any spell takes its blueprint, so each blueprint
        # has one owner even when a later step fails.
        run_artifacts.store(
            system_index=system_index,
            root_blueprints=root_blueprints,
        )
        self._attach_phase5_artifacts_for_snapshot(
            snapshot=filtered_snapshot,
            take_root_blueprint=run_artifacts.take_blueprint,
            spell_lookup=spell_lookup,
            root_builder=root_builder,
            spellspace_scoped_spell_ids=spellspace_scoped_spell_ids,
            publication_spell_ids=spellbook._spells_by_id.keys(),
        )
        self._invalidate_later_phases(spell, artifact)

        # Rebuild component-of index and register a revalidation hook for dirty roots.
        frame_name = self._get_required_spellbook_frame_name(spellbook)
        change_control_manager = spellbook._aether._get_change_control_manager(frame_name)
        owned_root_blueprints = self._filter_root_blueprints_to_owned(
            spellbook,
            root_blueprints,
        )
        change_control_manager.rebuild_component_of(
            conduit_id,
            {root_id: blueprint for root_id, blueprint in owned_root_blueprints.items()},
        )

        def _revalidate_dirty_roots(
                dirty_roots: Set[str],
                cancel_event: Optional[CancellationEvent],
        ) -> Set[str]:
            """
            Revalidate the supplied dirty roots for this conduit.

            This closure is the phase-5 bridge back into change control.
            Change-control notifies this hook with root ids that became dirty so
            each root spell can rebuild foundational phases in the same conduit.

            Contract:
                - Resolves each root spell from the live spellbook `_spell_id_pool`.
                - Reuses the compiler-system front façade for each root.
                - Re-runs foundational phases via `run_all_phases(...)` using
                  explicit `spellbook` and `spell` inputs instead of reaching
                  back through the spell-owned `SpellCrafter`.
                - Returns only successfully revalidated root ids.

            Returns:
                Set[str]:
                    Root ids that successfully revalidated for this conduit.
            """
            validated_roots: Set[str] = set()
            for root_id in dirty_roots:
                from melder.aether.spellbook.spell_compiler.spell_compiler_system import SpellCompilerSystem

                spell_instance = spellbook._spell_id_pool[root_id]
                compiler_system = SpellCompilerSystem()
                try:
                    compiler_system.run_all_phases(
                        spellbook,
                        spell_instance,
                        conduit_id=conduit_id,
                        cancel_event=cancel_event,
                    )
                finally:
                    compiler_system.cleanup()

                validated_roots.add(root_id)

            return validated_roots

        if not change_control_manager.has_revalidator_for_conduit(conduit_id):
            change_control_manager.set_revalidator(
                conduit_id,
                _revalidate_dirty_roots,
            )

    def run_local(
            self,
            spell: Spell,
            artifact: SpellCompilerArtifact,
            spellbook: Spellbook,
            spell_system_states: SpellSystemStates,
            conduit_id: str,
            cancel_event: Optional[CancellationEvent] = None,
    ) -> None:
        """
        Phase 5 local entrypoint.

        Build phase-5 artifacts for the target spell and its transitive
        dependency closure only.

        Responsibilities:
            - Build a full snapshot, then narrow to visible and locally-scoped
              ids.
            - Construct local root blueprints and phase-5 index.
            - Attach canonical phase-5 artifacts only to the selected target,
              matching the target-only Phase 8-11 rebuild. Its dependencies
              remain in the index/blueprint without invalidating their plans.
            - Leave the local root map and index, which cover the target
              alone, on the target's artifact, and invalidate its phases 8-11.

        Args:
            spell:
                Target spell whose local scope is rooted from its current id.
            artifact:
                Phase artifact receiving scoped phase-5 caches.
            spellbook:
                Spellbook providing visibility and ownership boundaries.
            spell_system_states:
                Required SpellSystemStates dependency.
            conduit_id:
                Conduit identifier used to scope resolution artifacts.
            cancel_event:
                Optional cancellation handle.

        Returns:
            None.
        """
        artifact.check_cleaned()
        target_spell_id = self._get_required_current_spell_id(spell)

        # --- 1. Build adjacency snapshot and scope to spellbook visibility ---
        adjacency_builder = SpellSystemAdjacencyBuilder()
        required_spell_system_states = self._get_required_spell_system_states(
            spell_system_states
        )
        snapshot = adjacency_builder.build(required_spell_system_states)

        # One copy of the pool serves the whole pass; see run_frame_wide.
        spell_lookup = spellbook._spell_id_pool.copy()
        visible_spell_ids = {
            spell_id
            for spell_id, candidate in spell_lookup.items()
            if candidate.resolvable and spell_id in snapshot.all_spell_ids
        }
        visible_snapshot = self._filter_snapshot_to_visible_spells(
            snapshot=snapshot,
            visible_spell_ids=visible_spell_ids,
        )

        scoped_spell_ids = self._collect_local_scope_spell_ids(
            root_spell_id=target_spell_id,
            snapshot=visible_snapshot,
        )
        scoped_snapshot = self._filter_snapshot_to_visible_spells(
            snapshot=visible_snapshot,
            visible_spell_ids=scoped_spell_ids,
        )

        root_builder = SpellSystemRootBlueprintBuilder()
        system_index, spellspace_scoped_spell_ids = self._build_system_index_for_snapshot(
            snapshot=scoped_snapshot,
            spell_lookup=spell_lookup,
            spell_system_states=required_spell_system_states,
        )
        local_root_blueprints = root_builder.build_root_blueprints(
            scoped_snapshot,
            spellspace_scoped_spell_ids=spellspace_scoped_spell_ids,
        )
        self._attach_phase5_artifacts_for_snapshot(
            snapshot=scoped_snapshot,
            take_root_blueprint=local_root_blueprints.get,
            spell_lookup=spell_lookup,
            root_builder=root_builder,
            spellspace_scoped_spell_ids=spellspace_scoped_spell_ids,
            publication_spell_ids=(target_spell_id,),
        )

        artifact._spell_system_index_phase5 = system_index
        artifact._entire_dag_blueprint_phase5 = {
            root_id: blueprint
            for root_id, blueprint in local_root_blueprints.items()
        }
        self._invalidate_later_phases(spell, artifact)

