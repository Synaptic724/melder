<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing

- **Signed off:** 2026-12-30, #549 (D89): the line under "Promises" on a deletion. The rest is a draft.
- **Worked in:** 2026-12-30, at 0.2.8372 (a7e36bde9): what goes back on a leave and a deletion (D85, #527),
  signed on 2026-12-30. It stands in the design docs. The rest of this file is still a draft.
- **Comes from:** It's a part of AethericFrame, and stands on the canvas of Conduit, `canvases/conduit.md`.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Lets a group of roots share the spells that are bound for a cluster, and keeps one object of each for the
  whole group.
- **Promises:**
  - Every member can meld every cluster spell of the others, and all of them get the same object. For that, the
    members have to be linked, and a leader has to be elected (*published*).
  - The members follow the owner of a spell from version to version (*proposed*, D33). *Not kept today:* after a
    notch, they have nothing (canvas 13).
  - A cluster spell that is bound later is shared as well (*proposed*). *Not kept today* until somebody refreshes
    the shares (canvas 16).
  - Another leader keeps the object. Deleting the cluster closes it (*published*).
  - A leave, join, election or unelection that meets the deletion of its cluster is refused with a clear error and
    changes nothing; one that started first finishes first (the owner, 2026-12-30, D89). *Not built yet* (#549).
    A root that ends meanwhile can't be refused: it waits for the deletion, at most as long as its world's limit
    for a claim. Past that it ends all the same, leaves without a transaction, and one error is logged
    (how the promise is kept; melder_architect, 2026-12-30, from the build).
- **What people see:** Without a leader, a meld is refused, and the error says so. When something can't be shared,
  also because two members aren't linked, the join raises at its end, and names who is missing what. The conduit is
  a member all the same (*recovered*). *Not kept today:* nobody is told (canvas 17).
- **Always holds:**
  - A conduit is in one cluster at most (*recovered*).
  - A root that has ended is in no cluster (the owner, 2026-10-14).
  - The object of a cluster belongs to the cluster, and to none of its members (0.2.8237).
- **Used by, and uses:** Used by AethericFrame, which owns the clusters, and by Conduit at the end of a root. Uses
  Conduit for pulls, Creations, DevOps Control Plane, Transaction Admission Plane and Crystallizer.
- **Threads** (D62, D63): any thread may join, leave and meld through a member. Which member leads changes only
  while no meld runs.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** whoever deletes the cluster calls it then, and its world calls it when
  the world ends. A second cleanup does nothing. A cluster holds its store and its list of members. When it's
  deleted, its objects end, and what it has lent goes back (D85).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The cluster: its members, and what its root lends them | Its world | One for all. One lock guards the two lists | When it's deleted, or its world ends. It clears both lists, and lets go of its world's register |
  | The team's store | The cluster | One for all. It's a store like any other (see Creations) | With the cluster. Its objects get their disposal methods |
  | Each member's way to that store | The member conduit | No lock. It changes only while no meld runs | With the member |
- **How we'll know:** `component_design_patch_conduit.md`, cases 13 to 17. And by the case under "Its checks".
- **State:** Built. Known differences, without a ticket yet: canvas 13, 16 and 17.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D33. The other decisions stand with their tickets under "How it works".
- **Still open:** One question, at the end of `src_architecture_design.md`, under "Open questions: ConduitCluster
  Auto-Sharing".

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/conduit.md` numbers them.

### `ConduitCluster`

- **What it does:** Is a named group of roots in one world. Each member lends its `unique_per_conduit_cluster`
  spells to all the others. The cluster also keeps the objects of these spells, one for the whole group. They can
  only be melded while a leader is elected.
- **Why it's like that:**
  - *It exists since 2025-12-07.* What it was needed for then isn't on record.
  - *It's made of links and pulls,* and marks what it has lent. So when somebody leaves, only that is taken back,
    and not what the two had shared by themselves.
  - *A conduit is in one cluster at most.* Otherwise, it wouldn't be clear which object is meant.
  - *Without a leader, there's no object.* Agreed on 2026-06-16 (epic `unique_per_conduit_cluster_team_store`).
  - *The objects belong to the cluster, and not to its leader* (0.2.8237, 2026-10-14). Before, a change of the
    leader left the object behind.
  - *A root that ends leaves its cluster first* (the owner, 2026-10-14, 0.2.8236). Before, it stayed in the list,
    and later calls failed on it.
  - *Joining and leaving are one change each,* since 2026-06-20. They hold every member while they run.
- **Who relies on it:** People who use clusters, through the cloud of a world (`create_cluster`,
  `add_conduit_to_cluster`, `get_cluster`). AethericFrame owns them. A root leaves its cluster when it ends. DevOps,
  the Crystallizer and Nexus know the members.
- **What looks odd:**
  13. **A notch takes the spell away from the other members.** A cluster lends the version that is active when
      somebody joins, by its id, and not the index. When its owner notches to another version, the members' copy is
      parked, and nobody lends them the new one. They can't meld the spell until somebody refreshes the shares, or
      until the notch is taken back. *From reading, not run.*
  14. **Who leaves after a notch keeps a version.** At the end, the cluster looks for what it has lent by the
      version that is active now, so it doesn't find the older one. That stays lent. When the owner notches back,
      its contract for the spell comes back, although it can't meld the spell itself. What was lent along with it,
      such as a dependency, it can still meld. *Run by melder_design_eng on 2026-12-25 (#436).* Corrected on that
      day: it said that the conduit can meld the spell again. *Repaired in 0.2.8372 (added 2026-12-30, #527).*
  15. **Deleting a cluster leaves what it has lent.** `delete_cluster` closes the objects and forgets the members,
      and takes nothing back. A member that leaves by itself gives everything back. The spells themselves can't be
      melded without the cluster. What was lent along with them, because they need it, still can. *From reading, not
      run.* *Repaired in 0.2.8372 (added 2026-12-30, #527).*
  16. **A spell that is bound later isn't shared.** Only a join and `refresh_cluster_shares_for_conduit` share
      something, and no text for users says so. The cluster has two methods for adding and taking away a single
      spell, and nobody calls them. The first one would share nothing when dependencies aren't linked along. *From
      reading.*
  17. **When a share fails, nobody hears of it.** That also happens when two members aren't linked: they're in the
      same cluster, and share nothing. The guide and the lesson say that links matter. The cluster itself says
      nothing. And when a join fails halfway, the conduit is in the cluster all the same (melder_0's answer on
      #398).
  18. **Its text describes a gap that is closed.** It says that joining isn't one change yet. It is, since
      2026-06-20. Only the text is wrong.

## Its checks

For **"everything releases its references"** (D64), *proposed*:

1. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
   that it held. The weak reference is dead: nothing in Melder holds it. Not run.
