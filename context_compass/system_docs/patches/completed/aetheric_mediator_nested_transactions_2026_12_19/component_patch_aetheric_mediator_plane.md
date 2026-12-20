# Component patch: Aetheric Mediator Plane - aetheric_mediator_nested_transactions_2026_12_19

As landed (0.2.8341, 2026-12-20): `within=session` landed as `existing_request_id=<request id>`,
`current_session()` as `get_active_session()`, and the join rules as their own class, `NestedTransactionJoiner`, on
the owner's direction of 2026-12-19 to mirror the frame-level DevOps mediator. src_architecture and src_components
describe the landed code; this patch keeps the design as proposed.

## Before

- `Mediator.begin`: the same identity on the same thread joins its open session before planning, so a joined call
  claims nothing; no way to nest a call of another identity; such a call opens a root and waits on its own caller's
  claims (the reason `has_any_active_session` and Aether's skip existed).

## After

- `begin(transaction_type, submitter, metadata, outcome_policy, within=None)`: with `within`, or when the calling
  thread holds an open session of the same identity, the call joins that session (`TransactionSession.join`, which
  refuses another thread and any status but OPEN), plans its own claims through its strategy, and extends the
  session's claims (`AdmissionOrchestrator.extend` -> `ClaimTable.try_extend`); a refused extension leaves the
  session at its former depth and raises RuntimeError with the blocking evidence. No strategy `on_start`/`on_end`
  for a joined call, as before.
- `ClaimTable.try_extend(holder, requested)`: under the table's condition, never waiting: covered scopes skipped;
  a weaker own claim or another holder's conflicting claim returns blocks and grants nothing; else grants the rest.
- `AdmissionOrchestrator.extend(holder, requested, claim_table)`: under the admission lock; renders a refusal as an
  `AdmissionResult` with evidence strings, as `admit` does.
- `Mediator.current_session()`: the calling thread's newest OPEN session, or None; `has_any_active_session` removed.
- `Identity` and the claim ownership: unchanged.

## Validation

- Unit: `try_extend` grants free scopes, skips covered ones, refuses another holder's and an upgrade atomically.
- Component, test-only strategies: a same-identity nested call of another type claims its scopes into the session;
  one meeting another identity's claim is refused at once; `within=` nests another identity on the same thread;
  `within=` from another thread is refused; a nested leave keeps the outer open and its claims; `current_session`.
