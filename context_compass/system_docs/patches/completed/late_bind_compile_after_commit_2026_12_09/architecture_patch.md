# architecture_patch

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Status: implemented at 0.2.8328; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-10T01:30:00Z
- Updated: 2026-12-10T01:39:36Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8328), GitHub story #362 under epic #209 (it closes C6); the owner's decisions of
  2026-12-09:
  - the bind transaction registers and commits; the compile no longer runs inside it;
  - the compile runs right after, in the same call (`bind`, `bind_inactive`, `ensure_bound`, `scan`, or the exit of a
    `with book.transaction("bind")` block): the Phases 1-4 the commit ran until now, on the spells the window
    late-bound; the late-bind marks and the Book's validation-flag pin stay on until it has run, then come off;
  - a failed compile undoes nothing: the spell stays bound and broken, and the call raises SpellbookValidationError
    saying so, with the cause; the agent fixes the cause, or `cleanup_spell`s it and binds again;
  - the meld gate's late-bind refusals and the notch's checks stay as they are.
- Non-goals: the meld gate's refusals (only their message's last clause, which promises the undo, changes);
  `cleanup_spell` in the mediator (#273); binds before conjure and conjure; what a consumer of a broken spell meets
  (pinned by a test, not changed).

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (Binding and Conjure) | modify | compile after the commit; undo retired | DevOps Control Plane |
| DevOps Control Plane | modify | no bind compile at commit, no refused-bind memory, no default abort hook | none |
| Creations and SpellSpace | modify | `Creations.forget_slot` retired (its only caller was the undo) | none |
| Meld Resolution Runtime | modify (text) | the late-bind refusal no longer says a refused bind is undone | none |
| SpellSystemStates Registry | modify (text) | comments that name the undo as a way a lineage leaves | none |

## Interface and Boundary Deltas
- Public API: no signature changes. Behaviour (Breaking against 0.2.8316): a late bind whose compile fails is not
  undone. The spell stays registered - Book maps, spell-id registry, frame registries, lineage, Nexus record, store
  slot and managed pool - and its lineage invalid; the call raises SpellbookValidationError whose first line says the
  spell is bound but broken, then the validation report. A retry of the same object meets `SpellIdCollisionError`
  (`ensure_bound` answers found) until `cleanup_spell` removes it.
- New internal: `Spellbook._compile_committed_late_binds()`, run by `end_transaction`'s bind branch at the outermost
  end of a window that committed, before `_end_bind_window`.
- Retired internals: `Spellbook._unwind_refused_bind_window` and its helpers (`_collect_unwind_announce_keys`,
  `_unwind_late_bound_spell`, `_unwind_parked_window_mate`, `_run_unwind_step`, `_remove_unwound_crystals`,
  `_pop_unwound_book_maps`, `_discard_unwound_pool`, `_clean_unwound_spell`); the bookkeeping only the undo read
  (`_pending_inactive_spells`, `_pending_composed_pool_ids`, `_pending_registered_slot_keys`);
  `ChangeControlManager._default_abort_hook` and `_refused_bind_requests`; the bind branch of
  `_default_structural_validator`; `Creations.forget_slot`. Kept: `Spellbook._release_unwound_gate`, which
  `_destroy_spell_index` calls (its docstring loses the undo).

## Cross-Component Invariants
- Nothing undoes a late bind. A spell leaves its Book through `cleanup_spell` or the Book's teardown, as every other
  spell does.
- While a late-bound spell is uncompiled, another thread's meld that reaches it is refused (its mark): the marks come
  off only after the compile has run, pass or fail.
- The commit of a bind compiles nothing; a notch's commit is unchanged (its validator branch stays).
- A window that aborted (its body raised) compiles nothing and keeps its spells bound, as before.

## Migration and Rollout Order
1. This patch and its consumption mapping in story #362's Notes.
2. Failing-first tests with the GIL off: a refused late bind stays registered and broken (bind, bind block, scan,
   ensure_bound); its melds raise; a retry collides and `ensure_bound` answers found; `cleanup_spell` then a corrected
   bind succeeds; the marks hold until the compile has run; ChangeControlManager compiles no bind and installs no
   abort hook.
3. The change in spellbook.py, change_control_manager.py, creations.py and the meld message.
4. The tests that pinned the undo, rewritten to the new contract; the C6 probe re-run; the full suite once.
5. src_architecture, src_components, tests_components, the source graph, docs/expert/transactions.md, the release
   note's #330 section; notch 0.2.8328; assets and bundles rebuilt last.

## Rollback Constraints
- Nothing persisted, cached or recorded changes shape: no cache generation or record version moves. Reverting the
  commit restores the undo.

## Risks and Unknowns
- The compile runs after the window's claims are released, so an admitted operation of the Book (a bind, a notch, a
  transfer) or a `cleanup_spell` can land between the commit and the compile. The compile takes only the spells
  still active in this Book when it starts; another thread's melds of them stay refused by their marks.
- UNKNOWN: whether a broken late-bound spell keeps the Book's validation flag up (every meld of the Book then takes
  the gate until it is cleaned up). Measured after the change.
- UNKNOWN: what a consumer whose plan needs a broken late-bound spell meets at its meld; pinned by a test.

## Ticket Coverage Matrix
| requirement (story #362) | patch section | validation |
|---|---|---|
| registers and commits; no compile inside | Interface deltas; DevOps patch | unit: no bind compile |
| compile right after, same call | Spellbook patch; code description | component: bind, block, scan |
| marks on until the compile ran | Invariants; code description | component: racing meld refused until the end |
| failure leaves the spell bound and broken | Interface deltas | component: registered, invalid, meld raises |
| undo retired | Interface deltas | unit and component: no unwind; retry collides |
| meld gate and notch unchanged | Non-goals | existing suites |
