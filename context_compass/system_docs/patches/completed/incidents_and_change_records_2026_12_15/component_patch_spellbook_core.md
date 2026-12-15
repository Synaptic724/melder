# component_patch: Spellbook Core (the Book's flag, the late-bind window, the untyped end, the incident producers)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: Spellbook Core (Binding and Conjure) - `Spellbook`, src/melder/aether/spellbook/spellbook.py; a new
  module for the window record, src/melder/aether/spellbook/bind_window.py; in
  src/melder/aether/spellbook/spellbook_creation_system.py only the removed field's clear and conjure's Raises.
- Status: draft - written before the code; story #372 (epic #371); closes C16 of #209. Version: one change, 0.2.8335.
- Created: 2026-12-15; revised the same day to architecture_patch.md as rewritten at 2026-12-15T20:30Z and to the
  cross-file API melder_0 fixed. Code read: melder 0.2.8334 (codex_features2 at b420f7a41). Every claim about today
  cites the lines read; "by reading" marks a claim no run tested; the probes ran with the GIL off (Evidence).
- Conforms to architecture_patch.md: scope 1, 2, 3, 6, 7 (the late bind and the notch) and 8 (the untyped end, the
  removed refresh, the docstring drift); invariants 1, 2, 4, 5, 7 and 9; settled choices 3, 7 and 13. Nothing there
  is re-decided here.
- Cross-file names, fixed by melder_0 and used exactly:
  - RiskManager: `open_window_reason(conduit_id: str, window_id: str) -> None` and
    `close_window_reason(conduit_id: str, window_id: str) -> None`, both idempotent;
    `lineage_has_open_reason(spellbook_id, lineage_id)`. `refresh_spellbook_flag` is removed.
  - SpellSystemStates: `dependents_of(index_ids: Iterable[str]) -> Set[str]` (a read-only walk, seeds excluded) and
    `owner_spellbook_id(index_id: str) -> Optional[str]`.
  - IncidentManager: `open_broken_spell_incident(*, spellbook_id: str, spell_index_id: str, spell_id: str,
    spell_name: str, summary: str, root_cause_code: str, root_cause_details: str, change_id: Optional[str],
    found_by: Optional[str], conduit_ids: Sequence[str], dependents: Sequence[Tuple[str, str]]) -> str`;
    `open_validation_required_incident(*, spellbook_id: str, spell_index_id: str, spell_id: str, spell_name: str,
    summary: str, change_id: str, conduit_ids: Sequence[str]) -> str`; the static `root_cause_of(spell)`;
    `on_lineage_settled(spellbook_id, lineage_id, "validated")`.
- The window's lifecycle, step by step: code_description_patch_late_bind_window.md.

## Before (0.2.8334)
1. The flag. `_spellbook_validation_required` has three writers: construction (True, spellbook.py:383-384), the late
   bind (True beside the pin, 7469-7474) and `_set_spellbook_validation_required` (8105-8133), which ORs in the pin
   (`bool(self._pending_late_bind_spell_ids)`) and is called only by the RiskManager, outside its lock, its errors
   swallowed (risk_manager.py:724-736).
2. The window's state is Book-level: `_pending_binding_frame_keys`, `_pending_structural_spells`,
   `_pending_late_bind_spell_ids` (slots 216-218; init 286-294; deleted 941-943). `begin_transaction` resets them at
   every new root bind window (5993-6008 -> `_prepare_bind_transaction_state`, 6230-6251); `bind` appends the late
   bind and writes the flag (7469-7474) and stages the spell (7553 -> 6529-6554); `end_transaction` runs
   `_finish_bind_window` once this thread holds no bind session for the Book (6099-6122) - after the root session
   was finalized and its claims released (transaction_mediator.py:893-903, 1051-1099) - and that compiles from the
   Book lists (6405-6463) and clears them (6308-6367 -> 6284-6306).
