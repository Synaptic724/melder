# Component patch: SpellSystemStates Registry and WeakConcurrentDict - risk_manager_lookup_and_dead_guards_2026_12_20

## Before (0.2.8343)
- `SpellSystemStates.__init__` typed nine dict fields `Optional[...]` - `_states_by_index_id`, `_states_by_spell_id`,
  `_resolution_by_conduit_id`, `_index_owner_spellbook_id`, `_collection_frames_by_index`,
  `_collection_dependents_by_spellbook`, `_contract_keys_by_index`, `_contract_dependents_by_spellbook`,
  `_binding_key_by_index` - while building each as an empty dict; no code ever set one to `None`, and `cleanup`
  deletes them. 42 `is None` / `is not None` tests on them sat in 19 methods (9 in `cleanup`; 2 on local aliases
  in `unregister_index`), beside a dead `_local_topologies` test, a dead store and a dead post-lock check there.
- `WeakConcurrentDict._dict`, typed `Dict` and built in `__init__`, deleted in `cleanup`, carried 23 such tests (8 on
  local aliases). With `auto_prune` on, `clear()` and `batch_update()` raised "dictionary changed size during
  iteration" on live entries, and `_on_node_collected` could leave the lock held when it raced cleanup.

## After (0.2.8344)
- The nine fields are typed as the dicts they are, and the 42 tests are gone: a guarded body runs unconditionally,
  an early return or raise on `None` is removed, a compound condition keeps its other terms; so are the three dead
  lines of `unregister_index`.
- The 23 tests on `_dict` are gone the same way. `clear()` and `batch_update()` walk a copy of their nodes, and
  `_on_node_collected` reads its lock once, releases it through that reference and catches only AttributeError
  (a collection racing cleanup).
- Every touched method has a full docstring.

## Interface deltas
- None public. The fields' annotations narrow from `Optional[...]` to their dict types.

## State and failure deltas
- The guards: none reachable. On a live object the tests were always true or always false; after `cleanup` the
  deleted fields raise AttributeError at their first read, as they did at the guard.
- `clear()` and `batch_update()` on an auto-pruning dict holding live values complete instead of raising.
- A collection that takes the lock after cleanup's locked block releases it; until 0.2.8344 it could not, and a
  thread still holding the lock object waited forever.

## Dependency and ordering
- None.

## Validation expectations
- The guards: no reachable behaviour changes, so no test can fail first; the SpellSystemStates unit and component
  suites, the RiskManager suites, the weak data-structure suites and the full suite pass unchanged.
- Two unit tests in test_weak_concurrent_dict.py, written to fail first with the RuntimeError on 0.2.8343:
  `clear()` and `batch_update()` on an auto-pruning dict holding live values.
- The collect-versus-cleanup race: a forced interleaving run before and after (scratch probe), the lock released
  once after the change and never before it.
