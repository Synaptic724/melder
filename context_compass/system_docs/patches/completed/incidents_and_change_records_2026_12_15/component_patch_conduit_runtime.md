# component_patch: Conduit Runtime (incidents, validate_pending, the untyped end, the notch's change id)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: Conduit Runtime (Normal and Lesser) - `Conduit.list_incidents`, `Conduit.validate_pending` (working
  name), `Conduit.end_transaction`, `Conduit.notch_spell` and `Conduit.validate_resolution`,
  src/melder/aether/conduit/conduit.py
- Status: draft - written before the code; part of the one change at 0.2.8335
- Created: 2026-12-15, by a subagent of melder_0 (synaptic_python_developer, reduced onboarding); revised the same
  day to architecture_patch.md as rewritten at 2026-12-15T20:30Z and the API melder_0 fixed. Code read at melder
  0.2.8334. Settled Choices 1, 7, 8 and 13 and Scope 4-5, 7 and 9 are the contract here.
- Specified elsewhere (the matrix row's last item): `cleanup_spell`'s change record and the notch's `change_reason`
  metadata - component_patch_transaction_admission_plane.md, sections "Conduit.notch_spell" and
  "Conduit.cleanup_spell" (U18 and U19 settled).

## 1. Purpose and Boundary
- The agent's side of incidents: read them (`list_incidents`), and run the owed full checks of a batch of versions
  in one call (`validate_pending`). Plus three Conduit edits the change needs: an untyped end that ends a bind window
  as the typed end does (Settled Choice 7), the notch's change id handed to the Book, and `validate_resolution()` as
  a producer (Settled Choice 8). Nothing here gates differently or writes a change record.

## 2. Before and After

### A. `Conduit.list_incidents(*, status=None) -> Tuple[IncidentRecord, ...]` (new)
- Before: no agent-facing incident surface; the IncidentManager is internal (aether.py:2896-2904;
  aetheric_frame.py:539-553) and its `list_incidents` hands out the live objects (incident_manager.py:229-268).
- After: the records of the incidents pinned to this conduit's Book, from `IncidentManager.list_records`, reached
  through the conduit's frame as other conduit paths reach the plane (`self._aetheric_frame.dev_ops_manager`,
  conduit.py:6225-6227).
  - `status`: None for all; an `IncidentStatus` member; or a str equal to a member's value ("open",
    "acknowledged", "resolved", "suppressed"), taken as that member - the member test first, since a StrEnum member
    is also a str (incident_status.py:4, 52-55). Another string raises ValueError naming the four; another type
    TypeError. Both before anything is read.
  - Scope: `self._spellbook._id`, read at call time (conduit.py:309); a lesser conduit shares its root's Book
    (conduit.py:101-102); a conduit upgraded to normal lists its new Book's (conduit.py:2652-2671). A structural
    incident is pinned to the lineage's owner Book, so a borrower does not list it for a lender's spell; a full
    check that fails at resolution is pinned to the Book of the conduit whose check failed (melder_0's ruling of
    2026-12-15), so a borrower lists its own failure of a lender's spell.
  - Order: open, acknowledged, suppressed, resolved; within each, opening order (`inc-N` ids are sequential,
    incident_manager.py:154-163). Records are frozen value copies; a later change does not reach one already
    returned. Only the latest 256 resolved incidents of the frame are kept; unresolved ones are always listed.
  - Both modes, no dynamic check: a read; an automatic frame has no incident and returns ().