3. C16. Sessions and their stacks are per thread (transaction_mediator.py:551-609, 1187-1196). Two bind windows on one
   Book never overlap: after conjure the root conduit's and its ward's scopes are claimed with no mode given, which is
   EXCLUSIVE (bind_transaction_strategy.py:216-302; transaction_mediator.py:438-440); before conjure the Book's
   transaction-owner scopes are (bind_transaction_strategy.py:139-193, 335-355). They meet in the gap between the first
   window's session end and its `_finish_bind_window`: a second thread's window start empties the lists (6242-6251),
   its end empties them again (6301-6306), and the first window's compile and end then find no late bind (6443-6451,
   6343-6345): its spell is not compiled by its own call and its mark is never cleared. Probed (Evidence P0).
4. `_pending_binding_frame_keys` has no reader in src or tests. It is written by staging (6550-6551), reset and
   cleared (6243-6246, 6302-6303), cleared again at conjure (spellbook_creation_system.py:1034-1037, in
   `_activate_conjured_conduit`) and deleted (941); the only test touch sets it and asserts the clear helper
   (tests/unit/melder/spellbook/test_spellbook.py:1784-1794).
5. An untyped `end_transaction()` skips the window's end: the bind branch runs only when a type is passed (6093-6122);
   with none, the thread's innermost request ends through `end_transaction_by_request_id` (6123-6141). Probed
   (Evidence P3): the session commits, the late bind is never compiled (lineage gated, no Phase-4 result), its mark and
   the pin stay, and another thread's meld of it is refused. `Conduit.end_transaction()` without a type has the same
   gap by reading (conduit.py:3783-3793; `_comparison_token(None)` returns None, transaction_request.py:108-130).
6. No incident producer in the Book. The late bind's compile raises SpellbookValidationError for its broken spells and
   says nothing of the ones that passed (6443-6463); the notch keeps a broken version and returns its report
   (4438-4477), which the Conduit raises after the commit (conduit.py:6293-6297). `_apply_notch` marks every index
   downstream of the notched one and discards what the marking returns (4640-4642) - "the spell-index ids this call
   marked, seeds excluded" (spell_system_states.py:1074-1123) - and returns the Spell it was given, which neither caller
   uses (4423, 5006). It then knocks the promoted id's spell- and root-level verdicts back to gated (4686-4704).
7. Conjure raises for a broken spell in both modes (spellbook_creation_system.py:1544-1591, 547-614), but
   `Spellbook.conjure`'s Raises do not name SpellbookValidationError (spellbook.py:9145-9152) and
   `SpellbookCreationSystem.conjure`'s say only "Exception" (spellbook_creation_system.py:224-225).
8. `_stage_spell_for_structural_phases`' docstring (6530-6549) says the commit compiles the staged spell and the notch
   refuses a never-compiled member that fails. Neither holds: the commit's validator compiles nothing for any type
   (change_control_manager.py:798-827), and the notch checks its version every time and keeps a broken one
   (4339-4369).

## After
### A. The Book's flag
- `_set_spellbook_validation_required(required)` becomes a plain store, `self._spellbook_validation_required =
  bool(required)`: no pin, no lock, no read of window state. Only the RiskManager calls it, under its own lock, with the
  value computed from the open reasons (architecture invariant 1; component_patch_devops_control_plane.md, "Required of
  the Spellbook").
- The late bind no longer writes the flag (the write at 7473 goes), so after construction the RiskManager is the only
  writer (grep: Before 1 lists every writer). The eight lock-free readers in the meld doors are unchanged
  (flag_paths_map_0_2_8334.md, B4).
- The Book no longer calls `refresh_spellbook_flag`, its only caller (6357-6367); the RiskManager removes it.
- Docstring: purpose (store the RiskManager's value), contract (only the RiskManager calls it, under its lock; the Book
  never computes the flag), threading (one reference store; read lock-free by the meld doors), history (the pin,
  0.2.8316 to 0.2.8334).

### B. The late-bind window, held per window
- New state `Spellbook._bind_windows: dict[str, BindWindow]`, keyed by the window's request id (the root bind
  session's `request.request_id`), replacing the three lists (slots, init, cleanup). `_pending_binding_frame_keys` is
  removed with its clear at conjure (spellbook_creation_system.py:1037): it has no reader (Before 4).
- `BindWindow` (bind_window.py) is a slotted `Cleanable`, not a dataclass, because it holds Spell references:
  `window_id: str`, the late-bound spell ids in bind order, the staged spells in bind order (borrowed - the Book owns
  them). `cleanup()` is idempotent and clears, then deletes, its fields. Only the window's thread touches it (only the
  session's owner thread can end it, transaction_mediator.py:875-879; joins are same-thread, 1414-1424); the Book's map
  is read and written under the Book lock.
- Start (`begin_transaction`, bind branch): keeps the session `start_transaction` returns and, when this thread had no
  bind session (6007), creates the record under its request id. A nested bind joins the outer session and so its
  window (spellbook.py:7390-7396; transaction_mediator.py:1414-1424). `_prepare_bind_transaction_state` is removed.
- The current window: a private helper resolves this thread's bind session for the Book (`get_session_for_identity`,
  outside the Book lock) and returns its record (under the Book lock); RuntimeError when there is no bind session or
  no record - Melder defects, since `bind` always runs inside `transaction("bind")` (7397-7406).
