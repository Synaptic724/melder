# architecture_patch

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Status: draft - written before the code; implementation follows on story #372 (epic #371) and closes C16 of #209
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-15T17:40:00Z; revised 2026-12-15T20:30:00Z with the owner's decisions on the component drafts
- Design record: `context_compass/artifacts/validation_flag_events_20261215/design_notes.md` (b420f7a41), the trace
  `flag_paths_map_0_2_8334.md` beside it, and #372's decision log and DECISION notes. Code read: melder 0.2.8334.
- Version: one change, 0.2.8335.
- Settled: every choice below is the owner's (section Settled Choices); the component patches conform to this file.

## Patch Scope and Non-Goals
Scope:
1. Reasons and the gate. The RiskManager owns the open reasons of each conduit: a structural reason per lineage; a
   resolution reason per (conduit, level, lineage) - spell-level and root-level verdicts no longer share a key, and a
   root-level reason exists only once a root-level verdict was published; a late-bind reason per bind window, owned
   by the window's request id. Opening and closing are idempotent by key. The Book's validation flag is computed from
   the open reasons at every change and written only by the RiskManager, under its lock; it is not kept as a running
   count, because the non-resolvable exclusion changes without a reason event of its own. The Book keeps no late-bind
   list and no pin.
2. The flag rule (the owner, 2026-12-15): the flag is off only when the Book has no open incident and nothing waiting
   for a check. Every open incident has an open reason in its Book (a dependent whose own reasons close before its
   root resolves is the one exception, invariant 2); the other reasons are "waiting for a check" (an
   unknown or gated verdict, a late bind in its window).
