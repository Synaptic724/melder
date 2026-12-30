<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: ConduitCluster, ConduitCloud, ClusterCreations and the ward (#598)

- **From:** commit 1a20b3b33. Not built.
- **Built from:** section 2 of #598, approved by the owner on 2026-12-30 with the lent spell lent as today, and the
  design patch of `583_several_clusters` (a draft).

## Behavior (`src_components.md`: "ConduitCluster Auto-Sharing", "ConduitCloud Registry", "Creations and SpellSpace"
(`ClusterCreations`), "ConduitWard and Contracts")
- Join: several clusters for a conduit; joining the same cluster twice is refused as today.
- A join into a cluster that has or is electing a leader is refused to a conduit in another such cluster, and says which
  to leave. An election is refused while a member is in another one, and names the member.
- A leave shuts only the shared-object window of its own cluster.
- After a leave, a deletion or a stopped share, what the led cluster's store holds stays there and is still served,
  unless it's purged or that cluster is deleted: nothing new is let go. What a conduit keeps in its own store that was
  built with the spells taken back is let go, as today (D48), without being disposed. A child scope keeps what it has
  stored, and may hand it out again, also after a rejoin.
- A link stays while any cluster has both its ends, also before that cluster has lent anything over it; the last one to
  leave cuts it. A deletion and a teardown go by the same rule.

## Interface and failure modes
new: two refusals, a join and an election that would give a conduit two clusters with leaders. Gone: the `ValueError`
for a second cluster.