### B. `Conduit.validate_pending(*, spell_ids=None) -> Tuple[str, ...]` (new, working name; Scope 4)
- Before: an owed full check runs only at a version's next direct meld (or inside `validate_resolution()`).
- After, the control flow:
```text
validate_pending(*, spell_ids=None)
  check_cleaned()                                                  # RuntimeError on a cleaned conduit
  TypeError: spell_ids is a str, or not None and not a sequence of str; ValueError: an empty id
  if not self.__dynamic_environment__: return ()                   # no incident can exist (Invariant 7)
  pending = [r for r in incident_manager.list_records(spellbook_id=self._spellbook._id)    # list order
             if r.kind == "validation_required" and r.status != "resolved"]
  targets = [self.get_spell_by_index_id(r.spell_index_id) for r in pending]   # each lineage's active version,
                                                                   # through the Book (conduit.py:3310-3352)
  drop a None target (the lineage left the Book) and a non-resolvable one (every door refuses it first,
      conduit_meld.py:577-579; U24)
  if spell_ids is not None: keep the targets whose lineage is that of a given id, each id resolved through the
      Book's active map (`_spells_by_id`, spellbook.py:6448); an id not active here or with nothing pending is
      neither checked nor returned
  passed, failed = [], []
  for spell in targets:                                            # one check at a time, in list order
      self._creation_gate.admit_ticket()                           # the meld's admission: waits out a freeze,
      try:                                                         # raises the closed refusal (conduit.py:5377-5398)
          self._meld._ensure_lineage_resolvable(spell)             # the gate, as conduit_meld.py:594-596 calls it
          if spell.resolution_required:
              self._meld._ensure_runtime_resolution_ready(spell)    # the deferred lane, as 597-598
          self._meld._run_full_target_pass(spell)                  # the full target pass whatever the verdicts
          passed.append(spell.spell_id)
      except SpellbookValidationError as error:
          failed.append((spell, error))                            # the gate's producer has recorded it (P3-P5)
      finally:
          self._creation_gate.unregister_ticket()
  if failed: raise SpellbookValidationError([spell for spell, _ in failed], preface=<"validate_pending: <n> of <m>
      pending spells failed their full check; their incidents are spell_broken (Conduit.list_incidents()).">),
      with one note per failed spell holding its own error's message (its incident line and report)
  return tuple(passed)
```
- The full check is the gate's calls through the conduit's own Meld (`self._meld`, conduit.py:347-354) - the
  structural rerun, the dependency catch-up, the gate's resolution step and the deferred lane, each under the spell's
  rebuild window and lock as the gate takes them (meld.py:970-1062, 1080-1160) - and then, whatever verdicts it
  reads, the full target pass (`Meld._run_full_target_pass`, component_patch_meld_resolution_runtime.md). The pass
  is what covers the narrow case a direct meld cannot clear (the known limit there: a notched version whose
  root-level verdict a meld never publishes again). The meld calls `_ensure_lineage_resolvable` only while the flag
  is up (conduit_meld.py:595-596); a Book with an open incident has its flag up (Invariant 2), so calling it
  unconditionally is the same call. Cost: a spell whose verdict was owed runs the target pass twice, once in the
  gate and once here - accepted on this manual, batch path. Nothing is built: no context is read and no executor
  runs (the meld's build follows the gate, conduit_meld.py:600 onward; `_execute_admitted`, meld.py:903-968).
- A passing check resolves its incident through the settlement announcement, not through a call; a failing one
  converts it into `spell_broken` in place with its change id (P5, or P3/P4). It writes no change record (Scope 5).
- An error other than SpellbookValidationError - a late-bind refusal or a dirty root (MeldExecutionError), a cleaned
  object - propagates at once after the ticket is released; the spells after it stay pending (U28).
- Threading: no conduit lock is held; each check holds a creation-gate ticket, as a meld does, so a notch's freeze
  waits for it and it waits out a freeze; concurrent checks of one spell serialize on its window and lock.
- Docstring: "Public API", Purpose, Contract (all of the above), Args, Returns, Raises, Threading and a short
  Example; the class's `AGENT_PURPOSE` (conduit.py:160-165) names it beside `list_incidents`.

### C. The untyped `Conduit.end_transaction()` (Settled Choice 7)
- Before: with no type, `_comparison_token(None)` is not "bind", so the conduit ends the thread's innermost frame
  through the mediator (conduit.py:3787-3793; `end_transaction` -> `end_frame`, transaction_mediator.py:794-825,
  905-938), and a bind window - opened under the Book's identity, since the conduit's bind begin delegates to the
  Book (conduit.py:3701-3710) - ends without the Book's window end.
- After: with no type, when the thread's innermost session (`get_active_session`, transaction_mediator.py:979-1003)
  is the Book's bind session (`get_session_for_identity(identity=self._spellbook._transaction_identity,
  transaction_type=BIND)`, 551-609 - the same object), the conduit calls `self._spellbook.end_transaction(
  ChangeTransactionType.BIND, success=success)`, exactly the typed branch (conduit.py:3787-3789); otherwise it ends
  the innermost frame as today. Like the typed end it can now raise SpellbookValidationError for a broken late bind
  (Interface deltas, architecture_patch.md). The Book's own untyped end routes the same way
  (component_patch_spellbook_core.md, its open choice 3, now Settled Choice 7). Docstring: Contract and Raises say so.

### D. `Conduit.notch_spell` hands the notch's change id to the Book
- Before: `start_transaction` returns the NOTCH session (transaction_mediator.py:680-700) and the conduit drops it
  (conduit.py:6245-6249); `_notch_spell` gets no change id (6279-6285).
- After: `session = mediator.start_transaction(...)`, and `self._spellbook._notch_spell(...,
  change_id=session.request.request_id)` (a session's `request`, transaction_mediator.py:1010-1013); the Book opens
  the notch's incident with it (lifecycle P2). Nothing else in the window changes.

### E. `Conduit.validate_resolution()` opens incidents (Settled Choice 8; producer P7)
- Before: with `refresh_structural`, the structural run raises SpellbookValidationError when a spell is broken
  (conduit.py:7300-7301; spellbook.py:9562-9583). Its Phase 4 has already pinned each broken spell invalid
  (compiler_phase_4.py:157-162) when `run_structural_phases` collects the Book's own spells and raises with them as
  `broken_spells` (spellbook_creation_system.py:1577-1588, 2240-2271; spellbook_validation_error.py:190). The
  resolution run raises no SpellbookValidationError (spellbook.py:9673-9700; spellbook_creation_system.py:1664-1726).
- After:
```text
if refresh_structural:
    try: spellbook._run_structural_phases()
    except SpellbookValidationError as error:
        if self.__dynamic_environment__:
            for spell in error.broken_spells:                      # in order, one best-effort except each
                protocol steps 1-4 (lifecycle P): open_broken_spell_incident(spellbook_id=owner Book, ...,
                    summary=<"'<name>' (spell_id <id>) is broken: validate_resolution() found it failing its
                    structural check; <Settled Choice 11's tail>">, root cause = root_cause_of(spell),
                    change_id=None, found_by="validate_resolution", conduit_ids=(conduit_id,),
                    dependents=<the filtered pairs>); a failure becomes a note on `error`
        raise                                                      # the same error object, as today
