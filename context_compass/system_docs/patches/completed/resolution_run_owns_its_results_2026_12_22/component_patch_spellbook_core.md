# Component patch: Spellbook Core, the resolution scope - resolution_run_owns_its_results_2026_12_22

## Before (0.2.8345)
- `SpellbookCreationSystem._collect_target_resolution_scope` answered the target plus the nodes of the index on its
  artifact, and as roots the keys of the map on it, or the target alone.
- After conjure that index covered the whole Book, so the deferred plan lane (`run_deferred_resolution_phases_for_
  target_spell`) took every visible spell as its scope: a visibility failure would mark each of them invalid. After any
  spell's cleanup the shared index was cleaned, and the lookup raised "SpellSystemIndex has already been cleaned."

## After (0.2.8346)
- The scope is the target plus what its own Phase 5 blueprint reaches; the target alone when it has none (an existing
  object). The root is the target.
- For a target-local pass this is the scope it had: its index held the target and its dependency closure, and that
  closure's only root is the target.
- For the deferred lane the scope narrows from the Book to the target's closure.

## State and failure deltas
- The deferred lane works after another spell's cleanup, and a visibility failure in it marks its target's closure.

## Validation expectations
- The two unit tests of the lookup, rewritten for the blueprint; a component test that runs the deferred lane after a
  cleanup, failing on 0.2.8345.
