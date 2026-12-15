# component_patch: Transaction Admission Plane (a change record at every root end; cleanup_spell's record)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: Transaction Admission Plane - `TransactionMediator`
  (src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py), and
  the two producer-side edits it needs in src/melder/aether/conduit/conduit.py: the notch's transaction metadata and
  `Conduit.cleanup_spell`'s own record
- Created: 2026-12-15, written before the code; code read at melder 0.2.8334 (codex_features2)
- Revised: 2026-12-15, to architecture_patch.md as rewritten at 20:30Z: invariant 6 covers every root transaction
  that ends; `cleanup_spell`'s record and the notch's `change_reason` stay specified here (the conduit runtime patch
  points here); `validate_pending()` writes no record.
- Version: part of the one change at 0.2.8335 (architecture_patch.md, Metadata)
- Companion: component_patch_devops_control_plane.md (`ChangeRecord`, the ChangeControlManager's queue,
  `record_change`, `list_change_records`).
- Path abbreviations (under src/melder/aether/):
  - `tm` aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py
  - `txm` aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_manager.py
  - `ses` aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_session.py
  - `req` aetheric_frame/dev_ops/change_control_manager/transaction_request/transaction_request.py
  - `stg` aetheric_frame/dev_ops/change_control_manager/orchestrator/staged_mutation.py
  - `ccm` aetheric_frame/dev_ops/change_control_manager/change_control_manager.py
  - `dvi` aetheric_frame/dev_ops/devops_identity.py; `dom` aetheric_frame/dev_ops/dev_ops_manager.py
  - `cd` conduit/conduit.py; `sb` spellbook/spellbook.py; `spell` spellbook/spell.py
  - "the map": context_compass/artifacts/validation_flag_events_20261215/flag_paths_map_0_2_8334.md; "design
    notes": design_notes.md beside it

## Before (0.2.8334, as read)
- Every root transaction ends in `_finalize_root_session` (tm:1051-1099), run on the root leave by the two close
  primitives (tm:893-903, 928-938), which then unregister the session under the mediator lock. Its exits:
  - abort-only at entry: abort pipeline, `mark_aborted`, orchestrator abort, return (tm:1067-1075);
  - commit: `mark_committing`, commit pipeline, the strategy's commit delta, orchestrator commit, `mark_committed`
    (tm:1077-1097);
  - commit failure: `mark_abort_only`, abort pipeline, `mark_aborted`, orchestrator abort, re-raise (tm:1086-1095);
  - in every case the strategy's `on_end` runs in the `finally`, exactly once; its error propagates, chained over an
    error already in flight (tm:1098-1142).
- Nothing records the change. `ChangeControlManager.commit_request` and `abort_request` (ccm:1102-1166) end a request
  without a session; no src code calls them (grep).
- What the session carries: the frozen request - `request_id`, `request_type`, `created_at`, `initiator_conduit_id`,
  `spellbook_id`, `conduit_ids`, scope keys, binding and contract keys, `metadata` (req:214-225; built at
  txm:244-277); the frozen staged mutation, whose `metadata` merges every join's metadata (stg:88-97, 163-214;
  tm:1283-1312); the submitter identity, Optional (ses:113-165, 230-236) - None only for a `begin_frame` session
  (tm:377-383), and no src code calls `begin_frame` (grep); the status and failure reason (ses:90-94, 247-263,
  353-407).
- The mediator reaches its owner only through injected callables: `admit_request_fn` (tm:144, 162-166, 215), which
  the ChangeControlManager passes as its bound `admit_request` (ccm:224-235).
- The notch's metadata (cd:6213-6237) holds `origin_surface`, `spellbook_id`, `owner_conduit_id`, `spell_index_id`,
  `spell_id`, `binding_key`, the gate facade and the linked root ids; `change_reason` goes only to `_notch_spell`
  (cd:6279-6285). `notch_spell` is the only Conduit verb that takes a `change_reason` (cd:6072, grep).
- `cleanup_spell` takes no transaction (cd:6793-6795): the frame and posture checks (cd:6842-6858), the target's
  resolution (cd:6861), the Book's locked disposal (cd:6870) and the destroy emission (cd:6873-6874).
