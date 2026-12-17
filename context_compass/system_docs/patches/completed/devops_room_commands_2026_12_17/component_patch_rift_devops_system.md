# Component patch: Rift DevOps System (new) - devops_room_commands_2026_12_17

Parent: architecture_patch.md (Objective 2). Ticket: https://github.com/Synaptic724/melder/issues/380.

## Component purpose and boundary

A new room-local object, `RiftDevOpsSystem`, in src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py:
the home of what DevOps offers the agents of one room. It holds the DevOps commands' argument contracts and calls the
conduit's private DevOps door. It checks no access: the room's command system resolves and gates the conduit first
(component_patch_riftspace_command_surface.md). The incident read and the owed check stay with the conduit
(component_patch_conduit_runtime.md).

## Before/after behavior

- Before (0.2.8337): no such object; the argument checks lived on `Conduit.list_incidents` and
  `Conduit.validate_pending`.
- After: `list_incidents(conduit, *, status=None)` MUST refuse a bad status before touching the conduit, then return
  `conduit._list_incidents(member)`; `validate_pending(conduit, *, spell_ids=None)` MUST refuse bad spell ids before
  touching the conduit, then return `conduit._validate_pending(spell_ids)`.

## Interface deltas

- `RiftDevOpsSystem(*, rift_id, space_id)`; ValueError for an empty id.
- Properties `devops_system_id`, `rift_id`, `space_id`; methods `list_incidents`, `validate_pending`, `cleanup`.
- `status`: None, an `IncidentStatus` member, or "open", "acknowledged", "resolved", "suppressed". Refusals:
  ValueError for another str and TypeError for another type, both naming `devops_list_incidents(status=...)`.
- `spell_ids`: None, or a sequence (a list or tuple) of non-empty str. Refusals: TypeError for a str, a non-sequence
  or a non-str entry, ValueError for an empty id, all naming `devops_validate_pending(spell_ids=...)`.

## State and lifecycle deltas

- State: its id, the owning Rift and room ids, and an `RLock`. It owns no child object.
- Owned by one capability or codegen `RiftSpace`: built after the room's base initialization, attached to the room's
  command system, and cleaned before the room's base teardown, as the codegen room's `CodegenSystem` is. The static
  room MUST NOT build one.
- Cleanup MUST be idempotent; every method MUST refuse after it (RuntimeError from `check_cleaned`).

## Failure mode deltas

The argument refusals above, raised before the conduit is read; RuntimeError after cleanup. The conduit's own errors
propagate unchanged.

## Dependency and ordering constraints

Depends on `IncidentStatus` and on the conduit's `_list_incidents` and `_validate_pending`. Built and attached in
room initialization; cleaned in room teardown before the command system that references it.

## Validation expectations

Unit tests of every refusal and its message with the conduit untouched, of the member and spell-id pass-through and
the unchanged results, of the ids and of cleanup; a component test that each capability and codegen room builds one
for its own Rift and room ids and that removing the Rift cleans it, and that the static room builds none.

## Unknowns and open decisions

None open.
