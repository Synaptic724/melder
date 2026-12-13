# component_patch: ConduitWard and Contracts (Subcomponent: Ownership Transfer)

## Metadata
- Patch ID: transfer_rollback_reports_2026_12_12
- Component: ConduitWard and Contracts - its Ownership Transfer subcomponent,
  src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py
- Created: 2026-12-12T14:33:11Z

## Before
- `execute`'s failure path ran `_rollback`, `_lift_disable(gated=True)` and `_record_incident`, then re-raised the
  original error. `_rollback` dropped every exception an undo step raised (`except Exception: continue`) and the
  cluster restore's; `_rollback_inactive_members` moved the parked members back in one loop inside one
  `except Exception: pass`, so the first failure stopped the rest; `_rollback_creations_move`,
  `_restore_contract_entry`, `_restore_contract_entry_with_fallback` and `_restore_cluster_shares` swallowed theirs;
  `_rollback_spellbook_move`
  swallowed its owner-id write. `TransferOfOwnership` had no logger; the incident's summary was the original error.
  Measured (C11 probe, 0.2.8331 and 0.2.8330): a part-way failure left a parked version in the target Book with
  nothing said, and the target's teardown later cleaned the source's live index.

## After
- `_rollback() -> List[str]`: every step runs newest first as before; each that raises adds
  "<step qualname>: <ErrorType>: <message>" to the returned list; the cluster restore's failure is added the same way.
- `_rollback_inactive_members`: each member moves back under its own SafeGuard of both Book locks; a member that
  fails stays where it is, the loop goes on, and after it a RuntimeError names the members left behind, chained from
  the first error.
- `_rollback_creations_move`: a failed take-out from the target no longer stops the restore to the source; afterwards
  it raises naming the spell_id. `_restore_contract_entry` and `_restore_contract_entry_with_fallback` raise what
  they could not restore (an AttributeError from a primary ward without the restore method still reaches the
  fallback ward). `_restore_cluster_shares` restores every share it can and raises naming the ones it could not, a
  cluster gone meanwhile included. `_rollback_spellbook_move`'s owner-id write raises like the rest of it.
- `execute`'s failure path: `failures = _rollback()`; `_lift_disable(gated=True)`; `left = _versions_left_in_target`
  (the index's members whose spell_id the target Book owns, active or parked; a failed check is itself a failure);
  when `failures or left`: `_report_incomplete_rollback` logs one ERROR line and adds one note to the error;
  `_record_incident(summary, exc, failures, left)`; `raise`.
- `_record_incident`: details gain `rollback_failures` and `left_in_target`; with versions left behind the severity is
  critical, the summary ends "(rollback incomplete: ...)" and `details["repair"]` names
  `cleanup_spell(spell_id=<its spell_id>)` through the target conduit for each parked version left there.
- `_logger`: the source conduit's SafeLogger, borrowed at construction, its reference deleted at cleanup.
- Added 2026-12-13: a failure of the ERROR line ("The ERROR line could not be logged: ...") or of the
  `ownership_transfer_failed` incident ("The ownership_transfer_failed incident could not be recorded: ...") is added
  to the original error as a note; both handlers dropped it before (`except Exception: pass`).
- Added 2026-12-13: the disable undo step registered by `_mark_lineage_disabled` is
  `partial(_restore_disabled_validity, state, prev_validity, prev_reason)`: a cleaned state - the one the flip
  unregistered - is left alone; a live one gets its validity and change reason back. Before, the step called
  `state.set_validity` directly and raised AttributeError on a retired state (it reads `_risk_manager`, which the
  state's cleanup deleted), on every transfer that failed after the flip.

## State and Failure Deltas
- New observable on an incomplete rollback: an ERROR log line, a note on the re-raised error, a critical incident.
- No new failure: the reporting is best-effort and never replaces the original error.

## Dependency Ordering
- No conduit lock in the rollback (as before). `_rollback_inactive_members` takes both Book locks per member instead
  of once (same order); `_versions_left_in_target` takes the target Book's lock alone; the logger and the incident
  manager take only their own. No new lock-order edge.

## Validation Expectations
- Component, the GIL off: three parked versions, the middle one's move back refused - the other two are back in the
  source, the middle one in the target; the error's note names it; the incident is critical with the failure, the
  version (parked) and the repair; one ERROR line; a completed rollback adds nothing (severity error, empty lists, no
  note, no ERROR line).
- Unit: `_rollback` returns each failing step and runs every step; the restore helpers raise what they could not
  restore and still restore the rest; the disable undo restores a live state and skips a retired one, reporting
  nothing either way.
- Component (2026-12-13): the target conduit's `cleanup_spell(spell_id=...)` of the version the rollback left
  parked there retires it, and the target's later teardown leaves the source's index and its melds alone.
