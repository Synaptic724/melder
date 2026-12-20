# Architecture patch: weak_callback_errors_and_topology_reads_2026_12_20

Ticket: https://github.com/Synaptic724/melder/issues/209 (correctness_defects), side findings (a)-(d) of note
7893824563. The owner's decisions of 2026-12-20 (note 7894593898) on the options of note 7894560973: one landing at
0.2.8345.

## Objective
1. `WeakRefNode` swallows no callback error. `_weakref_callback` (the GC path) and `fire_callbacks()` run every
   callback - the container's `on_collect`, then each added callback, as today - and then raise the failures as one
   `ExceptionGroup`. On the GC path no caller exists, so Python reports the group through `sys.unraisablehook`; from
   `fire_callbacks()` it reaches the weak container that fired it.
2. The weak containers - `WeakConcurrentDict`, `WeakConcurrentList`, `WeakConcurrentSet` - finish their own work
   before a callback failure leaves them. Every method that fires node callbacks completes its mutation (the
   removals, a replacement value stored, its own teardown) and cleans every node it took out, then raises: a method
   that fires one node raises that node's group, and one that fires several raises one `ExceptionGroup` holding each
   failing node's group.
3. A replaced or dropped `SpellLocalTopology` stays uncleaned, by design: side finding (c) is withdrawn as a defect.
   Readers take topologies from `SpellSystemStates` by reference and read them without the registry lock - the
   meld's planned-dependency walk, the site-graph build, Phase 5-6 strategies, Nexus publication, error rendering -
   and the notch revert registers back the object it saved, so cleaning on replace could hand a reader a cleaned
   object. The docstrings of `register_local_topology`, `unregister_index`, both lookups, `SpellLocalTopology` and
   `SpellSystemAdjacencySnapshot` state the ownership: the registry owns its map entries, readers share the objects,
   and `SpellSystemStates.cleanup()` cleans every topology still in the map.
4. `SpellSystemStates` gets two public reads, each taken under its lock: `adjacency_rows()` - for every registered
   lineage, its current spell id, a copy of its direct dependencies and its topology - and
   `local_topologies_by_spell_id()` - a copy of the spell-id -> topology map. `SpellSystemAdjacencyBuilder.build` uses
   the first and loses its reads of `SpellSystemStates`' and `SpellSystemState`'s private fields and locks and its
   dead `None` guard; `SpellOccurrenceGraphAnalyzerStrategy`'s four reads of `_local_topologies` use the second and
   `get_local_topology_by_id`. The adjacency snapshot then holds dependency-set copies, not the states' live sets,
   which a lineage's cleanup clears.
5. A `WeakConcurrentDict` node's collect callback carries its key (`_make_node(key, value)`), so `_on_node_collected`
   finds its entry with one lookup (`self._dict.get(key) is node`) instead of scanning a copy of the map. A prune
   costs O(1), so `clear()`, `update()`, `batch_update()` and the GC path are linear in the nodes they fire, and what
   a callback sees of the dict does not change.
6. `WeakConcurrentList` and `WeakConcurrentSet` take a node out before firing it on every removal path
   (`__delitem__`, `remove`, `discard`, `clear`, `batch_update`; `pop` already did), so their own collect callback,
   which also runs on an explicit firing, finds nothing left to remove. With `auto_prune` on, no element is removed
   twice, no walk runs over a changing set, every node is fired and cleaned once, and a hook meets a live node.
   Their `_on_node_collected` reads the lock once, releases through that reference and catches only
   AttributeError (a collection racing cleanup), and loses its dead `None` guard, as the dict's has since 0.2.8344.
   The set's `pop` cleans the node of a collected member it takes out. Added on the owner's decision of 2026-12-20
   (note 7895159656) after the subagent found the defects (note 7895159406).

