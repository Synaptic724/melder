# code_description_patch: the late-bind window, held per window (C16 of #209)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: Spellbook Core - the bind window: `Spellbook.begin_transaction` and `end_transaction` (their bind
  branches and the untyped end), `bind` (the late bind), `_stage_spell_for_structural_phases`,
  `_try_update_staged_binding_keys`, `_finish_bind_window`, `_compile_committed_late_binds`, `_end_bind_window`,
  `_set_spellbook_validation_required` (src/melder/aether/spellbook/spellbook.py), and the new `BindWindow`
  (src/melder/aether/spellbook/bind_window.py).
- Created: 2026-12-15; revised the same day to architecture_patch.md as rewritten at 2026-12-15T20:30Z. Code read:
  melder 0.2.8334 (codex_features2 at b420f7a41). Version: one change, 0.2.8335.
- Conforms to architecture_patch.md (scope 1 and 8; invariant 5; settled choice 7) and component_patch_spellbook_core.md
  (sections A, B, C and D1; Evidence P0 and P3). The RiskManager calls are the fixed ones:
  `open_window_reason(conduit_id: str, window_id: str) -> None` and `close_window_reason(conduit_id: str, window_id:
  str) -> None`, idempotent, each writing the Book's flag under the RiskManager's lock; `refresh_spellbook_flag` is
  removed.

## Trigger Justification
- Concurrency and state ownership change. The window's state moves from three Book-level lists, reset by every
  window's start and read by every window's end, to one record per window keyed by its request id; its hold on the
  flag moves from a pin the Book's setter reads to a reason the RiskManager owns. C16 is a lifecycle defect: two
  windows that never overlap still meet in the gap between the first one's session end and its last step
  (spellbook.py:6099-6122, after transaction_mediator.py:893-903), and there they share the lists (Evidence P0 of the
  component patch). The fix is a lifecycle contract, written here, with the untyped end that used to skip it.

## Lifecycle
- A window is a root bind session of this Book: from `begin_transaction("bind")` on a thread with no bind session for
  the Book, to its outermost end on that thread - `end_transaction("bind")`, or an untyped `end_transaction()` while
  it is the thread's innermost session. Its id is the session's `request.request_id`. Joins - a nested bind, scan's
  binds, any bind inside a bind window on the same thread - add frames to the same session
  (transaction_mediator.py:1414-1424; spellbook.py:7390-7396), so they are the same window.
- States of its record: none -> OPEN (in `_bind_windows`, from the start) -> FINISHING (popped at the outermost end;
  the compile, its incidents and the end run on the owner thread) -> gone (`cleanup()` done).
- Its reason is open from its first late bind to its end, and only after conjure. Each late-bound spell's mark is on
  from its `register_index` to its window's end, or until `cleanup_spell` unregisters its lineage first.
- Only the owner thread touches a record: only that thread can end the session (transaction_mediator.py:875-879) and
  joins are same-thread. `_bind_windows` itself is read and written under the Book lock, one short section each.
- Conjure never runs inside a window, so `_conjured` is constant across one: conjure claims the Book EXCLUSIVE and a
  window holds it INTENT (bind_transaction_strategy.py:181-186, 284-288; spellbook.py:9460-9462, 9477-9481) - by
  reading.

