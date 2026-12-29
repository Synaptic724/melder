<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Spellbook Core

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Behavior (#483)
- after: `Spellbook.transaction()` ends its transaction as failed after any `BaseException`, and the interrupt goes on.
  So a bind window doesn't stay open after an interrupt, and no later bind joins it.
- after: "Cleanup waits for running checks" (0.2.8351) says "Not covered: (...) and the end of a lender's whole root
  (#415)" -> the end of a root lets the checks that began earlier finish, within its one second; the last clause goes.

No change: interface, state, what a bind raises otherwise. Validation: an interrupt inside a bind transaction.
Unknowns: none.
