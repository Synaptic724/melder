# Architecture patch: aetheric_mediator_nested_transactions_2026_12_19

As landed (0.2.8341, 2026-12-20): `within=session` landed as `existing_request_id=<request id>`,
`current_session()` as `get_active_session()`, and the join rules as their own class, `NestedTransactionJoiner`, on
the owner's direction of 2026-12-19 to mirror the frame-level DevOps mediator. src_architecture and src_components
describe the landed code; this patch keeps the design as proposed.

Ticket: https://github.com/Synaptic724/melder/issues/382 (story under #209). The owner's direction of 2026-12-19:
build nesting in the Aetheric Mediator plane now, modelled on the frame-level mediator, identity-first, tested with
test-only submitters; the design was talked through and approved before any code (notes 7875737514, 7875819966).

## Objective and non-goals

- Objective: the plane handles a transaction begun inside another on the same thread itself, so no caller skips the
  plane to avoid waiting on its own open transaction.
- Non-goals: claim ownership (stays with the identity - one actor on one thread); the frame-creation identity (the
  owner's decision of 2026-12-19 keeps it); frame-local transactions; mode upgrades.

## The rules (identity-first; the frame-level mediator's behaviour where it applies)

1. Same identity, same thread: one session. A nested `begin` joins it, as before.
2. Explicit nesting: `begin(..., within=session)` names an open session on the calling thread; the call works under
   that session (another identity included) instead of opening a root that would wait on its own caller. A session
   owned by another thread, or not OPEN, is refused at once.
3. A joined call's plan is claimed into the session it joins: scopes the session already holds in a covering mode
   (EXCLUSIVE, or the same mode) are skipped; a scope nobody else holds is added to the session's claims; if anyone
   else holds a conflicting claim on any of them - or the session holds one in a weaker mode, an upgrade - the call
   is refused at once, nothing recorded, never waiting. This is the frame-level mediator's `extend_embargoes`.
   Until now a join claimed nothing.
4. Anything else opens a new root, as before.
- Added claims live with the session and are released at its end, with the rest of its identity's claims.
- `Mediator.current_session()` answers the calling thread's newest open session; `has_any_active_session` goes.

## Changed components

- Aetheric Mediator Plane: `ClaimTable.try_extend`, `AdmissionOrchestrator.extend`, `Mediator.begin(within=)`,
  `Mediator.current_session`; the nested-join path; `has_any_active_session` removed.
- Aether Singleton: a frame birth on a thread holding an open plane session (a crystallizer load's thread) begins
  FRAME_CREATE within that session instead of skipping the plane; its end leaves the outer session open. A thread
  the active load admits through the LoadGate with no session of its own (a restore worker) still skips.

## Invariants

- Admission and extension never wait inside a lock; an extension never waits at all.
- All-or-nothing: an extension grants every scope it needs or none.
- A nested call never ends its outer session: only the call that brings the depth to 0 commits or fails it.

## Migration order

Patch documents; tests written to fail first; the plane; Aether; the system documents; notch 0.2.8341, release
note, rebuild, full suite, one landing. Rollback: revert the landing commit.

## Ticket coverage

- #382 Open Questions 1-3: answered by rules 1-4 and the Aether change (DECISION notes 7875737514, 7875819966).
