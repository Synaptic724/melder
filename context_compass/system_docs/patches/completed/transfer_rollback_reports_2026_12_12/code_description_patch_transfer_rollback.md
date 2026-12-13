# code_description_patch: a failed transfer's rollback reports what it could not undo

## Metadata
- Patch ID: transfer_rollback_reports_2026_12_12
- Component: ConduitWard and Contracts (Ownership Transfer)
- Created: 2026-12-12T14:33:11Z

## Trigger Justification
- Error semantics and rollback behaviour change: undo failures become a report on three surfaces, and the order in
  which the failure path runs must keep the original error the one raised.

## Control Flow
```text
execute()
  try: ...forward steps...
  except Exception as exc:
      failures = _rollback()                        # every step runs; each failure kept as one line
      _lift_disable(index, gated=True)              # unchanged (best-effort, also on the success path)
      left, check_failure = _versions_left_in_target(index)   # [{"spell_id", "state": active|parked}]
      failures += check_failure                     # a failed check is reported, never raised
      if failures or left:
          _report_incomplete_rollback(exc, failures, left)    # ERROR line + exc.add_note(...), best-effort
      _record_incident(summary, exc, failures, left)          # best-effort, as before
      raise                                          # the original error, unchanged

_rollback()
  failures = []
  while actions: fn = actions.pop(); try fn() except Exception as e: failures.append(describe(fn, e))
  if cluster snapshot: try _restore_cluster_shares(...) except Exception as e: failures.append(...)
  return failures
```

## Edge and Error Semantics
- A helper that does part of its undo still does the rest, then raises naming what it could not restore; `_rollback`
  records that line and goes on.
- The left-behind check reads the index's members and the target Book's owned ids under the target Book's lock; if
  the Book was torn down meanwhile, the check's failure is one more line, not an exception.
- The ERROR line and the incident each sit in their own best-effort handler, so neither can replace the original
  error; the note is added directly (`add_note` with a str does not fail), and only when there is something to say.
  Corrected 2026-12-13 at the merge: this line said the note had a handler of its own. A failure to log the ERROR
  line, or to record
  the `ownership_transfer_failed` incident, is added to the error as one more note instead of being dropped
  (added 2026-12-13: the failure path drops nothing silently).
- The disable undo step (added 2026-12-13) acts on the lineage state it captured only while that state is live: the
  flip's `unregister_index` cleans the state it removes, and the current state - registered by the flip or by its
  undo - is set gated by `_lift_disable` after the rollback, so skipping the retired one changes no outcome and
  reports nothing.

## Invariants and Idempotency
- The rollback runs once per failed `execute` (the action list is drained, then cleared in `finally`).
- A completed rollback: `failures == []` and `left == []`; nothing new is logged or noted; the incident's severity
  stays error.

## Explicit Non-Goals
- No retry of a failed undo step; no automatic repair of a version left behind; no change to the forward steps.
- No new exception type: the note rides on the original error.

## Validation Focus Points
- The middle member of three fails: two go back, one stays, and every surface names that one.
- The original error object is the one the caller catches, with the note appended.
