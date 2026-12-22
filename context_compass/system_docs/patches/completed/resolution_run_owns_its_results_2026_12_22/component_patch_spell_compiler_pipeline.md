# Component patch: SpellCompiler and Validation Pipeline - resolution_run_owns_its_results_2026_12_22

## Before (0.2.8345)
- `CompilerPhase5.run_frame_wide` built, for the Book's visible spells, one `SpellSystemIndex` and a map of every root's
  `RootResolutionBlueprint`. It set the index on every owned spell's artifact, gave each owned constructed spell its
  own blueprint (a root's from the map, any other built for it), and left the map and the index on the artifact of the
  spell the run was started with, the Book's first.
- Phases 6 and 7 read both from the artifact of the Book's first spell at that moment, a different spell if the first
  one was removed in between.
- `SpellCompilerArtifact.cleanup` cleaned the spell's blueprint, the index and every blueprint in the map.
- No one cleaned the blueprint of a root no spell keeps one for (an existing object's, a borrowed spell's) unless the
  first-bound spell was cleaned.

## After (0.2.8346)
- `ResolutionRunArtifacts` (spell_compiler/system/resolution_run_artifacts.py) holds the pair for one run:
  - owns: the index, and each blueprint in the map no spell has taken;
  - does: takes the pair from Phase 5 (`store`), hands a root's blueprint to its spell (`take_blueprint`), serves the
    index and the whole map to Phases 6 and 7, and cleans what it still owns (`cleanup`);
  - must not: clean a blueprint a spell took, or outlive its run.
- `SpellCompilerSystem` owns one. One system serves one run, and its cleanup ends the run's pair; on a system that runs
  Phase 5 again, storing the new pair ends the old one first.
- `CompilerPhase5.run_frame_wide` stores the pair, then gives each owned constructed spell its blueprint through
  `take_blueprint`, building one for a spell that is no root. An existing object gets none, and its later-phase state
  is invalidated as before. Nothing is left on the spell the run was started with.
- `CompilerPhase5.run_local` is unchanged in result: its target gets its blueprint, and its own map and index.
- Phases 6 and 7 read the run's pair.

## Interface deltas
- See the architecture patch: `run_artifacts` on the whole-Book entries; two getters and one setter removed.

## State and failure deltas
- After a whole-Book run an artifact's `_spell_system_index_phase5` and `_entire_dag_blueprint_phase5` are those of the
  spell's own last target-local run, or None.
- `SpellSystemValidationState.nodes` refers to the run's index mapping, which is empty once the run has ended. Nothing
  in src reads it.
- A run that fails after Phase 5 stored the pair still cleans it: the system's cleanup runs in the run's `finally`.
- A spell removed between two phases of a run no longer decides whether the later phase finds the pair.

## Dependency and ordering
- `store` runs before any spell is given its blueprint, so a failure while giving them leaves each blueprint with one
  owner.
- The run's end cleans the pair before `cleanup_phase_artifacts_after_resolution`; that pass reads neither.

## Validation expectations
- Phase 5-7 verdicts, diagnostics and component-of calls are unchanged in their suites.
- After any one spell's cleanup, every other spell's own blueprint is live.
- After a run, on success and on failure, its index and every blueprint no spell took are cleaned, and none a spell
  holds is.
