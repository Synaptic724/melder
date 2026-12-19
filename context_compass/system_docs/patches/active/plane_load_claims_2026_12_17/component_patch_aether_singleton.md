# Component patch: Aether Singleton (Global Runtime) - plane_load_claims_2026_12_17

Parent: architecture_patch.md. Ticket: https://github.com/Synaptic724/melder/issues/209. Written before the code.

## Component purpose and boundary

Aether owns the frame registry, the LoadGate and the Aetheric Mediator plane. Frames are born through two doors:
`_ensure_frame` (create-or-return, used by Spellbook construction, the restore engine, Nexus's descriptor manager and
the default frame) and `_create_frame` (strict, used by Nexus's frame manager). This patch changes how both doors
meet the plane, and adds one read to the LoadGate.

## Before/after behavior

- Before: `_ensure_frame` opens a FRAME_CREATE session on every call unless the calling thread already holds a plane
  session, whether or not the frame exists; `_create_frame` takes no claim at all. No load holds a plane claim, so
  neither door ever waits for a load, and a frame can be born inside a load's span.
- After:
  - `_ensure_frame` MUST first look the name up under the Aether lock and return an existing frame (healing the
    default pointer as today) without touching the plane. Only when the frame is absent does it open FRAME_CREATE -
    unless the thread is already admitted - and run `_ensure_frame_locked`, which re-checks, seals the first frame's
    regime and inserts, as today.
  - `_create_frame` MUST refuse an existing name at once (ValueError, no wait), then open FRAME_CREATE unless the
    thread is already admitted, then run its strict body, which re-checks the name under the lock.
  - `_frame_creation_is_already_admitted` MUST return True when the plane is absent or cleaned (as today), when the
    calling thread holds an open plane session (as today), or when the LoadGate admits the calling thread - the
    active load's holder or one of its enrolled restore workers, whose births the load's claim already covers.
  - `LoadGate.admits_calling_thread()` MUST answer, without waiting and without a cleaned check (like its other
    reads), whether a load holds the gate and the caller is its holder or an enrolled worker.

## Interface deltas

- New: `LoadGate.admits_calling_thread() -> bool`.
- Internal behaviour of `_ensure_frame`, `_create_frame` and `_frame_creation_is_already_admitted` as above; no
  signature changes.

## State and lifecycle deltas

None: no new field on Aether or the LoadGate; FRAME_CREATE sessions are opened and ended inside one call, as today.

## Failure mode deltas

- A birth on a thread outside an active load waits for the load's claim, up to the plane's wait limit (30 s), and then
  raises the plane's RuntimeError ("transaction ... was refused: ...", naming the blocking scope and holder).
- `_create_frame` of an existing name raises ValueError without waiting (it waited on nothing before either).
- A lookup of an existing frame raises only what it raises today (a cleaned Aether, an unavailable registry).

## Dependency and ordering constraints

The plane is constructed with Aether before any frame (unchanged). The admitted check reads the plane first, then the
LoadGate; neither read takes the Aether lock. The lookup takes the Aether lock and releases it before any plane wait,
so no thread waits on the plane while holding the Aether lock.

## Validation expectations

Unit: `admits_calling_thread` - open gate False; holder True; enrolled worker True; foreign thread False; after
release and after cleanup False. `_frame_creation_is_already_admitted` - the same four thread cases. `_ensure_frame`
of an existing frame opens no plane session; a birth opens FRAME_CREATE and waits on a held `world` EXCLUSIVE claim;
`_create_frame` likewise, and refuses an existing name without waiting. Component: the load cases in
component_patch_crystallizer_root.md.

## Unknowns and open decisions

Decision requests 1, 2 and 5 of the architecture patch, settled by the owner on 2026-12-19 (recommendations).
