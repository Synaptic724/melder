# Architecture patch: risk_manager_lookup_and_dead_guards_2026_12_20

Ticket: https://github.com/Synaptic724/melder/issues/209 (correctness_defects), side findings (1) and (4) of note
7751959227 and the dead guards of note 7888518626. The owner's go of 2026-12-20 (note 7893190486): one landing.

## Objective
1. The Book reads its frame's RiskManager directly. `Spellbook._get_risk_manager` - typed `Optional[Any]`, returning
   None on any error - is removed. The four helpers (`_register_conduit_with_risk_manager`,
   `_unregister_conduit_from_risk_manager`, `_register_spell_with_risk_manager`,
   `_unregister_spell_with_risk_manager`) read `_get_required_devops_manager().risk_manager`, typed `RiskManager`,
   and lose their `None` branch, their dead argument guards and their `except Exception` catch-and-log.
2. `success` is defined for a bind window in `end_transaction`'s docs, the Book's and the Conduit's: ignored, a
   no-op in an early window, and, in a late window, an abort that leaves the agent to run `validate_resolution()`.
   The Conduit's Args line that says `False` marks the frame abort-only is corrected for bind windows.
3. `scan`'s docs say how to recover from a scan stopped by a failing target: bind what failed rather than scanning the
   module again, and, after conjure, run `validate_resolution()`.
4. The dead `None` guards go. `SpellSystemStates` types its nine dict fields as the dicts `__init__` builds (they were
   `Optional`) and drops its 42 `is None` / `is not None` tests on them (40 on the fields, 2 on local aliases) in 19
   methods, with a dead `_local_topologies` test, a dead store and a dead post-lock check in `unregister_index`;
   `WeakConcurrentDict` drops its 23 tests on `_dict` (15 on the field, 8 on local aliases), typed `Dict` already.
   Every method this touches gets a full docstring (Args, Returns, Raises, Threading).
5. Two `WeakConcurrentDict` defects in methods objective 4 touches, the first of them the crash 0.2.8343 fixed in
   `_prune_dead_locked`: `clear()` and `batch_update()` walk a copy of their nodes, since with `auto_prune` on a node's
   `fire_callbacks()` runs the dict's own collect callback, which removes the entry mid-walk, so both raised
   "dictionary changed size during iteration" on live entries. And `_on_node_collected` reads its lock once and
   releases it through that reference: a collection racing cleanup could take the lock after cleanup's locked
   block, then fail to release it once cleanup deleted the attribute - a failure its `except Exception: pass` hid,
   leaving the lock held for good. Its broad except around the lock read narrows to AttributeError.

## Non-goals
- No change to bind, scan, a bind window's end or the RiskManager. A bind window keeps committing what it bound; an
  abort keeps skipping the announcement and the check (the owner's ruling of 2026-12-20, note 7893136054).
- An unbind before conjure: backlog ticket #383.
- The plane's thread-local getattr (note 7883500788) and the other `Optional` fields of `SpellSystemStates`
  (`_frame`, and `_risk_manager`, which is None until `set_risk_manager`).
- `WeakRefNode` swallowing its callbacks' errors, the dead alias guard in `SpellSystemAdjacencyBuilder`, and the
  quadratic cost of `clear()` on an auto-pruning dict (each collect callback scans the map): #209 side findings.

## Changed components
- Spellbook Core (Binding and Conjure): the four RiskManager helpers; `end_transaction` and `scan` docs.
- Conduit Runtime: `end_transaction`'s docs.
- DevOps Control Plane, Subcomponent SpellSystemStates Registry: field types and guards.
- Utilities, the weak data structures: `WeakConcurrentDict`'s guards.

## Invariants
- A Book's frame RiskManager exists whenever a Book calls it: `DevOpsManager.__init__` builds it and only its own
  cleanup deletes it; frame teardown cleans its conduits - a root conduit's teardown cleans its Book - before
  `SpellSystemStates` and DevOps (note 7891882153).
- `SpellSystemStates`' nine dict fields and `WeakConcurrentDict._dict` exist from `__init__` until `cleanup` deletes
  them; no code sets them to `None`. A read after cleanup raises AttributeError, before and after this change.

## Interface deltas
- Removed: `Spellbook._get_risk_manager` (internal). No public signature changes.
- A RiskManager error during one of the four helpers reaches the caller; until 0.2.8344 it was logged at ERROR and
  skipped. Callers: conjure (the conduit's registration, after the root conduit is built), a late bind (after the
  spell is published), a reactivated or added contracted copy, the index moves and disposals, and the Book's cleanup
  (its first step). On a live frame the RiskManager raises only on its own defect.

## Migration order
1. Tests first: the helpers route to the frame's RiskManager and let its errors through (unit), and a late bind
   surfaces a RiskManager registration error with its spell left bound (component) - both fail on 0.2.8343. The unit
   test that pinned the swallowing and the `None` return is rewritten to the new contract.
2. The source: the helpers, the docs, the guards.
3. The system documents, the source graph, the notch, the release note, the asset and bundle rebuild, the full suite.

## Rollback
Revert the landing's commit: the helpers' lookup and catch come back, the docs and the guards return.

## Coverage (patch section -> implementation -> validation)
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | spellbook.py: `_get_risk_manager` removed; the four helpers rewritten with rich docstrings | the two new tests fail first, then pass; the rewritten unit test; test_validation_flag_reasons_component |
| Objective 2 | spellbook.py and conduit.py: `end_transaction` Args `success` | docstrings only; the full suite |
| Objective 3 | spellbook.py: `scan` Contract | docstring only |
| Objective 4 | spell_system_states.py: nine fields retyped, 42 tests and three dead lines removed; weak_concurrent_dict.py: 23 tests removed; full docstrings | no reachable behaviour changes, so nothing can fail first; the registry and weak-structure suites, the full suite |
| Objective 5 | weak_concurrent_dict.py: `clear()` and `batch_update()` walk a copy; `_on_node_collected` releases through its one lock read | two unit tests written to fail first (the RuntimeError on 0.2.8343); a forced collect-versus-cleanup interleaving, run before and after |
