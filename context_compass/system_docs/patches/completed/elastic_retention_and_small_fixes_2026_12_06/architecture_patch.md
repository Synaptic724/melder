# architecture_patch

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Patch Scope and Non-Goals
- One pass of four tickets the owner chose on 2026-12-06, landed together, one notch each:
  - #354: a lesser torn down for good (`permanent_cleanup()`) leaves its parent's lesser registry, so
    `Aether.get_conduit_by_id` stops answering it at once, as it already does for a lesser returned to its pool.
  - #355: `new_ulid()` encodes its 26 characters with 13 lookups of a 1,024-entry table of character pairs
    instead of 26 single-character steps; the output is byte for byte what it was. It lands only if it measures
    faster.
  - #353: `Pack` and `Package` leave Melder (Breaking): the root exports, `utilities/helpers/package.py` and their
    tests go; MelderOps carries its own copy, integrated by its agents from a ticket in its tracker.
  - #351: the elastic managed pool's five retention settings, fixed today, become optional bind options of a
    managed binding in `elastic` mode - `managed_spell_baseline_idle`, `managed_spell_stretch_percent`,
    `managed_spell_settle_time_seconds`, `managed_spell_decay_percent_per_interval` and
    `managed_spell_decay_interval_seconds` - each None by default, which keeps today's value. They are binding
    settings, recorded in the binding manifest and the SpellCrystal and replayed by restore and graft.
- Non-goals: a new managed mode (the story's `adaptive_elastic`, re-scoped by the owner to options on `elastic`);
  new demand signals (concurrent leases); prewarming; changing the defaults; #352's docstring guide, #347's
  investigation and #209's C-items, which wait.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Conduit Runtime (Normal and Lesser) | modify | #354: a hard lesser teardown detaches from its parent; #351: `bind`/`bind_inactive` facades take the five options | ConduitWard and Contracts |
| ConduitWard and Contracts | modify | #354: `cleanup()` pops its conduit from the parent's registry; `cleanup_all_lesser_conduits` walks a snapshot | none |
| Binding Pipeline (Bind, Spell, SpellIndex) | modify | #351: Bind validates the five, Spell keeps them, the manifest hashes the ones set; `scan_bind` and `SpellBinder` take them | none |
| Spellbook Core (Binding and Conjure) | modify | #351: `bind`/`bind_inactive` take the five and pass them to Bind | Binding Pipeline |
| Managed Spell Pools | modify | #351: an elastic pool is sized from its Spell's five settings; a rebind takes new ones | Binding Pipeline |
| Crystallizer Root, Persistence Record, And Module-World Surfaces | modify | #351: the crystal records the five (record 5.1.0) and replay passes them to bind | Binding Pipeline |
| Public API and Runtime Guardrails | modify | #353: `Pack` and `Package` leave the root and the bind guard | none |
| Logging and Initialization Helpers (utilities) | modify | #355: `new_ulid` encodes by character pairs; #353: `utilities/helpers/package.py` is deleted | none |

## Interface and Boundary Deltas
- Breaking (#353): `from melder import Pack, Package` and `melder.utilities.helpers.package` no longer exist
  (ImportError / ModuleNotFoundError). Remedy: `functools.partial` or a plain callable for argument binding; MelderOps
  carries its own copy. The bind guard and the agent-documentation manifest lose `Package`.
- Additive (#351): five keyword-only options on `Spellbook.bind`, `Spellbook.bind_inactive`, `Conduit.bind`,
  `Conduit.bind_inactive`, `SpellBinder.as_managed_spell_quantity` and `scan_bind`; `Spell` and `BindingManifest`
  gain five read-only properties; `SpellCrystal.managed_spell_options()` and `managed_bind_options()` carry them.
  Refused before any registry change (ValueError / TypeError naming the remedy): on another existence, on a mode
  other than `elastic`, a wrong type or a bool, a value out of range, a baseline above the limit.
- Behaviour (#354): `Aether.get_conduit_by_id` raises its not-found ValueError for a lesser torn down with
  `permanent_cleanup()` (it returned the cleaned conduit); `Conduit.cleanup_lesser_conduits()` keeps working when
  each child detaches itself while the walk runs.
- None (#355): `new_ulid()` and `ULID_Factory.new_ulid` return the same strings for the same clock and random bytes.

## Cross-Component Invariants
- A parent's lesser registry holds only lessers that are attached and live: a pool return and a hard teardown
  both remove the child, so the ID walk never answers a cleaned conduit.
- A binding that sets none of the five options has the binding hash it had before they existed: the manifest
  hashes an option's line only when it is set, so no creation-cache bundle or record identity moves.
- An elastic pool's effective settings are the Spell's options where set and today's defaults elsewhere
  (baseline min(20, limit), stretch 0, settle 1800 s, decay 10% per 600 s); `describe()` shows the effective values.
- A record that predates the options (5.0.x) replays with every option unset - today's pool.

## Migration and Rollout Order
1. Tickets: claims, routes, decisions; the MelderOps integration ticket.
2. #354 with its failing-first component test; #355 with a before/after measurement and an encoding contract test.
3. #353: remove the exports, the module and its tests; adapt the agent-metadata test.
4. #351: Bind, Spell, manifest, the doors, the pool, the crystal and replay, with tests.
5. One full run with the GIL off; then system docs, the managed-spells guide, the release note, four notches
   (0.2.8319-0.2.8322) and the asset and bundle rebuild.

## Rollback Strategy
- Rollback trigger: a regression in a suite the diff reaches, or #355 not measuring faster (then #355 alone is
  dropped and its notch is not taken).
- Rollback steps: revert the commits of the failing item; #351's record keys are additive (a 5.0 reader ignores
  them, and 5.1 replay treats their absence as unset).
- Post-rollback verification: the suites the diff reached pass again.

## Validation Expectations and Evidence Plan
- Failing-first tests, the GIL off: #354's hard-retired lesser is not found by id while its siblings are and a
  soft-returned one is not; `cleanup_lesser_conduits()` cleans every child. #355: the pair encoding equals the
  single-character encoding for fixed clock and random inputs; decoders round-trip; leading character 0-7.
  #351: Bind refusals per option; the hash of an unset binding is unchanged and of a set one differs; the pool
  sizes and behaves (controlled clock) from the options; a rebind takes new options; the crystal records them and
  restore and graft replay them; `scan_bind` and `SpellBinder` pass them. #353: the root imports fail.
- Evidence source: the Notes of #354, #355, #353 and #351.

## Ticket Coverage Map
- Epic: none
- Story: STORY-2026-12-01-managed-spell-adaptive-elastic (#351), re-scoped
- Tasks: TASK-2026-12-03-permanent-lesser-live-id (#354), the new_ulid task (#355), TASK-2026-12-02-retire-pack
  (#353)

## Unknowns and Decision Requests
- Decided 2026-12-06 (the owner): this scope; #351 as options on `elastic`, not a new mode; #355's table as a
  module-level tuple, kept only if faster; #353 removed from Melder with a ticket for the MelderOps agents to
  integrate `Package` (they build a wheel from the landed Melder); agent_systems' two users of `Package` are out of
  scope.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: all five steps of the migration order at 0.2.8319-0.2.8322 (the Notes of #354, #355, #353
  and #351); #355 measured faster at every thread count, so it landed; the full suite passes with the GIL off.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
