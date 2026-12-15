# code_description_patch: the incident lifecycle (open, refresh, convert, link, resolve)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: DevOps Control Plane (IncidentManager, Incident, IncidentRecord, DevOpsManager) and the producers
- Status: draft - written before the code; part of the one change at 0.2.8335
- Created: 2026-12-15, by a subagent of melder_0 (synaptic_python_developer, reduced onboarding); revised the same
  day to architecture_patch.md as rewritten at 2026-12-15T20:30Z and the cross-file API melder_0 fixed. Code read at
  melder 0.2.8334. Interfaces: component_patch_devops_incidents.md. The meld's producers:
  component_patch_meld_resolution_runtime.md. The Conduit's: component_patch_conduit_runtime.md.

## Trigger Justification
- A state machine over three keyed kinds (open, refresh, conversion in place, labels, resolution with a root), links
  kept symmetric across Books, a retention bound, and a listener the RiskManager calls with its lock released, on any
  thread, with the GIL off. Seven producer sites in four components call it.

## Definitions
- Lineage: the SpellIndex id, `Incident.spell_index_id` (risk_manager.py:569-581 folds a spell onto it the same way).
- Owner Book: `SpellSystemStates.owner_spellbook_id(lineage)` - every incident is pinned to it (Scope 3).
- Keyed kinds: `spell_broken` (root, error), `impacted_by_dependency` (dependent, warning), `validation_required`
  (warning). Key: (owner Book id, lineage id); at most one unresolved keyed incident per key (Invariant 4). The
  transfer's kinds are outside the key.
- Unresolved: status open, acknowledged or suppressed. Labels: acknowledged and suppressed, an agent's only acts.
- Settled: the RiskManager's announcement `(Book id, lineage, "validated")` when the lineage has no open structural,
  spell-level or root-level reason left in that Book; `(Book id, lineage, "removed")` when it leaves that Book's
  buckets (`unregister_spell`: a disposal, which unregisters before the lineage ends, spellbook.py:899-919, or a
  transfer out); `(None, lineage, "removed")` when it leaves the frame (CLEANED).
- Dependents of a root: the pairs (owner Book, lineage) of `SpellSystemStates.dependents_of((root lineage,))` - the
  reverse edges and contract consumers, read without marking (Scope 3, Settled Choice 9) - or, at a notch, of the set
  its own marking returned.

## Control Flow

### O. `IncidentManager.open_broken_spell_incident`
```text
open_broken_spell_incident(spellbook_id, spell_index_id, spell_id, spell_name, summary, root_cause_code,
                           root_cause_details, change_id | found_by, conduit_ids, dependents) -> str
  check_cleaned(); validate every argument                        # ValueError before anything changes
  now = time.time()                                               # one timestamp for the whole call
  with self._lock:
      check_cleaned()
      held = the unresolved keyed incident on (spellbook_id, spell_index_id), or None
      if held is None:                                                              # O1 open
          root = Incident(spell_broken, error, summary, root cause, change_id | found_by, conduit_ids,
                          root_ids=(spell_id,), opened_at=now); register(root)       # inc-N; key and lineage indexes
      elif held.kind is spell_broken:                                               # O2 re-detection (U6)
          held._refresh(summary, root cause, root_ids=(spell_id,), conduit_ids added, change_id only if held has
                        none, found_by only if held has none, seen_at=now)          # count + 1
          root = held
      else:                                                                         # O3 conversion in place
          if held.kind is impacted_by_dependency: unlink held and its former root, both sides
          held._convert(kind=spell_broken, severity=error, summary, root cause, root_ids=(spell_id,), conduit_ids
                        added, change_id = the call's or held's, found_by = the call's or held's, seen_at=now)
          root = held                                                               # same id, count + 1
      for (dep_book, dep_lineage) in dependents, first occurrence only, skipping the root's own key:   # O4
          dep = the unresolved keyed incident on (dep_book, dep_lineage), or None
          if dep is None:
              dep = Incident(impacted_by_dependency, warning, dependent_line(root), dep_book, dep_lineage,
                             root cause = root's, change_id | found_by = the call's, conduit_ids,
                             root_incident_id=root.id, opened_at=now)
              register(dep); root._add_dependent(dep.id)
          elif dep.kind is impacted_by_dependency:
              dep._refresh(seen_at=now)                 # count + 1; stays with the root that opened it
          # spell_broken or validation_required: left as it is and not linked (U21)
      return root.id
```
- `dependent_line(root)` is one line naming the root spell, its spell id, its Book and the root incident id, and
  saying the dependent resolves with its root.