- Checks take no transaction: `validate_resolution` runs phases only (cd:7268-7305); the meld gate (the map, B6).

## After
### TransactionMediator
- New constructor keyword `record_change_fn: Optional[Callable[[ChangeRecord], None]] = None`, stored as
  `_record_change` (added to `__slots__`, tm:119-133) and deleted in `cleanup` beside `_admit_request` (tm:258). None
  writes nothing - the unit-test posture `admit_request_fn` already has (tm:162-166).
- `_finalize_root_session` writes one record on every exit path, after `on_end`:
```text
_finalize_root_session(session)
    outcome = ChangeRecord.OUTCOME_FAILED                    # NEW: holds until a branch completes
    try:
        if session.status == STATUS_ABORT_ONLY:
            run_abort_pipeline; mark_aborted; orchestrator.abort_request          # as now
            outcome = ChangeRecord.OUTCOME_ABORTED           # NEW
            return
        mark_committing
        try:
            run_commit_pipeline; _apply_strategy_commit_delta; orchestrator.commit_request    # as now
        except Exception:
            mark_abort_only; run_abort_pipeline; mark_aborted; orchestrator.abort_request; raise   # as now
        else:
            mark_committed
            outcome = ChangeRecord.OUTCOME_COMMITTED         # NEW
    finally:
        try:
            _dispatch_strategy_on_end(session)               # as now: exactly once per root end
        finally:
            _write_change_record(session, outcome)           # NEW: runs even when on_end raises

_write_change_record(session, outcome)                       # NEW
    if self._record_change is None: return
    self._record_change(_change_record_for(session, outcome))

_change_record_for(session, outcome) -> ChangeRecord         # NEW; reads the session only
    request = session.request; metadata = session.staged.metadata; identity = session.submitter_identity
    ChangeRecord(
        change_id=request.request_id,
        change_type=_normalize_transaction_name(request.request_type),       # tm:1381-1401: "bind", "notch", ...
        initiator_kind=identity.owner_kind if identity is not None else None,     # dvi:179-199
        initiator_id=identity.owner_id if identity is not None else None,
        spellbook_id=request.spellbook_id,
        conduit_ids=request.conduit_ids,                     # a tuple already (txm:270)
        spell_id=_metadata_text(metadata, "spell_id"),
        spell_index_id=_metadata_text(metadata, "spell_index_id") or _metadata_text(metadata, "index_id"),
        why=_metadata_text(metadata, "change_reason"),
        outcome=outcome,
        recorded_at=time.time())

_metadata_text(metadata, key) -> Optional[str]               # NEW static helper
    the value when it is a str that is not empty, else None  # metadata values are Any (req:225, stg:97)
```
The outcomes:

