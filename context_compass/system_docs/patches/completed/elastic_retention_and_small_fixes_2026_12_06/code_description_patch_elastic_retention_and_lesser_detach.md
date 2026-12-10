# code_description_patch_elastic_retention_and_lesser_detach

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Managed Spell Pools; ConduitWard and Contracts
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Control Flow Commitments
- Elastic sizing (#351): `ManagedSpellQuantity` resolves one effective tuple - baseline, stretch, settle, decay
  percent, decay interval - from the Spell (option, else default) through one helper used by `__init__` and by
  `_rebind_spell`, so construction and rebind cannot size a pool differently.
- Rebind compares the effective tuple with the pool's current one, beside mode, limit, timeout and reset names;
  equal -> re-point only; different -> write every retention field under `_condition` (the pool's leaf lock),
  restart the target at the baseline, recompute the decay step, notify waiters.
- Lesser detach (#354): `ConduitWard.cleanup()`, inside its lock, after its own children are cleaned and before it
  deletes `_parent_conduit`, pops `self._id` from the parent ward's `_lesser_conduits` when the parent and its ward
  still exist.

## Edge and Error Semantics
- A parent deletes its ward only after that ward has cleaned every attached child, so the parent's ward is live
  whenever an attached child is cleaned: the pop reads it directly and catches nothing (corrected 2026-12-06 at
  implementation: this said a missing parent ward is caught as `AttributeError`; a child cleaned after its parent's
  teardown already returned at `_cleaned`).
- `dict.pop(key, None)`: a child already detached (pool return, upgrade, a racing parent clear) is a no-op.
- A pool torn down between `ensure_managed_quantity`'s check and the rebind is left as it is (unchanged).

## Invariants and Idempotency
- `ConduitWard.cleanup()` stays idempotent: the second call returns at `_cleaned`.
- Equal-settings rebinds (an ownership transfer's restamp) change nothing, as before.
- No new lock and no lock-order edge: the pop runs under the child ward's lock (the lock `_detach_for_pool` pops
  under), and a parent iterating its registry walks a snapshot; the pool's writes stay under its leaf lock.

## Explicit Non-Goals
- No change to how a pool return, an upgrade or a parent's teardown detaches children.
- No new retention signal; no change to limited_quantity or queue sizing.
