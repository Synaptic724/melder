<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: CrystallizerCache: a save waits for a held file

- **From:** commit 13f755cbd (Melder 0.2.8368). Not built.
- **Built from:** the plan in part 2 of #545 (for #513, #514, #540, #545, #546), approved by the owner on 2026-12-29.

## Behavior (`src_components.md`, "Crystallizer Root, Persistence Record, And Module-World Surfaces", and where a
refused save is described)
- "a PermissionError is retried up to `REPLACE_ATTEMPTS` (5) attempts" for the build plans stays.
- new (#540): a checkpoint save on Windows tries the rename up to 25 times (`CrystallizerCache.RENAME_ATTEMPTS`), 3
  seconds in all, where it tried 8 times, 0.28 seconds. The store's lock is held meanwhile, as today.

## Also (`tests_components.md`)
The two open lines go: the storage folders on a real system with a deleted cache folder, and the two untried ways a
transfer can fail (#513, #514). macOS stays "not run" until the hosted CI has run them.

## Unknowns
None.
