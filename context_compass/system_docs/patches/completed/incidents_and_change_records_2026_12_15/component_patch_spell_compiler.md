# component_patch: SpellCompiler and Validation Pipeline (Phase 6's verdict recorder stops swallowing)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: SpellCompiler and Validation Pipeline - `SpellSystemValidationSystem._record_conduit_resolution_state`,
  src/melder/aether/spellbook/spell_compiler/system/spell_system_validation_system.py:220-267
- Created: 2026-12-15, after architecture_patch.md's rewrite of 20:30Z, written before the code; code read at melder
  0.2.8334 (codex_features2)
- Version: part of the one change at 0.2.8335 (architecture_patch.md, Metadata)
- Settled: architecture_patch.md scope 8 and settled choice 10 - the recorder stops swallowing errors in this change.
- Companion: code_description_patch_reasons_and_gate.md (the verdict publishers, which propagate into this recorder
  after the change).
- Path abbreviations (under src/melder/aether/):
  - `svs` spellbook/spell_compiler/system/spell_system_validation_system.py
  - `p6` spellbook/spell_compiler/phases/compiler_phase_6.py; `scsys` spellbook/spell_compiler/spell_compiler_system.py
  - `scs` spellbook/spellbook_creation_system.py; `sb` spellbook/spellbook.py; `cd` conduit/conduit.py
  - `meld` conduit/meld/meld.py
  - `sss` aetheric_frame/dev_ops/spell_system_states/spell_system_states.py
  - `crs` aetheric_frame/dev_ops/spell_system_states/conduit_resolution_state.py

## Before (0.2.8334, as read)
- `validate` runs the strategies, then - when a conduit id is given - calls the recorder (svs:184-196), and returns
  the aggregated state; it is a verdict-only surface that raises nothing for an ERROR verdict (svs:198-217).
- The recorder (svs:220-267) returns at once for no conduit id (svs:237-238); takes `invalid` with an error
  diagnostic, else `valid` (svs:240-245); publishes the spell-level verdict of every node of the index
  (svs:247, 251-255), the root-level verdict of every blueprint key (svs:248, 256-260) and the diagnostics
  (svs:261), and clears the conduit's dirty flag after a pass with no error (svs:262-264). The four calls sit in
  `try: ... except Exception: return`, commented "Resolution state is best-effort; diagnostics still returned to
  caller." (svs:250-267): a failure skips every later call silently, and `validate` returns as if the verdicts had
  been recorded.
- What can fail inside it:
  - the registry cleaned: `get_or_create_conduit_resolution_state` raises RuntimeError (sss:1289-1291), reached by
    the bulk writers and the diagnostics write (sss:1635-1636, 1691-1692, 1716-1717);
  - a conduit state cleaned meanwhile (`drop_conduit_resolution_state`, sss:1446-1473): its `check_cleaned` raises
    RuntimeError (crs:356, 514, 647; crs:784 through `clear_conduit_dirty`, sss:1778-1781);
  - after the DevOps patch, a RiskManager error that the bulk publishers no longer swallow (crs:375-385, 533-543).
- Every caller reaches the recorder through `SpellSystemValidationSystem.validate` (svs:188-196):

| Caller | Path to Phase 6 (read) |
|---|---|
| conjure | `_prepare_resolution_for_conjure` (scs:517-545) -> `run_resolution_phases_for_conduit` (scs:1664-1723) -> the conduit-wide Phase 6 unit (scs:3487-3507) -> `SpellCompilerSystem.run_phase_system_validation` (scsys:440-479) -> `CompilerPhase6.run_frame_wide` (p6:330-392; `validate` at p6:374-384) |
| `Conduit.validate_resolution()` | cd:7303 -> `Spellbook._run_resolution_phases_for_conduit` (sb:9673-9700) -> scs:1664-1723 -> the same unit, which notes it runs from `validate_resolution` (scs:3488-3490) -> p6:330-392 |
| the meld's target pass | the gate's resolution step (meld:1368-1394) and the deferred lane's full pass (meld:1142-1146) -> `Spellbook._run_resolution_phases_for_target_spell` (sb:9702-9732) -> scs:1729-1838 -> `_run_target_foundational_resolution_phases` (scs:2418-2476, `system_validation_local`) -> scsys:481-513 -> `CompilerPhase6.run_local` (p6:394-511; `validate` at p6:494-504) |
| `Conduit.validate_pending()` (new; the conduit runtime patch) | the full check a direct meld runs (architecture_patch.md, scope 4): the same target pass |
| others, callers not traced | `SpellCompilerSystem`'s all-phases sequence (scsys:868-897, Phase 6 at 892-897); `SpellbookCreationSystem.run_resolution_phases` (scs:1505-1542) |

- Phase 6's visibility-gap path publishes its `invalid` verdicts directly, outside the recorder and without a try
  (p6:464-478); unchanged.

