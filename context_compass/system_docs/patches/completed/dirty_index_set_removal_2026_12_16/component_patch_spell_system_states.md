# Component patch: DevOps Control Plane, SpellSystemStates Registry (C4 of #209)

Patch: dirty_index_set_removal_2026_12_16 (architecture_patch.md, Objective 1 and invariants 1-2).

## Before

`SpellSystemStates` (src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py) keeps
`_dirty_indexes: Optional[Set[str]]`, a slot set to `set()` in `__init__`, cleared and deleted by `cleanup`. Seven
methods add ids to it beside their write to the lineage state: `register_index` (every registration),
`update_dependencies`, `mark_structural_change`, `compute_impact_closure`, `_mark_dependents_locked` (behind
`mark_dependents_for_revalidation` and the walk-on of `mark_contract_dependents_dirty`),
`mark_collection_dependents_dirty` and `mark_contract_dependents_dirty`. `unregister_index` discards the removed
index's id in both its branches. Their live-state guards test `self._dirty_indexes is None` beside the other maps.
`consume_dirty_indexes()` returns the set and clears it; nothing in src calls it. The class docstring describes the set
as the worklist DevOps and validation flows drain.

## After

The slot, the field, its seven writes, its two removals, its cleanup lines and `consume_dirty_indexes()` are removed.
The guards keep their other terms; the set was deleted at cleanup together with the maps they test, so they decide
exactly as before. The docstrings describe the marks as writes to the lineage state: the class docstring says the
meld reads each lineage's state and that the broad marks return what they marked; each method's Behaviour or Contract
bullet that named the dirty set says what the method marks instead. The section comment over the structural marks no
longer names a validation governor.

## Interface deltas

Internal only: `consume_dirty_indexes()` is removed. No public API changes; every return value stays.

## State and failure deltas

- No runtime behaviour changes: nothing read the set.
- One write fewer per mark under the registry lock, and no set holding an id per live index.

## Dependency and ordering

- Lock order unchanged; the RiskManager callbacks each mark triggers are unchanged.

## Validation expectations

- The tests that read the drain - 53 reads in 8 files - assert the marks themselves instead: the lineage's validity,
  change reason and flags after the action (each lineage first returned to its compiled state with `clear_dirty`,
  which also clears the earlier reason and flags, where the drain was used to clear earlier marks), or the set the
  mark returns. The two tests of the drain itself test that registration gates the lineage.
- The full suite passes with the GIL off.
