<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: DevOps Control Plane (incidents)

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

## Behavior (#475)
- before: "Every incident opens with an open reason in its Book (the post-open check), except that an
          `impacted_by_dependency` incident whose own reasons close before its root resolves stays open with its Book's
          flag down"
- after:  two exceptions. The second: an `ownership_transfer_failed` incident of an incomplete undo. A passed check
          ("validated") passes it over, and so does the post-open check; "removed" closes it, when the spell leaves its
          Book (a disposal, a transfer out).
- must hold: "a passed check" and "leaves its Book" stay the only two outcomes; only melder opens and resolves.

## Failure modes
- such an incident stays open with the Book's flag down, until the spell goes. `devops_list_incidents` lists it.

No change: interface, the other kinds, retention. Open: none; how the incident is told apart is the code's choice.
