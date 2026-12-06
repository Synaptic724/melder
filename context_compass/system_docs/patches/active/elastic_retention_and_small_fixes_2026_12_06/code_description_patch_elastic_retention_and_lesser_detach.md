# code_description_patch_elastic_retention_and_lesser_detach

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Managed Spell Pools; ConduitWard and Contracts
- Status: active
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T09:57:24Z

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
- A parent whose ward was deleted (its teardown finished) leaves nothing to detach from: the missing attribute is
  caught as `AttributeError` at that one read, as `_get_lesser_conduit` already does after hard teardown.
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
