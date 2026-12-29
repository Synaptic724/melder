<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: DevOps Control Plane

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Behavior (point 5)
- before: "Defaults are `timeout=30.0` and `interval=0.1`."
- after:  a change looks every millisecond whether the melds have ended.
- stays:  the plane lock is held across that wait, and the 30 s limit.
- with #479: a gate that has ended is passed over when a lineage is closed or opened again.

No change: interface, ownership. Validation: a borrower's root ending during its lender's notch, at both of its ends.
Unknowns: none.
