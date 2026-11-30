# architecture_patch

## Metadata
- Patch ID: spell_cleanup_route_2026_11_30
- Status: implemented at 0.2.8318; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-11-30T11:40:00Z
- Updated: 2026-11-30T17:20:00Z

## Patch Scope and Non-Goals
- Objective: one clean route retires a spell, reached two ways - `Conduit.cleanup_spell` (the agents' door) and
  `Spellbook.cleanup_spell` (the Book's, which goes through its root conduit once conjured) - and every other way
  that tore a spell down becomes a private step of that route or enters it. The route does every step a clean
  retirement owes: the version leaves every contract, the version is retired, and when it was its lineage's last
  version the lineage ends completely. Ending a lineage is one routine whatever the last version's state, and it
  keeps the frame's link to the Book's spell ids (C1 of #209) and takes the index's creation gate with it (C2).
- The frame's spell registry gets one owner per lifetime: the root's entry and its link are made at conjure
  (`register_conduit_spells`) and dropped only, and always, at the root's teardown (`unregister_conduit_spells`);
  an index joins and leaves through the single-index pair, which never drops the link.
- A version's creation gate follows its index: an index move (the `bind_inactive` fold, `add_to_spell_index`,
  `remove_from_spell_index`) re-points the moved version's gate to its new index's gate, so the gate of an index
  that ends is held by no live version (C3 of #209, the constraint on C2's fix).
- Posture (the owner's decisions, 2026-11-30, during implementation): a spell is retired one at a time only in
  a dynamic frame and only where a spell can be bound - cleanup follows bind's own posture check. An automatic
  frame, before and after conjure, and a dynamic frame that refuses binding (`disable_bind`, before and after
  conjure; `disable_all_transactions_after_conjure`, after conjure) keep their spells until the Book goes - its
  cleanup, or the root conduit's teardown: every way in refuses them before anything changes. Before conjure
  nothing is stamped or compiled, so the route retires a dynamic Book's active version without invalidating
  it.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (Binding and Conjure) | modify | the route, the private inner disposal, one lineage-end routine with the gate release, the index moves' re-point, the teardown's unconditional frame drop, the teardown re-checks | AethericFrame Services; Binding Pipeline |
| AethericFrame Services | modify | `unregister_conduit_spells` is the root-lifetime verb only | none |
| Aether Singleton (Global Runtime) | modify | `_remove_spells_from_aether` drops a root's whole frame entry | AethericFrame Services |
| Binding Pipeline (Bind, Spell, SpellIndex) | modify | a direct `Spell.cleanup()` enters the route; `Spell._repoint_creation_gate` | Spellbook Core |
| Conduit Runtime (Normal and Lesser) | modify | `Conduit.cleanup_spell` refuses an automatic frame and names the direct cleanup as a way in | none |

## Interface and Boundary Deltas
- Boundary delta: `Spellbook.cleanup_and_remove_spell` leaves the public surface (Breaking): it becomes
  `Spellbook._cleanup_and_remove_spell`, called only by `_dispose_spell`. Use `cleanup_spell`.
- Boundary delta: a direct `Spell.cleanup()` of a live spell goes through `Spellbook.cleanup_spell` (Breaking): it
  releases the version from every contract and tells index-link borrowers when its index ends, it disposes a parked
  version (it refused one: "Spellbook could not resolve the requested local spell."), and its refusals are
  `cleanup_spell`'s.
- Boundary delta: spell cleanup follows binding (Breaking): `Conduit.cleanup_spell`, `Spellbook.cleanup_spell` and
  a direct `Spell.cleanup()` refuse an automatic frame, before conjure too ("Dynamic environment is not enabled.
  cleanup_spell requires dynamic mode: ..."), and a frame that refuses binding ("cleanup_spell is disabled for
  the current frame posture: ..."); a direct cleanup removed such a spell, `cleanup_spell` failed at the
  invalidation in an automatic frame, and the bind flags did not apply. A dynamic Book's `cleanup_spell`
  retires an active version before conjure, where it failed at the invalidation.
- Interface delta (internal): `AethericFrame.unregister_conduit_spells(conduit_id)` and
  `Aether._remove_spells_from_aether(conduit_id, aetheric_frame_name)` take no index set.
- Interface delta (internal): `Spell._repoint_creation_gate()`.

## Cross-Component Invariants
- The frame holds a root's entry and its link to the Book's spell-id set from the root's conjure to its teardown,
  however many indexes the root has meanwhile, and nothing for a torn-down root.
- Every live dynamic version's `_creation_gate` is the gate registered under its current index id.
- A spell-index gate is registered while its index lives; ending the index unregisters and cleans it.
- Retiring a spell runs the same steps whichever way in was used.
- No spell of an automatic frame, or of a frame that refuses binding, is retired except with its Book.

## Migration and Rollout Order
1. The frame and Aether verbs, the Book's teardown drop.
2. The lineage-end routine (`_destroy_spell_index` with the gate release), `_cleanup_and_remove_spell` on it, the
   index moves' re-point.
3. The ways in: `Spell.cleanup()`'s direct route, `cleanup_spell`'s and `_dispose_spell`'s teardown re-checks, the
   posture refusals at both doors (automatic; bind refused), the invalidation only once conjured.
4. Tests, docs, release note, notch, rebuild.

## Rollback Strategy
- Rollback trigger: a regression in a suite the diff reaches.
- Rollback steps: revert the commit; nothing persisted, cached or recorded changes shape.
- Post-rollback verification: the suites the diff reached pass again.

## Validation Expectations and Evidence Plan
- Failing-first component tests, the GIL off: C1 in the same frame, across frames under process-wide ids and at a
  second Book's conjure, emptied by `cleanup_spell` and by a direct `Spell.cleanup()`; no frame entry after a root's
  teardown; C2 after the fold, `cleanup_spell` and an index move; a staged, moved or split version is admitted on its
  index's gate; a direct `Spell.cleanup()` releases contracts, tells index-link borrowers, disposes a parked version
  and refuses as `cleanup_spell` refuses; every way in refuses an automatic frame before and after conjure and a
  frame that refuses binding (each flag, before and after conjure as bind does), and a dynamic Book retires an
  active version before conjure.
- Existing suites that call the old public name or assert the old direct-cleanup texts move to the route.
- Evidence source: Notes of TASK-2026-11-23-frame_link_and_staged_gate (#343).

## Ticket Coverage Map
- Epic: EPIC-2026-10-17-correctness_defects (#209), items C1, C2 and C3
- Story: none
- Tasks: TASK-2026-11-23-frame_link_and_staged_gate (#343)

## Unknowns and Decision Requests
- Decided 2026-11-30 (the owner): the shape above, C2's fix in the same change; and, once the first full run showed
  the dynamic-only invalidation refusing automatic frames, the posture rule above - first for automatic frames,
  then, the same day, for every frame that refuses binding.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: all four steps of the migration order at 0.2.8318, the posture rule included (#343's Notes);
  the full suite passes with the GIL off.
- What remains: nothing in this patch; the gates a root's teardown leaves registered wait on #209.
- Next entrypoint: none (completed).
