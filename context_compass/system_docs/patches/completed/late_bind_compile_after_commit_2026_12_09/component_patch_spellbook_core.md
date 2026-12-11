# component_patch: Spellbook Core (Binding and Conjure)

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Component: Spellbook Core (Binding and Conjure)
- Created: 2026-12-10T01:30:00Z

## Before
- A bind after conjure registers its spell (marked `SpellState.late_bind_in_progress`, the Book's flag pinned up) and
  stages it (`_stage_spell_for_structural_phases`). The window's commit, inside `end_transaction`'s call to
  `mediator.end_transaction_for_identity`, runs Phases 1-4 on the staged spells through ChangeControlManager's
  structural validator; a refusal is undone in the abort slot (`_unwind_refused_bind_window`) and re-raised with a
  note. `_end_bind_window` then clears the marks, the pending collections and the pin and refreshes the flag.
- The window keeps three collections for the undo alone: `_pending_inactive_spells`, `_pending_composed_pool_ids`,
  `_pending_registered_slot_keys`.

## After
- `end_transaction`'s bind branch keeps the session `end_transaction_for_identity` returns. At the outermost end
  (no bind session left), when that session committed (`TransactionSession.STATUS_COMMITTED`), it runs
  `_compile_committed_late_binds()` and then, in a `finally`, `_end_bind_window()`; a commit that raised or a window
  that aborted runs `_end_bind_window()` alone.
- `_compile_committed_late_binds()`: under the Book lock it takes the staged spells whose spell_id the window
  late-bound and that are still this Book's active versions (`_spells_by_id[spell_id] is spell`); outside the lock it
  runs Phases 1-4 (`_run_post_conjure_structural_phases`) on those with no Phase-4 result, then raises
  SpellbookValidationError for every one that is broken - a fresh one, or one the binding thread already compiled
  broken in its window - with a one-line preface naming them as bound but broken, chained from the compile's error.
  Nothing is unregistered.
- Retired: `_unwind_refused_bind_window`, `_collect_unwind_announce_keys`, `_unwind_late_bound_spell`,
  `_unwind_parked_window_mate`, `_run_unwind_step`, `_remove_unwound_crystals`, `_pop_unwound_book_maps`,
  `_discard_unwound_pool`, `_clean_unwound_spell`; the three collections, their writes in `bind` and
  `bind_inactive`, their reset and clear and their slots.
- Docstrings and comments of `transaction`, `bind`, `bind_inactive`, `ensure_bound`, `scan`, `_end_bind_window`,
  `_prepare_bind_transaction_state`, `_clear_bind_transaction_state`, `_set_spellbook_validation_required` and
  `_release_unwound_gate` say what runs now.

## State and Failure Deltas
- A late bind whose Phases 1-4 fail: registered and invalid; `bind` (and every way in) raises
  SpellbookValidationError, its message `preface + report`; `broken_spells` lists the broken spells.
- A phase-execution failure other than a validation verdict propagates as raised, the spell registered.
- The marks and the pin come off in `_end_bind_window`, after the compile, on every path.

## Dependency Ordering
- Book lock -> nothing (the snapshot); the compile runs with no Book lock held, as the commit validator ran it; no
  new lock or lock-order edge.

## Validation Expectations
- Component tests, the GIL off: a late bind refused for HIDDEN_PROVIDER, AMBIGUOUS_PROVIDER and SELF_DEPENDENCY stays
  registered, its lineage invalid, its melds raise; the first line of the error names it bound but broken; a retry
  raises SpellIdCollisionError and `ensure_bound` returns found; `cleanup_spell` and a corrected bind succeed; a
  `with book.transaction("bind")` block and `scan` keep every spell and raise naming the broken ones; a passing late
  bind melds; another thread's meld is refused until the compile has run.