## Control Flow
```text
Spellbook.begin_transaction("bind", ...)                               # bind branch, spellbook.py:5974-6009
    posture check; bind metadata                                        # as now
    existing = mediator.get_session_for_identity(identity, BIND)        # this thread only, as now
    session = mediator.start_transaction(identity, BIND, metadata)      # NEW: the returned session is kept
    if existing is None:                                                # the root start on this thread, as now
        window_id = session.request.request_id                         # NEW (was _prepare_bind_transaction_state)
        with self._lock: self._bind_windows[window_id] = BindWindow(window_id)
    # a join creates nothing: its binds land in the outer window

Spellbook._current_bind_window() -> BindWindow                         # NEW private helper
    session = mediator.get_session_for_identity(identity, BIND)        # outside the Book lock
    if session is None: raise RuntimeError(...)                         # bind always runs inside transaction("bind")
    with self._lock: window = self._bind_windows.get(session.request.request_id)
    if window is None: raise RuntimeError(...)                          # names the request id: a Melder defect
    return window

Spellbook.bind(...)            # inside `with self.transaction("bind")`, after claim_lookup (7460-7461)
    late_bind_thread_id = None
    if self._conjured and self._conduit is not None:                   # a late bind
        window = self._current_bind_window()
        window.record_late_bind(new_spell.spell_id)                    # NEW (was the Book list, 7471-7472)
        risk_manager.open_window_reason(self._conduit._id, window.window_id)   # NEW (was the flag write, 7473)
        late_bind_thread_id = threading.get_ident()
    self._spell_system_states.register_index(..., late_bind_thread_id=late_bind_thread_id)   # as now (7475-7481)
    publish the Book maps under the Book lock                           # as now (7489-7493)
    ... _register_spell_with_risk_manager (7548-7552) as now ...
    self._stage_spell_for_structural_phases(new_spell)                 # the current window (7553)

Spellbook._stage_spell_for_structural_phases(spell)
    self._current_bind_window().stage(spell)                           # NEW (was the two Book lists, 6550-6553)
    self._try_update_staged_binding_keys()

Spellbook._try_update_staged_binding_keys()
    session = mediator.get_session_for_identity(identity, BIND)        # as now (6581-6584)
    if session is None: return                                          # as now: no window, nothing to push
    with self._lock: staged = <the record of session.request.request_id>'s staged spells   # NEW (was the Book list)
    keys = the staged spells' keys, de-duplicated in order               # as now (6589-6596)
    if keys: mediator.update_transaction_for_identity(identity, BIND, binding_keys=keys)    # as now (6597-6601)

Spellbook.end_transaction(transaction_type=None, *, success=True)      # spellbook.py:6087-6141
    bind_session = mediator.get_session_for_identity(identity, BIND)   # as now (6089-6092)
    is_bind = transaction_type is not None and token(transaction_type) == "bind" and bind_session is not None
    if transaction_type is None and bind_session is not None:          # NEW: the untyped end (settled choice 7)
        active = mediator.get_active_session()                          # the top of this thread's stack
        is_bind = active is not None and active.request.request_id == bind_session.request.request_id
    typed mismatch check as now (6093-6098)
    if is_bind:                                                         # the bind branch, as now (6099-6122)
        window_id = bind_session.request.request_id                    # NEW: read before the end, which can raise
        committed = False
        try:
            ended = mediator.end_transaction_for_identity(identity, BIND)   # success from the in-flight exception
            committed = ended.status == TransactionSession.STATUS_COMMITTED  # as now
        finally:
            if mediator.get_session_for_identity(identity, BIND) is None:   # the outermost end, as now
                self._finish_bind_window(window_id, committed)        # NEW argument
        return
    any other end: the innermost request, as now (6123-6141)

Spellbook._finish_bind_window(window_id, committed)                    # was 6369-6403
    with self._lock: window = self._bind_windows.pop(window_id, None)  # NEW: once, before anything can raise
    if window is None: raise RuntimeError(...)                          # a Melder defect
    try:
        if committed: self._compile_committed_late_binds(window)       # may raise SpellbookValidationError
    finally:
        self._end_bind_window(window)

Spellbook._compile_committed_late_binds(window)                        # was 6405-6463
    with self._lock:                                                    # as now: the identity check reads Book maps
        late_bound = [spell for spell in window.staged_spells
                      if spell.spell_id in <set of window.late_bind_spell_ids>
                      and self._spells_by_id.get(spell.spell_id) is spell]
    if not late_bound: return                                           # as now (a pre-conjure window returns here)
    run Phases 1-4 on those with no Phase-4 result; keep a SpellbookValidationError as compile_error   # as now
    broken = [spell for spell in late_bound if its Phase-4 result exists and spell.is_broken]         # as now
    if not broken and compile_error is not None: raise compile_error   # as now; not expected, opens nothing
    clean = [spell for spell in late_bound if its Phase-4 result exists and not spell.is_broken]      # NEW
    error = SpellbookValidationError(broken, preface=_late_bind_broken_line(broken)) if broken else None
    failures = []                                                       # NEW: the incidents (component patch, D1)
    for spell in broken:  open_broken_spell_incident(change_id=window.window_id, root cause, dependents_of pairs)
                          + the race check; a failure of any of it is kept in failures
    for spell in clean:   open_validation_required_incident(change_id=window.window_id) + the race check; likewise
    if error is not None:
        each failure becomes error.add_note("The incident for '<Name>' (spell_id <id>) could not be recorded: ...")
        raise error from compile_error                                  # as now
    each failure is logged at ERROR with exc_info                       # nothing raised: best-effort, documented

Spellbook._end_bind_window(window)                                     # was 6308-6367; runs in the finally above
    marked = list(window.late_bind_spell_ids)
    if marked:                                                          # only a late-binding window holds marks
        try: self._spell_system_states.clear_late_bind_marks(marked)   # this window's own ids only
        except Exception as error: log at ERROR                         # documented best-effort, as now (6346-6353)
        try: risk_manager.close_window_reason(self._conduit._id, window.window_id)   # NEW (was refresh_spellbook_flag)
        except Exception as error: log at ERROR                         # documented best-effort, as the refresh was
    window.cleanup()                                                    # NEW: idempotent; clears and deletes fields

Spellbook._set_spellbook_validation_required(required)                 # was 8105-8133
    self._spellbook_validation_required = bool(required)               # NEW: no pin; only the RiskManager calls it

BindWindow                                                             # NEW, a slotted Cleanable
    window_id: str
    late_bind_spell_ids: the window's late-bound spell ids, in bind order (record_late_bind appends)
    staged_spells: the spells the window staged, in bind order (stage appends; borrowed, never cleaned here)
    cleanup(): returns when cleaned; clears both lists, deletes the three fields, marks cleaned
```
`risk_manager` above is the frame's RiskManager reached directly, not through `_get_risk_manager()`, which returns
None on any error (spellbook.py:8093-8103): at the open a failure must raise, at the end it must be logged, and
neither may pass silently. The incident calls, their arguments, the pins, the dependents and the race check are the
component patch's D0 and D1.

