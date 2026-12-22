# Architecture patch: resolution_run_owns_its_results_2026_12_22

Ticket: https://github.com/Synaptic724/melder/issues/384 (cleanup_breaks_other_spells), a story of #209. The owner's
rule and go of 2026-12-22 (notes 7958335107 and 7962658929): a spell owns its own parts, and a Spellbook owns its
spells. One landing at 0.2.8346.

## Objective
1. What a whole-Book resolution run builds for the Book belongs to that run. Phase 5 builds one blueprint per spell and
   gives each to its own spell; it also builds two things for the Book: the map of every root's blueprint and the
   `SpellSystemIndex`. Until now both were left on spells - the map on the first-bound spell, the index on every owned
   spell - and `SpellCompilerArtifact.cleanup` cleaned them as that spell's own, so cleaning up one spell destroyed
   blueprints other spells still use. The run keeps both now, hands them from Phase 5 to Phases 6 and 7, and cleans
   them when it ends.
2. After a cleanup, every other spell keeps its own blueprint, whatever the bind order: a meld that must recompile does
   so, and never meets "RootResolutionBlueprint has already been cleaned." or runs a plan over a removed definition.
3. A target's resolution scope - the ids a target-local pass and the deferred plan lane cover - is read from the
   target's own blueprint, not from an index left on it.

## Non-goals
- Which spells a cleanup flags (#386), what a provider's arrival reaches (#385), incidents for a cleanup (#387) and a
  whole Spellbook's teardown (#388).
- The order of marks in the meld gate: it marks a rechecked spell's structure valid before it gates its old plan. No
  known path fails between the two after this change (the owner's go, note 7962658929).
- A target-local run. Its map and index cover its target alone and stay on that spell, as its own parts.
- `SpellCompilerArtifact.cleanup`: unchanged. What it finds is the spell's own.
- A blueprint a later run replaces: dropped without cleaning, as today, because another thread may still read it.

## Changed components
- SpellCompiler and Validation Pipeline: a new `ResolutionRunArtifacts`; `SpellCompilerSystem` owns one; the whole-Book
  entries of `CompilerPhase5`, `CompilerPhase6` and `CompilerPhase7` and their `SpellCompiler` facades take it.
- Spellbook Core: `SpellbookCreationSystem._collect_target_resolution_scope`.

## Invariants
- A blueprint has one owner: the spell it was given to, or the run that built it. A run never cleans a blueprint a spell
  holds, and a spell's cleanup never cleans another spell's.
- After a whole-Book run, no spell holds the run's map or index.
- Each run has its own pair, so two runs of one Book, or a meld during one, never read a pair the other cleaned.
- Phases 6 and 7 of a whole-Book run read what Phase 5 of the same run built.
- Verdicts, diagnostics, component-of records and per-spell plans are what they were.

## Interface deltas
- Public: none.
- Internal: `CompilerPhase5/6/7.run_frame_wide` and `SpellCompiler.run_phase_root_blueprints`,
  `run_phase_system_validation` and `run_phase_change_control` take a keyword-only `run_artifacts`.
  `SpellCompilerSystem`'s three methods keep their signatures and pass its own. Phases 6 and 7 of a whole-Book run on a
  `SpellCompilerSystem` that ran no Phase 5 raise RuntimeError, as they did for a spell with no parked map.
- `CompilerPhase5._set_spell_system_index_phase5` and Phase 6's two getters go: nothing calls them.

## Migration order
1. Tests first: the reproducer's two cases, the deferred lane after a cleanup and the ownership of a run's results,
   each failing on 0.2.8345.
2. The source: `ResolutionRunArtifacts`, Phases 5 to 7, the facades, `SpellCompilerSystem`, the scope lookup; then the
   tests that read the pair from an artifact after a direct whole-Book phase call.
3. The system documents, the source graph, the notch, the release note, the asset and bundle rebuild, the full suite.

## Rollback
Revert the landing's commit: the pair returns to the spells, and with it the defect.

## Coverage (patch section -> implementation -> validation)
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | resolution_run_artifacts.py; compiler_phase_5.py, _6.py, _7.py; spell_compiler.py; spell_compiler_system.py | unit tests of the holder and the system; a component test of a run's end, on success and on failure |
| Objective 2 | the same | component tests of the reproducer's parts 2 and 3, written to fail first; the reproducer re-run |
| Objective 3 | spellbook_creation_system.py: `_collect_target_resolution_scope` | the two scope unit tests, rewritten; a component test of the deferred lane after a cleanup |
