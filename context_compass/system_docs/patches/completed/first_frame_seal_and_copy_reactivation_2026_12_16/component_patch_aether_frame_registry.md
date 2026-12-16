# Component patch: Aether Frame Registry (C13 of #209)

Patch: first_frame_seal_and_copy_reactivation_2026_12_16 (architecture_patch.md, Objective 1 and invariant 1).

## Before

`Aether._create_frame(name)` (src/melder/aether/aether.py:1412-1468): `check_cleaned`, a str name, a live registry;
under the Aether lock, the registry check again, ValueError for an existing name, then the new `AethericFrame` is
inserted (and becomes the default frame for "default"). It never calls `_collapse_configuration_on_first_frame`, so a
first frame inserted here leaves the regime unsealed: `_process_wide_unique_spell_ids` keeps its `__init__` value (True)
whatever configuration is installed, and that configuration stays unfrozen; with none installed, none is installed.

`Aether._ensure_frame_locked(name)` (aether.py:1285-1336) calls the seal first in its lock hold, then gets or inserts.

## After

`_create_frame`, in its one lock hold: the registry check, the existing-name ValueError, then
`self._collapse_configuration_on_first_frame()`, then the insert. The seal is a no-op once any frame exists (its own
first check), so only the process's first frame seals; a refused name seals nothing.

## Interface deltas

None. Docstring: `_create_frame`'s Contract gains the seal, in the same words as `_ensure_frame_locked`'s.

## State and failure deltas

- A first frame born through `_create_frame` leaves `_configuration` installed and frozen and
  `_process_wide_unique_spell_ids` equal to its regime, as `_ensure_frame` does.
- The seal never raises (unchanged), so `_create_frame` raises only what it raised before.

## Dependency and ordering

- Lock order unchanged: the seal runs inside the Aether lock hold `_create_frame` already takes, as in
  `_ensure_frame_locked`; it takes no other lock.
- After the name check, so a refused duplicate name changes nothing.

## Validation expectations

- Unit (tests/unit/melder/aether/test_aether.py): a first `_create_frame` with a per-frame configuration installed seals
  False and freezes it; with nothing installed it installs and freezes the defaults; a second `_create_frame` seals
  nothing (a configuration installed between the two stays unfrozen). The duplicate-name refusal before the seal is
  read in the code, not tested.
- Component (tests/component/melder/aether/test_aether_component_configuration_collapse_on_first_frame.py): a first
  frame created by `Nexus.frame_manager.create_dynamic_frame` after `Aether.configure(per-frame ids)` runs per-frame
  ids: one class bound in two frames registers in both.
