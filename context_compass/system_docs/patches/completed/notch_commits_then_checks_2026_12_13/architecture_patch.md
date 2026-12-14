# architecture_patch

## Metadata
- Patch ID: notch_commits_then_checks_2026_12_13 (the id predates the owner's choice of design below; it is kept
  because epic #209 cites it)
- Status: draft - written before the code; implementation follows on epic #209 (C15)
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-13T16:00:00Z
- Revised: 2026-12-14 - the owner's direction of 2026-12-13, given after he reviewed a first implementation that
  copied the late bind's mechanics: take the late bind's approach (a failed check never undoes the change), not its
  mechanics. That implementation did not land.
- Revised again: 2026-12-14 - the owner's direction of 2026-12-14: `notch_spell` takes `validate: bool = True`. With
  True the notch checks the version it makes active every time, fresh, whatever the version remembers; with False it
  runs no Phases 1-4 and the version's first meld checks it. The commit validator compiles nothing for a notch, so
  the notch's own check is the only one and False means no check at all.

## Patch Scope and Non-Goals
- One change, one notch (0.2.8334), C15 of epic #209. A notch takes the late bind's approach (#362, the owner's
  decision of 2026-12-09): compiling never undoes the change. A version that fails its check stays active and broken;
  mapping the change ahead and rolling it back is the agent's job.
- The steps:
  1. Inside the window, as since 0.2.8262: the switch (`Spellbook._apply_notch`), then - when `validate` is True,
     the default - the structural check of the version it made active (`Spellbook._check_notched_version`: Phases
     1-4 while it is active, so Phase 3 resolves against it), then the borrower fan-out (the Conduit's after-switch
     hook, design 2). The check runs every time, fresh: a version's remembered result is not trusted, since it can
     be out of date in either direction (a cause removed, or a provider bound, between two notches). Until 0.2.8333
     only a version never compiled was checked. With `validate=False` no Phases 1-4 run; the version is active
     unchecked, its lineage gated as after any notch, and its first meld checks it. The sealed conduits' creation
     gates hold every other meld for the whole window, so nothing runs at the same time as the check.
  2. A check that finds the version broken no longer reverts anything: the verdict stays on the version (its Phase-4
     result; the lineage reads invalid), the borrowers follow, the promotion is journaled, and `_notch_spell` returns
     a SpellbookValidationError whose first line says the notch happened and names the version to notch back to
     (`_notch_broken_line`), chained from the check's own error.
  3. The commit compiles nothing for a notch: `ChangeControlManager._default_structural_validator` returns for it,
     as for a bind since #362. Until 0.2.8333 it compiled a notched member never compiled, which the entry's check had
     always compiled first; with `validate=False` it would compile one at the commit, and a broken one would fail the
     commit with the switch made.
  4. `Conduit.notch_spell` raises that error after `end_transaction(success=True)`: the notch has committed.
  5. Any other error inside the window - the borrower fan-out, or the check failing to run - aborts it as before:
     `_revert_refused_notch`, then `Conduit._undo_borrower_fan_out`, and the transaction ends failed.
- What goes away: the refusal of a broken version (`_notch_refusal_line`, "... so the notch did not happen; ...").
- Non-goals: no change to the notch's threading or seal, to its door refusals (an incoming version not parked in the
  index, an address another spell holds), to the borrower fan-out, to the meld gate or to the late bind. No pin of
  the Book's flag and no late-bind mark: the switch already raises the flag (`_apply_notch` registers the version
  with the RiskManager), and no other meld runs inside the window. The integration file that pinned the refusal
  keeps its name (a rename waits for the owner's word).

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (the notch entry) | modify | a failed check keeps the switch and returns its error | none |
| Conduit Runtime (`notch_spell`) | modify | raises the check's error after the commit | Spellbook Core |
| DevOps Control Plane (commit validator) | modify | a notch commit compiles nothing | none |

## Interface and Boundary Deltas
- **Breaking change:** `Conduit.notch_spell` to a version that fails its structural check no longer refuses with
  nothing moved: the notch stands, the lender and its borrowers select the broken version, its melds raise
  SpellbookValidationError, and the call raises SpellbookValidationError "notch_spell: '<name>' (spell_id <id>) is
  now the active version of the index but failed its structural check, so it stays active and broken; notch back to
  '<outgoing>' (spell_id <id>) to restore the version it replaced." (or "...; the index had no active version before
  it.") plus the validation report, after the notch has committed. A notch to the version already active stays a
  no-op.
- `Conduit.notch_spell(..., validate: bool = True)`, keyword-only (the owner's direction of 2026-12-14): True checks
  the version every time, fresh; False runs no Phases 1-4 and the call never raises for a broken version. A
  `validate` that is not a bool raises TypeError before anything starts. Calls that do not pass it are unchanged in
  form; with True they now check a version checked before too.
- Internal: `Spellbook._notch_spell(..., validate=True)` returns `Optional[SpellbookValidationError]` (the check's
  error, or None) instead of the Spell; the Conduit returns the Spell it resolved. `_notch_refusal_line` becomes
  `_notch_broken_line`. `_check_notched_version` no longer skips a version with a Phase-4 result or a Phase-5 root
  blueprint.

## Cross-Component Invariants
- Compiling never undoes a notch: a version that fails its check stays active, claimed, routed and published for the
  lender, and its borrowers follow it.
- The check runs inside the window, so no other meld runs at the same time as it (unchanged since 0.2.8262).
- An error inside the window that is not the check's verdict still leaves the structure as it was.

## Migration and Rollout Order
1. This patch and its consumption mapping on #209 (before any code).
2. Failing-first tests, the GIL off: the integration file that pinned the refusal rewritten to the new contract,
   with the fresh check (a second notch to a broken version raises again; a version fixed meanwhile passes; a version
   broken meanwhile raises) and `validate=False` (no check, no raise, the melds still refuse it); a component file for
   a meld on another thread issued during the check (it waits for the window, then builds a sound version or raises
   a broken one's report); Conduit unit tests that the check's error is raised after a successful commit, that
   `validate` reaches the Spellbook and that a non-bool is refused; the validator's unit tests (a notch commit
   compiles nothing).
3. The change in spellbook.py, conduit.py and change_control_manager.py.
4. The notch, meld and late-bind suites, then the full suite once.
5. src_architecture, src_components, tests_components, the source graph, the release note (breaking change), the
   expert guide on governed change, notch 0.2.8334; assets and bundles rebuilt last.

## Rollback Constraints
- Nothing persisted changes shape; reverting the commit restores the refusal.

## Risks and Unknowns
- Tests elsewhere that expect the refusal fail and are rewritten to the new contract; the notch suites find them.

## Ticket Coverage Matrix
| requirement (C15; the owner's direction of 2026-12-13) | patch section | validation |
|---|---|---|
| a failed check never undoes the notch | Scope (step 2) | the rewritten integration file |
| a broken version stays active and broken, borrowers too | Interface deltas | integration: index, borrowers, melds |
| the call says so and names the way back | Interface deltas | integration: the message's first line |
| no meld runs at the same time as the check | Cross-component invariants | component: the waiting meld |
| the error is raised after the commit | Scope (step 4) | unit: raised after `end_transaction(success=True)` |
| every notch checks fresh unless `validate=False` (2026-12-14) | Scope (step 1) | integration: re-notch, fixed, broken |
| `validate=False` runs no Phases 1-4, at the notch or its commit | Scope (steps 1, 3) | integration; unit: validator |
