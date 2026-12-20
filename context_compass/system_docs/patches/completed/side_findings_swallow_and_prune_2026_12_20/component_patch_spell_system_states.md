# Component patch: SpellSystemStates Registry - side_findings_swallow_and_prune_2026_12_20

## Before
- `cleanup` wrapped the cleanup of each local topology and conduit resolution state, and the clearing of four
  dependent maps, in `try`/`except Exception: pass`.
- `set_risk_manager` swallowed a child's failed attach (`_set_risk_manager`) for spell states and conduit
  resolution states alike.
- `drop_conduit_resolution_state` swallowed the removed state's failing cleanup, its docstring calling that
  best-effort.

## After
- None of the three swallows. A child's failing cleanup or attach raises to the caller; the plain `clear()` calls
  run unwrapped.
- `drop_conduit_resolution_state`'s docstring says a failing cleanup raises.

## State and failure deltas
- A child that raises now stops `cleanup` there, with the registry already marked cleaned - as a failing
  `SpellSystemState` cleanup already did. Its callers, frame teardown among them, see the error.
- `set_risk_manager` stops at the first child that fails to attach and raises.

## Dependency and ordering
- None changed.

## Validation expectations
- A unit module pins each method's propagation with a child that raises; written to fail first.
- The SpellSystemStates, RiskManager and conduit suites, then the full suite, pass.
