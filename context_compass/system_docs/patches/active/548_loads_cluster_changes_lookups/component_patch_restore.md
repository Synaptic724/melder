<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a load replays each loan with who asked for it (#548)

- **From:** commit efd012b84 (Melder 0.2.8377). Not built.
- **Built from:** the plans in part 2 of #548, #549 and #558, one landing, approved by the owner on 2026-12-30 with each
  sentence or rule and the recommended choice.

## Behavior (`src_components.md`: the loader's restore, "ConduitWard Contract Graph")
- The load replays each loan with its reasons as the record says, translating inside them the conduit id of a cluster's
  mark and every spell id, as it translates the id of what is lent. So a cluster's and a dependency's loan go again
  after a load, and a parked version that a cluster lent comes back parked and still the cluster's.
- "after a load, what a cluster had lent counts as lent by hand (#548)" in ConduitCluster's "Not kept today" and in the
  tests documents: goes.

## Interface and failure modes
What is saved doesn't change. Index links are still not replayed, and the load reports them.
