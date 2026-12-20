# Architecture patch: aether_always_present_fields_2026_12_20

Ticket: https://github.com/Synaptic724/melder/issues/209 (correctness_defects). The owner's direction of 2026-12-20:
the Aetheric Mediator plane always exists on a live Aether, so the defensive `getattr` that reads it goes, properly;
and the Python of the C17 and #382 landings is held to the synaptic code rules and corrected where it falls short.

## Objective
1. Aether reads the objects it builds in `__init__` directly: the plane, the LoadGate, the frame registry, the
   Crystallizer, Nexus and the utility system. Every `getattr` and `None` guard on them goes. None of them can be
   None or missing on a live Aether: `__init__` builds them all or raises and discards the instance, and `cleanup`
   deletes them only at its end, after which a guarded read raises AttributeError exactly as a direct one does.
2. The C17 and #382 Python meets the typing rules: `Aether._frame_creation_transaction` gets its return annotation,
   `NestedTransactionJoiner` imports its typing-only collaborators under `TYPE_CHECKING`,
   `RestoreEngine._posture_frame` types its posture instead of `Any`, and `CrystalLoaderSystem` no longer quotes its
   `Aether` annotations.

## Non-goals
- No behaviour change on any reachable path, and no public API change.
- The plane's per-thread session map, read with `getattr` on a `threading.local` where the attribute is genuinely
  absent on a thread that never opened a session, is left for the owner's decision.
- Optional fields (`_configuration`, `_default_frame`) keep their None checks.

## Changed components
- Aether Singleton: the guards in `cleanup`, `cleanup_aetheric_frames`, `_detach_cleaned_frame`, the four frame-door
  methods, `_frame_creation_is_already_admitted` and the four load-authority verbs; the two RuntimeErrors only those
  guards could raise ("Aether frame registry is unavailable.", "Aether LoadGate is unavailable."); the docstrings and
  comments that described an absent plane or registry.
- Aetheric Mediator Plane: `NestedTransactionJoiner`'s imports only.
- Crystallizer Root: `RestoreEngine._posture_frame`'s annotation and `CrystalLoaderSystem`'s annotations only.

## Invariants
- A live Aether holds its plane, LoadGate, frame registry, Crystallizer, MutationResearch, Nexus, utility system,
  spell-id registry and release registry from the end of `__init__` until `cleanup` deletes them.
- `_frame_creation_is_already_admitted` keeps its cleaned-plane answer: a birth that passed `check_cleaned` just
  before `cleanup` began finds the plane cleaned and completes without a claim.

## Interface deltas
- None public. Internal: the two unreachable RuntimeErrors leave the Raises sections that listed them.

## Migration order
1. The code.
2. The three unit tests that set `_aetheric_frames = None` on a live Aether - a state production never reaches -
   are removed.
3. The system documents (the absent-plane and unavailable-registry wording, the moved citations), the source graph,
   the notch to 0.2.8342, the release note header and the rebuild.

## Rollback
- Revert the commit; nothing persisted or published changes.

## Ticket coverage
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | aether.py guards, Raises sections and comments | test_aether, the frame-door and load suites |
| Objective 2 | the four typing edits | the full suite, the asset and bundle checks |
