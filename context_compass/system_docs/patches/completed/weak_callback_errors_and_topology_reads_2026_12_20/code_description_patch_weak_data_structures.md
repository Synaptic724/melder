# Code description patch: the weak data structures - weak_callback_errors_and_topology_reads_2026_12_20

## WeakRefNode: running the callbacks
1. Take the container's `on_collect` and the added callbacks out (unchanged), so no later firing runs them again.
2. Run `on_collect`, then each added callback in order, each inside `try` / `except Exception as error`, appending the
   error. The broad catch exists to keep running the rest; nothing caught is dropped.
3. If any failed, raise `ExceptionGroup("<n> WeakRefNode callback(s) failed", errors)`. On the GC path Python hands
   it to `sys.unraisablehook`; from `fire_callbacks()` the caller receives it.
- Not changed: `_weakref_callback` still returns at once on a cleaned node and still marks the node dead and fired
  first; `fire_callbacks()` still does not mark the node dead and is a no-op with nothing registered.

## The containers: firing and finishing
- One node fired (`__setitem__` replacing, `__delitem__`, `pop`, `popitem`, `setdefault` over a dead entry,
  `remove`, `discard`, a single-index `__delitem__`): fire inside
  `try` / `except ExceptionGroup`, keep the group; clean the node and complete the method's mutation (store the
  replacement, finish the removal); then raise the kept group.
- Several nodes fired (`clear`, `update`, `batch_update`, a slice `__delitem__`, `cleanup`): for
  each node, fire inside `try` / `except ExceptionGroup`, append the group, clean the node in `finally`; complete the
  rest of the method (the final clear, the teardown's deletes); then, if any group was kept, raise
  `ExceptionGroup("<Container>.<method>(): callbacks of <k> node(s) failed", groups)`.
- Edge: `cleanup()` sets `_cleaned` before its walk and finishes its deletes before it raises, so a failed hook leaves
  a cleaned container, never a half-torn one.

- A method's own error after some callbacks failed (a value that cannot be weakly referenced in a rebuild or an
  update) is raised in one `ExceptionGroup` with the kept groups, as a lesser conduit's pool return does.

## WeakConcurrentList and WeakConcurrentSet: out before firing
- Every removal path takes its node or nodes out of the container first - `del` by index or slice, `remove`,
  `discard`, `clear` (a copy of the nodes, then the container emptied), `batch_update` (the same, before the
  rebuild) - and only then fires and cleans them. The container's collect callback, which also runs on an explicit
  firing, then finds no node to remove or clean.
- The list's `remove` scans a copy, holds the matched element until it returns and removes the matched node by
  identity, so a prune on the same thread - an element freed inside a value's `__eq__`, or the matched element once
  its comparison drops its last reference - can neither skip an element nor shift the removal onto a neighbour
  (found in review of the subagent's pass; the probe case is a test written to fail first).
- `_on_node_collected`: returns when cleaned or not auto-pruning; reads the lock once (AttributeError: a collection
  racing cleanup, return); under it returns if cleaned, else removes and cleans the node if still present;
  releases through the same reference.

## WeakConcurrentDict: the keyed prune
- `_make_node(key, value)` builds `WeakRefNode(value, on_collect=functools.partial(self._on_node_collected, key))`.
- `_on_node_collected(key, node)`: returns when cleaned or not auto-pruning (unchanged); reads the lock once
  (unchanged); under it, returns if cleaned, then pops the entry and cleans the node only when
  `self._dict.get(key) is node`.
- Idempotency: a node already popped finds a different node, or none, under its key and changes nothing.

## Explicit non-goals
- No change to when callbacks run or in what order. What a hook sees of the container changes only for the list's
  and set's removal paths (the node is already out); the dict's is unchanged.
