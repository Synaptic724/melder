<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: ConduitWard and Contracts

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Allowed by: the whole system's cleanup law: "A borrower never ends what it borrowed" (D57, D64).

## State and cleanup (#493)
- before: "it ends the logger it only borrows, so later teardown errors of the conduit are lost"
- after:  the ward lets go of the logger. The Conduit ends it, last, as it does already.
- stays:  the order "sever the links, end the children, leave the parent's registry, empty the maps, end the identity,
          delete the fields, logger last".

Validation: a test that an error later in the conduit's teardown is logged. Open: none.
