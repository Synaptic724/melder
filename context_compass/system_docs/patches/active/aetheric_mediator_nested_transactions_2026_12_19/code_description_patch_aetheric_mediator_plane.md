# Code description patch: Aetheric Mediator Plane - aetheric_mediator_nested_transactions_2026_12_19

`Mediator.begin(*, transaction_type, submitter, metadata=None, outcome_policy=UNWIND, within=None)`:
1. `check_cleaned()`. `outer = within`, or else this thread's open session of `submitter` (`_current_session`).
2. With an `outer`: resolve the strategy, `plan = build_start_plan(submitter, metadata)`, then `outer.join()`
   (raises for another thread or a status other than OPEN, before anything changes). Then
   `verdict = orchestrator.extend(holder=outer.holder, requested=plan, claim_table)`. Refused: `outer.leave()`,
   render the refusal, clean the verdict, raise RuntimeError. Granted: clean the verdict, return `outer`.
3. Without one: the root path, unchanged.

`ClaimTable.try_extend(holder, requested)`, under `_condition`, never waiting:
- for each scope: the holder's own claim in EXCLUSIVE or the requested mode -> covered, skipped; its own claim in a
  weaker mode -> a block naming itself (an upgrade, refused); other holders' claims incompatible with the requested
  mode -> blocks. Any block: return them all, grant nothing. Else `_grant` the uncovered scopes.

Edge and error semantics: an empty plan joins with nothing to claim. A nested call never commits or fails the outer
session; the caller's `leave()` returns the remaining depth and only depth 0 finalises. Non-goals: upgrades, waiting
for an extension, cross-thread nesting.
