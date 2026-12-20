# Component patch: Aether Singleton - aetheric_mediator_nested_transactions_2026_12_19

As landed (0.2.8341, 2026-12-20): `within=session` landed as `existing_request_id=<request id>`,
`current_session()` as `get_active_session()`, and the join rules as their own class, `NestedTransactionJoiner`, on
the owner's direction of 2026-12-19 to mirror the frame-level DevOps mediator. src_architecture and src_components
describe the landed code; this patch keeps the design as proposed.

## Before

- `_frame_creation_is_already_admitted` skipped the plane when the calling thread held any open plane session
  (`has_any_active_session`), so a frame born on a crystallizer load's thread took no claim.

## After

- That branch becomes nesting: when the calling thread holds an open plane session, `_frame_creation_transaction`
  begins FRAME_CREATE `within` it (`Mediator.current_session()`), so the birth's scopes join the outer session's
  claims - for a checkpoint load, `frame:<name>` beside its `world`; a refused extension raises. The birth's end
  calls `leave()` and commits or fails only at depth 0, so a birth never ends the load's session.
- Unchanged: a thread the active load admits through the LoadGate with no session of its own (a restore worker)
  skips the plane; the lookup-first doors; `_create_frame`'s name check; Aether's one frame-creation identity.
- The birth's identity is cleaned on every path, a refused `begin` included (it was not, since 2026-08-03).

## Validation

- Component: a birth on the thread holding a world claim begins FRAME_CREATE within it and its frame scope is then
  held by the outer identity until that session ends; the C17 frame-door and load tests still pass.