```
- `conduit_id` is the resolution conduit (the root's for a lesser, conduit.py:7270-7282). The error gains no first
  line: Scope 7 gives that to the meld's errors only. What `validate_resolution()` runs is unchanged.

## 3. Interface Deltas
```text
Conduit.list_incidents(self, *, status: Optional[Union[IncidentStatus, str]] = None) -> Tuple[IncidentRecord, ...]
Conduit.validate_pending(self, *, spell_ids: Optional[Sequence[str]] = None) -> Tuple[str, ...]
Conduit.end_transaction(transaction_type=None, *, success=True)      # signature unchanged; untyped bind end routed
Conduit.notch_spell(...)                                              # signature unchanged; passes change_id
Conduit.validate_resolution(*, refresh_structural=True)               # signature unchanged; opens incidents
```
- Imports: `IncidentStatus` at runtime (the coercion); `SpellbookValidationError` as today; `IncidentRecord` under
  `TYPE_CHECKING`. A new private helper `_record_broken_spells(error, conduit_id)` holds section E's loop.
- Both new methods open their docstrings with "Public API", the conduit's convention (conduit.py:6075-6076,
  6732-6733, 7239-7240); `IncidentRecord` is `AGENT_ACCESS: public`; `IncidentStatus` stays internal and unexported
  from the `melder` root (incident_status.py:46-50; no `Incident` name in src/melder/__init__.py, grep), so the
  docstrings give its import path and the four strings (U9).

## 4. State and Lifecycle Deltas
- No new field or lock on the conduit. `list_incidents` takes the IncidentManager's lock alone; `validate_pending`
  holds one creation-gate ticket per check and the gate's own windows and locks.

## 5. Failure Mode Deltas
- `list_incidents`: RuntimeError on a cleaned conduit, before anything is read (cleanable.py:140-155), or a cleaned
  frame (aetheric_frame.py:552); TypeError and ValueError for `status`.
- `validate_pending`: RuntimeError on a cleaned conduit or a closed gate (the ticket's refusal); TypeError and
  ValueError for `spell_ids`; one SpellbookValidationError after checking every target, naming each that failed; any
  other error at once.
- The untyped end can raise SpellbookValidationError for a broken late bind, as the typed end does.
- `validate_resolution()` raises what it raises today; an incident-recording failure is a note on that error
  (Invariant 9).

## 6. Dependency and Ordering Constraints
- On the IncidentManager API (component_patch_devops_incidents.md), the DevOps Control Plane patch
  (`dependents_of`, `owner_spellbook_id`, `lineage_has_open_reason`, `LINEAGE_SETTLED_VALIDATED`), the meld's
  producers (component_patch_meld_resolution_runtime.md), the Book's `_notch_spell(..., change_id)` and bind branch
  (component_patch_spellbook_core.md). These land after them (architecture_patch.md, Migration 3).

## 7. Validation Expectations
Failing first, every run with the GIL off (`.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`). Not run.
- Unit, tests/unit/melder/aether/conduit/: `list_incidents` - the four strings and members filter alike, bad input
  is refused before any read, a cleaned conduit raises; `validate_pending` - a str or a non-str entry is refused, an
  automatic frame returns (); the untyped end delegates only when the innermost session is the Book's bind session;
  `notch_spell` passes the NOTCH request id.
- Component, tests/component/melder/aether/conduit/:
  - Records: a dynamic Book's incident is listed by its conduit and a lesser of it, in the stated order, frozen and
    detached; another Book's conduit does not see it; an automatic frame lists nothing.
  - A batch: several notches leave `validation_required` incidents; one `validate_pending()` checks them all,
    returns the passing ids, their incidents resolve `validated`, and the flag drops once nothing else holds it; one
    broken version converts into `spell_broken` keeping its change id, and the call raises one error naming it, with
    its note, after checking the rest; `spell_ids` narrows the batch; no change record is written.
  - A notch in its window freezes the gate: `validate_pending()` waits for it.
  - The narrow case (a notched version without its own Phase-5 root blueprint whose spell-level verdict a consumer's
    pass stamped valid): a direct meld leaves its incident open; `validate_pending()` settles it.
  - `begin_transaction("bind")`, a late bind and `end_transaction()` with no type: the window compiles, a broken
    spell raises its SpellbookValidationError and opens its incident, the mark and the reason are gone.
  - `validate_resolution()` finding a broken spell: `spell_broken`, found by "validate_resolution", the filtered
    dependents, and the same error re-raised.

## 8. Unknowns and Open Decisions
- U9 Settled by melder_0 (2026-12-15, told to the owner): status strings are accepted, and neither `IncidentStatus`
  nor `IncidentRecord` is exported from the `melder` root in this change.
- U27-U30 below are confirmed by melder_0 (2026-12-15) as this change's choices.
- U24 (lifecycle): a non-resolvable version owes no full check; `validate_pending` skips it.
- U27 Given ids that are not active in this Book or have nothing pending are skipped and not returned, not refused.
- U28 A non-verdict error stops the batch at that spell; the alternative is to collect it and go on.
- U29 A spellspace-only version (`requires_spellspace_request`) is checked through the conduit's Meld, whose gate
  builds nothing; a direct conduit meld refuses such a spell before its gate (conduit_meld.py:580-585).
- Known limit (component_patch_meld_resolution_runtime.md): in one narrow case a direct meld never clears a notched
  version's incident, and only `validate_pending()`'s unconditional pass does.
- U30 The double target pass for a spell whose verdict was owed; avoiding it would mean splitting the gate's
  resolution step out of `_ensure_lineage_resolvable`, a refactor not asked for.
