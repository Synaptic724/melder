<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: AethericFrame: the order in which its roots end

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, "Component: AethericFrame Services")
- "`_cleanup_data_structures`, which cleans each conduit (`permanent_cleanup`, reaching its ward)"
  after: it ends a borrower before its lender, so each consumer is closed while what it uses is still open. Today they
  end in the order in which they were conjured, and a lender is often first. In a ring of conduits that borrow from each
  other, one has to be first: there each object is closed too, one of them after what it uses.

## Interface and failure modes
Unchanged: teardown never stops on a conduit.

## State, lifecycle, ordering
The order is read from the links as the frame ends. The Aether ends its frames as today.

## Validation
A lender conjured first and one conjured second; a ring of two and of three.

## Unknowns
1. An object in a cluster's store is still closed after all roots, so also after its lender. Left out by the plan.
