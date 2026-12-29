<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a load's refusal and its way back

- **From:** commit 480819601 (Melder 0.2.8357). Not built.
- **Built from:** the plan in part 2 of #499, approved by the owner on 2026-12-29; it covers #517.
- **Design patch:** `architecture_design_patch.md`, in this folder.

## Why this file
Several ways to fail, and an order that decides what is left afterward.

## Control flow
1. Claim, detach the record, read it together.
2. The one check: everything that the load brings against what is there. Anything taken: refuse, list all, stop.
3. Replay in the canonical stage order.
4. A failure in a stage: take back the built units, newest first, the frames that this load made included; switch
   Nexus and MutationResearch off if this load switched them on; raise the failure, chained.

## Edge behavior and invariants
A refusal has changed nothing. A frame that was there before the load is never ended. A second try after a failure
finds nothing of the first in its way.

## Non-goals
No half-built world that agents repair (the owner's sentence of 2026-07-29 ends here). No use of an empty frame.

## Validation focus
A failure after frames, after binds and after conjure; a saved piece into a live frame that then fails.
