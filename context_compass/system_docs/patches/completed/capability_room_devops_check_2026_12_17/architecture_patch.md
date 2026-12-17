# Architecture patch: capability_room_devops_check_2026_12_17

Ticket: https://github.com/Synaptic724/melder/issues/380 (reopened). The owner's decision of 2026-12-17 (#380 note
7809434509). Notch: 0.2.8339. Written after the implementation (a gate miss recorded on #380); it describes the change
as built. Its parent design is patch devops_room_commands_2026_12_17 (0.2.8338).

## Patch scope and non-goals

- Scope: the capability room serves `devops_validate_pending` as well as `devops_list_incidents`, because notches happen
  there through the live conduits it hands out, whose own `notch_spell` and binds stay callable. The codegen room
  still serves both; the static room still serves neither.
- Non-goals: any change to what either command does, to `RiftDevOpsSystem`, or to the owed check itself.

## Changed-components matrix

| Component | Change | Component patch |
| --- | --- | --- |
| RiftSpace Workstation And Command Surface | The capability list composes `_DEVOPS_COMMAND_METHOD_NAMES`; the unused `_DEVOPS_READ_COMMAND_METHOD_NAMES` is removed; docstrings name both rooms. | component_patch_riftspace_command_surface.md |
| Spellbook Core | Texts: the notch's and the late bind's owed-check summaries name the capability or codegen room. | component_patch_spellbook_core.md |

Documentation only, no behaviour or interface change and so no component patch: the docstrings of Rift DevOps System
(`RiftDevOpsSystem`) and Conduit Runtime (`AGENT_PURPOSE`, `Conduit._validate_pending`) now say the capability and
codegen rooms serve both commands. No code description patch: the change has no control-flow, error, concurrency or
idempotency delta.

## Interface and boundary deltas

- `devops_validate_pending` is in the capability room's `list_supported_command_methods()`, `describe_commands()` and
  `tool_definitions()`, and `run_command` dispatches it there; it no longer answers `command_not_supported`.
- Internal: `CommandSystem._DEVOPS_READ_COMMAND_METHOD_NAMES` is removed.
- Texts: the owed-check summaries end "... which its next direct meld or devops_validate_pending in a Nexus capability
  or codegen room runs."

## Cross-component invariants

1. Every room kind that can leave an owed check - the capability room through the live conduits it hands out, the
   codegen room through its code - MUST serve the check; the static room MUST serve neither command.
2. Unchanged from patch devops_room_commands_2026_12_17: the commands' conduit lookup and access checks, the command
   lock released before the checks run, and the detached results.

## Migration/rollout order

1. Tests written to fail first, GIL off.
2. The capability list, the removed group, the docstrings and the two summaries.
3. The system documents, the notch 0.2.8339, the release note, the rebuild and the full suite.

## Rollback strategy

Revert the change; no persisted state, record format or released signature changes.

## Validation expectations and evidence plan

The capability room's list, tool schemas, `run_command` dispatch and refusals for both commands, and a component test
that settles a notch's owed check through a real capability room; the full suite with the GIL off.

## Ticket coverage map

| Item | Section |
| --- | --- |
| #380, the owner's decision of 2026-12-17 (note 7809434509) | Scope; Interface and boundary deltas; invariant 1 |

## Unknowns and decision requests

None open.
