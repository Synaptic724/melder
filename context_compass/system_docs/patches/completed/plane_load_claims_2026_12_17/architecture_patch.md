# Architecture patch: plane_load_claims_2026_12_17

Ticket: https://github.com/Synaptic724/melder/issues/209 (point 1 the 0.2.8336 C13/C14 fixes left open; notes
7816235598 and 7822155699). The owner's go of 2026-12-17: fix it through the Aetheric Mediator plane - understand,
propose, then implement. Written before the code, as the proposal; its five choices settled 2026-12-19.

## Patch scope and non-goals

- Scope: a checkpoint or formation load holds its Aetheric Mediator claim for its whole span, and every frame birth
  takes the FRAME_CREATE claim, so a frame cannot be born by a thread outside the load while the load runs. This
  closes the two races the probes showed - a first frame sealing the spell-id regime before the load's
  `aether_configuration` stage, and a Nexus frame of a recorded name freezing its posture before the frames stage -
  and adds the missing report entry when a recorded frame posture is not applied.
- The plane's two load families, CHECKPOINT_LOAD and FORMATION_LOAD, get their submitters; FRAME_CREATE gets its
  second door (`Aether._create_frame`, the one Nexus uses). Three of the plane's eight families are then live.
- Non-goals: removing or weakening the LoadGate (it still parks foreign root transactions inside frames - the plane
  does not see those); wiring the other five families (index graft, subsystem activate/configure/deactivate, agent
  repair); a cohort or cross-thread join inside the plane; any change to what a load restores when nothing races it;
  #298's wider question of the plane's role.

## Changed-components matrix

| Component | Change | Component patch |
| --- | --- | --- |
| Aether Singleton (Global Runtime) | `_ensure_frame` claims only a birth; `_create_frame` claims too; a thread the active load admits counts as covered; the LoadGate gains a read-only admission query. | component_patch_aether_singleton.md |
| Crystallizer Root, Persistence Record, And Module-World Surfaces | `load_checkpoint` and `restore_formation_record` hold their plane session for the span; the restore engine reports a recorded frame posture it could not apply. | component_patch_crystallizer_root.md |
| Aetheric Mediator Plane | Status: three families live. Docstrings that say the load families are never bound, and that describe the restore engine's re-entry, match the code. | component_patch_aetheric_mediator_plane.md |

Code description patches (concurrency and ordering change): code_description_patch_aether_singleton.md and
code_description_patch_crystallizer_root.md.

## Interface and boundary deltas

- `Aether._ensure_frame(name)` (internal): returns an existing frame without touching the plane (a lookup under the
  Aether lock); only a birth opens FRAME_CREATE. Today every call opens a FRAME_CREATE session, existing frame or not.
