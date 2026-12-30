<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: cluster changes and a deletion (#549)

- **From:** commit efd012b84 (Melder 0.2.8377). Not built.
- **Built from:** the plans in part 2 of #548, #549 and #558, one landing, approved by the owner on 2026-12-30 with each
  sentence or rule and the recommended choice.

Allowed by the sentence: "A leave, join, election or unelection that meets the deletion of its cluster is refused with a
clear error and changes nothing; one that started first finishes first."

## Behavior (`src_components.md`: "ConduitCluster Auto-Sharing", "ConduitCloud Registry"; `src_architecture.md`:
"Cluster team store", "Root teardown: it leaves its cluster")
- Each change of a cluster counts itself in. A deletion closes the cluster to new changes, waits for those under way,
  refuses the later ones, and only then takes claims; it holds none while it waits.
- A root conduit that ends meanwhile leaves without an error in the log. `delete_cluster` from inside a change of the
  same cluster is refused, because it would wait for itself. At the end of a frame nothing waits.
- "a leave, join or election at the moment of a deletion can get an internal error (#549)": goes.

## Interface and failure modes
new: the refusal for a change that meets a deletion, and for a deletion from inside a change. A late join is refused
where it joined and gave everything back. Nothing on the meld path.

## Also
The change manager keeps its claims when something fails right after it takes them (#564): not in this plan.
