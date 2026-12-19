# Code description patch: Crystallizer Root - plane_load_claims_2026_12_17

Parent: component_patch_crystallizer_root.md. Written before the code.

## Control flow

`CrystalLoaderSystem.load_checkpoint(checkpoint_id)` (and `restore_formation_record`, with FORMATION_LOAD and
`{"target_frame_name": target_frame_name}`):
1. `check_cleaned()`; take the loader lock (unchanged).
2. With an Aether host: `session = aether.aetheric_mediator.begin(transaction_type=CHECKPOINT_LOAD,
   submitter=self._plane_identity, metadata={"checkpoint_id": checkpoint_id})`. A refusal raises here, before load
   authority; nothing has been taken.
3. In a `try`: `acquire_load_authority(...)` (gate, then drain), then the body the verb has today (enrol the cohort,
   plan, execute, remember the payload), with `release_load_authority()` in its own `finally` (unchanged).
4. On any exception: `depth = session.leave()`; when 0, `mediator.fail(session, reason=<the error>)`; re-raise.
   On success: `depth = session.leave()`; when 0, `mediator.commit(session)`.
5. Without an Aether host: steps 2 and 4 are skipped (unchanged bare-record posture).

`RestoreEngine._posture_frame(frame_name, posture)`:
1. `frame = Aether()._ensure_frame(frame_name)` (the loading thread or an enrolled worker: never a plane wait).
2. New: `live = frame.frame_configuration`; when `live` is frozen and `not live.matches_posture(posture)`, add the
   shortfall `("frame", frame_name, "live_frame_posture_kept_recorded_posture_skipped")`. The check runs before the
   bind because a conflicting bind cleans the attempted posture.
3. `frame.bind_frame_configuration(posture)` and `self._postured_frames.add(frame_name)` (unchanged).

## Edge and error semantics

- A nested load on the holding thread joins its own open session; `acquire_load_authority` then refuses it ("LoadGate
  is already held ..."), its `leave` returns 1, and it re-raises without ending the outer session.
- The plane session ends after the LoadGate is released, so a foreign root transaction never waits on a gate whose
  load already gave up the plane, and the claim outlives the whole replay.
- `fail` and `commit` release the claims on every path, even when an end hook raises (the plane's law).

## Invariants and idempotency

- One plane session per load span, owned by the loading thread, ended exactly once.
- The loader's identity is created once and cleaned once by the loader.

## Explicit non-goals

- No change to the LoadGate span, the drain, the cohort enrolment or either restore driver.
- No retry of a refused load.