### V. `IncidentManager.open_validation_required_incident`
```text
open_validation_required_incident(spellbook_id, spell_index_id, spell_id, spell_name, summary, change_id,
                                  conduit_ids) -> str
  check_cleaned(); validate                                         # ValueError; change_id is required
  with self._lock:
      held = the unresolved keyed incident on the key, or None
      if held is None: open validation_required (warning, change_id, root_ids=(spell_id,), no root cause)   # V1
      elif held.kind is validation_required:                                         # V2 refresh (U6)
          held._refresh(summary, root_ids=(spell_id,), change_id=the call's, conduit_ids added, seen_at=now)
          # the latest change wins: the owed check is now the version this call names (melder_0, 2026-12-15)
      else: return held.id                     # spell_broken, or impacted_by_dependency (U22): nothing changes
      return the incident's id
```

### S. `IncidentManager.on_lineage_settled` - the RiskManager's listener
```text
on_lineage_settled(spellbook_id, lineage_id, outcome)
  if self._cleaned: return                        # documented: an announcement racing teardown records nothing
  ValueError unless lineage_id is non-empty, spellbook_id is None or non-empty, and outcome is
      RiskManager.LINEAGE_SETTLED_VALIDATED with a Book id, or RiskManager.LINEAGE_SETTLED_REMOVED with or without one
  now = time.time()
  with self._lock:
      if self._cleaned: return
      chosen = [i for i in self._unresolved_ids_by_lineage.get(lineage_id, [])      # opening order
                if (outcome is REMOVED and (spellbook_id is None or i.spellbook_id == spellbook_id))  # every kind
                or (outcome is VALIDATED and i.spellbook_id == spellbook_id
                    and i.kind is not impacted_by_dependency)]
      for i in chosen: _resolve(i, resolved_by=outcome)       # resolve(); off both indexes; onto _resolved_order
      for root in chosen whose kind is spell_broken:                                # settled choice 6
          for d in root.dependent_incident_ids: if d is unresolved: _resolve(d, resolved_by="root_resolved")
      while len(self._resolved_order) > RESOLVED_RETENTION:                          # retention, oldest first
          self._incidents_by_id.pop(self._resolved_order.popleft()).cleanup()
```
- `resolved_by` records why: "validated" (a check left nothing to check in that Book - a meld, `validate_pending()`,
  `validate_resolution()`, a notch or a late bind whose checks passed), "removed" (the lineage left that Book - a
  disposal by `cleanup_spell`, a transfer out - or the frame, through `unregister_index`,
  spell_system_states.py:1300-1417; a disposal announces the Book first, so its incident is never labelled
  "validated" on the way out), or "root_resolved" (a dependent, resolved with its root; its `root_incident_id`
  names which).
- A dependent never resolves on its own lineage's "validated" (settled choice 6); it resolves with its root or when
  its own lineage leaves its Book or the frame.

### L. Labels
```text
Incident.acknowledge() / Incident.suppress()
  with self._lock:
      RuntimeError naming the incident if self._status is resolved
      self._status = acknowledged | suppressed           # idempotent; open <-> acknowledged <-> suppressed freely
```
- A label changes no index: the incident stays unresolved, keeps its key, is refreshed or converted with its label
  kept, and resolves like any other. Labels never touch a reason, a verdict or the flag (Invariant 3).

### Q. `IncidentManager.list_records`
```text
list_records(spellbook_id, status=None)
  check_cleaned(); ValueError for an empty spellbook_id; TypeError unless status is None or an IncidentStatus
  with self._lock:
      chosen = [i for i in self._incidents_by_id.values()                # opening order (dict insertion)
                if i.spellbook_id == spellbook_id and (status is None or i.status is status)]
      chosen.sort(key=rank)                             # stable: open 0, acknowledged 1, suppressed 2, resolved 3
      return tuple(i.to_record() for i in chosen)
```

