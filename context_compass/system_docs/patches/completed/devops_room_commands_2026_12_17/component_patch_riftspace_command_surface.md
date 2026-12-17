# Component patch: RiftSpace Workstation And Command Surface - devops_room_commands_2026_12_17

Parent: architecture_patch.md (Objective 1). Ticket: https://github.com/Synaptic724/melder/issues/380.

## Component purpose and boundary

The room's mediated command layer (src/melder/nexus/rift/command_system/): the base `CommandSystem` and the static,
capability and codegen subclasses resolve frames, conduits and spells through the room's ACL and run the room's
commands. Each room composes its own command list. This patch adds two DevOps commands to the base and composes them
into the capability and codegen lists; the DevOps work itself belongs to the Rift DevOps System
(component_patch_rift_devops_system.md).

## Before/after behavior

- Before (0.2.8337): no room command reads incidents or runs owed checks.
- After: the base `CommandSystem` carries `devops_list_incidents` and `devops_validate_pending`. The capability room
  MUST list `devops_list_incidents` only; the codegen room MUST list both; the static room MUST list neither. The
  listed ones MUST sit right before the help commands, which stay last, and MUST appear in `describe_commands()`
  and `tool_definitions()`.

## Interface deltas

- `devops_list_incidents(conduit_id, *, status=None, frame_name=None) -> Tuple[IncidentRecord, ...]`; `status` is
  annotated `Optional[Literal["open", "acknowledged", "resolved", "suppressed"]]`, so its tool schema is an enum.
- `devops_validate_pending(conduit_id, *, spell_ids=None, frame_name=None) -> Tuple[str, ...]`; `spell_ids` is
  annotated `Optional[List[str]]`, an array of strings in the tool schema.
- `attach_devops_system(devops_system)` (internal), and the name groups `_DEVOPS_READ_COMMAND_METHOD_NAMES` and
  `_DEVOPS_COMMAND_METHOD_NAMES`.
- Both commands MUST resolve the conduit with `_get_conduit_by_id_locked` (raw-runtime access, the frame's command
  enablement, the conduit's command ACL) before anything else reads it.

## State and lifecycle deltas

- Slot `_devops_system: Optional[RiftDevOpsSystem]`, None until the room attaches one; `attach_devops_system` MUST
  refuse None (TypeError).
- Cleanup MUST drop the reference without cleaning the system: the room owns and cleans it.

## Failure mode deltas

- No DevOps system attached (the static room): RuntimeError "This room has no DevOps system: DevOps commands are
  served by capability and codegen rooms."
- A conduit outside the room's reach: the lookup's ValueError; the frame closed to commands: its ValueError.
- An unlisted name through `run_command`: its usual refusal payload (`command_not_supported`).
- The DevOps system's argument refusals and the check's own errors propagate unchanged.

## Dependency and ordering constraints

- The capability and codegen rooms MUST attach their DevOps system right after their base initialization, before
  the room is used.
- `devops_validate_pending` MUST release the command lock before the checks run (code_description_patch).

## Validation expectations

- Each room's list and the help commands' position; the rows of `describe_commands()` and the schemas of
  `tool_definitions()`; `attach_devops_system(None)`; the static room's refusal; `run_command` refusals; reach and
  frame refusals; the results of both commands, direct and through `run_command`; the lock-release test.

## Unknowns and open decisions

None open: the rooms that serve each command are the owner's decision of 2026-12-17 (#380 note 7805565709).