## Edge and Error Semantics
- C16, the gap. Window A's session has ended; thread B starts window B before A's `_finish_bind_window` pops A's
  record, or after: B's start creates B's record under B's request id and touches no other record; B's late binds
  record into B, open B's reason and mark B's spells; B's end pops B's record, compiles B's late binds, opens their
  incidents with B's request id, clears B's marks and closes B's reason. A then compiles Alpha, opens its incident with
  A's request id, clears Alpha's mark and closes A's reason. Nothing of A is read or written by B, so no mark outlives
  its window. While A's reason is open the flag stays up, so a meld of Alpha on another thread takes the gate and meets
  the mark (meld.py:1575-1630), as inside the window.
- Nested binds: one record, one reason (the open is idempotent), one compile and one end, at the outermost end.
- A window before conjure: its record exists, nothing is late-bound, no reason opens, the compile returns at once, no
  incident opens and the end only cleans the record.
- A window that aborted, or whose commit failed: `committed` is False, nothing is compiled and nothing opens; the end
  still clears its marks and closes its reason. Its spells stay bound (#362). A failed commit raises out of
  `end_transaction_for_identity`; the window id was read before (transaction_mediator.py:1086-1095).
- A late-bound spell disposed (`cleanup_spell`) or transferred before the compile is left out of it - and of its
  incidents - by the identity check, and `clear_late_bind_marks` skips its id (spell_system_states.py:764-765,
  788-795), as today.
- The reason fails to open: the late bind raises before `register_index` and the maps; the bind's except branch runs as
  for a `register_index` failure today (7597-7603: the spell-id claim is released; the frame's lookup claim taken at
  7460 is not - existing, by reading); the window's `with` exits failed, and its end clears nothing for the unmarked id
  and closes a reason that may never have opened (idempotent).
- A recording failure at the compile: a note on the raised SpellbookValidationError when the window has a broken
  spell, a log line at ERROR otherwise; the window's end then runs as always. The compile's own error is never
  replaced.
- Closing fails at the end: logged at ERROR, never raised over an error in flight; the reason then holds the flag up
  (slow melds, no refusals: the marks are cleared first).
- No record at the start of a bind call, or none at `_finish_bind_window`: RuntimeError - every root bind session of
  this Book starts through `begin_transaction`'s bind branch (the Conduit's bind window delegates to it,
  conduit.py:3701-3710, 3787-3789).
