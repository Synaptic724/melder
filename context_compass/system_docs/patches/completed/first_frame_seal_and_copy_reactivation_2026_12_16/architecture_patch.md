# Architecture patch: first_frame_seal_and_copy_reactivation_2026_12_16

Ticket: https://github.com/Synaptic724/melder/issues/209 (C13 and C14). The owner's go of 2026-12-16: fix both as one
change, each with a test written to fail first. Notch: 0.2.8336.

## Objective

1. C13 - every first frame seals the spell-id regime, whichever path creates it. `Aether._ensure_frame_locked` seals it
   (`_collapse_configuration_on_first_frame`) before it inserts the process's first frame; `Aether._create_frame`, the
   strict path `NexusFrameManager._create_configuration` takes, inserts the frame without it. A first frame born
   through Nexus therefore leaves a configured per-frame regime reported but not applied (every frame shares the
   process-wide registry, and one class bound in two frames is refused at the second bind), and with nothing
   configured installs and freezes no configuration. Measured on 0.2.8327 and again on 0.2.8335 (probe
   `probe_nexus_first_frame_regime.py`, identical output).
2. C14 - a borrowed copy made active again wakes the consumers waiting under its keys, as an added copy does.
   `Spellbook._add_contracted_spell` announces the copy's frame key, and a framed copy's type key, to the Book's
   collection-dependent watchers (`_mark_collection_dependents_dirty`), then marks its SpellContract consumers (rule 2).
   `Spellbook._reactivate_contracted_spell`, the path a lender's notch fan-out takes for a parked copy, does only the
   rule-2 mark. A consumer refused for lack of a provider while the copy was parked no longer resolves the copy as a
   contract and waits under the frame key instead, so it keeps its "nothing registered provides it" refusal after the
   copy is active again; a consumer bound fresh resolves the copy. Measured on 0.2.8335 with a version grant notched
   away and back (probe `probe_c14_version_grant_reactivation.py`, 9cd76e2f3).

## Non-goals

- The FRAME_CREATE plane claim. `_create_frame` also inserts its frame with no FRAME_CREATE claim, which `_ensure_frame`
  takes; whether that matters during a checkpoint load is UNKNOWN (not probed) and stays on #209.
- The park side. `_deactivate_contracted_spell` marks only SpellContract consumers too; whether a collection consumer
  (`list[Frame]`) keeps a parked copy in its plan is UNKNOWN and stays on #209. A parked copy's consumer is refused
  correctly today (the rule-2 mark reaches it while it still resolves the copy).
- #210's general waiting-consumer watchers. This patch closes the one reactivation path C14 measured.

## Changed components

| Component | Change |
| --- | --- |
| Aether Singleton (Global Runtime) - Aether Frame Registry | `_create_frame` runs `_collapse_configuration_on_first_frame()` inside its lock hold, after the name check and before the insert. |
| Spellbook Core (Binding and Conjure) - contracted copies | `_reactivate_contracted_spell` announces the copy's frame key (and a framed copy's type key) after releasing the Book lock, before its rule-2 mark, once the Book has conjured. |

## Invariants

1. Every first frame of a process, whichever creator inserts it (`_ensure_frame_locked` or `_create_frame`), seals the
   spell-id regime before it is inserted, in the same hold of the Aether lock: an installed configuration is frozen
   and its regime sealed; with none installed the defaults are installed, sealed and frozen. Later frames seal
   nothing.
2. A borrowed copy that becomes active in a conjured Book - added or reactivated - announces the same keys to the
   Book's collection-dependent watchers: its frame key and, for a copy bound under a spellframe or a binding name, its
   class's type key (`CompilerPhase3._hidden_type_key`). The announcement runs after the Book lock is released, then
   the rule-2 contract mark, then the RiskManager registration.
3. Unchanged: the seal never raises; a mark failure is logged and propagates with the map change it followed kept
   published; meld reads neither.

## Interface deltas

None public. Behaviour: a per-frame regime configured before a first frame born through Nexus now applies, and with
nothing configured that frame installs and freezes the defaults, as any first frame does. A borrower's consumer
refused for lack of a provider re-resolves at its next meld once a lender's notch reactivates the copy.

## Migration order

1. Patch documents and the mapping note on #209.
2. Tests written to fail first (GIL off): `_create_frame` unit tests and a Nexus first-frame component test (C13); a
   reactivation unit test and a version-grant component test (C14).
3. The two edits, the docstrings, the system documents, the notch and the release note; the rebuild; the full suite.

## Rollback

Revert the two edits; no state, format or public signature changes.

## Risks

- More re-gating: a reactivation now re-gates the Book's collection-dependent consumers of the copy's keys, as an add
  does - each recompiles its phases 1-4 at its next meld. It runs only on a notch's fan-out or an index-link refresh,
  never on a warm meld.

## Ticket coverage

| Item | Section |
| --- | --- |
| #209 C13 | Objective 1, invariant 1, component_patch_aether_frame_registry.md |
| #209 C14 | Objective 2, invariant 2, component_patch_spellbook_contracted_copies.md |
