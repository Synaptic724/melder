from typing import Collection, Dict, Optional, Set, TYPE_CHECKING, ClassVar

# Melder imports
from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellLocalTopology


class SpellSystemAdjacencySnapshot(Cleanable):
    """
    Frame-wide structural view of SpellSystemStates.

    This Phase 5 helper exposes the spell_id-level adjacency:

        * dependencies:  spell_id -> {spell_id, ...}
        * reverse_dependencies: spell_id -> {spell_id, ...}
        * all_spell_ids: collection of all spell_ids we know about in this frame
        * root_spell_ids: spells with **no incoming edges**

    Notes
    -----
    * All spell_ids are the selected spell_ids of their indexes (spell.spell_index.selected_spell_id).
    * This view holds the collections its builder made, and does not copy or
      own them. Since 0.2.8345 (GitHub #209) the builder reads the registry
      through `SpellSystemStates.adjacency_rows()`, so each dependency set is
      a copy taken under the registry's lock, not a state's live set (which a
      lineage's cleanup clears). The topologies are shared: the registry owns
      their map entries, readers share the objects, and this view never
      cleans them.
    """
    __slots__ = Cleanable.__slots__ + [
        "_dependencies",
        "_reverse_dependencies",
        "_all_spell_ids",
        "_root_spell_ids",
        "_topologies",
    ]

    def __init__(
            self,
            dependencies: Dict[str, Set[str]],
            reverse_dependencies: Dict[str, Set[str]],
            all_spell_ids: Collection[str],
            root_spell_ids: Set[str],
            topologies: Optional[Dict[str, Optional[SpellLocalTopology]]] = None,
    ) -> None:
        """
        Initialize a frame-wide adjacency snapshot.

        Contract:
            - Stores the supplied adjacency collections by reference.
            - Treats the topologies mapping as optional snapshot context owned
              elsewhere.
            - Does not copy or normalize the supplied graph structures.

        Args:
            dependencies: Spell id -> the spell ids it depends on.
            reverse_dependencies: Spell id -> the spell ids that depend on it.
            all_spell_ids: Every spell id the snapshot covers.
            root_spell_ids: The spell ids nothing depends on.
            topologies: Spell id -> its shared local topology (None where none is registered), or None
                when the builder supplies no topology context.

        Returns:
            None.
        """
        super().__init__()
        self._dependencies: Dict[str, Set[str]] = dependencies
        self._reverse_dependencies: Dict[str, Set[str]] = reverse_dependencies
        self._all_spell_ids: Collection[str] = all_spell_ids
        self._root_spell_ids: Set[str] = root_spell_ids
        # SpellLocalTopology references, shared with SpellSystemStates, which owns their map entries; never
        # cleaned here.
        self._topologies: Optional[Dict[str, Optional[SpellLocalTopology]]] = topologies


    def cleanup(self) -> None:
        """
        Release the snapshot's live references.

        Contract:
            The snapshot does not own the underlying graph/topology collections,
            so cleanup only drops references instead of clearing them.
        """
        if self._cleaned:
            return
        self._cleaned = True

        del self._dependencies
        del self._reverse_dependencies
        del self._all_spell_ids
        del self._root_spell_ids
        del self._topologies

    # ------------------------------------------------------------------
    # Read-only accessors
    # ------------------------------------------------------------------
    @property
    def dependencies(self) -> Dict[str, Set[str]]:
        """
        Outgoing edges for each spell_id:

            spell_id -> { dependency_spell_id, ... }

        The returned dictionary and sets should be treated as read-only
        by callers. Callers may copy if they need to mutate.
        """
        return self._dependencies

    @property
    def reverse_dependencies(self) -> Dict[str, Set[str]]:
        """
        Incoming edges for each spell_id:

            spell_id -> { parent_spell_id, ... }

        A spell_id that does not appear as a key in this mapping has
        no known incoming edges.
        """
        return self._reverse_dependencies

    @property
    def all_spell_ids(self) -> Collection[str]:
        """
        All known spell_ids participating in this frame.

        This may be a live view (e.g., a dict_keys view), so callers should
        treat it as read-only and avoid assuming set mutability.
        """
        return self._all_spell_ids

    @property
    def root_spell_ids(self) -> Set[str]:
        """
        Structural roots for this frame.

        By definition:

            root_spell_ids = all_spell_ids - { any spell_id that appears
                                               as a dependency somewhere }

        These are spells that **nothing else depends on**. They are the
        natural root candidates for RootResolutionBlueprints in Phase 5.
        """
        return self._root_spell_ids

    @property
    def topologies(self) -> Optional[dict[str, Optional[SpellLocalTopology]]]:
        """
        Snapshot of local constructor topologies keyed by spell_id.

        The contained topologies are shared with SpellSystemStates, which
        owns their map entries; callers must not mutate or cleanup them from
        this snapshot.
        """
        return self._topologies

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------
    def get_dependencies_for(self, spell_id: str) -> Set[str]:
        """
        Returns the outgoing dependencies for the given spell_id.

        Args:
            spell_id: Spell id whose forward dependencies are requested.

        Returns:
            Set[str]: The spell ids this spell depends on.
        """
        return self._dependencies[spell_id]

    def get_reverse_dependencies_for(self, spell_id: str) -> Set[str]:
        """
        Returns the incoming dependencies (parents) for the given spell_id.

        Args:
            spell_id: Spell id whose reverse dependencies (dependents) are
                requested.

        Returns:
            Set[str]: The spell ids that depend on this spell.
        """
        return self._reverse_dependencies[spell_id]
