# Code description patch: Aether Singleton (Global Runtime) - plane_load_claims_2026_12_17

Parent: component_patch_aether_singleton.md. Written before the code.

## Control flow

`Aether._ensure_frame(name)`:
1. `check_cleaned()`; type check; registry check (unchanged).
2. Lookup: under `self._lock`, `frame = self._aetheric_frames.get(name)`; when present, heal the default pointer for
   "default" exactly as `_ensure_frame_locked` does and return it. The lock is released before step 3.
3. Birth: when `_frame_creation_is_already_admitted()` is False, run `_ensure_frame_locked(name)` inside
   `_frame_creation_transaction(name)` (FRAME_CREATE: `world` INTENT + `frame:<name>` EXCLUSIVE); otherwise run it
   directly. `_ensure_frame_locked` re-checks the name under the lock - another thread may have created it while this
   one waited - then seals the first frame's regime and inserts, as today.

`Aether._create_frame(name)`:
1. `check_cleaned()`; type check; registry check (unchanged).
2. Under `self._lock`, refuse an existing name with the ValueError it raises today; release the lock.
3. When not already admitted, run steps 4-5 inside `_frame_creation_transaction(name)`.
4. Under `self._lock`, refuse the name again if it now exists (the load, or another creator, may have made it while
   this thread waited), seal the first frame's regime, construct and insert - the body it has today.

`Aether._frame_creation_is_already_admitted()`:
1. Plane absent or cleaned: True (unchanged - teardown must still create frames).
2. `mediator.has_any_active_session()`: True (unchanged - the thread's outer transaction covers the birth).
3. `self._load_gate is not None and self._load_gate.admits_calling_thread()`: True - the active load's holder or an
   enrolled restore worker, covered by the load's claim.
4. Otherwise False.

`LoadGate.admits_calling_thread()`: under the gate's condition lock, return
`holder is not None and (caller == holder or caller in cohort)`. It never waits and skips the cleaned check, like
`is_held` and `describe` (after cleanup the holder is the None tombstone, so it returns False).

## Edge and error semantics

- No thread waits on the plane while holding the Aether lock: the lookup releases it first, and both bodies re-take it
  after admission.
- A refused FRAME_CREATE (wait limit) raises the plane's RuntimeError out of `_frame_creation_transaction`, which
  fails the session and releases its claims; nothing is inserted.
- An exception inside the locked body fails the FRAME_CREATE session (unchanged) and propagates.
- The default-pointer heal and the first-frame seal keep their exact current behaviour; the seal is still a no-op once
  any frame exists.

## Invariants and idempotency

- A frame name is inserted at most once (the locked re-check), whoever waited.
- `_ensure_frame` stays idempotent for an existing name and never opens a plane session for it.
- An admitted thread never opens FRAME_CREATE, so the load's own threads cannot wait on their own load's claim.

## Explicit non-goals

- No change to what a FRAME_CREATE claim covers, to the plane's wait limit, or to the LoadGate's waiting semantics.
- No cross-thread session sharing in the plane.
