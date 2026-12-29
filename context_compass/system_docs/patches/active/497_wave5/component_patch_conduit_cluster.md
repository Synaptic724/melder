<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: ConduitCluster: it ends itself

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

Components: "Subcomponent: ConduitCluster Auto-Sharing", "Subcomponent: ConduitCloud Registry"; `src_architecture.md`
"Cluster team store".

## Behavior
- "`ConduitCloud.delete_cluster` (which unelects the leader first) and the cloud at the frame's end"
  after: `ConduitCluster.cleanup()` unelects the leader, which drains the members, then leaves both maps of the cloud,
  then ends its own state and the store. `delete_cluster` checks the posture, looks the cluster up and calls it (#494).
- A refused unelect, such as from inside a meld (#473), leaves everything as it was; before, the cloud had lost the
  cluster by then.
- The end of the frame still ends clusters without an unelect, their members being gone.

## Unknowns
None.
