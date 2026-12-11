# architecture_patch

## Metadata
- Patch ID: spell_id_registry_2026_12_09
- Status: implemented at 0.2.8327; merged into src_architecture, src_components, tests_components and the
  source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-09T21:50:00Z
- Updated: 2026-12-09T22:43:53Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8327), GitHub story #361 under epic #359; the owner's decisions of 2026-12-09:
  - one registry type for identity lookup and deduplication: a dict from spell_id to its owning Spellbook, claimed in
    one atomic call. Under process-wide unique spell ids the Aether owns one that every frame uses; under per-frame
    ones each frame owns its own. The regime, sealed when the first frame is born, picks which;
  - a spell_id is registered whenever a Book takes ownership of it - every bind, before conjure too (a behaviour
    change) - and released wherever the Book gives it up; explicit release, not garbage collection;
  - the frame keeps its address claims and its index registry; its live links to each Book's id set go;
  - the mediator keeps ordering multi-step transactions and gets no spell_id claim; its late-claim recorder
    (`extend_embargoes`) arbitrates.
- Non-goals: the index registry and its readers (`find_index_for_spell`, `find_conduit_id_for_spell`, transfer's
  reads); ordering `cleanup_spell` (#273); the other transaction families; the dead `_update_owned_spell_id`.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| AethericFrame Services | modify | the registry type; the frame holds the one its regime gives it; links retired | none |
| Aether Singleton (Global Runtime) | modify | the shared registry; `_check_for_spell` reads it; `_get_all_spell_ids` retired | AethericFrame Services |
| Spellbook Core (Binding and Conjure) | modify | claim at the bind guard, release at every giving-up point, `ensure_bound`, no conjure preflight | AethericFrame Services |
| ConduitWard and Contracts | modify | a transfer moves the registry entry with the ids | AethericFrame Services |
| Transaction Admission Plane (Scope Acquisition) | modify | `extend_embargoes` refuses a key another request holds | none |

## Interface and Boundary Deltas
- New internal type `SpellIdRegistry` (`src/melder/aether/aetheric_frame/spell_id_registry.py`): `claim`,
  `release`, `move`, `owner_of`, `cleanup`. `AethericFrame.spell_id_registry` exposes the frame's.
- Retired internals: the frame's per-Book links and `has_spell`, `spells_in_index`, `_has_spell_unless_cleaned`,
  `_spells_in_index_unless_cleaned`, `_find_index_for_spell_unless_cleaned` (its only caller was the retired sweep);
  `Aether._get_all_spell_ids` and `Aether._aetheric_frame_view` (read only by the two retired cross-frame sweeps);
  `Spellbook._spell_id_integrity_checker` and its message helper; `register_conduit_spells` and
  `Aether._add_spells_to_aether` lose their `spell_ids` parameter.
- `Aether._check_for_spell` returns bool (every caller used its truth value).
- Public API: no signature changes. Behaviour: a Book binding an object another Book in its uniqueness scope holds is
  refused at that bind, before conjure too; `ensure_bound` answers such an object as found even when the other Book
  wins a race; `registered_spell_id`, `check_if_bound` and `inspect_spell` see pre-conjure registrations.
- `extend_embargoes` raises RuntimeError, recording nothing, when another request holds one of the new keys.

## Cross-Component Invariants
- A spell_id has at most one owner in its uniqueness scope; the owner is in the registry exactly while the id is in
  that Book's `_spell_ids` (claim before the add, release after the discard, both under the Book's own path).
- A claim is one `dict.setdefault` call with a fresh entry object, so of two racing Books exactly one sees its own
  entry stored; only the owning Book releases or moves its entry. Release, move and cleanup serialize on the
  registry's leaf lock (read the entry, then delete or replace it); claims and reads take none.
- The duplicate check (`_spell_id_registered`, `Aether._check_for_spell`) is one dict lookup, whatever the number of
  Books and frames.
- An exclusive key is never held by two requests: late claims are checked against other holders first.

## Migration and Rollout Order
1. Story #361's decisions and this patch, with the consumption mapping in its Notes.
2. Failing-first tests with the GIL off: two Books racing one object before and after conjure, in one frame and in
   two under process-wide ids; per-frame ids in two frames; `ensure_bound` across Books; release and rebind;
   transfer; teardown; the registry type; `extend_embargoes`.
3. `SpellIdRegistry`; the Aether's and the frame's placement; the Spellbook's claim and release points; the readers;
   conjure; transfer; `extend_embargoes`; the retired tests rewritten to the registry.
4. #359's probes and walk benchmark; one full run with the GIL off; documents, release note, notch, graph, rebuild.

## Rollback Strategy
- Rollback trigger: a regression the change reaches.
- Rollback steps: revert the change's commits; nothing persisted records the registry.
- Post-rollback verification: the suites the change reached pass again.

## Validation Expectations and Evidence Plan
- #359's race probes: no round in which two Books own one spell_id; the walk benchmark flat across Books and frames.
- Component tests with real Books for each acceptance criterion of #361; unit tests for the registry and the
  embargo manager. Evidence: the Notes of #361.

## Ticket Coverage Map
- Epic: #359 (spell_id_ownership)
- Story: #361 (spell_id_registry)
- Tasks: none

## Unknowns and Decision Requests
- Decided 2026-12-09 (the owner): see Patch Scope.
- UNKNOWN: which existing tests bind one object in two Books of one scope; the full suite names them.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: all four steps, landed at 0.2.8327: the registry, its placement, the claims and releases, the readers,
  conjure, transfer and `extend_embargoes`; the tests that bound one object in two Books of one scope changed on
  purpose; the full suite passes with the GIL off; #359's probes show no duplicate (0 of 200 rounds in each case) and
  the duplicate check costs the same at 1 Book and 300, in 1 frame and 50.
- What remains: nothing in this patch. The first-frame seal on Nexus's frame path (`Aether._create_frame`) is an open
  question filed in #209.
- Next entrypoint: none; the canonical documents carry the change.