- The untyped end (settled choice 7): it takes the bind branch only when the thread's innermost session is this Book's
  bind session; otherwise it ends the innermost request as today, and a bind window open deeper in the stack is left
  to its own end. Today's untyped end skipped the window's end (Evidence P3); after this change no untyped end of a
  window leaves its record, its reason or its marks behind. The Conduit's untyped end reaches the same branch (the
  Conduit Runtime's side).
- A session never ended: its record and reason stay until the Book's cleanup, which cleans every record left and
  deletes the map; reasons go with the conduit's RiskManager bucket (spellbook.py:457-459) and marks with the lineages.
- With the GIL off: the record is single-writer (its owner thread); the map is guarded by the Book lock; the flag is
  written only under the RiskManager's lock and read lock-free by the meld doors, as the architecture patch assumes.

## Invariants and Idempotency
1. One record per root bind session of the Book, created at its start and popped once at its outermost end, both on
   the owner thread, whichever end - typed or untyped - finishes it.
2. A window reads and writes only its own record, opens and closes only its own reason, and clears only its own marks
   (architecture invariant 5); its incidents carry its own request id.
3. From a late bind's open to its window's end the flag is up, written by the RiskManager, before the mark and the
   maps publish the spell.
4. After the outermost end of any window - committed, aborted or failed - none of its spells' marks is published, its
   reason is closed and its record is gone. The C16 sequence ends with no mark.
5. Idempotent steps: `open_window_reason` and `close_window_reason` by key; `clear_late_bind_marks` skips ids already
   clear; `BindWindow.cleanup()` returns when cleaned; the pop removes the record once.
6. No Book-level window state and no pin; the Book writes its flag only through `_set_spellbook_validation_required`,
   which stores what the RiskManager gives it.

## Explicit Non-Goals
- No change to a window's claims or admission, to the mediator's per-thread sessions, to what the compile checks, to
  its SpellbookValidationError (beyond a note when an incident cannot be recorded), or to the meld's refusal of a marked
  spell. Nothing is undone (#362).
- No incident for C16 itself: it is a Melder defect fixed in code (design_notes.md 4.8). The compile's incidents are
  for its late-bound spells: `spell_broken` for a broken one, `validation_required` for one that passed (component
  patch, D1).
- No fix for a session that is never ended. The Conduit's untyped end is the Conduit Runtime's; it delegates here.
- The typed and untyped bind ends keep taking success from the in-flight exception and ABORT_ONLY, not from
  `success` (transaction_mediator.py:740-756): `end_transaction("bind", success=False)` outside an `except` commits.
  Unchanged.
- No new lock. On the window's paths the Book lock is never held across a call into the RiskManager, the registry or
  the IncidentManager.

## Validation Focus Points
Failing first, every run with the GIL off (`-X gil=0`).
- The C16 probe as a component test (component patch, Validation 1); interleavings where B starts before and after
  A's pop, where B aborts, and where B's late bind is broken (B's incident carries B's request id, A's carries A's).
- Nested windows (scan, an inner bind): one record, one reason, one compile and one set of incidents at the outermost
  end.
- Order at the late bind on a recording RiskManager double: open, then `register_index` with the mark, then the maps.
- A window that aborts and one whose commit fails: no compile and no incident; marks cleared; reason closed; record
  gone.
- A pre-conjure window opens no reason and no incident and leaves no record.
- A missing record raises RuntimeError; a reason that fails to open fails the bind before the mark.
- The untyped end (Evidence P3 as a test): `end_transaction()` of a late-bind window ends with no record, no mark and
  the reason closed, and raises SpellbookValidationError for a broken late bind; an untyped end whose innermost
  session is another one ends that one as today.
- A recording failure: noted on the raised error for a broken late bind, logged at ERROR for a passing one.
