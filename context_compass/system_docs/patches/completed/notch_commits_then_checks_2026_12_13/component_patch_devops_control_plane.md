# component_patch: DevOps Control Plane (the commit's structural validator)

## Metadata
- Patch ID: notch_commits_then_checks_2026_12_13
- Component: DevOps Control Plane - `ChangeControlManager._default_structural_validator`,
  src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py
- Created: 2026-12-14 for the owner's `validate` parameter (architecture patch, Metadata)

## Before
- Only a notch entered: it compiled a notched member with no Phase-4 result and no Phase-5 root blueprint. Since
  0.2.8262 the notch entry always checked such a member first, so the validator met it checked and skipped it. A bind
  compiles nothing here since #362 (0.2.8328).

## After
- It compiles nothing for any transaction type: the notch entry's check is the only one, and `validate=False` runs
  none. Without this a notch with `validate=False` would compile a never-compiled version at its commit, and a broken
  one would fail the commit with the switch made (the shape of the bug S8 fixed at 0.2.8262).
- It stays the manager's default structural validator (`set_structural_validator` replaces it). Its resolvers
  (`_resolve_spellbook_for_staged`, `_resolve_spells_for_binding_keys`) stay: the dirty marker uses them.

## State and Failure Deltas
- A notch commit can no longer fail on a structural verdict.

## Validation Expectations
- Unit: a notch commit compiles none of its staged members, in every spelling of the notch type; the staged Book and
  spells still resolve through the conduit ids for the dirty marker.
