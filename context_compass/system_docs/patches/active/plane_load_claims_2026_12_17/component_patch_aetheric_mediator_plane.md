# Component patch: Aetheric Mediator Plane - plane_load_claims_2026_12_17

Parent: architecture_patch.md. Ticket: https://github.com/Synaptic724/melder/issues/209. Written before the code.

## Component purpose and boundary

The above-frame admission plane Aether owns. Its package does not change in behaviour; what changes is who submits to
it, and with that its documented status.

## Before/after behavior

- Before: one family live - FRAME_CREATE through `Aether._ensure_frame` only. CHECKPOINT_LOAD and FORMATION_LOAD are
  registered with no submitter (no code outside the plane begins either), while `Aether._ensure_frame`'s comment and
  `Mediator.has_any_active_session`'s docstring describe a checkpoint load holding `world` EXCLUSIVE.
- After: three families live - FRAME_CREATE through both frame doors (births only), CHECKPOINT_LOAD through
  `CrystalLoaderSystem.load_checkpoint`, FORMATION_LOAD through `restore_formation_record`. `TransactionType`'s
  member notes name the submitters; `has_any_active_session`'s account of the restore engine holds as written for the
  loading thread, and names the LoadGate cover for the load's restore workers.

## Interface deltas

None in the package.

## State and lifecycle deltas

None.

## Failure mode deltas

None in the package; the waits and refusals its callers now meet are in the other two component patches.

## Dependency and ordering constraints

The plane stays free of `melder.aether` imports: the load-worker cover is decided by Aether, which owns both the plane
and the LoadGate, not by the plane.

## Validation expectations

The plane's own tests stay green unchanged (no import of `melder.aether` from the package, enforced by test).

## Unknowns and open decisions

None beyond the architecture patch's.
