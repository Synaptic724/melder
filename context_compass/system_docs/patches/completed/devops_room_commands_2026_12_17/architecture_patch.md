# Architecture patch: devops_room_commands_2026_12_17

Ticket: https://github.com/Synaptic724/melder/issues/380, under #371. The design #379 settled with the owner on
2026-12-16 (note 7783673877), refined on 2026-12-16 and 2026-12-17 (#380 notes 7790925291 and 7805565709). Notch:
0.2.8338.

## Objective

1. Agents reach DevOps through room commands, the flat verbs a harness receives as tools: `devops_list_incidents`
   lists the incidents of one conduit's Book, and `devops_validate_pending` runs the full checks that notches and
   late binds left owed there. The codegen room serves both; the capability room serves `devops_list_incidents`,
   since its commands change links and clusters and its `meld` can meet an incident but none of them notches or
   binds; the static room changes nothing and serves neither. (A conduit the capability room hands out is the live
   object, whose own `notch_spell` and binds stay callable; that path is outside the room's commands.)
2. Each capability and codegen room owns one `RiftDevOpsSystem`, the home of what DevOps offers agents in a room. It
   holds the commands' argument contracts and calls the conduit; later DevOps features are a method on it and a thin
   command.
3. `Conduit.list_incidents` and `Conduit.validate_pending` leave Conduit's public surface. Both landed at 0.2.8335,
   after the 0.2.8330 release, so no published API breaks. The check's logic stays on Conduit, beside its Meld and
   creation gate, as private methods the room's DevOps system calls.

## Non-goals

- The structural verbs - notch, staging, the index moves, ownership transfer - stay on Conduit; the conduit split by
  `SystemState` is backlog story #381.
- Other DevOps reads (change records, the recheck state, the information-strategy catalog), acknowledging or
  resolving incidents, a DevOps permission family, and listing across every reachable conduit at once.
- Any change to how incidents are opened, resolved or retained, or to what the check does.

## Changed components

| Component | Change |
| --- | --- |
| Conduit Runtime (Normal and Lesser) | `list_incidents` and `validate_pending` become `_list_incidents` and `_validate_pending`; their argument checks move to `RiftDevOpsSystem`; texts name the room commands. |
| RiftSpace Workstation And Command Surface (RiftSpace Command System) | The base `CommandSystem` gains `devops_list_incidents`, `devops_validate_pending`, two command-name groups and `attach_devops_system`; the capability and codegen lists compose them. |
| Rift DevOps System (new) | `RiftDevOpsSystem` in `src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py`, owned by the capability and codegen rooms. |
| Meld Resolution Runtime; Spellbook Core | Texts only: the meld gate's incident line and the notch's and late bind's owed-check lines name the room commands. |

## Invariants

1. Incidents are opened, converted, resolved and retained exactly as at 0.2.8337; the meld never reads them, and the
   warm meld path is unchanged.
2. The check is unchanged: the same batch, one creation-gate ticket per check, the gate, the deferred lane and the
   full target pass, the failures gathered into one SpellbookValidationError, the passed spell ids returned, nothing
   built, and `()` in an automatic frame.
3. A room command reaches only a conduit its room may reach: the lookup is `_get_conduit_by_id_locked` - raw-runtime
   access, the frame's command enablement and the conduit's command ACL - as every conduit command's is.
4. A command's result is detached: `IncidentRecord` values and spell-id tuples, as the Conduit methods returned.

## Interface deltas

- Removed (unreleased): `Conduit.list_incidents(*, status=None)` and `Conduit.validate_pending(*, spell_ids=None)`.
- Added, in the room command lists, `describe_commands()` and `tool_definitions()`:
  `devops_list_incidents(conduit_id, *, status=None, frame_name=None) -> Tuple[IncidentRecord, ...]` (capability,
  codegen) and `devops_validate_pending(conduit_id, *, spell_ids=None, frame_name=None) -> Tuple[str, ...]` (codegen).
- Internal: `Conduit._list_incidents`, `Conduit._validate_pending`, `CommandSystem.attach_devops_system`,
  `RiftDevOpsSystem`.
- Texts: the meld gate's incident line, the notch's and the late bind's `validation_required` lines, the check's
  batch preface and the argument refusals name the room commands.

## Migration order

1. These patch documents and the mapping note on #380.
2. Tests written to fail first, run with the GIL off.
3. `RiftDevOpsSystem`; the base commands, groups and attach; the capability and codegen rooms build, attach and clean
   it; the Conduit methods made private; the texts.
4. The existing tests of the two Conduit methods move: behaviour tests to the private methods, argument tests to
   `RiftDevOpsSystem`.
5. The system documents, the graph, the notch and the release note's incidents section; the rebuild; the full suite.

## Rollback

Revert the change. No persisted state, record format or released signature changes.

## Risks

- Host code outside a room loses the one owed check that builds nothing; a meld still runs a spell's owed check.
  Accepted on the owner's decision of 2026-12-16 (#380 note 7790925291).
- Behaviour tests call private Conduit methods; accepted with the plan of 2026-12-17 - the contract is the same and
  the room commands have their own tests.
- `devops_validate_pending` runs its checks after releasing the command lock, so another command of the room can run
  meanwhile; see code_description_patch_riftspace_command_surface.md.

## Validation

Failing first: the room lists, the tool definitions, the commands' access refusals and results, the DevOps system's
argument refusals and cleanup, and a component test in a real Nexus room over a dynamic frame - a notch's owed check
listed, run and resolved through the commands. The moved tests keep their assertions. The full suite passes with the
GIL off.

## Unknowns and decision requests

None open. The decisions are the owner's of 2026-12-16 and 2026-12-17 (#380 notes 7790925291 and 7805565709). Not
in scope and not decided: whether host code outside a room ever gets a batch check again (Risks), and the conduit
split by `SystemState` (#381).

## Ticket coverage

| Requirement (#380) | Section |
| --- | --- |
| A DevOps room object in each capability and codegen room | Objective 2; component_patch_rift_devops_system.md |
| The room commands per room kind | Objective 1; component_patch_riftspace_command_surface.md; code_description_patch_riftspace_command_surface.md |
| The two Conduit methods leave the public surface | Objective 3; component_patch_conduit_runtime.md |
| The texts name the room commands | Interface deltas; component_patch_conduit_runtime.md |