### C. `IncidentManager.root_cause_of(spell, *, diagnostics=(), failure_code=None)` - static, no lock
```text
failure_code = failure_code if failure_code is not None else CAUSE_STRUCTURE_NOT_VALID   # root_cause_of(spell) works
errors = spell.validation_result_phase4.errors if that result exists else []   # spell.py:1760-1776;
                                                                    # spell_validation_result.py:93-107
if errors:                                                          # 1. the spell's own Phase-4 errors
    codes = {e.code for e in errors}
    first = the first e whose SpellbookValidationError.SUPERSEDED_BY.get(e.code) is not in codes   # sve.py:144-148
    others = the other distinct codes in issue order, superseded ones left out
    return first.code, first.message + (" (also: " + ", ".join(others) + ")" if others else "")
errs = [d for d in diagnostics if d.severity is SystemDiagnosticSeverity.ERROR]   # system_diagnostic.py:139-167
d = first of errs whose spell_id or root_id is spell.spell_id, else first of errs, else None   # 2. and 3.
if d is not None: return d.code, d.message
return failure_code, "No recorded validation error names '<name>' (spell_id <id>)."            # 4.
```
- `diagnostics` is what the conduit recorded for its resolution: `ConduitResolutionState.list_diagnostics()`
  (conduit_resolution_state.py:678-690), stored by `record_diagnostics` and replaced on every run
  (conduit_resolution_state.py:621-658; `SpellSystemStates.record_conduit_diagnostics`,
  spell_system_states.py:1694-1719). A target pass that fails hands the same list to its error
  (spellbook_creation_system.py:1778-1799); a visibility failure records its ERROR under the missing dependency's id,
  not the spell's (spellbook_creation_system.py:2631-2665) - hence step 3. Structural producers call it with the spell
  alone: a broken spell always has a Phase-4 error (compiler_phase_4.py:146-147).

