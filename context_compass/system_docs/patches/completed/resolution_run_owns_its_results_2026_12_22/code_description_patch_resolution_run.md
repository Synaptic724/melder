# Code description patch: a whole-Book run's results - resolution_run_owns_its_results_2026_12_22

Required by the change: lifecycle and cleanup ownership, and data handed between worker threads.

## Control flow of one run
1. `run_resolution_phases_for_conduit` makes one `SpellCompilerSystem`, which makes one empty `ResolutionRunArtifacts`.
2. Phase 5 builds the index and the root map, calls `store`, then for each owned visible spell:
   - an existing object: its later-phase state is invalidated; it is given no blueprint;
   - a constructed spell: `take_blueprint(spell_id)` returns its blueprint if it is a root, and the run stops owning it;
     otherwise a blueprint is built for it. The spell's artifact keeps it.
3. Phase 6 validates over `system_index` and `root_blueprints`; Phase 7 records component-of over the owned roots of
   `root_blueprints`. Both read blueprints spells already took.
4. The run's `finally` cleans the `SpellCompilerSystem`: its `ResolutionRunArtifacts` first, then the compiler and the
   validator.

## Edge and error semantics
- Reading `system_index` or `root_blueprints` before `store` raises RuntimeError naming the missing Phase 5.
- After `cleanup` every method raises the standard "has already been cleaned." RuntimeError.
- `store` on a holder that still has a pair cleans that pair first: a `SpellCompilerSystem` that runs Phase 5 twice.
- A phase that times out can still be running when the run is cleaned. `take_blueprint` and the cleanup each remove a
  blueprint with one `dict.pop`, so exactly one of them gets it: a spell can never be given a blueprint the run cleans.

## Invariants and idempotency
- `cleanup` is idempotent. It cleans the index once and each blueprint still owned once.
- No lock is added. The phase scheduler runs the three phases one after another, and each run has its own holder.

## Explicit non-goals
- No change to what Phase 5 builds, to which spells it publishes to, or to when a run happens.
- Blueprints a later run replaces on a spell are dropped uncleaned, as before.
