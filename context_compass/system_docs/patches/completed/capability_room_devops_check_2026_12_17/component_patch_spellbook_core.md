# Component patch: Spellbook Core - capability_room_devops_check_2026_12_17

Parent: architecture_patch.md. Ticket: https://github.com/Synaptic724/melder/issues/380. Written after the
implementation; it describes the change as built.

## Component purpose and boundary

The Spellbook opens a `validation_required` incident for a version a notch or a late bind made active without its
full check; the incident's summary tells the reader where that check runs. This patch changes only the text of
those two summaries.

## Before/after behavior

- Before (0.2.8338): `Spellbook._notch_pending_summary` and `Spellbook._late_bind_passed_summary` ended "... which
  its next direct meld or devops_validate_pending in a Nexus codegen room runs."
- After: both MUST end "... which its next direct meld or devops_validate_pending in a Nexus capability or codegen
  room runs.", since both rooms now serve the command. The rest of each summary is unchanged.

## Interface deltas

The two summaries' text, as `IncidentRecord.summary` shows it. No signature or record field changes.

## State and lifecycle deltas

None: when an incident opens, what it pins and how it settles are unchanged.

## Failure mode deltas

None.

## Dependency and ordering constraints

The wording follows the capability room's list (component_patch_riftspace_command_surface.md); both land in one
change.

## Validation expectations

The component test's expected summary (`_owed_summary` in the DevOps room commands component test) names "a Nexus
capability or codegen room"; the notch and late-bind incident tests that read the summary pass unchanged otherwise.

## Unknowns and open decisions

None open.
