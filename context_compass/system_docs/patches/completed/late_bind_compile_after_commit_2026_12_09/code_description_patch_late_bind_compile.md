# code_description_patch: the late-bind compile after the commit

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Component: Spellbook Core (Binding and Conjure)
- Created: 2026-12-10T01:30:00Z

## Control Flow
```text
end_transaction("bind")
  committed = False
  try:  session = mediator.end_transaction_for_identity(...)      # commit: dirty marker, no compile
        committed = session.status == STATUS_COMMITTED            # nested ends never get here as root
  finally:
        if no bind session is left (outermost end):
            try:     if committed: _compile_committed_late_binds()  # may raise SpellbookValidationError
            finally: _end_bind_window()                              # marks, pending collections, pin, flag
```

## Edge and Error Semantics
- Body raised (`transaction()` ends with an exception in flight): the mediator aborts, nothing compiles, the spells
  stay bound uncompiled (unchanged).
- Commit pipeline raised: its error propagates, nothing compiles, `_end_bind_window` runs (unchanged).
- Compile verdict broken: SpellbookValidationError(broken, preface=...) from the compile's error; the spells stay.
- Other phase failure: propagates as raised.
- A spell cleaned (`cleanup_spell`) or moved (transfer) between the commit and the compile is not compiled.

## Idempotency
- `_compile_committed_late_binds` compiles only spells with no Phase-4 result, so a spell the binding thread melded
  inside its window is not compiled twice; it is reported when that result is broken.

## Explicit Non-Goals
- No lock is taken around the compile beyond the snapshot; no rebuild window (the commit validator took none, and
  other threads' melds are refused by the marks until the compile has run).
- No retry, no rollback, no note on the error beyond the preface.