- `Aether._create_frame(name)` (internal, Nexus's door): opens FRAME_CREATE before its strict create, as
  `_ensure_frame` does for a birth.
- `Aether._frame_creation_is_already_admitted()` (internal): also True when the calling thread is the load-authority
  holder or an enrolled restore worker.
- `LoadGate.admits_calling_thread() -> bool` (new, read-only, never waits): True while a load holds the gate and the
  caller is its holder or an enrolled worker.
- `CrystalLoaderSystem.load_checkpoint` / `restore_formation_record`: open a plane session - CHECKPOINT_LOAD
  (`world` EXCLUSIVE); FORMATION_LOAD (`world` INTENT + `frame:<target>` EXCLUSIVE, or `world` EXCLUSIVE with no
  target) - before taking load authority, and end it after releasing it: commit on success, fail on error.
- Restore report: a new shortfall reason, `live_frame_posture_kept_recorded_posture_skipped`, when the live frame of a
  recorded name holds a frozen posture other than the recorded one.
- Visible behaviour while a load runs: a frame birth on a thread outside the load - a Spellbook built for a new frame,
  Nexus's frame creation - waits for the load, up to the plane's wait limit (30 s), and then raises the plane's
  refusal naming the load's claim. After the load, Nexus's create of a frame the load restored raises "already
  exists", as any strict create of an existing frame does. Looking up an existing frame never waits.

## Cross-component invariants

1. While a load holds its plane claim, no thread outside the load births a frame (`world` EXCLUSIVE excludes every
   FRAME_CREATE; a formation load's `frame:<target>` EXCLUSIVE excludes births of its target).
2. The load's own threads - the holder, whose plane session is open, and the workers it enrolled in the LoadGate - are
   covered by the load's claim and never open FRAME_CREATE, so the parallel restore driver cannot wait on its own load.
3. A lookup of an existing frame never takes a plane claim and never waits.
4. Order of a load span: plane claim, LoadGate acquire, drain, replay, LoadGate release, plane commit or fail. Every
   claim is released on every path.
5. A recorded frame posture the load does not apply is reported.

## Migration/rollout order

1. Tests written to fail first, GIL off (the probes become tests).
2. The LoadGate query, the Aether frame doors, the loader's plane sessions, the restore shortfall, the docstrings.
3. System documents (the Unknowns entry closes), notch, release note, rebuild, full suite.

## Rollback strategy

Revert the change: no persisted record, format or released public signature changes. The plane claims are
in-memory and released on every path.

## Validation expectations and evidence plan

- A real checkpoint load paused after its plane claim: a foreign `_ensure_frame` of a new name and a foreign
  `_create_frame` wait, and proceed once the load ends.
- The per-frame-id record that a concurrent birth made refuse (the regime race) loads complete.
- Nexus `create_dynamic_frame` of a recorded name during a load waits, then raises "already exists"; the restored
  frame keeps the recorded posture and has no Nexus root.
- A frame frozen with another posture before the load: the load completes with the new shortfall.
- A load that fails releases its claim: a birth right after proceeds at once.
- Formation load with a target: a foreign birth of the target waits; a birth of another frame does not.
- `LoadGate.admits_calling_thread` and `_frame_creation_is_already_admitted` unit cases; `_ensure_frame` of an
  existing frame opens no plane session.
- The parallel restore driver (the default): every existing restore test stays green with the claims in place.
- The full suite, GIL off.

## Ticket coverage map

| Item | Section |
| --- | --- |
| #209 point 1: the spell-id regime race (notes 7814651521, 7816235598) | Scope; invariants 1 and 4 |
| #209 point 1: the same-name posture race (note 7822155699) | Scope; invariants 1 and 2 |
| #209 point 1: the unreported posture (note 7822155699) | Interface deltas (shortfall); invariant 5 |
| src_architecture Unknowns: the two points C13 and C14 left out | Closed by this patch and note 7816242425 |

## Unknowns and decision requests

Decided by the owner on 2026-12-19 (#209 note 7872855057): the recommendation of each of the five below, which
were put to him as decision requests (note 7822521695).
1. Claim only births (recommended) - a lookup of an existing frame skips the plane - or keep today's claim on every
   `_ensure_frame`, which would make every lookup on a foreign thread wait during a load (Spellbook construction in
   an existing frame, Nexus's descriptor refresh while it holds its own lock).
2. Cover the load's restore workers through the LoadGate's enrolment (recommended: Aether owns both and asks the gate)
   - or add a cohort to the plane, against its rule that sessions belong to one thread.
3. A formation load with no target frame claims `world` EXCLUSIVE (recommended: the family's own fallback) - or read
   the record's frame first to claim it alone.
4. A recorded frame posture the load cannot apply: report it and keep the live posture (recommended: as the Aether
   stage does for a configured root) - or refuse the load.
5. A foreign frame birth during a load longer than the plane's 30 s wait fails with the plane's refusal (recommended:
   as foreign root transactions already time out at the LoadGate) - or give frame births a longer wait.

No other unknowns: the call sites of every frame birth, the load verbs, the restore drivers and the plane's admission
were read for this patch (#209 notes 7816235598, 7822155699).
