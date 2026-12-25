<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Draft: ConduitCluster Auto-Sharing

This part isn't in the design yet, because the owner hasn't signed it off. After the yes, the entry moves into
`../src_components_design.md`, and the cases into `../tests_components_design.md`.

## Entry

- **Signed off:** Not yet. This is a draft. It's a part of AethericFrame, and stands on the canvas of Conduit,
  `../../canvases/conduit.md`.
- **Job:** Lets a group of roots share the spells that are bound for a cluster, and keeps one object of each for the
  whole group.
- **Promises:**
  - Every member can meld every cluster spell of the others, and all of them get the same object. For that, the
    members have to be linked, and a leader has to be elected (*published*).
  - The members follow the owner of a spell from version to version (*proposed*, D33). *Not kept today:* after a
    notch, they have nothing (canvas 13).
  - A cluster spell that is bound later is shared as well (*proposed*). *Not kept today* until somebody refreshes
    the shares (canvas 16).
  - Whoever leaves gives back everything that the cluster has lent it, and what the two have shared by themselves
    stays (*recovered*). *Not kept today* after a notch (canvas 14). The same goes for everybody when the cluster is
    deleted (*proposed*). *Not kept today* (canvas 15).
  - Another leader keeps the object. Deleting the cluster closes it (*published*).
- **What people see:** Without a leader, a meld is refused, and the error says so. When something can't be shared,
  also because two members aren't linked, the join raises at its end, and names who is missing what. The conduit is
  a member all the same (*proposed*). *Not kept today:* nobody is told (canvas 17).
- **Always holds:**
  - A conduit is in one cluster at most (*recovered*).
  - A root that has ended is in no cluster (the owner, 2026-10-14).
  - The object of a cluster belongs to the cluster, and to none of its members (0.2.8237).
- **Used by, and uses:** Used by AethericFrame, which owns the clusters, and by Conduit at the end of a root. Uses
  Conduit for links and pulls, Creations, DevOps Control Plane, Transaction Admission Plane and Crystallizer.
- **How we'll know:** `conduit.md`, cases 13 to 17.
- **State:** Built. Known differences, without a ticket yet: canvas 13 to 17.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `../decisions/INDEX.md`, D33. The other decisions stand with their tickets in the canvas.
- **Still open:** One question, at the end of `../src_components_design.md`, under "Open questions: ConduitCluster
  Auto-Sharing".
