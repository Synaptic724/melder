# Component patch: SpellSystemStates Registry - weak_callback_errors_and_topology_reads_2026_12_20

## Before (0.2.8344)
- The registry exposed one topology per spell id through `get_local_topology` and `get_local_topology_by_id`, and no
  read of every lineage's spell id and dependencies; `SpellSystemAdjacencyBuilder` and
  `SpellOccurrenceGraphAnalyzerStrategy` read its private `_lock`, `_states_by_index_id` and `_local_topologies`.
- `register_local_topology`'s docstring said a replaced topology, and one `unregister_index` pops, is dropped without
  being cleaned, without saying why.

## After (0.2.8345)
- `adjacency_rows() -> List[Tuple[str, Set[str], Optional[SpellLocalTopology]]]`: under the registry lock, one row
  per registered lineage - its current spell id, a copy of its direct dependencies and the topology registered for
  that spell id, or None. Raises RuntimeError after cleanup (`check_cleaned`).
- `local_topologies_by_spell_id() -> Dict[str, SpellLocalTopology]`: a copy of the spell-id -> topology map, under
  the registry lock; RuntimeError after cleanup.
- The docstrings of `register_local_topology`, `unregister_index`, `get_local_topology`, `get_local_topology_by_id`
  and the class state the ownership: the registry owns its map entries; a topology handed out by a lookup is shared
  with its reader, who reads it without the registry lock; one replaced or dropped is not cleaned, so such a reader
  never meets a cleaned object (the notch revert even registers back the one it saved); `cleanup()` cleans every
  topology still in the map, when no reader is left.

## Interface deltas
- Two new public reads. No signature changes.

## State and failure deltas
- None: the reads mutate nothing; the topology behaviour is unchanged.

## Dependency and ordering
- Before the builder and the analyzer move to the reads.

## Validation expectations
- Unit tests: `adjacency_rows()` returns every registered lineage's spell id, dependencies (a copy the caller may
  change without touching the registry) and topology, None where none is registered; `local_topologies_by_spell_id()`
  returns a copy of the map; both raise RuntimeError after cleanup.
