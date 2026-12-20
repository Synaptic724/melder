# Component patch: the weak data structures - weak_callback_errors_and_topology_reads_2026_12_20

## Before (0.2.8344)
- `WeakRefNode._weakref_callback` and `fire_callbacks()` took the callbacks out, then ran each inside
  `try: ... except Exception: pass`: a failing callback was silent, on the GC path and on a container's removal path.
- So every container method that fires node callbacks always completed, and none could report a callback failure.
- `WeakConcurrentDict._on_node_collected(node)` found its entry by scanning a copy of the map, so each prune cost O(n)
  and a `clear()`, `update()` or `batch_update()` of n auto-pruned nodes cost O(n^2); a GC-path prune cost O(n).
- With `auto_prune` on, the list's and set's collect callback removed and cleaned a node that a removal path fired,
  and the path then removed again: the list lost an extra element on `del`, `remove` and slice `del` and skipped
  half the nodes on `clear()`; the set's `clear()` and `batch_update()` raised "Set changed size during iteration".
  Their collect callbacks re-read the lock to release it, inside `except Exception: pass`.

## After (0.2.8345)
- Both `WeakRefNode` paths run every callback, collect the failures, and raise one `ExceptionGroup` once all ran. The
  GC path's group goes to `sys.unraisablehook`; `fire_callbacks()` raises it to its caller.
- Each container method that fires node callbacks catches each node's `ExceptionGroup`, finishes its work - every
  removal, the replacement stored, every node it took out cleaned, its teardown done - and then raises: the one
  node's group, or one `ExceptionGroup` that holds each failing node's group.
- `WeakConcurrentDict._make_node(key, value)` binds the key into the node's collect callback, and
  `_on_node_collected(key, node)` pops the entry only when `self._dict.get(key) is node`.
- The list's and set's removal paths take nodes out before firing them, so each node is removed, fired and cleaned
  exactly once and its hooks meet it live; their collect callbacks release the lock through the one reference they
  read.

## Interface deltas
- `WeakRefNode.fire_callbacks()` and the containers' firing methods (listed in the architecture patch) can raise
  `ExceptionGroup`; the class and method docstrings say when.
- `_make_node` and `_on_node_collected` take the key (internal).

## State and failure deltas
- A failing callback is reported: raised to the container's caller, or, on the GC path, reported by Python.
- A container never stops part-way through its work because a callback failed.
- A prune is one dict lookup; callbacks see the dict as before.

## Dependency and ordering
- `WeakRefNode` first, since the containers handle the group it raises.

## Validation expectations
- `WeakRefNode`: both paths run every callback after one fails, and raise (or, on the GC path, report) a group
  holding each failure; written to fail first.
- Each container: a failing hook during each firing method kind (one node, several nodes, a replacement, cleanup)
  leaves the container's work done - entries gone, nodes cleaned, the other hooks run - and raises the group;
  written to fail first.
- `WeakConcurrentDict`: a prune reads no copy of the map (a counting map), written to fail first; the existing prune,
  clear and batch-update tests pass unchanged.
