# Architecture patch: dirty_index_set_removal_2026_12_16

Ticket: https://github.com/Synaptic724/melder/issues/209 (C4 and C7). The owner's decision of 2026-12-16, after
talking through how the set overlaps the lineage states and incidents: remove the dirty-index set. C7, the stale
docstring precondition, lands with it. Notch: 0.2.8337.

## Objective

1. C4 - remove `SpellSystemStates._dirty_indexes` and `consume_dirty_indexes()`. Every mark writes two things today:
   the lineage's own state (`gated` with a change reason and a flag), which the meld reads, and an id in
   `_dirty_indexes`, which nothing in src reads: the drain that empties it has never had a src caller under this name
   or its earlier one, and no code reads the registry's slots generically. The set was meant as the worklist of an
   eager revalidation flow that was never built; Melder revalidates lazily, at the meld. In a running process it
   holds about one id per live index, since every registration adds one and nothing drains it. Only the duplicate
   goes: every mark keeps its write to the lineage state, and the broad marks keep returning the indexes they marked.
2. C7 - correct `Spellbook._run_post_conjure_structural_phases`' docstring. It says the caller holds the Spellbook
   lock; neither caller does, and the runner takes none: `_check_notched_version` calls it on the notch thread inside
   the notch's held window, and `_compile_committed_late_binds` on the bind window's thread after the window's claims
   are released, other threads' melds of those spells refused by their late-bind marks until the window ends.

## Non-goals

- ChangeControl's dirty roots (`revalidate_dirty_roots`, `is_root_dirty`): the same keep-or-wire question is #297.
- `compute_impact_closure`: kept; `unregister_index` uses it to mark a removed index's dependents.
- The DevOps toolkit for agents: #379 designs it on incidents, owed checks and the lineage states.
- The side findings of #209 note 7751959227: each waits for the owner's call.

## Changed components

| Component | Change |
| --- | --- |
| DevOps Control Plane - SpellSystemStates Registry | The set, its slot, its writes in the seven marking methods, its two removals in `unregister_index`, its cleanup lines and `consume_dirty_indexes()` go; the guards keep their other terms; the docstrings stop describing a dirty set. |
| Spellbook Core (Binding and Conjure) | Docstring only: `_run_post_conjure_structural_phases`' Threading section. No behaviour, interface or state change, so no component patch. |

## Invariants

1. Every mark still gates its lineage with the reason and flag it sets today, and `mark_dependents_for_revalidation`,
   `mark_collection_dependents_dirty`, `mark_contract_dependents_dirty` and `compute_impact_closure` still return the
   indexes they marked or reached. The meld-time gate is unchanged.
2. What needs a recheck is read from the lineage states; what needs an agent's attention, from incidents.
3. Unchanged: lock order, the RiskManager callbacks, every return value.

## Interface deltas

Internal only: `SpellSystemStates.consume_dirty_indexes()` and the `_dirty_indexes` slot are removed; tests were their
only users. No public API changes.

## Migration order

1. Patch documents and the mapping note on #209.
2. The removal in `spell_system_states.py` and C7's docstring in `spellbook.py`.
3. The tests that read the drain (53 reads in 8 files) move to the lineage states and the marks' return values; the
   two tests of the drain itself become tests that registration gates the lineage.
4. The system documents, the graph, the notch and the release note; the rebuild; the full suite.

## Rollback

Revert the change; no persisted state, record format or public signature changes.

## Risks

- A test weakened in the move: each drain assertion is replaced by an equal or stronger assertion on the mark itself
  (validity, change reason, flag, or the set the mark returns), and the whole test diff is reviewed.

## Validation

A pure removal has no behaviour that can fail first: nothing reads the set. The moved tests pass with the set gone,
and the full suite passes with the GIL off.

## Ticket coverage

| Item | Section |
| --- | --- |
| #209 C4 | Objective 1, invariants 1-2, component_patch_spell_system_states.md |
| #209 C7 | Objective 2 (docstring only) |
