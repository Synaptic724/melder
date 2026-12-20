# Component patch: Spellbook Core (Binding and Conjure) - risk_manager_lookup_and_dead_guards_2026_12_20

## Before (0.2.8343)
- `_get_risk_manager() -> Optional[Any]`: `Spellbook._aether._get_devops_manager(frame)` in a `try`, `None` on any
  exception. `RiskManager` was already imported under `TYPE_CHECKING`.
- Each of the four helpers returned at once on a `None` argument or an empty id, returned silently when the lookup
  gave `None`, and wrapped its RiskManager call in `except Exception` that logged at ERROR and went on.
- `end_transaction`'s Args named only `transaction_type`; its Contract said the bind branch takes success from the
  error in flight and ABORT_ONLY, not from `success`.
- `scan`'s Contract said a scan is not atomic, and nothing on how to recover from one stopped by a failing target.

## After (0.2.8344)
- No `_get_risk_manager`. Each helper calls its RiskManager verb on
  `self._get_required_devops_manager().risk_manager` (`RiskManager`) and lets whatever it raises through. The argument
  guards go: all ten callers pass a live conduit or a non-empty conduit id and a Spell.
- `end_transaction`'s Args define `success`: honoured for every transaction but a bind window; ignored for a bind
  window, typed or untyped. An early window's commit and abort differ only in the change record's outcome; a late
  window's commit announces what it bound and checks its late binds, an abort does neither, and an agent that fixes
  and rebinds after a failed window runs `Conduit.validate_resolution()`.
- `scan`'s Contract adds the recovery: bind the target that failed, fixed; a second scan of the module refuses the
  first target already bound (`SpellIdCollisionError`); after conjure, run `validate_resolution()` once the rest is
  bound.

## Interface deltas
- Internal only: `_get_risk_manager` removed. Docstrings of public `end_transaction` and `scan`.

## State and failure deltas
- A RiskManager error during a helper reaches its caller instead of an ERROR log line: out of conjure after the root
  conduit is built (the RiskManager has already written the Book's flag True, its fail-safe), out of a late bind
  after the spell is published (the spell stays bound, as after any failure past its publish), out of a contract or
  index move or a disposal, and out of the Book's `cleanup` at its first step.
- `_get_required_devops_manager` raises ValueError for a missing frame and RuntimeError for a cleaned Aether or
  frame; by the teardown order no Book reaches it with its frame gone.

## Dependency and ordering
- Unchanged: the helpers run where they ran.

## Validation expectations
- Unit: the helpers reach the frame's RiskManager through `_get_required_devops_manager` and let its errors through
  (fails first: they were swallowed). The test that pinned the swallowing and the `None` return is rewritten.
- Component: a late bind whose frame RiskManager fails `register_spell` raises that error, its spell bound (fails
  first: the bind returned).
- `test_validation_flag_reasons_component.py` reads the RiskManager through `_get_required_devops_manager`.