- Staging appends to the current window; `_try_update_staged_binding_keys` pushes the current window's staged keys and
  stays a no-op without a bind session (6581-6588). The keys still feed the commit's dirty marker
  (change_control_manager.py:829-876).
- The late bind (7462-7481), when the Book is conjured: records the spell id in the current window, opens the window's
  reason (`open_window_reason(<root conduit id>, <window id>)`, which writes the flag up under the RiskManager's lock),
  then registers the lineage with its mark (`register_index(..., late_bind_thread_id=...)`), then publishes the Book
  maps (7489-7493) - today's order: flag, mark, maps. The open does not go through `_get_risk_manager()`, which returns
  None on any error (8093-8103): it raises - TypeError or ValueError for a bad id, RuntimeError after cleanup, by the
  control-plane patch - before the mark and the maps, because a spell published with the flag down could be served
  warm on another thread.
- End (`end_transaction`, bind branch): the window id is read from `bind_session` before the end (6089-6092), because
  `end_transaction_for_identity` raises on a failed commit and returns nothing then (transaction_mediator.py:740-756,
  1086-1095). At the outermost end `_finish_bind_window(window_id, committed)` pops the record, compiles exactly its
  late binds when it committed (opening their incidents, D1), then, in a `finally`, clears exactly its marks
  (`clear_late_bind_marks`, spell_system_states.py:751-797), closes its reason (`close_window_reason`) when it
  late-bound anything, and cleans the record. `_clear_bind_transaction_state` is removed;
  `_compile_committed_late_binds` and `_end_bind_window` take the record.
- No Book-level window list and no pin remain. C16's gap is harmless: the second window creates, compiles, clears and
  closes only its own record, marks and reason.

### C. The untyped end (settled choice 7)
- `Spellbook.end_transaction(transaction_type=None, *, success=True)`: after reading `bind_session` (6089-6092), when
  no type is given and the thread's innermost session (`mediator.get_active_session()`, the top of its stack,
  transaction_mediator.py:979-1003) has `bind_session`'s request id, the call takes the bind branch (6099-6122) exactly
  as `end_transaction("bind")`: the window id read first, `end_transaction_for_identity`, and at the outermost end
  `_finish_bind_window`, which can raise SpellbookValidationError for a broken late bind. Any other untyped call ends
  the innermost request as today (6123-6141), including one whose bind window lies deeper in the stack.
- Like the typed branch it takes success from the in-flight exception and ABORT_ONLY, not from `success`
  (transaction_mediator.py:740-756): unchanged here (side finding: `end_transaction("bind", success=False)` outside an
  `except` commits).
- The Conduit side is the Conduit Runtime's: its untyped `end_transaction()` delegates to this branch (today it ends
  the frame through the mediator, conduit.py:3787-3793).
- Docstring: Contract (the routing rule) and Raises (SpellbookValidationError from an untyped end of a bind window).

### D. The incident producers: the late bind and the notch
D0. Rules common to both.
- Reach the frame's IncidentManager and RiskManager through its DevOps manager, as `_get_risk_manager` does
  (spellbook.py:8099-8103) but without its `except Exception: return None`: a missing manager is a recording failure,
  handled as below, never a silent skip.