### P. Producers - where each calls and what it passes
The protocol every producer follows:
1. Compute, before any call: `book` - for P5, the Book of the Meld whose full check failed at resolution, where
   that verdict and its reason live (melder_0's ruling of 2026-12-15); otherwise `owner_spellbook_id(lineage)`, or
   the producer's own Book when the registry
   records no owner - the reported spell's own Book at the meld, the Book of the window or the notch in the
   Spellbook, the source Book at a transfer (P6). A missing owner record must never lose the incident; step 3 settles
   one whose lineage has nothing pending (melder_0's ruling of 2026-12-15, as component_patch_spellbook_core.md D0;
   this replaced "None: open nothing"). The dependent pairs: for each `i` in `dependents_of((lineage,))` (P2: the
   set its marking returned), sorted, the pair `(owner_spellbook_id(i) or book, i)` kept only when
   `risk_manager.lineage_has_open_reason(<that Book>, i)` is True - so an unaffected consumer, such as a contract
   consumer that still resolves another provider, is never named (Scope 3); the root cause from `root_cause_of`.
2. Open (O or V).
3. Post-open check (U4, adopted): `if not risk_manager.lineage_has_open_reason(book, lineage):
   incident_manager.on_lineage_settled(book, lineage, LINEAGE_SETTLED_VALIDATED)` - a settlement announced between
   the producer's check and its open is applied here, so every open incident keeps an open reason (Invariant 2).
4. Failure (U15; Invariant 9): steps 1-3 sit in one documented best-effort broad `except` per producer. A producer
   that raises its own error adds the failure to it as a note ("The incident for '<Name>' (spell_id <id>) could not
   be recorded: <type>: <message>"; the transfer keeps its per-kind lines, transfer_of_ownership.py:2563-2567); one
   that raises nothing logs it at ERROR with exc_info through its own logger. Either way it then raises or returns
   exactly what it does today (Scope 7).

- P1 Late bind (Spellbook Core's call site, `_compile_committed_late_binds`, spellbook.py:6405-6463 as that patch
  reworks it). For each late-bound spell that is broken: `open_broken_spell_incident(spellbook_id=book,
  spell_index_id, spell_id, spell_name, summary=<one line per spell>, root cause = root_cause_of(spell),
  change_id=window.window_id, found_by=None, conduit_ids=(the Book's root conduit id,), dependents=<the filtered
  pairs>)`. For each that passed:
  `open_validation_required_incident(spellbook_id=book, ..., change_id=window.window_id, conduit_ids=(...))`. When a
  spell is broken the compile raises (notes); when none is, it logs.
- P2 Notch (Spellbook Core's call site, `_notch_spell`, spellbook.py:4306-4477), after the guarded section and the
  journal: a broken version - `open_broken_spell_incident(..., summary=_notch_broken_line(spell, restored),
  change_id=<the change_id Conduit.notch_spell passes>, found_by=None, dependents=<the filtered pairs of the set
  mark_dependents_for_revalidation returned in _apply_notch, spellbook.py:4642>)`, with notes on the returned report;
  a version that passed, or one notched with `validate=False` (its summary says no check ran) -
  `open_validation_required_incident(..., change_id=...)`, a failure logged. An aborted window opens nothing (U23).
  Neither P1 nor P2 opens `validation_required` for a version bound resolvable=False (U24).
- P3 Meld gate, the spell's own structural rerun (meld.py:1033-1046); P4 meld gate, a dependency's refresh
  (meld.py:1734-1799, the melded consumer added to the pairs); P5 a full check failing at resolution, in the gate
  (meld.py:1384-1394) and in the deferred lane (meld.py:1142-1146, 1190-1212; U25 settled), except when every ERROR
  diagnostic naming the target restates a broken dependency (C4 settled):
  component_patch_meld_resolution_runtime.md. All three pass `found_by="meld"`, no change id,
  `conduit_ids=(the meld's conduit id,)`, and raise their error with a first line naming the incident.
- P6 Transfer, `TransferOfOwnership._record_incident` (transfer_of_ownership.py:2490-2585): its two `create_incident`
  calls keep their kinds, severities, summaries and details, and add `spellbook_id` (the lineage's owner Book after
  the rollback; the source conduit's Book when the registry has none), `spell_index_id` as today,
  `conduit_ids=(source, target)`, `change_id` = the TRANSFER_OWNERSHIP request id (`execute()` runs inside that
  transaction, conduit.py:4638-4658, so it is the active root request, transaction_mediator.py:1005-1013), and the
  root cause (`type(exc).__name__`, `str(exc)`); then the post-open check. The reminder's `except Exception: pass`
  (2584-2585) becomes the note the first call uses (2563-2567).
- P7 `Conduit.validate_resolution()`: component_patch_conduit_runtime.md - one `open_broken_spell_incident` per
  spell of the structural run's error, `found_by="validate_resolution"`, then the same error re-raised.

### W. Wiring and teardown (DevOpsManager)
```text
__init__: ... self._risk_manager = RiskManager(...)
          self._risk_manager.add_lineage_settled_listener(self._incident_manager.on_lineage_settled)
          spell_system_states.set_risk_manager(self._risk_manager)
cleanup:  unchanged order (incident, change control, risk, ...; dev_ops_manager.py:201-206); the RiskManager's
          cleanup deletes its listeners; an announcement landing after the incident step returns at S's first line
```

### A. Automatic mode - no producer runs (Invariant 7)
- P1: after an automatic conjure bind and scan are refused (`_bind_family_disabled_for_current_posture`,
  spellbook.py:4174-4196). P2: `Conduit.notch_spell` refuses a non-dynamic conduit (conduit.py:6192-6200). P6:
  transfers are dynamic only (conduit.py:4620-4621; conduit_ward.py:3925-3926).
- P3-P5: open nothing unless the Meld is dynamic (`self._dynamic_environment`, meld.py:292); also unreachable by
  reading, since nothing re-gates a lineage after an automatic conjure (U13).
- P7: opens nothing unless the conduit is dynamic (`__dynamic_environment__`, conduit.py:299).
- Conjure opens nothing in either mode: it stays strict (Scope 6, Settled Choice 3).

## Edge and Error Semantics
- A lineage that resolved and breaks again opens a new incident with a new id; resolved incidents are never
  refreshed, converted, relabelled or linked.
- A transfer out resolves the old owner Book's incidents for the lineage `removed`; the lineage's next failing check
  opens a new incident in its new owner Book.
- A root's dependent list keeps every dependent it opened, resolved ones included, minus any that converted.
- An unresolved dependent always has an unresolved root: a root resolves its dependents with it, and retention
  drops only resolved incidents.
- Argument errors raise before the lock is taken; nothing is half-recorded.
- Times are wall-clock seconds (`time.time()`, as compiler_phase_4.py:164 records validation); ordering uses the
  opening order, never a time.

## Invariants and Idempotency
1. At most one unresolved keyed incident per (owner Book, lineage); a re-detection refreshes it; a failed check
   converts `validation_required` or `impacted_by_dependency` into `spell_broken` in place (Invariant 4).
2. A dependent's `root_incident_id` names a root whose list holds it, and a root's list holds only incidents that
   point at it, while both are retained (O3 and O4 keep both sides in one locked section).
3. An incident becomes resolved once, by S; a resolved incident takes no label.
4. Only melder opens and resolves; meld never reads an incident; the warm meld path writes nothing.
5. Unresolved incidents are never dropped; resolved ones beyond 256 per frame are dropped oldest first and cleaned.
6. Idempotent: an identical open refreshes; a repeated announcement is a no-op; labels repeat harmlessly; cleanup
   runs once.
7. The IncidentManager's lock is a leaf (component_patch_devops_incidents.md, section 1).

## Explicit Non-Goals
- No persistence, no per-spell fast path (#342, Settled Choice 12), no agent-facing acknowledge or suppress verb:
  labels stay on the internal `Incident`.
- No incident at conjure (Scope 6), at the gate's hard blocks of an already invalid lineage or verdict
  (meld.py:1319-1327, 1361-1366, 1377-1382: they rerun nothing), or for a lineage left gated rather than broken (a
  missing SpellContract provider, REQUIRED_HOLE and UNRESOLVED_INPUT are warnings,
  contract_provider_presence_strategy.py:230-231, required_holes_strategy.py:125-126, 227-228).
- No SpellSystemStates write: `SpellState.has_open_incident` and `incident_opened` / `incident_resolved` keep no
  producer (spell_state.py:99; spell_state_change_reason.py:91-92).

## Validation Focus Points
Every run with the GIL off (`-X gil=0`).
- The owner's example through a notch: one root and its dependents, each on its own Book, with the notch's change
  id; a notch back settles the root and resolves every dependent with it.
- A passing late bind and a passing notch open `validation_required`; a direct meld's passing full check, or
  `validate_pending()`, settles it; a failing one converts it into `spell_broken` with the same change id.
- A broken late bind opens `spell_broken` and holds the flag; a `cleanup_spell` of the lineage resolves it `removed`.
- `validate_resolution()` finding a broken spell opens its root with found_by "validate_resolution" and re-raises.
- A failed transfer records its incidents with the new fields.
- The post-open check: a lineage settled between the pin and the open ends resolved.

## Conflicts and Unknowns
- C4 P5 converts a dependent into a `spell_broken` root when its full check fails only because its root is still
  broken: Phase 6 reports `broken_spell_in_dag` with the broken root as `spell_id` and the dependent as `root_id`
  (broken_spell_in_dag_strategy.py:82-106), so the dependent's resolution verdict fails while its own structure is
  sound. Scope 3 keeps such a spell a dependent ("broken only because a spell it depends on is broken"). The same
  holds for a `validation_required` dependent (U21). Settled by melder_0 (2026-12-15), within settled choice 6 (a
  dependent becomes a root only when its own check fails): P5 opens nothing for a target whose ERROR diagnostics
  naming it are all restating codes (`broken_spell_in_dag`, `root_not_viable`, spellbook_validation_error.py:142);
  the broken dependency's own incident explains it.
- C5 (known limit) The filter checks a dependent's open reason when it opens. A dependent does not resolve on its own
  "validated" (Settled Choice 6), so one whose reasons later close in its own Book - for example one that no longer
  depends on a still-broken root - stays open, with no open reason there, until its root resolves or its lineage
  leaves its Book or the frame.
- U21 A dependent key holding `validation_required` is left as it is and not linked (no kind fits both); with C4
  settled its full check failing only on the broken root converts nothing, so it stays `validation_required` until
  its root is fixed and its own full check passes.
- U22 `open_validation_required_incident` on a key holding `impacted_by_dependency` changes nothing; the fixed API
  names only `spell_broken`.
- U23 Settled by melder_0 (2026-12-15): `notch_spell(validate=False)` runs no Phases 1-4 and still owes its full
  check, so it opens `validation_required` with the NOTCH change id and a summary saying no check ran (Scope 3 as
  amended; component_patch_spellbook_core.md, D2).
- U24 Settled by melder_0 (2026-12-15): a version bound resolvable=False owes no full check and its unknown verdict
  never closes (risk_manager.py:159-166), so P1 and P2 open no `validation_required` for it and `validate_pending()`
  skips it.
- U25 Settled by melder_0 (2026-12-15): a full check that fails in the deferred lane - the own target pass
  (meld.py:1142-1146, 1190-1212) or the pass's own raise (spellbook_creation_system.py:1786-1799) reached from there -
  is a P5 site, so a `validation_required` version whose check runs there converts like one checked in the gate.
- Known limit, the automatic path's gap (component_patch_meld_resolution_runtime.md): a notched version with no
  Phase-5 root blueprint of its own, whose spell-level verdict a consumer's target pass stamped valid
  (spell_system_validation_system.py:247-255) and which the dependency flagging skipped
  (spellbook_creation_system.py:1932-1944, 1962-1977), never has the root-level verdict the notch gated
  (spellbook.py:4700-4704) published again by a direct meld - the gate returns at meld.py:1358-1359, the deferred
  lane at 1119-1130 - so its lineage never settles and its `validation_required` incident stays open until
  `validate_pending()`, whose full target pass runs whatever the verdicts read.
- U13 P3-P5's unreachability in automatic mode is by reading; the dynamic check makes it hold by construction.
- Reconciled, not a conflict: `validate_resolution()`'s resolution run raises no SpellbookValidationError
  (spellbook.py:9673-9700; spellbook_creation_system.py:1664-1726; the creation system's raises are at 611, 1794
  and 2271, grep), so P7 has only the structural run, as Scope 7 says.
