# Component patch: RiftSpace Workstation And Command Surface - capability_room_devops_check_2026_12_17

Parent: architecture_patch.md. Ticket: https://github.com/Synaptic724/melder/issues/380. Written after the
implementation; it describes the change as built.

## Component purpose and boundary

The room's mediated command layer: each room composes its own command list from the base `CommandSystem`'s name
groups. This patch changes only the capability room's composition and the base's groups.

## Before/after behavior

- Before (0.2.8338): the capability room listed `devops_list_incidents` alone (`_DEVOPS_READ_COMMAND_METHOD_NAMES`);
  `run_command("devops_validate_pending", ...)` answered `command_not_supported` there.
- After: the capability room MUST list both DevOps commands (`_DEVOPS_COMMAND_METHOD_NAMES`), right before the help
  commands, as the codegen room does; the static room MUST list neither.

## Interface deltas

- `devops_validate_pending` joins the capability room's list, catalog rows and tool definitions.
- `_DEVOPS_READ_COMMAND_METHOD_NAMES` is removed from `CommandSystem`; nothing else reads it.

## State and lifecycle deltas

None: the capability room already built, attached and cleaned its `RiftDevOpsSystem` at 0.2.8338.

## Failure mode deltas

The capability room no longer refuses `devops_validate_pending` through `run_command`; the command's own refusals
(the room's lookup, the DevOps system's argument checks) and the check's errors apply there as in the codegen room.

## Dependency and ordering constraints

None beyond the parent patch.

## Validation expectations

Each room's list; the capability room's catalog rows, tool schemas, `run_command` dispatch, reach and closed-frame
refusals for both commands; the lock-release test in both rooms; a component test in a real capability room.

## Unknowns and open decisions

None open.