| Exit | Outcome |
|---|---|
| the orchestrator committed the request | `committed` |
| the session ended abort-only and its rollback completed (a caller's `success=False`, a failed nested frame, a failed `on_start`, tm:1453-1466) | `aborted` |
| the commit pipeline, the strategy delta or the orchestrator commit raised, and the session was rolled back | `failed` |
| the abort path itself raised | `failed` |
| `on_end` raised after a commit | `committed` (the change stands; the `on_end` error propagates as today) |

- Index ids reach the metadata under two names: `spell_index_id` (the notch, cd:6217) and `index_id` (the contract
  verbs, cd:7653-7659); the record reads the first, then the second.
- Docstrings: the class (the record at every root end), `__init__` (the new keyword), `_finalize_root_session`'s
  Contract (the record, after `on_end`, on every exit path, and its outcome), and the two new helpers.
### ChangeControlManager wiring
- `__init__` passes `record_change_fn=self.record_change` to the mediator (ccm:224-235), after the queue exists
  (component_patch_devops_control_plane.md).
### Conduit.notch_spell
- Its transaction metadata (cd:6213-6237) gains `"change_reason": str(change_reason)` - the record's `why`.
  `SpellStateChangeReason` is a StrEnum, so `str` gives its value. Nothing else in the notch changes.
### Conduit.cleanup_spell
```text
cleanup_spell(*, spell=None, spell_id=None)
    checks as now (cd:6842-6858)                             # a refused call writes no record
    spell = self._resolve_spell_to_move(...)                 # as now; a refused argument writes no record
    ward = self._spellbook._conduit._conduit_ward            # as now
    operation_id = "op-" + uuid.uuid4().hex                  # NEW (request ids are "tx-" + uuid4 hex, txm:248)
    outcome = ChangeRecord.OUTCOME_FAILED
    destroyed_index_id = None
    try:
        destroyed_index_id = self._spellbook._dispose_spell(spell, release_contracts=ward._emit_spell_disposed)
        if destroyed_index_id is not None:
            ward._emit_index_destroy(destroyed_index_id, ())                      # as now
        outcome = ChangeRecord.OUTCOME_COMMITTED
    finally:
        self._record_cleanup_change(operation_id, spell.spell_id, destroyed_index_id, outcome)   # NEW

_record_cleanup_change(operation_id, spell_id, destroyed_index_id, outcome)   # NEW private helper
    identity = self._transaction_identity                    # Optional: None on a lesser conduit (cd:331, 545-571)
    record = ChangeRecord(change_id=operation_id, change_type=ChangeRecord.TYPE_CLEANUP_SPELL,
                          initiator_kind=identity.owner_kind if identity is not None else None,
                          initiator_id=identity.owner_id if identity is not None else None,
                          spellbook_id=self._spellbook._id, conduit_ids=(self._id,),
                          spell_id=spell_id, spell_index_id=destroyed_index_id, why=None,
                          outcome=outcome, recorded_at=time.time())
    self._aetheric_frame.dev_ops_manager.change_control_manager.record_change(record)
                                                             # the conduit reaches DevOps so at cd:6225-6227;
                                                             # the property: dom:237-251
```
- `spell.spell_id` stays readable after the Spell's cleanup (spell:488, 699-701), so it is read after the disposal.
- The index id is recorded only when the disposal destroyed the index (cd:6870): the docstring forbids reading the
  spell's index before the Book's decision (cd:6774-6781, 6865-6869), and after the disposal the spell is cleaned.
- Docstring: Contract (one record per call that reached the disposal, its outcome, the operation id) and Raises (a
  record-write error after the disposal).

## Interface Deltas
- Public (user-facing): none. `Conduit.notch_spell` and `cleanup_spell` keep their signatures, returns and errors;
  a record-write failure is the only new raise (below).
- `TransactionMediator.__init__(..., record_change_fn: Optional[Callable[[ChangeRecord], None]] = None, ...)`,
  keyword-only like its neighbours; existing constructions are unchanged in form.
- Internal: `TransactionMediator._write_change_record`, `_change_record_for`, `_metadata_text`;
  `Conduit._record_cleanup_change`.
- Producers may read the change id of the window they run in through `get_active_request()` (tm:1005-1013) - for
  the incidents' patch; not decided here.

## State and Failure Deltas
- New mediator field `_record_change` (borrowed callable, deleted at cleanup). No other state.
- A record-write failure (the ChangeControlManager cleaned, a malformed record) propagates. It runs after `on_end`,
  so it never skips the strategy's reopen; with an error already in flight it chains over it, as `on_end` does
  (tm:1116-1119). The mediator holds no logger (tm:119-133), and a silent loss would break invariant 6.
- The transaction's own outcome is unchanged: the record is written after the commit or the abort completed.
- `cleanup_spell`: one record per call that reached `_dispose_spell` - `committed` when the disposal and any destroy
  emission returned; `failed` when either raised, the error propagating unchanged (a refusal inside `_dispose_spell`,
  cd:6816-6819, is a failed attempt). Calls refused before the target resolved write none, as a transaction refused
  at admission writes none.
- No record: a refused admission (no session: `_admit_with_scope_wait` raises before the session exists,
  tm:1198-1268, 521-548); a check; the late bind's post-commit compile and window end, which run after the session
  ended (the map, B6); a session that never ends - abandoned at the mediator's cleanup (tm:243-251), or admitted
  but never built (an error between tm:521 and tm:548) - which invariant 6, covering every root transaction that
  ends, does not ask for.
- `Conduit.validate_pending()` (new; the conduit runtime patch) writes no record: it is a check (architecture_patch.md,
  scope 5, invariant 6). It must therefore run no mediator transaction, as `validate_resolution()` runs none
  (cd:7268-7305) - a root transaction it started would leave a record at its end.
- Neither writer reads the frame's mode. An automatic frame then records its binds and its conjure and nothing after,
  because its mutation verbs are refused after conjure (design notes, section 4.12; melder_0's reading, not re-read
  here).

## Dependency and Ordering
- After the queue and `ChangeRecord` (component_patch_devops_control_plane.md), in the same change.
- Inside `_finalize_root_session`: the outcome is fixed by the branch; `on_end`, then the record; then the close
  primitive unregisters the session (tm:896-902, 931-937).
- The record write takes only the queue's leaf lock (no mediator lock is held at that point, tm:896-902).

## Validation Expectations
- Failing first, every run with the GIL off: `.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`; read only
  failures; nothing is run or reported with the GIL on (settled choice 5).
- New, tests/unit/melder/aether/dev_ops/change_control_manager/test_transaction_mediator_change_records.py, with a
  recording `record_change_fn` and the existing mediator fixtures:
  - a committed root writes one record whose fields come from the request, the staged metadata and the identity;
  - `success=False` -> `aborted`; a raising commit validator -> `failed`, the error propagates, one record;
  - a raising `on_end` after a commit -> one `committed` record and the `on_end` error;
  - a raising abort pipeline -> `failed`;
  - nested joins write one record, at the root leave; a non-waitable denial writes none;
  - `record_change_fn=None` writes nothing; a `begin_frame` session records no initiator;
  - a raising `record_change_fn` propagates after `on_end` ran once, and chains over a commit failure in flight;
  - metadata values that are not non-empty strings give None; `index_id` is read when `spell_index_id` is absent.
- Conduit unit tests: the notch's metadata carries `change_reason` and its record's `why` equals it; `cleanup_spell`
  writes one `cleanup_spell` record (`op-` id, spell id, Book, conduit; index id only when destroyed), `failed` when
  `_dispose_spell` raises (its error unchanged), none for an automatic frame, a refused posture or a bad argument; a
  lesser conduit's record has no initiator.
- Integration (real dynamic frame): a bind window, a conjure, a notch with a reason, an aborted notch and a
  `cleanup_spell` leave records in order with the expected types and outcomes; a meld, `validate_resolution()` and
  `validate_pending()` add none; an automatic frame records only its binds and its conjure; 300 changes keep the
  last 256.
- GIL off: root ends on 8 threads over disjoint scopes leave one record each.
- Existing mediator and conduit suites pass unchanged (the new keyword has a default).

## CONFLICT and UNKNOWN
- Settled by the owner (architecture_patch.md, 20:30Z): CONFLICT 5 - invariant 6 now reads "every root transaction
  that ends"; CONFLICT 6 - `cleanup_spell`'s record and the notch's `change_reason` metadata stay specified here, and
  the conduit runtime patch points to this file (architecture_patch.md, Changed-Components Matrix).
- UNKNOWN 8: index and spell ids under other metadata names than the two read (cd:6213-6237, 7653-7659) - the other
  verbs' keys were located by grep only (cd:4763-4764, 6607-6608, 6712-6713, 7750; conduit/conduit_cluster.py:404).
- UNKNOWN 9: the identity is read live at the root end (dvi:179-199); one cleaned before its root ends
  (dvi:171-172) would raise in the record write. `_dispatch_strategy_on_end` already reads the same identity there
  (tm:1128-1142).

## Choices made here, to confirm
1. The record is written after `on_end`, in a nested `finally`, so a record failure never skips `on_end`.
2. A record-write failure propagates (no logger in the mediator) rather than being logged.
3. `cleanup_spell` records only once its target resolved, and any raise from the disposal path is `failed`; it has no
   `aborted` outcome.
4. `why` comes only from the notch, the one verb with a `change_reason`.
5. The initiator is read from the live identity, as `on_end` reads it, not from the metadata's `transaction_identity`
   snapshot.
