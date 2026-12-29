<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

Allowed by the plan's approved points: "The end of a link, whether by a sever, by the end of its lender or by taking
back a version, drops only what was borrowed through that link", "A transfer's target has to be a root, and anything
else is refused", "a borrower ends before its lender", and D71: "When an arriving object needs a place that is already
taken, the transfer raises before anything changes."

## Scope and non-goals
- Scope: what a conduit lets go of when it or a link ends; which links a release or a failed pull ends; what a transfer
  moves, refuses and takes back; the order in which a frame ends its roots.
- Not: the path of a warm meld, the locks, the order of one conduit's end, a world without links, #410.

## Changed components
`component_patch_conduit_ward.md`, `component_patch_creations.md` (with managed pools),
`component_patch_ownership_transfer.md` with `code_description_patch_ownership_transfer.md`, and
`component_patch_aetheric_frame.md`.

## Before and after (`src_architecture.md`)
- The known issues "#403 (...) isn't disposed when that root ends" and "#404 (...) loses its whole pool" go.
- Sequence: Cleanup, step 1, "which takes its SpellContract consumers out of its store before step 7 could dispose
  them - OPEN FINDING, GitHub #403"
  after: a conduit that is ending drops nothing at the end of a link; its store closes them a moment later.
- "a sever marks each side that borrowed (...) and there every SpellContract consumer, not only those of the copies
  that left" after: it marks, and drops, only the consumers of what left with the link.
- "A moved entry replaces what the target's store holds under that id, undisposed"
  after: a moved entry never replaces anything; a taken place refuses the transfer.
- new: at the end of a frame, a borrower's root ends before its lender's; in a ring, one has to be first.

## Invariants
- MUST: D48 stays: a pull, a removal, a sever and the end of a lender don't close the consumers that they concern.
- MUST: a transfer closes nothing (D16). The end of a root waits one second at most (D21).
- MUST: a world without links, and an object in a child conduit, behave as today.

## Migration, rollback, validation
One landing with one version number; no stored data changes. A test for each row of the plan's table and each of its
points. Not run here.

## Tickets
The seven of the wave. #410 and what borrowers get after a transfer stay open.

## Unknowns
In the component patches.