## After
- The `try`/`except Exception: return` around the four calls (svs:250-267) goes. The calls run in the same order;
  the first one that raises ends the recorder, and its error propagates out of `validate` to the phase that ran it.
  The verdicts, their order and the no-conduit return (svs:237-238) are unchanged.
- The comment at svs:265-266 is replaced, not deleted: the recording propagates its errors (0.2.8335) because a
  verdict lost here leaves the RiskManager's reasons and the meld gate reading a stale verdict (architecture_patch.md,
  invariant 9).
- Docstrings: the recorder's (the order; nothing after a raising call runs; Raises: RuntimeError for a cleaned
  registry or conduit state, and whatever a verdict publisher raises); `validate`'s Raises (svs:145-147) names the
  recording errors; the class Contract (svs:58-64) says the recording is not best-effort.
- No new type, field, lock or except; signatures and type hints are unchanged.

## Interface Deltas
- Public: no signature changes. `Conduit.validate_resolution()` can now raise a recording error it used to hide; its
  Raises section (cd:7259-7263) should name RuntimeError for a cleaned registry or conduit state (the conduit runtime
  patch owns that docstring).
- Internal: `SpellSystemValidationSystem.validate` and `_record_conduit_resolution_state` raise what the registry and
  the publishers raise.

## State and Failure Deltas
- On a raise, verdicts published before the failing call stay and later calls do not run: a failing spell-level
  write leaves the root-level verdicts, the diagnostics and the dirty clear unwritten - the partial state the swallow
  left, now reported.
- At each caller:
  - conjure raises, and no conduit is made (conjure stays strict, settled choice 3);
  - `validate_resolution()` raises - it has no handler (cd:7268-7305);
  - the meld's gate raises out of its resolution step, the rebuild window and the spell lock released by their
    `with` (meld:1372); the deferred lane keeps the spell flagged, bumps its door epoch and re-raises
    (meld:1152-1157);
  - `validate_pending()` raises (how it reports a failed check is the conduit runtime patch's).
- The error passes through the phase scheduler's run (scs:2158-2171). `run_resolution_phases_for_target_spell`
  documents PhaseExecutionError for phase failures (scs:1756-1758) and catches only a plan-phase
  PhaseExecutionError naming missing dependencies (scs:1815-1830); Phase 6 runs in the foundational part
  (scs:1769-1777), so its error passes through. Whether the scheduler wraps it: UNKNOWN 12.

## Dependency and Ordering
- Lands with the DevOps patch's publishers: together they carry a RiskManager error from the publisher to the check's
  caller, where today the publisher and then this recorder each drop it.
- Order inside the change (architecture_patch.md, Migration 3): Phase 6's recorder last.

## Validation Expectations
- Failing first, every run with the GIL off: `.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`; read only
  failures; nothing is run or reported with the GIL on (settled choice 5).
- The test that pins the swallow today, rewritten:
  tests/unit/melder/spellbook/spell_crafter/system/test_spell_system_validation_system.py:387-415
  `test_set_validity_skips_missing_state_and_swallows_errors` builds `_States(..., raise_on_spell_set=True)` (:401)
  and asserts the validation still succeeds (:412-415). It becomes: the RuntimeError propagates out of `validate`,
  and the root-level write, the diagnostics and the dirty clear did not run.
- New, in the same file, with the double's switches that no test sets today (:93-96, 177-178, 196-197, 215-216; a
  grep of tests finds only :401): a raising root-level write, diagnostics write or dirty clear each propagates and
  stops the later calls; the success path and the no-conduit test (:728-742) pass unchanged.
- No other test pins it: a grep of tests for the recorder, "swallow" and "best effort" finds only the file above
  among the Phase 6 tests (tests/unit/melder/spellbook/spell_compiler/phases has none).
- Component (real frame, dynamic): `validate_resolution()` whose RiskManager callback raises raises instead of
  returning (fails today); a meld's target pass meeting a conduit state dropped meanwhile raises.
- Suites the diff reaches, once, capped: tests/unit/melder/spellbook/spell_crafter/system,
  tests/unit/melder/spellbook/spell_compiler/phases (test_compiler_phase_6.py, test_compiler_phase_6_local.py), and
  the meld and `validate_resolution` suites.

## CONFLICT and UNKNOWN
- No CONFLICT found.
- UNKNOWN 12: whether the scheduler wraps a unit's error in PhaseExecutionError (scs:2158-2171 delegates to
  `run_all_phases`, not read); either way it reaches the callers above.
- UNKNOWN 13: the callers of scsys:868-897 and scs:1505-1542 were not traced; they inherit the propagation.
- UNKNOWN 14: `record_local_resolution_visibility_failure` (scs:2606-2665) publishes verdicts outside the recorder;
  not read, so whether it swallows errors is not verified.
