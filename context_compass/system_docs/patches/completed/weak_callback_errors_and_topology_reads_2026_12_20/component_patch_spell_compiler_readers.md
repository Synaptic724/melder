# Component patch: SpellCompiler readers of SpellSystemStates - weak_callback_errors_and_topology_reads_2026_12_20

## Before (0.2.8344)
- `SpellSystemAdjacencyBuilder.build` took `SpellSystemStates._lock`, tested `_states_by_index_id` for None (dead
  since 0.2.8344: the field exists until cleanup deletes it), and read each `SpellSystemState`'s `_lock`,
  `_current_spell_id` and `_direct_dependencies`, storing that live set in the snapshot.
- `SpellOccurrenceGraphAnalyzerStrategy` read `spell_system_states._local_topologies` in `_build_graph_shape_rows`,
  `_append_topology_dependencies`, `_count_topology_dependencies` and `_count_dag_fallback_dependencies`, without the
  registry lock.
- `SpellSystemAdjacencySnapshot` said it holds live references to `SpellSystemStates` data.

## After (0.2.8345)
- `build` reads `spell_system_states.adjacency_rows()` and builds the same snapshot from the rows: dependencies,
  reverse dependencies, all spell ids, roots and topologies, as before; each dependency set is a copy.
- The analyzer reads `local_topologies_by_spell_id()` where it walks every topology and `get_local_topology_by_id`
  where it reads one. Each touched method is held to the synaptic rules in full.
- The snapshot's docstrings say it holds the rows' copies and the shared topologies.

## Interface deltas
- None public.

## State and failure deltas
- The snapshot no longer changes when a lineage's state is later cleaned or its dependencies replaced.
- After the registry's cleanup, `build` raises RuntimeError from `check_cleaned` (the dead guard's message was the
  same in substance, and unreachable).

## Dependency and ordering
- After the registry's two reads.

## Validation expectations
- The existing adjacency, Phase 5-6 and analyzer suites pass unchanged; no private read of `SpellSystemStates` remains
  in either file (checked in review).
