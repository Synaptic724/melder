from typing import TYPE_CHECKING, Dict, Optional, Set, ClassVar



# Melder imports
from melder.aether.spellbook.spell_compiler.system.spell_system_adjacency_snapshot import SpellSystemAdjacencySnapshot
if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import (
        SpellSystemStates,
    )
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellLocalTopology

class SpellSystemAdjacencyBuilder:
    """
    Builder for: class:`SpellSystemAdjacencySnapshot`.

    This is a thin adapter over: class:`SpellSystemStates` and is
    intentionally dumb:

        * It trusts that SpellSystemStates contain correct per-spell
          direct_dependencies at the **spell_id** level.
        * It does **not** perform validation or cycle detection.
        * It does **not** understand sockets or contracts.

    All higher-level semantics (RootResolutionBlueprints, Phase 6
    validation, etc.) sit on top of this structural view.
    """
    __slots__ = []

    @staticmethod
    def build(spell_system_states: SpellSystemStates,
              ) -> SpellSystemAdjacencySnapshot:
        """
        Build a frame-wide adjacency view from SpellSystemStates.

        Args
        ----
        spell_system_states:
            The SpellSystemStates instance is owned by the Spellbook /
            Aether DevOps layer. This must already have had dependencies
            populated by the Phase 3 local frame builder via
            SpellSystemStates.update_dependencies.

        Returns
        -------
        SpellSystemAdjacencySnapshot
            A structural view over all known spell_ids and their
            direct dependencies. Each dependency set is a copy, so the
            snapshot does not change when a lineage's dependencies are
            replaced or its state is cleaned later.

        Raises
        ------
        RuntimeError
            If `spell_system_states` has been cleaned (raised by
            `SpellSystemStates.adjacency_rows`).

        Threading
        ---------
        Reads the registry once, through `adjacency_rows()`, which takes its
        lock for the read (since 0.2.8345, GitHub #209; until then this
        builder took the registry's private lock and read its private maps
        and each state's private fields). The snapshot is built from the
        rows after that lock is released.
        """
        # Outgoing edges: spell_id -> { dependency_id, ... }
        dependencies: Dict[str, Set[str]] = {}

        # Incoming edges: spell_id -> { parent_spell_id, ... }
        reverse_dependencies: Dict[str, Set[str]] = {}

        # All node ids we have seen as "owners" (sources in the graph).
        all_spell_ids: Set[str] = set()

        # All node ids that are used as dependencies anywhere.
        all_dependency_ids: Set[str] = set()

        # Optional per-spell constructor topologies keyed by spell_id.
        topologies: Dict[str, Optional[SpellLocalTopology]] = {}

        # One row per registered lineage, read under the registry's lock: (spell_id, dependencies, topology).
        for spell_id, direct_dep_set, topology in spell_system_states.adjacency_rows():
            all_spell_ids.add(spell_id)
            dependencies[spell_id] = direct_dep_set

            for dep_id in direct_dep_set:
                all_dependency_ids.add(dep_id)
                reverse_dependencies.setdefault(dep_id, set()).add(spell_id)

            topologies[spell_id] = topology

        # Structural roots are spells that **never appear as a dependency**
        # of any other spell in the frame.
        root_spell_ids: Set[str] = all_spell_ids.difference(all_dependency_ids)

        return SpellSystemAdjacencySnapshot(
            dependencies=dependencies,
            reverse_dependencies=reverse_dependencies,
            all_spell_ids=all_spell_ids,
            root_spell_ids=root_spell_ids,
            topologies=topologies,
        )