3. Incidents, kept by the IncidentManager, pinned to the Book that owns the lineage - except a full check that fails
   at resolution, which is pinned to the Book of the conduit whose check failed, where that verdict and its reason
   live (melder_0's ruling of 2026-12-15) - opened and resolved by melder only; agents read, acknowledge and
   suppress, which are labels and change no reason, verdict or flag. Kinds:
   - `spell_broken` (severity error): a spell whose own check failed - the root cause (its validation code and
     details) and the change that surfaced it, or the check that found it;
   - `impacted_by_dependency` (severity warning): a spell broken only because a spell it depends on is broken; it
     points at its root incident, the root lists it, and it resolves with its root. A dependent whose own check later
     fails becomes a `spell_broken` root in place;
   - `validation_required` (severity warning): a version that a notch or a late bind made active and that was not
     found broken - it passed its Phases 1-4 check, or a notch with `validate=False` ran none - and still owes its
     full check (every phase, as a meld runs them); none for a version bound resolvable=False, which owes no check; a
     failed full check turns it into `spell_broken` in place, with the same change id, unless the failure only
     restates a broken dependency (then the dependency's incident explains it);
   - the ownership transfer's existing kinds, moved onto the new fields.
   At most one unresolved incident per (Book, lineage) among the first three kinds; a re-detection refreshes it. An
   incident resolves when its spell has nothing left to check in its Book - the RiskManager announces it - or when its
   lineage leaves its Book or the frame (announced as removed); a dependent resolves with its root. Dependents are
   listed from the reverse edges SpellSystemStates already keeps (`direct_dependents`, and the SpellContract
   consumers by binding key), read
   without marking; a dependent incident opens only for a dependent whose lineage has an open reason in its own Book
   (`RiskManager.lineage_has_open_reason`), so an unaffected consumer is never named.
4. Validation paths for `validation_required` (the owner, 2026-12-15): automatic - the version's next direct meld
   runs its full check, and melder resolves the incident when it passes; manual - a new conduit verb (working name
   `Conduit.validate_pending(spell_ids=None)`) runs the owed full checks for the Book's open `validation_required`
   incidents in one call, for batches (7 to 10 notches, a later group notch). `validate_resolution()` runs what it
   runs today; when its verdicts leave a spell with nothing to check, that spell's incident resolves like any other.
5. Change records. One small value record per change - change id (the request id), type, initiator (its twin
   identity), target ids (spell, index, Book, conduit), why (the caller's `change_reason` where the verb takes one),
   outcome, time - written by the TransactionMediator where every root transaction ends; `cleanup_spell`, which stays
   outside the mediator, writes its own. The ChangeControlManager keeps them in a bounded queue, oldest dropped;
   checks (a meld, `validate_resolution()`, `validate_pending()`) write none. The same in both modes.
6. Conjure is unchanged in both modes (the owner, 2026-12-15): a conjure with a broken spell raises its report and
   makes no conduit, so no incident opens at conjure. Only its docstrings change (their Raises).
7. Producers, all in dynamic frames only: the late bind's post-commit compile (`spell_broken` with dependents for a
   broken spell, `validation_required` for one that passed); the notch's check (`spell_broken` with the dependents
   the notch marked, or `validation_required`); the meld gate when it pins a spell invalid (`spell_broken`) and when a
   dependency's refresh fails (`spell_broken` for the dependency, the melded consumer among its dependents);
   `validate_resolution()` when its structural run finds a spell broken (`spell_broken`, found by
   "validate_resolution"); the ownership transfer's existing incidents. Every producer still raises or returns
   exactly what it does today; the meld's errors gain a first line naming the incident.
8. Hygiene: the verdict publishers, the RiskManager's seeding and Phase 6's verdict recorder
   (spell_system_validation_system.py:250-267) stop swallowing errors; a retired verdict returns the conduits tracking
   its lineage to "waiting for a check"; an untyped `end_transaction()` (Spellbook or Conduit) ends a bind window as
   `end_transaction("bind")` does; `refresh_spellbook_flag` goes with its only caller; `unregister_spell` drops the
   `spell:<id>` keys; the docstring drift in `_stage_spell_for_structural_phases` is corrected.
9. The agent lookup `Conduit.list_incidents(status=None)`.

Non-goals:
- Persistence of incidents or change records (the Crystallizer, later).
- A per-spell fast path while the flag is up (#342): the owner keeps the Book-wide flag; a Book with something broken
  or pending takes the slow lane, where the gate already checks only the melded spell (meld.py:1028-1062).
- A dynamic conjure that returns a broken conduit (recorded as a possible later change; probes in #372's notes).
- A re-check of a broken consumer when one of its competing providers is disposed (a #209 follow-up); until then its
  incident's summary tells agents to run `validate_resolution()` after such a fix.
- Managing agents, orchestration, requests for change (#371 P4); changing what the validation gate decides; bringing
  `cleanup_spell` into the mediator (the owner, 2026-12-12); any change to automatic-mode behaviour.

## Changed-Components Matrix

| Component (src_components) | Change | Patch documents |
|---|---|---|
| DevOps Control Plane: RiskManager, SpellSystemStates, ConduitResolutionState, ChangeControlManager | reasons and the gate; the per-Book "nothing left to check" announcement; read-only dependents walk and owner-Book read; no swallowed callbacks; separate verdict keys; retired verdicts; the change-record queue | component_patch_devops_control_plane.md; code_description_patch_reasons_and_gate.md |
| DevOps Control Plane: IncidentManager, Incident, IncidentRecord, DevOpsManager | incident kinds and lifecycle; resolution by announcement; dependents with their root; retention; wiring | component_patch_devops_incidents.md; code_description_patch_incident_lifecycle.md |
| Transaction Admission Plane: TransactionMediator | a change record at every root end | component_patch_transaction_admission_plane.md |
| Spellbook Core: the flag, the late-bind window, the notch's check, conjure's docstrings | flag a plain store; the window held per request id; the untyped end; the late-bind and notch producers | component_patch_spellbook_core.md; code_description_patch_late_bind_window.md |
| Meld Resolution Runtime: the gate | the gate's producers; error first lines naming the incident | component_patch_meld_resolution_runtime.md |
| Conduit Runtime | `list_incidents`; `validate_pending`; the untyped `end_transaction()`; the notch's change id; `validate_resolution()`'s incidents; `cleanup_spell`'s record and the notch's `change_reason` (specified in the admission-plane patch) | component_patch_conduit_runtime.md |
| SpellCompiler and Validation Pipeline: Phase 6's verdict recorder | no swallowed errors | component_patch_spell_compiler.md |

## Interface and Boundary Deltas
Public:
- `Conduit.list_incidents(*, status=None)` and `Conduit.validate_pending(*, spell_ids=None)` (working name), new.
- An untyped `Spellbook.end_transaction()` or `Conduit.end_transaction()` ends a bind window as the typed end does,
  so it can raise SpellbookValidationError for a broken late bind.
- Late bind, notch, transfer, meld and `validate_resolution()`: calls, returns and error types unchanged; they open
  incidents, and the meld's validation errors gain a first line naming the incident.
- Conjure: unchanged; its Raises sections name SpellbookValidationError.
Internal:
- RiskManager: reasons by key; the flag computed and written under its lock; window reasons; a listener told when a
  lineage has nothing left to check in a Book, or left the frame.
- SpellSystemStates: a read-only dependents walk and a public owner-Book read; retirement notifies the RiskManager.
- Spellbook: `_spellbook_validation_required` a plain store the RiskManager writes; windows held per request id.
- IncidentManager / Incident / IncidentRecord: the kinds, open-or-refresh, conversion in place, resolution by
  announcement and with the root, records by Book.
- ChangeControlManager and TransactionMediator: the change-record queue and its writer.
- ConduitResolutionState / SpellSystemState / Phase 6's recorder: errors no longer swallowed.

## Cross-Component Invariants
1. A Book's flag is written only by the RiskManager, under its lock, computed from the open reasons at every change;
   it is up while any reason of the Book is open.
2. Every open incident has an open reason in its Book, so a Book with an open incident has its flag up - except a
   dependent whose own reasons close before its root resolves, which stays open with its Book's flag down until the
   root resolves (settled choice 6; found in the documentation review of 2026-12-15).
3. Only melder opens and resolves incidents; acknowledging and suppressing change no reason, verdict or flag.
4. At most one unresolved `spell_broken`, `impacted_by_dependency` or `validation_required` incident per (Book,
   lineage); a re-detection refreshes it; a failed check converts the other two into `spell_broken` in place.
5. A late-bind window opens and closes only its own reason and clears only its own marks; nothing of it outlives its
   end.
6. Every root transaction that ends leaves exactly one change record, on every exit path; a `cleanup_spell` that
   reaches its disposal leaves one; a check leaves none.
7. No incident opens in an automatic frame; conjure raises in both modes as today.
8. The warm meld path writes nothing; meld never reads an incident or a change record.
9. No error on these paths is swallowed. The new broad `except` clauses are documented best-effort ones only: the
   RiskManager's announcement to its listeners (a listener's error logged at ERROR), and each producer's incident
   recording, whose failure becomes a note on the producer's own error, or is logged at ERROR when the producer
   raises nothing. A bind window's end keeps its existing best-effort clause, now around the close of its reason
   (it was around the removed refresh): a failure is logged at ERROR and never replaces an error in flight.

## Migration and Rollout Order
1. These patch documents, linked from #372, and a note mapping each patch section to its implementation and
   validation steps.
2. Failing-first tests, every run with the GIL off (`-X gil=0`): C16's probe as a component test; a broken late bind
   opens `spell_broken` and holds the flag; a passing late bind and a passing notch open `validation_required`, which
   a direct meld or `validate_pending()` resolves; a broken notch opens its root and its dependents; the meld's two
   producers and `validate_resolution()`'s; dependents resolving with their root; the untyped end; a change record per
   root end, aborted ones included, and `cleanup_spell`'s; the queue's bound; separate verdict keys; retired verdicts;
   Phase 6 propagating; a warm-meld measurement.
3. Code, in dependency order: reasons, the gate and the announcement, with the SpellSystemStates reads; the Book's
   flag, the window and the untyped end; incidents and their wiring; the producers; `validate_pending` and
   `list_incidents`; change records; Phase 6's recorder.
4. Targeted suites, the notch to 0.2.8335 with its release note, the system documents, the patch moved to completed,
   the rebuild, the full suite once, then the commit and the ticket records.

## Rollback Constraints
- One commit; reverting it restores 0.2.8334. Incidents and change records live in memory only, so no state needs
  migrating either way.

## Risks and Unknowns
- The warm meld's cost (#342's numbers are the baseline): measured before and after; the flag-down path must not
  change.
- The flag stays up longer by design: a `validation_required` incident holds it until its full check; a batch is
  cleared with one `validate_pending()` call.
- Whether every kind of fix re-gates a broken lineage: disposing one of two competing providers does not (measured);
  its incident stays open until `validate_resolution()` (a #209 follow-up).
- Incident volume when a widely used spell breaks: one per broken spell, bounded by the Book; resolved incidents are
  retained up to 256 per frame.
- Existing tests that pin swallowed errors, the old incident API or the removed window lists change with the contract.

## Settled Choices (the owner, 2026-12-15)
1. The incident lookup is `Conduit.list_incidents(status=None)`, returning detached, read-only records of the
   conduit's Book's incidents, open incidents first.
2. Sizes: the last 256 change records per frame, oldest dropped; the latest 256 resolved incidents per frame; open
   incidents are never dropped.
3. Conjure stays strict in both modes: a broken spell raises its report and no conduit is made (this replaces the
   earlier choice of a dynamic conjure returning a broken conduit, and with it the graph-level-error rule).
4. A retired verdict returns every conduit still tracking the lineage to "waiting for a check", instead of leaving its
   last clean value.
5. Every test run is with the GIL off; nothing is run or reported with the GIL on.
6. A dependent incident resolves with its root; a dependent whose own check fails becomes a root of its own.
7. An untyped `end_transaction()` ending a bind window is fixed in this change.
8. `validate_resolution()` opens incidents for the broken spells it finds; what it runs is unchanged.
9. Dependents come from the dependency edges SpellSystemStates already keeps, at every producer.
10. Phase 6's verdict recorder stops swallowing errors in this change.
11. A fix that does not re-gate a broken spell keeps its incident open until `validate_resolution()`; the incident's
    summary says so; the re-check on disposal is a #209 follow-up.
12. No per-spell fast path: the Book-wide flag stays the router, and a Book with a problem takes the slow lane.
13. A notch keeps both of its verdict marks; a notch and a late bind open `validation_required`; it resolves
    automatically at the version's next direct meld or manually through `validate_pending()`.

## Ticket Coverage Matrix

| Ticket | Covered by |
|---|---|
| #372 validation_flag_events | this patch, entire |
| #209 C16 | the late-bind window as an owned reason (scope 1, invariant 5) |
| #209 follow-up | the re-check on disposal (non-goal; filed there) |
| #371 change_management_itsm | incidents (P1's kind of producer), the lookup and `validate_pending` (a first slice of P2), change records (P3) |
| #342 validation_flag_stuck_up | not covered: the owner keeps the Book-wide flag (settled choice 12) |
