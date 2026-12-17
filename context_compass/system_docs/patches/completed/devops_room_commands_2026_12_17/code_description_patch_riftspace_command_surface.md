# Code description patch: the DevOps room commands - devops_room_commands_2026_12_17

Parent: component_patch_riftspace_command_surface.md. Ticket: https://github.com/Synaptic724/melder/issues/380.
Written after the implementation (a gate miss recorded on #380); it describes the code as built.

## Trigger justification

Concurrency: `devops_validate_pending` releases the room's command lock before its checks run, while the command's
Rift gate ticket stays held - a lock-ordering choice the component patch alone does not pin.

## Control flow

devops_list_incidents(conduit_id, status, frame_name):
1. `check_cleaned()`.
2. Enter the command action (Rift gate ticket, action hooks, memory on success), then take the command lock.
3. `_require_devops_system()`; resolve the frame; resolve the conduit with `_get_conduit_by_id_locked`.
4. Return `devops_system.list_incidents(conduit, status=status)`, still under the lock (a short read).

devops_validate_pending(conduit_id, spell_ids, frame_name):
1. `check_cleaned()`.
2. Enter the command action.
3. Under the command lock: `_require_devops_system()`, resolve the frame, resolve the conduit.
4. Release the command lock.
5. Return `devops_system.validate_pending(conduit, spell_ids=spell_ids)`, inside the command action.

## Edge and error behavior

- No DevOps system, a conduit out of reach, or a frame closed to commands: the command raises before the DevOps
  system or the conduit is asked, and the action exits without a memory record.
- Argument refusals come from the DevOps system before the conduit is read.
- The check's errors (SpellbookValidationError after the batch, MeldExecutionError at once, RuntimeError for a
  cleaned conduit or a closed creation gate) propagate unchanged; nothing is rolled back.

## Invariants and idempotency

- The command lock is never held while a check runs; the Rift gate ticket spans the whole command, so a room removal
  waits for it.
- Each check holds one creation-gate ticket of the conduit, as before; the commands add no lock.
- Repeating a command is safe: the read changes nothing, and a second check of a settled lineage finds nothing owed.

## Non-goals

No new lock, no batching across conduits, no change to the check itself, and no memory record of the check's
content beyond the command action's own.

## Validation focus

The lock-release test: inside the check, another command of the room that takes the command lock MUST finish within
its bound. The refusal tests: nothing reaches the conduit when the room refuses.