- Every argument is a value computed before the call; the IncidentManager calls nothing outside itself
  (component_patch_devops_incidents.md, section 1). `root_cause_code, root_cause_details =
  IncidentManager.root_cause_of(spell)`, called only for a broken spell (its Phase-4 result is on the spell).
- Pin: `spellbook_id` = `owner_spellbook_id(spell.spell_index.id)`, or this Book's id when it returns None.
  `spell_index_id` is the lineage, `spell.spell_index.id`. `conduit_ids` = (this Book's root conduit id,). No change
  type is passed: the change record carries it, joined by `change_id`. `found_by` = None.
- Dependents: one pair per index id, `(owner_spellbook_id(index_id) or this Book's id, index_id)` - each dependent's
  own Book - in sorted index-id order, keeping only the pairs for which `lineage_has_open_reason(<that Book>,
  index_id)` is True (architecture_patch.md, scope 3): a consumer with nothing pending is not affected and is not
  named.
- After every open, the race check: `lineage_has_open_reason(<pinned Book id>, <lineage id>)`; when False,
  `on_lineage_settled(<pinned Book id>, <lineage id>, "validated")`, which resolves an incident whose lineage had
  nothing left to check by the time it opened.
- Recording failures (decided): when the producer raises its own error, every failure of these calls - the root-cause
  read, an open, the race check, reaching a manager - is added to that error as a note, "The incident for '<Name>'
  (spell_id <id>) could not be recorded: <type>: <message>", and the error is raised exactly as today; when the
  producer raises nothing, each failure is logged at ERROR with exc_info through the Book's logger. Documented
  best-effort: never swallowed, never replacing the producer's error. CONFLICT 1.
- Summaries (content fixed here; the wording is the implementer's, in static helpers beside `_late_bind_broken_line`
  and `_notch_broken_line`):
  - late bind, broken: the spell by name and spell_id; bound but broken, its structural check failed after its bind
    committed; the ways out - fix the cause and meld it (its next meld rechecks it), run `validate_resolution()` when
    the fix does not touch it (such as disposing one of two competing providers; settled choice 11), or dispose it with
    `cleanup_spell` and bind it again;
  - notch, broken: `_notch_broken_line(spell, restored)` (4896-4928) and the same `validate_resolution()` clause;
  - late bind, passed: the spell; it passed its structural check (Phases 1-4) and still owes its full check, which its
    next direct meld or the manual check (`Conduit.validate_pending`, working name; scope 4) runs;
  - notch, not found broken: the spell is the index's active version and passed its structural check - or, with
    `validate=False`, no check ran - and it still owes its full check, as above.
D1. The window end - `_compile_committed_late_binds(window)` (6405-6463).
- As today up to `broken` (6443-6459), from the window's record: `late_bound` holds the window's late-bound spells
  that are still the Book's active versions (the identity check, 6445-6449).
- When `broken` is empty and the phase runner's SpellbookValidationError was caught (`compile_error`), it is raised as
  today and nothing opens - not expected, since the runner raises only for broken spells
  (spellbook_creation_system.py:1626-1633). A runner failure that is no verdict propagates from 6456 as today and
  nothing opens.
- `clean` = the spells of `late_bound` with a Phase-4 result and not broken - compiled now, or by a meld inside the
  window.
- When `broken` is not empty the error is built first, as today:
  `SpellbookValidationError(broken, preface=_late_bind_broken_line(broken))`.
- For each broken spell, in `broken`'s order: `open_broken_spell_incident(spellbook_id=<pin>, spell_index_id,
  spell_id, spell_name, summary=<late bind, broken>, root_cause_code, root_cause_details,
  change_id=window.window_id, found_by=None, conduit_ids, dependents=<pairs for dependents_of({spell_index_id})>)`,
  then the race check.
- For each clean spell bound resolvable (a version bound resolvable=False owes no full check and is skipped), in
  bind order: `open_validation_required_incident(spellbook_id=<pin>, spell_index_id,
  spell_id, spell_name, summary=<late bind, passed>, change_id=window.window_id, conduit_ids)`, then the race check. A
  spell the binding thread fully melded inside its window has nothing left to check, and the race check settles its
  incident at once.
- Then: with `broken`, each recording failure becomes a note on the error and `raise error from compile_error` (as
  today, 6461); without, each failure is logged at ERROR and the call returns.
- The window's reason is still open meanwhile: the end closes it after the compile (B), so the flag stays up while
  the incidents are opened. A window before conjure late-binds nothing and opens nothing.
D2. The notch - `_notch_spell(..., change_id: str)` (4306-4477).
- `change_id` is a required keyword-only argument: the NOTCH request id. TypeError for a non-str, ValueError for an
  empty one, raised first, before anything moves, so a bad id can never surface as a recording failure after the
  switch. `Conduit.notch_spell`, its only caller (conduit.py:6279-6285), keeps the session `start_transaction` returns
  (6245-6249) and passes `session.request.request_id` - the Conduit Runtime's side; the NOTCH session is the
  Conduit's (6246), so the Book could not find it under its own identity.
- `dependents_marked = self._apply_notch(...)` (4423): the set the seam's marking returned (E).
- After the guarded section (4439-4469) and the journal (4473-4476), right before `return check_error` (4477) - the
  notch stands, the switch kept and the borrowers moved:
  - `check_error` is set (the version failed its check): `open_broken_spell_incident(spellbook_id=<pin>,
    spell_index_id=spell_index.id, spell_id, spell_name, summary=<notch, broken>, root_cause_code,
    root_cause_details, change_id=change_id, found_by=None, conduit_ids, dependents=<pairs for dependents_marked>)`,
    then the race check; a recording failure becomes a note on `check_error`, which the Conduit raises after the
    commit (conduit.py:6293-6297).
  - otherwise (it passed, or `validate=False` ran no check), unless the version is bound resolvable=False (it owes
    no full check; nothing opens): `open_validation_required_incident(spellbook_id=<pin>,
    spell_index_id=spell_index.id, spell_id, spell_name, summary=<notch, not found broken>, change_id=change_id,
    conduit_ids)`, then the race check; a recording failure is logged at ERROR.
- Nothing opens for a notch to the version already active (it returns at 4412-4414, before the seam) or for a window
  that reverts (4455-4469 re-raise before this point).
- It runs inside the held window, whose frozen creation gates keep the sealed conduits' melds waiting (4345-4348), so
  the marked dependents are still gated when they are named (Evidence P4: Listener and Audience in the lender's Book
  and Speaker in the borrower's, all gated right after the notch).
- A NOTCH commit that fails afterwards does not undo the switch: the manager's abort hook is never set (the setter and
  the dispatch, change_control_manager.py:536-562, 626-653; grep finds no caller of the setter), and the session's abort
  pipeline runs only hooks and rollbacks registered on it (transaction_session.py:502-526), which only the ownership
  transfer registers (grep). The incident stays true; the change record names the failed outcome.
D3. No producer runs in an automatic frame (invariant 7): after conjure a bind is refused unless the frame is dynamic
  (`_bind_family_disabled_for_current_posture`, 4174-4196, checked at 5974-5982 and 7382-7389), and
  `Conduit.notch_spell` refuses a conduit that is not dynamic before anything starts (conduit.py:6192-6200).

### E. The notch seam - `_apply_notch` (4479-4705)
- Returns the set its marking returns: `-> Set[str]`, what `mark_dependents_for_revalidation((spell_index.id,))`
  returned at 4642 (a set the registry built for this call, seeds excluded); the idempotent branch (4576-4578) returns
  an empty set. Docstring Returns updated. `_revert_refused_notch` (5006-5010) and the component test
  (tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py:230) ignore the
  return, as they ignore today's Spell.
- Both verdict marks stay (4691-4704; settled choice 13). The comment above them (4686-4690) is reworded, deleting
  nothing it says, to: "Bind gets its meld revalidation for free: a freshly bound id was never validated in this
  conduit (UNKNOWN verdict). A notched member can carry a stale conjure-era `valid` verdict here, so both of the
  promoted id's verdicts go back to gated. The spell-level mark is the explicit flag that makes meld's validation lane
  recompile it. The second, root-level mark is the full check the new version still owes: only the version's own full
  check - its next direct meld, or the manual pending check - publishes its root-level verdict again, and until then
  the version's `validation_required` incident, opened by the entry (`_notch_spell`), holds it (its `spell_broken`
  incident when the check failed). `validate_resolution()` does not publish it for a version that is not a structural
  root (both marks kept by the owner, 2026-12-15)." Basis: code_description_patch_reasons_and_gate.md, CONFLICT 4.

### F. Conjure: unchanged (settled choice 3; scope 6)
- No behaviour change in either mode: a broken spell raises its report and no conduit is made, so no incident opens at
  conjure. Docstrings only: `Spellbook.conjure`'s Raises (9145-9152) and `SpellbookCreationSystem.conjure`'s
  (spellbook_creation_system.py:224-225) name SpellbookValidationError - a spell broken in the structural run, or a
  from-scratch resolution with an ERROR diagnostic.
- Recorded for a possible later change, not part of this one: the probes P1 and P2 (Evidence).

### G. Docstrings in this change
- `_stage_spell_for_structural_phases` (6530-6549), replacing the drift of Before 8: "Stage `spell` on the current
  thread's bind window and push the window's staged binding keys onto its session. The commit compiles nothing
  (`ChangeControlManager._default_structural_validator` returns for every transaction type since 0.2.8334; a bind
  compiles nothing at its commit since #362, 0.2.8328): the staged keys feed the commit's dirty marker
  (`_default_dirty_marker`). After conjure the window's late binds are compiled right after its commit, at the
  window's end (`_compile_committed_late_binds`); before conjure, conjure's structural run covers them. A notch does
  not stage: its entry checks the version it makes active itself, inside the held window, every time (`_notch_spell`
  with `validate` True), and a version that fails stays active and broken (C15 of #209, 0.2.8334)."
- Windows, records and reasons replace "Book lists" and "the pin" in: the init comment (288-293), `begin_transaction`
  (5921-5970), `end_transaction` (6057-6086, also C), `transaction` (6156-6211), `bind` (7265-7276 and the comment at
  7462-7468), `_finish_bind_window`, `_compile_committed_late_binds` (also D1), `_end_bind_window`,
  `_set_spellbook_validation_required`.
- `_notch_spell` (4315-4400): `change_id`, the incidents and the notes; `_apply_notch` (4486-4570): Returns and E;
  conjure's Raises (F).

## Interface Deltas
Public:
- An untyped `Spellbook.end_transaction()` whose innermost session is this Book's bind window ends it as
  `end_transaction("bind")` does, so it can raise SpellbookValidationError for a broken late bind.
- The late bind and the notch: calls, returns and error types unchanged; they open incidents, and a recording failure
  can add a note to the error they raise.
- Conjure: unchanged; its Raises name SpellbookValidationError.
Internal:
- Spellbook: `_bind_windows` and `BindWindow` replace the three lists; `_prepare_bind_transaction_state` and
  `_clear_bind_transaction_state` go; `_finish_bind_window(window_id, committed)`,
  `_compile_committed_late_binds(window)` and `_end_bind_window(window)` take the window; a current-window helper;
  `_notch_spell(..., change_id: str)`, keyword-only and required; `_apply_notch(...) -> Set[str]`; the flag setter is a
  plain store; no call of `refresh_spellbook_flag`.
- SpellbookCreationSystem: `_activate_conjured_conduit` stops clearing `_pending_binding_frame_keys` (1037).
- Conduit Runtime (its author): `notch_spell` passes the NOTCH request id; its untyped `end_transaction()` delegates
  to the branch of C.

## State and Failure Deltas
- Owned state: `_bind_windows` (cleanup cleans every record still in it, then deletes it; their reasons go with the
  conduit's RiskManager bucket at `_unregister_conduit_from_risk_manager`, spellbook.py:457-459, and their marks with
  the lineages `_cleanup_spells` unregisters). Removed: the three lists and the pin.
- A failed reason open fails the late bind before its mark and maps; a failed mark clearing or reason close at the
  window's end is logged at ERROR and never replaces an error in flight (today's contract, 6330-6332).
- A recording failure: a note on the error the producer raises, or a log line at ERROR when it raises nothing (D0).
- A session never ended keeps its record and its reason open until the Book is cleaned (today: its pin and marks until
  the next window's start, then the marks orphaned).
- An untyped end of a bind window can now raise SpellbookValidationError (C).

## Dependency and Ordering
- Late bind: record the id -> open the reason (RiskManager lock) -> `register_index` (registry lock) -> the maps (Book
  lock); one lock at a time, as today.
- Window end: pop (Book lock) -> compile and open the incidents (no Book lock; the IncidentManager's lock is a leaf;
  the RiskManager's for the race check) -> clear marks (registry lock) -> close the reason (RiskManager lock) -> clean
  the record.
- Notch: inside the held window, after the guarded section and the journal, before the Conduit's commit.
- Implementation order (architecture_patch.md, Migration 3): the reasons, the gate, the announcement and the
  SpellSystemStates reads; then this flag, window and untyped end; then the incidents; then these producers.

## Validation Expectations
Failing first, every run with the GIL off (`-X gil=0`); tests named after the symptom. Code rules: rich docstrings on
every new or changed class and method (purpose, contract, args, returns, raises, threading, lifecycle), full type
hints with Optional/Union, no `type: ignore`, `noqa`, `from __future__`, print, defensive getattr/hasattr or
`except ...: pass`; broad except only for the documented best-effort recording and logging above; no module-level
constants; `BindWindow` cleans up deterministically and idempotently; lines of at most 120.
1. Component (tests/component/): the C16 probe as a test. Thread A's late bind is held in its post-commit compile (an
   Event in `_run_post_conjure_structural_phases` on A's thread); B late-binds on the same Book and finishes; A is
   released. After B: A's mark is published, B's is not. After A: `late_bind_thread_ids` is empty and the Book holds
   no window; Alpha melds on the main thread and a fresh thread. After `validate_resolution()` the flag is down; after
   a later late bind Alpha still melds on a fresh thread. Fails at 0.2.8334 (P0).
2. Unit, rewriting test_spellbook.py:1784-1814: a window start creates one record under the session's request id; a
   nested bind joins it; staging and `_try_update_staged_binding_keys` use the current window; the end pops it; a
   missing record raises RuntimeError.
3. A late bind opens its window's reason before it marks (call order on a recording RiskManager double); its end
   closes it; nothing in the Book writes the flag but the setter.
4. A broken late bind raises its SpellbookValidationError unchanged and opens `spell_broken` per broken spell with the
   window's request id, `root_cause_of`'s code and details and the `dependents_of` pairs; the clean spells of that
   window open `validation_required`; a passing late bind opens only `validation_required`. With a failing
   IncidentManager double: the broken late bind's error carries the note and is still raised; the passing one logs at
   ERROR and raises nothing.
5. A broken notch raises after its commit as today and opens `spell_broken` with the NOTCH request id and the marked
   dependents paired by owner Book (the P4 world: Listener and Audience under the lender, Speaker under the borrower);
   a passing notch and `validate=False` open `validation_required` (the latter's summary says no check ran); a no-op
   notch and a reverted notch open nothing; a non-str or empty `change_id` raises before anything moves.
6. The race check: an open whose lineage has no open reason (a late-bound spell melded fully inside its window) is
   settled at once through `on_lineage_settled(..., "validated")`.
7. The untyped end (P3 as a test): `end_transaction()` of a late-bind window compiles it, clears its mark, closes its
   reason and raises SpellbookValidationError for a broken late bind; an untyped end whose innermost session is not
   the bind window ends that session as today.
8. The notch's marks: after a passing notch both of the version's verdicts are gated until its next direct meld; a
   `validate_resolution()` leaves the root-level one gated for a version that is not a structural root (the owner's
   choice pinned).
9. Conjure: the tests that pin its raise in a dynamic frame pass unchanged
   (tests/integration/melder/spellbook/test_spellbook_integration_self_dependency.py:91-125, the `_conjure_error`
   helper of tests/integration/melder/spellbook/test_spellbook_integration_validation_report.py:106-110).
Existing tests that change: test_spellbook.py:1784-1814 (the removed fields); the `assert_not_called` lines on
`_prepare_bind_transaction_state` / `_clear_bind_transaction_state` at
tests/component/melder/aether/dev_ops/change_control_manager/test_transaction_surface_component.py:142-143,
tests/unit/melder/aether/dev_ops/change_control_manager/test_link_family_transaction_strategies_expansion.py:329-330
and tests/unit/melder/aether/dev_ops/change_control_manager/test_transaction_strategy_builder_and_strategies.py:374-375
(on a MagicMock - read for the first, test_transaction_surface_component.py:39-60; the other two located by grep - so
they would pass vacuously once the names go: point them at nothing removed); the exact-call assertions on
`_notch_spell` at tests/unit/melder/aether/conduit/test_conduit_notch_target.py:98-104 and 131-137, which gain
`change_id` (the Conduit side). The tests that call `_set_spellbook_validation_required` directly (the fast-door
components; test_spellbook.py:1883-1922) keep working: it still stores a bool.

## Conflicts and Unknowns
- CONFLICT 1 (settled by melder_0, 2026-12-15): invariant 9 now names each producer's incident recording as a
  documented best-effort broad `except`, beside the announcement's, so D0 catches a failure of any type and turns it
  into a note or an ERROR log line, never replacing the producer's own error.
- UNKNOWN 1 (settled by melder_0's review, 2026-12-15): the sibling patches now use the fixed names and state their
  error contracts (component_patch_devops_incidents.md, section 5; code_description_patch_reasons_and_gate.md, the
  control flow); D0 handles any failure of them the same way, as a note or an ERROR log.
- UNKNOWN 2 (settled by melder_0, 2026-12-15): a dependent is named only when its lineage has an open reason in its
  own Book (D0, architecture_patch.md scope 3), so invariant 2 holds for dependents too. For a new spell the set is
  usually empty: an edge to it is recorded only by a consumer's later Phase 3 (by reading).
- UNKNOWN 3: the Conduit's untyped end is by reading only (Before 5); its fix is the Conduit Runtime's.

## Evidence (read-only probes, melder 0.2.8334, python 3.14.7, GIL off, dynamic frames, caching off)
The probe scripts and outputs are outside the repository (the drafting agent's session scratchpad, named in its
report).
- P0, artifacts/correctness_defects_20261017/runs/probe_c16_bind_window_mark_0_2_8334_gil0.txt: with B's late bind
  during A's compile, "marks after A's bind returned: ['alpha']"; Alpha's melds on any thread are refused "is being
  late-bound by another thread"; `validate_resolution()` drops the flag and keeps the mark; after Gamma's late bind the
  refusals return; `cleanup_spell` clears it. The control run ends with no mark.
- P3, probe_untyped_bind_end: `end_transaction()` after a late bind in `begin_transaction("bind")` - session gone,
  Book list ['alpha'], marks ['alpha'], flag up, Alpha gated with no Phase-4 result, another thread's meld refused;
  `end_transaction("bind")` - list and marks empty, Alpha valid, another thread's meld builds.
- P4, probe_notch_marked_dependents (the C15 world: lender English, Listener, Audience; borrower Speaker contracting
  the index; all melded once): a notch to SelfMade (broken) and one to Spanish (sound) each call the marking once, and
  it returns Audience and Listener (owner: the lender's Book) and Speaker (owner: the borrower's Book), all gated.
- Recorded for a possible later change, not part of this one (a dynamic conjure that would build around broken
  spells): P1 (probe_dynamic_conjure_broken) - with a broken spell left in Phases 5-11, an AMBIGUOUS_PROVIDER world
  marks every conduit verdict invalid and skips the plan group, and a SELF_DEPENDENCY world aborts in Phase 5 ("DagNode
  cannot depend on itself"); with the broken spells and their dependents left out of Phase 5's visible set both worlds
  conjure, the healthy spells build and the left-out ones raise at their melds; disposing one of two competing Clocks
  does not re-gate the broken consumer until `validate_resolution()`. P1b - after such a conjure the post-resolution
  cleanup leaves the broken spell's report without its reason. P2 - the same holds with the broken spell bound first
  and with every spell broken.
