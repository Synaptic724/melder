# Component patch: Crystallizer Root, Persistence Record, And Module-World Surfaces - plane_load_claims_2026_12_17

Parent: architecture_patch.md. Ticket: https://github.com/Synaptic724/melder/issues/209. Written before the code.

## Component purpose and boundary

The crystallizer's loader (`CrystalLoaderSystem`) runs the two load verbs, `load_checkpoint` and
`restore_formation_record`, each under load authority (the LoadGate span) and through the restore engine. This patch
makes each verb hold its Aetheric Mediator claim for the span and makes the engine report a recorded frame posture it
could not apply.

## Before/after behavior

- Before: a load takes only the LoadGate, which parks foreign root transactions inside frames; frame births are not
  excluded, so a birth on another thread inside the span can decide the restored world's spell-id regime or keep its
  own posture on a recorded frame. A frozen conflicting posture on a recorded frame is kept silently.
- After:
  - The loader MUST own one plane identity (`Identity(kind="crystallizer", ...)`), created in `__init__` and cleaned
    in `cleanup`, and each load verb with an Aether host MUST, inside its loader lock and before
    `acquire_load_authority`, open a plane session: CHECKPOINT_LOAD for `load_checkpoint` (`world` EXCLUSIVE);
    FORMATION_LOAD for `restore_formation_record` with `target_frame_name` as its metadata (`world` INTENT plus
    `frame:<target>` EXCLUSIVE, or `world` EXCLUSIVE with no target).
  - The session MUST end after `release_load_authority`: leave, then commit on success or fail with the error on any
    exception - only when the leave returns depth 0. A nested load on the holding thread joins the open session (same
    identity, same thread), the LoadGate refuses it as today, and its leave returns depth 1, so the outer load's
    claim is untouched.
  - `RestoreEngine._posture_frame` MUST add the shortfall `live_frame_posture_kept_recorded_posture_skipped` for the
    frame when, before binding, the live frame's posture is frozen and does not match the recorded one; the bind then
    runs as today and keeps the live posture.
  - Without an Aether host (the bare-record posture) nothing changes: no gate, no plane.

## Interface deltas

- No public signature changes. New shortfall reason `live_frame_posture_kept_recorded_posture_skipped`.

## State and lifecycle deltas

- New owned field on `CrystalLoaderSystem`: `_plane_identity` (an Identity), cleaned and deleted in `cleanup`. The
  plane never cleans an identity; its owner does.

## Failure mode deltas

- A load whose plane admission is refused - another load's claim, or a frame birth in flight, holding a scope past the
  plane's 30 s wait - raises the plane's RuntimeError before taking load authority; nothing is built.
- A drain timeout or a replay failure ends the session through `fail` after the LoadGate is released; the claim is
  released on every path, so a birth waiting on it proceeds.

## Dependency and ordering constraints

Plane claim, then LoadGate acquire and drain, then the replay; LoadGate release, then the plane session ends. The
restore engine's frame births run on the loading thread (covered by its open session) or on the restore workers the
loader enrolled (covered through the LoadGate - component_patch_aether_singleton.md).

## Validation expectations

Component, with a real checkpoint load paused after its claims: a foreign `_ensure_frame` of a new name and a foreign
`_create_frame` wait and proceed after the load; the per-frame record a concurrent birth used to make refuse loads
complete; Nexus `create_dynamic_frame` of a recorded name waits, then raises "already exists", and the restored frame
keeps the recorded posture with no Nexus root; a frame frozen with another posture before the load gives the new
shortfall; a failed load releases its claim; a targeted formation load blocks a birth of its target only. Every
existing restore test (the parallel driver is the default) stays green.

## Unknowns and open decisions

Decision requests 3 and 4 of the architecture patch, settled by the owner on 2026-12-19 (recommendations).