## Non-goals
- Cleaning replaced or dropped topologies (objective 3).
- The dict's firing order: its `clear()`, `update()`, `batch_update()` and replacements still fire a node while its
  entry is present (the owner's item-(d) decision), so with `auto_prune` on its collect callback still cleans such a
  node before the node's added hooks run.
- The analyzer's two contracted-map fallbacks in `_build_graph_shape_rows`: kept until a probe of a concurrent
  contract change (the owner's decision of 2026-12-20).
- The cost of a node lookup in `WeakConcurrentList` (a list) or any other container cost.
- The RiftSpace workstation, which swallows its own hook's publisher errors, probes `has_fired` with `getattr` and
  reads `WeakConcurrentDict._dict` to attach that hook: a #209 side finding, outside these methods.
- Other `SpellSystemStates` readers; side finding (6); the plane's thread-local getattr.

## Changed components
- Utilities, the weak data structures: `WeakRefNode`, `WeakConcurrentDict`, `WeakConcurrentList`,
  `WeakConcurrentSet`.
- DevOps Control Plane, Subcomponent SpellSystemStates Registry: two public reads; the topology ownership docs.
- SpellCompiler and Validation Pipeline: `SpellSystemAdjacencyBuilder`, `SpellSystemAdjacencySnapshot` (docs),
  `SpellOccurrenceGraphAnalyzerStrategy`.

## Invariants
- Every callback registered on a node runs at most once per firing, whatever an earlier one raised: both paths still
  take the callbacks out before running them.
- A weak container method that raises a callback failure has done its work first: the container is in the state its
  contract describes for a call that succeeded.
- A `WeakConcurrentDict` node is made for one key and stored under it (every `_make_node` call), and no node moves to
  another key, so the key its callback carries stays right; `self._dict.get(key) is node` leaves a newer node under
  that key alone.
- `adjacency_rows()` reads each lineage's spell id and dependencies under the registry lock, which every writer of
  them holds (`register_index`, `update_dependencies`), so a row is never torn.

## Interface deltas
- `WeakRefNode.fire_callbacks()` raises `ExceptionGroup` after running every callback when one fails; until 0.2.8345
  it returned. The GC path reports the group through `sys.unraisablehook`.
- The weak containers' methods that fire node callbacks raise `ExceptionGroup` after their work when a callback
  fails: `WeakConcurrentDict` `__setitem__`, `__delitem__`, `pop`, `popitem`, `update` and its keyword form, `clear`,
  `batch_update` and `cleanup`; `WeakConcurrentList` `__delitem__`, `remove`, `pop`, `clear` and `cleanup`;
  `WeakConcurrentSet` `remove`, `discard`, `pop`, `clear`, `batch_update` and `cleanup`. `pop` and `popitem` raise
  instead of returning; the entry is gone either way. No callback in src raises today: the containers' own collect
  callbacks raise only on a defect, and the workstation's hook catches its own errors.
- A hook running during a list or set removal no longer sees its element still in the container (objective 6).
- New public reads: `SpellSystemStates.adjacency_rows()` and `SpellSystemStates.local_topologies_by_spell_id()`.
- Internal: `WeakConcurrentDict._make_node(key, value)` and `_on_node_collected(key, node)`.

## Migration order
1. Tests first, with the GIL off: `WeakRefNode` runs every callback and raises the group on both paths; each firing
   method of the three containers finishes its work when a hook fails, then raises; a `WeakConcurrentDict` prune reads
   no copy of the map; the two `SpellSystemStates` reads.
2. The source: `WeakRefNode`, then the containers, then `SpellSystemStates`, the builder and the analyzer; the
   topology docs.
3. The system documents, the source graph, the notch, the release note, the asset and bundle rebuild, the full suite.

## Rollback
Revert the landing's commit: the callbacks swallow again, the scans and the private reads come back.

## Coverage (patch section -> implementation -> validation)
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | weak_ref_node.py: `_weakref_callback`, `fire_callbacks`, docstrings | unit tests written to fail first (both paths) |
| Objective 2 | the three containers' firing methods | a test per firing method kind, written to fail first; the weak-structure suites |
| Objective 3 | docstrings in spell_system_states.py, spell_local_topology.py, spell_system_adjacency_snapshot.py | docs only |
| Objective 4 | spell_system_states.py: two reads; the builder; the analyzer | unit tests for the reads; the compiler suites unchanged |
| Objective 5 | weak_concurrent_dict.py: `_make_node`, `_on_node_collected`, its six callers | a counting test written to fail first; the dict suite |
| Objective 6 | the list's and set's removal paths and `_on_node_collected` | auto-prune tests written to fail first (the probe's cases); a forced collect-versus-cleanup run before and after |
