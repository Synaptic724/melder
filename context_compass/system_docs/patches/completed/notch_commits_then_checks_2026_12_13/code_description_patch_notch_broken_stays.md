# code_description_patch: a notch whose check fails stands (the late bind's approach)

## Metadata
- Patch ID: notch_commits_then_checks_2026_12_13
- Component: Spellbook Core and Conduit Runtime (the notch)
- Created: 2026-12-13T16:00:00Z; revised 2026-12-14 twice: the owner's choice of design and his `validate`
  parameter (architecture patch, Metadata)

## Trigger Justification
- Error semantics change: a failed check no longer undoes the notch, and its error is raised after the commit.

## Control Flow
```text
Conduit.notch_spell(..., validate=True)
  checks (NEW: validate must be a bool), resolve the target, start_transaction(NOTCH)   # seal; gates frozen
  try:
      _owned_notch_target(...)                                  # as now
      check_error = Spellbook._notch_spell(..., after_switch=fan_out, validate=validate)
          before-state; a notch to the active version returns None   # as now (no-op)
          _apply_notch(...)                                     # as now (the switch)
          check_error = None
          try:
              try: if validate: _check_notched_version(spell)  # NEW: Phases 1-4 every time, fresh
              except SpellbookValidationError as error:         # NEW: the version is broken - keep the switch
                  check_error = SpellbookValidationError(error.broken_spells,
                                                         preface=_notch_broken_line(spell, restored))
                  check_error.__cause__ = error
              if after_switch: after_switch()                   # as now: the borrowers follow
          except: _revert_refused_notch(...); raise             # as now: any other error aborts the window
          _record_research_promotion(...)                       # as now: the notch stands
          return check_error
  except:
      undo the fan-out when started; end_transaction(success=False); raise   # as now
  end_transaction(success=True)                                 # NEW: the validator compiles nothing for a notch
  if check_error is not None: raise check_error                 # NEW: after the commit
  return spell
```

## Edge and Error Semantics
- The report is built inside the guarded section, while the Phase-4 result it renders from is on the version: a
  reversal after a failed fan-out resets those artifacts, and the fan-out's error is raised instead.
- A no-op notch checks nothing and returns None. A notch back to a version compiled before is checked too, fresh;
  `validate=False` checks nothing for any notch, and the version's first meld checks it.
- A commit that raises after a broken check propagates its own error; the check's error is not raised then.

## Invariants and Idempotency
- The window, its seal and its frozen creation gates are unchanged, so no other meld runs at the same time as the
  check.

## Explicit Non-Goals
- No retry, no automatic notch back, no new exception type, no change to the late bind.

## Validation Focus Points
- A broken version stands active for lender and borrowers; its melds raise SpellbookValidationError; a notch back
  restores the old version.
- A meld on another thread issued during the check waits for the window, then builds a sound version or raises a
  broken one's report.
