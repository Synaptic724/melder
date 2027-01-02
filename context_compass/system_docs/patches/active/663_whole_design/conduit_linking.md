# Conduit and linking: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **Conduit Runtime (Normal and Lesser)** owns the scopes of a conjured world: a root, its child conduits, their gates
  and the pool of ended children. It's the public door for melding and for changes of a running world (*recovered*,
  read).
- **ConduitWard and Contracts** owns the links between roots, what is lent over them, what a lender blocks, the move of
  a spell to a new owner, and each conduit's list of children (*recovered*, read).
- **ConduitCluster Auto-Sharing** owns named groups of roots that share spells while they are members, and one store of
  shared objects for a group with an elected leader (*recovered*, read).

### Who may use what

- A program reaches a conjured world through a conduit, and clusters through the conduit cloud. Every link, loan,
  block, policy and transfer call is a conduit's, but for the loans of a cluster's share and strip (*recovered*,
  read).
- Only a root conduit of a dynamic world changes structure. A child is refused, but it may clean a spell up, and turn
  itself into a new root (*recovered*, run).
- Sharing is a pull: a conduit gets what it asked for, by a borrow, or by joining a cluster, which is asking for what
  the cluster shares. Borrow all is the borrower's call only (D92). A lender decides what may go (D91, D94).
- A cluster lends and takes back only through ConduitWard. A capability room can create, delete, join, leave and
  list clusters, and a codegen room lists them; no room command elects a leader or shares a spell by hand
  (*recovered*, read).
- Forbidden: a link, loan or transfer between two worlds (signed, the owner, 2026-11-07); a link to a child
  (*recovered*, run); a transfer to a child (#478).

### What holds everywhere

- Links, loans and transfers stay inside one world (signed, the owner, 2026-11-07). *Not kept today:* a cluster takes a
  root of another world, and a sharing cluster then links it and lends across (see ConduitCluster Auto-Sharing).
- A call that a world's switch refuses is refused before anything starts (*recovered*, read). What each switch stops
  stands in "Details: Conduit Runtime"; two stop less than their names say (open questions 1 and 2).

### Open questions: Conduit and linking

1. **What must the switch that refuses every change after conjure stop?** With it on, a bind, a link and a transfer are
   refused, and `notch_spell`, a block and a child's `upgrade_to_normal` still go through (bug B4; the switch's own
   text says that it refuses every new change). *Proposed:* every change of structure or of sharing is refused, and
   the error names the switch. A check (`validate_resolution()`) stays.
2. **Does the linking switch cover clusters?** With linking off, a sharing cluster links `a` and `b`, and
   `a.sever_link(b)` is refused (bug B13). *Proposed:* the switch stops a cluster's links too, and severing is always
   allowed, as the setting's own text says.
3. **What does a meld see that outlasts its root's end, and what becomes of what it built?** A worker is building a
   `many` `Connection` with a close method while `root.cleanup()` runs. The worker gets an internal error, and a
   `Connection` that takes nothing is never closed (bug M13; one with a dependency is). *Proposed:* a Melder error
   that names the ended scope, and every such object is closed, as a `unique` is today.
4. **Does a member's leave empty a sharing cluster's store?** A cluster that shares everything has a leader. `a`'s
   `Bus`, unique per cluster, takes `b`'s `Config`. `b` leaves: the store drops the `Bus`, nothing ever closes it, and
   `a`'s next meld of `Bus` raises (bug K1). The signed line says that nothing is let go from that store, and the
   later plan of #604 left a sharing cluster's store as it was. *Proposed:* the line holds, and the store closes the
   `Bus` at the cluster's end.
5. **What does `disable_meld()` hold?** On a root: its own melds and every spell space below it, not its children's
   melds. On a child: its own melds, not its spaces'. In an automatic world: nothing. A notch or a leader's
   unelection lifts it (bug B33). *Proposed:* the conduit and every scope below it, and an error in an automatic world.
6. **May a conduit that isn't a member lead a cluster, or share into it?** Today `elect_leader` takes any root of the
   world, and `add_and_share_spell` takes a spell of a conduit outside the cluster (bug K6). Such a leader stays
   recorded after it has ended. *Proposed:* both are refused.
7. **Should a cluster say what it couldn't share, and share it when it can?** Two unlinked members join a default
   cluster and both calls return; with a leader elected, `b`'s meld of `a`'s cluster spell raises `KeyError`. In a
   sharing cluster, a pair whose policies refused the link stays unshared after they open and link (bugs K3, K4).
   *Proposed:* every join raises and names what it couldn't share, and a refresh shares over a later link, in both
   kinds.
8. **Which calls of the cluster object are public?** A program writes the `members` of `get_cluster("team")` or calls
   `add_member`; nothing checks, and a cluster with a leader can then not be deleted. *Proposed:* `elect_leader`,
   `unelect_leader`, `add_and_share_spell`, `remove_and_strip_spell`, `get_members`, `describe` and `cleanup`. The rest
   is Melder's own.

*For the architect, not design text.* Already listed, now answered: ConduitCluster 1 (D100, #599), ConduitWard 2 (D97,
#598). Still open: Conduit 1 to 4, ConduitWard 1 and 3, Ownership Transfer 1.

## For src_components_design.md

### Component: Conduit Runtime (Normal and Lesser)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** the scope in which spells are melded, and the public door to a conjured world: a conjure returns a root, and
  children are opened under it. It decides whether a scope may make a call, which stores its melds use and in which
  order it ends. It doesn't decide who may borrow, or how an object is built (*recovered*, read).
- **Promises:**
  - One Spellbook has one root. A child shares it, so it resolves what its root can (*recovered*, read).
  - After conjure, a Book's structure changes only in a dynamic world (D4). Only a root makes such a change, but a
    child can clean a spell up (*recovered*, run).
  - `notch_spell` makes another version active, and the borrowers of the index move with it (D33). A version that
    fails its check stays active, and the call raises (D14).
  - `cleanup_spell` retires one spell, where the world allows binding, after every loan of it has ended (D15). It
    ends those loans itself, waits for no borrower, and waits ten seconds at most for lending calls under way
    (*recovered*, read). The active version of an index that has parked ones is refused (D56).
  - When a scope ends, its children end first, then its spell spaces, then its own objects. All of it ends, also when
    a disposal method fails, and those failures are raised together. `with conduit:` does what `cleanup()` does
    (signed, the owner, 2026-09-27; children first also 2026-07-02, epic
    `flatten_lesser_conduit_ownership_to_root_star`). Another fault in an end for good is logged, but one in the
    logger itself ends it half way (*recovered*, run).
  - Ending a root is final. A child goes back to its root's pool and is handed out again. Its name and own hooks are
    cleared then (*recovered*, run). The pool keeps at most 256, and more than 20 only while new ones were needed
    lately (*recovered*, read).
  - A child can have a name, unique in its world, given at creation and gone with the scope (signed, the owner, epic
    `named_lesser_conduit_discovery`).
  - `upgrade_to_normal` makes a childless child a root: same id and objects, an empty Spellbook and the `default` link
    policy. The old spell ids stop resolving there (*recovered*, run).
  - The end of a root waits one second at most for the melds inside, and goes on (D21).
  - No change here adds anything to a warm meld (D18). A conduit has no DevOps calls: agents use their room (D27).
  - Not promised: anything through a reference kept after a scope has ended; a meld that runs while its scope ends;
    that a child logs to the logger that its caller passed (*recovered*, run).
- **What people see:**
  - A call that needs a root or a dynamic world raises before anything changes. On a child, `notch_spell` and the index
    moves fail with "identity must not be None" instead (K9; *recovered*, run).
  - After the end, calls raise "Conduit has already been cleaned", but `enter_spellspace()` and the contract calls and
    reads fail with an internal error (K7). A child back in its pool opens no child, and `link()` to it returns
    `False`, but not every call refuses it (*recovered*, run).
  - A meld that outlasts a root's end fails, mostly with an internal error (*recovered*, run).
  - A teardown's disposal failures arrive as one error group, after the scope has ended (signed, the owner,
    2026-09-27). A world's end only logs them (A1; *recovered*, run).
  - Some calls raise after the change stands: a notch whose version fails its check (D14), a bind or notch that research
    can't record (D78), and a bind, index move or lending change that a borrower can't follow (*recovered*, read).
- **Always holds:** a child never outlives its parent (signed, the owner, 2026-07-02), and an object belongs to the
  scope that built it (D11).
- **Threads** (D62, D63): one object for all. Any thread may meld and open children; a lock guards changes, and a meld
  doesn't take it. In a dynamic world a meld is counted in at the conduit's gate, a spell space's meld at its root's. A
  spell space belongs to the thread that entered it. `upgrade_to_normal` expects no other thread to use the conduit
  meanwhile. Not safe today: ending a scope while another thread melds in it (*recovered*, run).
- **Cleanup** (D57, D64): a second call does nothing until the child is handed out again. What is borrowed (the world,
  configuration, gates' control, Nexus; for a child also its root's Spellbook, pool and cluster view) is only let go
  of, but an ended child keeps its Crystallizer, MutationResearch and world name. What a meld finishes after its root
  has ended isn't kept: it is closed, but for a `many`, per-conduit or lineage object of a class that takes nothing
  (*recovered*, run).

  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A root | The program or its world | Clusters, gates (D21), ward and children, spaces, objects, Book |
  | A child | Itself, or its parent at its end | Children, spaces, objects, then the root's pool |
  | Idle children | The root's pool | At the root's end, or earlier when the pool lets them go |
  | Spell spaces and their pool | Their conduit | At the end of their block, or with the conduit |

- **Used by, and uses:** used by programs, rooms (whose DevOps commands use two private calls), Spellbook,
  AethericFrame, the Aether (which finds a conduit by its id), ConduitCluster, ConduitWard and Crystallizer. Uses
  Spellbook, Meld, Creations, ConduitWard, the conduit cloud and ConduitCluster (a root's end leaves them),
  AethericFrame, the Aether, the admission plane, DevOps, Crystallizer, MutationResearch and Nexus (*recovered*,
  read).
- **How we'll know:** a check each: a child resolves; root-only refusals; notch and spell cleanup; end order and
  failures; a reused child; names; upgrade; a root's end with a meld inside; after-end errors; a warm meld timed.
- **Known differences:**
  - The end of a root waits longer than one second (D21): for a `unique` being built (M14), and, when it leads a
    cluster, for melds in any member, up to 30 seconds (run).
  - A `many`, per-conduit or lineage object of a class that takes nothing, finished after its root has ended, isn't
    closed (D57; M13). A world ended beside named child scopes can freeze the program (A22).
  - A conduit's end calls `cleanup()` on a channel logger that the program only lent (D64; A13). A logger that fails
    can end a root half way (A11). A world's end raises no disposal failure (A1).
  - Ending a scope beside a meld isn't safe (D62): the scope's next user can get the other's object (F1, F53; spell
    spaces F2, F52, F54).
  - A child ended by another thread while it opens a child becomes its own child: its cleanup always raises, and its
    objects are never closed, against "a child never outlives its parent" (run; K23).
  - `cleanup_lesser_conduits()` logs its children's disposal failures and raises none, against the signed lines
    (run; K24).
  - A child's pause and first logger stay with it in the pool (M15, M22), and a call through an old reference ends
    the child's new use (M16). A notch or a leader's unelection lifts `disable_meld()` (B33).
  - The switch after conjure lets changes of structure through (B4). Linking off doesn't stop a cluster's links, and
    refuses `sever_link()` (B13).
  - It writes ConduitWard's and Meld's data, and at a notch moves the borrowed copies in the borrowers' Books (D59;
    `hld.md`, "Where the borders leak"). No ticket.
  - `remove_from_spell_index` leaves the moved version parked alone in an index of its own (D56; K10).
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
  Exception: the end of a root waits only one second (D21).
- **Details:** "Details: Conduit Runtime" below; the patch folder `436_conduit` (not signed off).
- **Why:** `decisions/INDEX.md`, D4, D11, D14, D15, D18, D21, D27, D33 and D56.

### Component: ConduitWard and Contracts

- **Signed off:** 2026-12-29: D71, D72, D74 (#519) and the plan of wave 3 of #497. 2026-12-30: D86 (#552, with #557),
  D88 (#558), borrow all (#565) and blocking (#569). 2026-12-31: D97 (#598), D98 (#588, #603) and D99 (#602). These
  are the lines below with a mark. The rest of the entry is a draft in `437_conduit_ward/` and isn't signed off yet.
- **Job:** says who may borrow which spell from whom, with what permission, and how long a link lasts; moves a spell
  to a new owner; and holds a conduit's children. It builds nothing and closes nothing itself: ending its children
  ends their objects, and a transfer closes only what D72 says (*recovered*, read).
- **Promises:**
  - The end of a link, by a sever, by the end of its lender or by taking back a version, drops only what was
    borrowed through that link (#405). A managed spell keeps its pool (#404).
  - A managed object that somebody holds while the link ends goes back into its pool as always, because Melder keeps
    no record of who holds one (D43). The next pull lets go of it (#404).
  - At the end of a frame or of the Aether, a borrower ends before its lender, so a consumer is closed while what it
    uses is still open. In a ring, one of them closes after what it uses (#403).
  - A link that was there before a failed pull stays (#414).
  - A link knows who holds it: your `link()` until your `sever_link()`, each cluster that has both its ends, and a
    borrow that had to make it, while something of it is on it. It's severed when the last holder lets go and nothing
    is on it, index links included. `sever_link()` and the end of a root sever it whoever holds it (D97).
  - A borrower holds every part of what it borrowed: a borrow brings them, a `SpellContract` provider among them. A
    part that is blocked or can't be lent refuses the borrow. A part held by its id stops counting when the lender
    notches it; a shared index follows the notch (D99).
  - What a conduit has in its own creations stays usable after a loan ends, also as a part of something new. The lent
    spell itself is gone: it can't be asked for and nothing new is built from it. An object that is still held can be
    passed as an `override` (D98).
  - A transfer's target has to be a root, and anything else is refused (#478).
  - A transfer leaves no borrower with the spell from the old owner. With `force_unshare=False`, whoever
    borrowed it, or its index, holds it from the new owner afterward, with the same permission. When the new
    owner can't lend to one of them, the transfer is refused before anything changes (D86).
  - With the default, every loan of the spell that was made by hand ends, also one of a whole index or of a
    parked version (#557).
  - A lookup by `spell_id`, and the lists of what a conduit has on loan, answer with exactly that version, active
    or inactive, and never with another one. A meld still refuses an inactive one (D88).
  - A transfer in which an arriving object's place is taken raises before anything changes (D71). One exception: a
    managed pool that was left behind, and that nobody can lease from, is ended when the spell comes back. Its idle
    objects are closed, and the arriving pool takes its place. An object that is still lent out then belongs to
    whoever has it, and giving it back at the end of its `with` block raises an error that says so (D72).
  - A managed spell isn't transferred without its objects while one of them is out (D74). An ordinary transfer takes
    the pool along, so what is out goes back into it. Not covered: an object given back by its class after its root
    ended, or after its spell was cleaned up and bound elsewhere, can still go into another pool, and so can one
    that the caller built.
  - A link joins two roots of one dynamic world; `link()` on a link that's there makes it the program's, unless the
    policies now refuse to start it. A borrow needs a link to the lender (*recovered*, run).
  - A borrow takes one version, a whole index that follows the lender (D33), or everything, asked by the borrower only
    (D92) and including what is bound later; ending it returns what only it brought (signed, #565).
  - A lender blocks a version or an index, at the bind or later. Every borrower loses it at once and has it back when
    the block comes off (signed, #569; D90, D91). The narrower setting wins between `block_all`, `whitelist_all`, a
    spell and its index (D94). `inbound_only` and `outbound_only` only say who may start a link (*recovered*, read).
  - When sharing gives a class two providers, its next meld raises and names both (D96).
- **What people see:** a refused transfer raises before anything changes. For an object that is out, it says how many
  are out. For borrowers that the new owner can't lend to, it names each of them. A meld of a borrowed class is
  refused, naming the part, while the borrower doesn't hold one that it would be built with.
  - A failure after a transfer's move is taken back, and the error and an incident say what couldn't be (D16). One
    error comes after the transfer stands: a borrower of all of the new owner couldn't be given what moved
    (*recovered*, read).
- **Always holds:** a link is there for both sides or for neither (*recovered*, read). A version that is cleaned up
  leaves every loan first (D15).
- **Threads** (D62, D63): one object for all. Each conduit and each link has a lock, and two conduits' locks are taken
  in one order. Changes wait their turn in the admission plane (D23), but for a spell's cleanup (D2), a policy change,
  the lending after a block comes off or a late bind, and the removal after a version leaves an index: the locks order
  those. A root's end also severs its links without waiting (*recovered*, run). A spell's cleanup waits for loans
  under way, ten seconds at most (*recovered*, read).
- **Cleanup** (D57, D64): only its conduit ends it: it severs the links, ends the children, leaves its parent's list and
  the DevOps records, and lets go of the borrowed logger last. A link ends by the rules of its holders (D97), a loan
  with its link. A borrowed spell is only let go of. A second cleanup does nothing (*recovered*, read).
- **Used by, and uses:** used by Conduit, Spellbook, ConduitCluster, AethericFrame, Aether, Crystallizer and Nexus. Uses
  Conduit, Spellbook, Creations, ConduitCluster, AethericFrame, the Aether, the admission plane, DevOps, Crystallizer
  and Nexus (*recovered*, read).
- **How we'll know:** a check each: link holders; borrowed parts; after a loan; each way to borrow; blocks and
  policies; two providers; each transfer refusal; lookups by id; a failed borrow; a save and load of each loan.
- **Known differences:**
  - A borrow doesn't bring a part that the lender got after its last check of the spell, nor refuse it when blocked,
    and never brings a `SpellContract` provider; the meld refuses and names the part (D99; K11, K12).
  - A transfer that keeps loans is checked for link policies only: a permission the new owner can't give fails it after
    the move, and a `block_all` new owner that whitelists the spell is refused (D86; K14).
  - A transfer with `include_dependencies` moves the parts after the spell, so the new owner closes a part before its
    user, and a part left behind is closed while still used (K22).
  - A borrow that fails after its first loan has already let go of the objects that took that address through a
    `SpellContract`, and nothing closes them (D98; K17).
  - A sharing cluster links a conduit of another world and lends across (K13), against "two roots of one dynamic
    world". Binds of an aborted bind window never reach borrowers of all (S8).
  - The linked-conduit queries can raise while other conduits link or sever (D62; K20).
  - A meld beside a transfer can build a second `unique` that nothing ends, against D16 (#410; B5).
  - With `move_creations=False`, a parked version's object stays with the old owner and is closed when that ends,
    though D16 says that what is left behind isn't closed (run; K25).
  - At a world's end, an object in a cluster's store is closed after its lender (K8; noted on #403, which is closed).
  - A load brings a hand-borrowed index back as loans that don't follow the lender; the report says so (D30; K19).
  - It writes lending rules onto spells and indexes and two Spellbooks at a transfer, and works out a cluster's
    sharing itself (D59, D61). No ticket.
  - A cluster's share or strip that isn't admitted in time is skipped, and the call returns as if done (F50).
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** "Details: ConduitWard and Contracts" below; `sdd_links.md`, and `437_conduit_ward` (not signed off).
- **Why:** `decisions/INDEX.md`, D43, D48, D71, D72, D74, D86, D88, D97, D98 and D99, and the plan of wave 3 on #497.
  Built in 0.2.8360, 0.2.8373, 0.2.8380, 0.2.8385 (borrow all), 0.2.8389 (blocks), 0.2.8400 and 0.2.8401.

### Component: ConduitCluster Auto-Sharing

- **Signed off:** 2026-12-29, #494 (D79), the lines on ending a cluster, approved with the plan of wave 5 of #497.
  2026-12-30, #518 (D95), on sharing everything; #527 (D85), on what goes back; #559 (D87), on a transfer; #549 (D89),
  on a deletion. 2026-12-31, #598, on several clusters and links (D97, D98); #599, on how a cluster shares (D100). The
  rest is a draft in `436_conduit/` and isn't signed off yet.
- **Job:** lets named groups of roots of one world share spells while they are members, and keeps one object of each
  cluster spell for a group. It builds no object itself (*recovered*, read).
- **Promises:**
  - A cluster shares by SpellIndex unless it's made to share by spell id; the setting holds for its life and is
    saved. What it shares by itself, its cluster spells or everything, carries every change in either setting: a new
    version, a later bind, a block, a transfer. A later bind is listed and saved at once (#619). A spell shared by
    hand follows its index too, or stays on the version shared when the cluster shares by spell id. A later joiner
    gets the same as the others, and stopping a share takes it all back from everybody (D100).
  - A conduit can be in more than one cluster, at most one of which has a leader. The others share their spells on
    top of it. A join that would give it a second cluster with a leader is refused and says which one to leave. An
    election is refused while a member is in another cluster with a leader, and names the member.
  - A spell that is unique per cluster is used only in a cluster with a leader, so a conduit has at most one set of
    shared objects. A lent spell that needs one is lent as any other, and is built in the borrower's own cluster with a
    leader, where the borrower holds that spell too.
  - Whoever leaves a cluster gives back everything that the cluster has lent it, and everybody does when it's
    deleted. What two conduits have shared by themselves stays. Nothing is let go from the store of the cluster with
    the leader: what it holds stays until it's purged. A version that the conduit's own index link also covers stays,
    until the index is unlinked (#605).
  - A cluster holds the link between two of its members, also before it has lent anything over it. A leave or a
    deletion never severs a link that was made with `link()`; a link that a cluster made is severed once no cluster
    holds it and nothing is on it (D97).
  - After a transfer, with or without `force_unshare`, the cluster lends the spell from the new owner when the
    new owner is a member, and lists it as who shares it. Otherwise its members no longer have it, and the
    call's report names them (D87).
  - A leave, join, election or unelection that meets the deletion of its cluster is refused with a clear error and
    changes nothing; one that started first finishes first (D89). A root that ends meanwhile waits for the
    deletion, at most as long as its world's limit for a claim. Past that it ends all the same, and one error is
    logged (the last two sentences: *recovered*, read).
  - `cluster.cleanup()` does all that `delete_cluster` does. A call that is refused changes nothing.
  - Only one thread ends a cluster: another `cleanup()` returns meanwhile, and `delete_cluster` by name raises once
    the cluster is off the list (*recovered*, run).
  - A default cluster shares its members' `unique_per_conduit_cluster` spells over the links that are there. To bring
    a part that another conduit owns, it links the borrower to that owner, member or not (*recovered*, run).
  - A sharing cluster (`share_everything=True`) links members as their policies allow and gives each what the others
    own, but what is blocked; a `block_all` conduit may join it (D95). In it, one spell isn't shared, stripped or given
    back by itself (signed, #518).
  - A saved world keeps the cluster's kind and members, and a load shares again; a room creates a default one (signed,
    #518).
- **What people see:** without a leader, a meld of a cluster spell raises (*recovered*, run). A sharing cluster's join
  that couldn't give something raises and names it, and the conduit is a member all the same (signed, #518). A default
  one doesn't say (K3). A link made between two members after both joined a default cluster shares nothing until
  `refresh_cluster_shares_for_conduit`, or a block or whitelist change of the lender; the refresh does nothing in a
  sharing cluster (*recovered*, run). A load elects no leader: until the program does, a cluster spell's meld raises,
  and the load report says so (*recovered*, read).
- **Always holds:** a root that ends leaves its clusters first, and the cluster's objects belong to the cluster, not to
  a member (signed, the owner, 2026-10-14). The leader and a hand share need not come from a member (*recovered*, run).
- **Threads** (D62, D63): one object for all, with one lock. Join, leave, election and unelection are each one change
  over every member, but a join claims only those that it saw before it waited (B32). A deletion waits for them, and
  is refused from inside one, from inside a meld while one runs, and from inside any meld when the cluster has a
  leader; it doesn't wait for shares by hand. The store is used from any thread (*recovered*, read and run).
- **Cleanup** (D57, D64): `delete_cluster`, `cluster.cleanup()` (D79) or the world ends it. In order: the leader steps
  down, members give back, it leaves the cloud's list, and the store ends last, with its failures raised together. At a
  world's end the roots end first, then the clusters, with no giving back, and failures are only logged. A member's
  view of the store is shut when it leaves. A second call does nothing (*recovered*, run).
- **Used by, and uses:** used by programs through the conduit cloud, rooms, AethericFrame (which owns them), a root at
  its end, ConduitWard at a transfer, Spellbook at a late bind and Crystallizer. Uses Conduit, ConduitWard, Spellbook,
  Creations, the admission plane, DevOps and Crystallizer (*recovered*, read).
- **How we'll know:** a check each: each kind's shares; both settings after a notch and a later bind; leave and
  deletion; transfer; one leader; deletion beside a change; what a join reports; save and load.
- **Known differences:**
  - A root of another world is taken in, and a sharing cluster links it and lends across the two worlds, against the
    signed rule of one world (2026-11-07; K13). While such a root is listed and a leader is elected, unelecting,
    deleting and the leader's leave fail with an internal error (K21).
  - A hand share beside a leave lends to the conduit that left (D85; K16). A leave or a deletion also takes back what
    a cluster lent whose name begins with this one's name and a colon (D85, D97; K15).
  - In a sharing cluster with a leader, a member's leave drops from the store what was built with its spells, and
    nothing closes it, against the line on that store (K1; open question 4).
  - A deletion refused as it takes back has already unelected the leader, so no cluster spell is melded until one is
    elected, against "a call that is refused changes nothing" (run; K26).
  - Against the lines on how it shares: a sharing cluster lists no later bind (#619 lists cluster spells only); a later
    joiner doesn't get the parts that `add_and_share_spell(link_dependencies=True)` gave while the cluster's setting
    is off (run; K27); and binds of an aborted window reach no member (S8).
  - A strip or a share that isn't admitted in time is skipped, and the call returns as if done (F50).
  - It binds and unbinds each member's view of its store, and the cloud writes its count of elections: writes into
    another part that aren't on the list of leaks (D59). No ticket.
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** "Details: ConduitCluster Auto-Sharing" below; `436_conduit`, `518_cluster_shares_all` and
  `583_several_clusters`.
- **Why:** `decisions/INDEX.md`, D79, D85, D87, D89, D95, D96, D97, D98 and D100.
  Built in Melder 0.2.8367, 0.2.8372, 0.2.8375, 0.2.8380, 0.2.8393, 0.2.8400, 0.2.8402, 0.2.8409 and 0.2.8415.

## Details: Conduit Runtime

**Pausing** (`disable_meld()`, `enable_meld()`)

- It holds the conduit's own melds. On a root also every spell space below it, its children's too, but not the
  children's own melds; on a child, not its spaces' melds. In an automatic world it does nothing (*recovered*, run).
- A held meld waits without a limit, and raises when its root ends; a notch or a leader's unelection lets it go on
  (B33). A child's return to its pool releases neither it nor the pause (M15) (*recovered*, run).

**Hooks**

- A hook that a conduit registers for itself replaces, for that event, the hooks that its root has (*recovered*, run).
- Creation hooks run for every use of a child, a reused one too. Cleanup hooks run only when a conduit ends for good: a
  child that goes back to its pool runs none, idle children run them when they're destroyed, and the hook after a
  cleanup gets a conduit that refuses its calls (*recovered*, run).
- A lifecycle, link or contract hook that raises is logged, and the call goes on. A conduit's meld hook that raises
  fails the meld with `HookExecutionError` (*recovered*, run).
- Contract hooks run when a call borrows or gives back versions, and when borrow all stops; not for an index borrow or
  unlink, starting borrow all, a block, a root removal, a transfer or what a cluster lends or takes back. Link hooks
  run for `link()` and `sever_link()` only (*recovered*, run; the removal and transfer cases read).

**Lookups and change windows**

- A conduit finds any spell by its id, and the conduit that owns it, in its own world or in one that it names, linked
  or not. A lookup isn't a loan, so permissions and blocks don't apply to it (*recovered*, run; the last read).
- `transaction(...)` opens a change window on a root; an error or an interrupt that leaves it ends it as failed. Giving
  back one or several versions, borrowing several and removing a root need a link window that names every conduit they
  touch. A single borrow, an index borrow or unlink and borrow all open their own or join it. A block or whitelist call
  opens its own, and inside a window of the same thread it waits for the world's claim limit and raises (*recovered*,
  run; joining read).
- A `scan` holds the conduit until its binds are done: opening a child and `link()` wait, melds don't (*recovered*,
  run).
- A notch, an `upgrade_to_normal` or a cluster's `unelect_leader()` made from inside a meld that it would wait for is
  refused at once (#473).

**Children and upgrades**

- `upgrade_to_normal` needs a dynamic world and an attached child without children. A setup that fails before the new
  Book is attached leaves it a child. The new Book gets default settings, or the world's shared ones, unless others are
  given; what the child held ends with the new root (*recovered*, run; the failed setup read).
- `prewarm_lesser_conduits(n)` and `prewarm_spellspaces(n)` make up to 256 ready and return how many; `n` must be
  positive (*recovered*, run).
- A child name that is taken or empty raises `ValueError`, one that isn't text `TypeError` (*recovered*, run). In a
  recording world roots and named children are recorded (*recovered*, read).
- `cleanup_lesser_conduits()` ends every child and raises nothing: a child's failure is logged. A link of the parent
  waits while it runs, so a disposal method mustn't wait for one (*recovered*, run).
- Not promised: what `permanent_cleanup()` does on a child that is back in its pool. Today the pool keeps a dead child,
  and the next opening that gets it fails with an internal error (M25; *recovered*, run).

**The world's switches** (the settings themselves belong to the world)

- The switch for every change after conjure refuses binds, links, severing, clusters, transfers and `cleanup_spell`.
  Notches, index moves, blocks, whitelists, `set_new_policy` and `upgrade_to_normal` go through (B4; *recovered*,
  run).
- Linking off refuses `link()` and `sever_link()`. A sharing cluster still links its members and lends (B13;
  *recovered*, run).
- Contract changes off refuses the program's own loan calls, never what a cluster, a load, a cleanup, a sever or a
  transfer does (#482). Blocks and whitelists are refused too (*recovered*, run).
- Clusters off refuses creating, joining, leaving, deleting and refreshing. Transfer off refuses transfers. Binding off
  refuses binds and `cleanup_spell` (*recovered*, read).

## Details: ConduitWard and Contracts

**Borrowing and giving back**

- A borrow asks for `create` unless told otherwise, so a `read` spell needs `permissions="read"`, but from a
  `whitelist_all` lender (*recovered*, run). `read` is checked when the loan is made; the borrower then builds as with
  `create` (*recovered*, read).
- Borrowing a version again with the same permission, while the lender would still lend it so, only marks it as
  borrowed by hand: giving back a class that brought it then leaves it (*recovered*, run). With another permission it's
  refused. A version that an index link lends keeps that link's permission (*recovered*, read).
- A meld refuses a part that the borrower doesn't hold, unless the object is there already or the parameter is passed
  (D99; only by name, *recovered*, run).
- The borrow links the borrower to the owners of the parts, so the link policies can refuse it.
  `link_dependencies=False` brings the class alone. By default a part that is already held keeps its permission;
  `True` refuses one held with another (*recovered*, run; the last read).
- A spell that its owner is cleaning up isn't lent (*recovered*, read).
- Giving a version back by hand drops it for every reason it was held, also as a part of another borrowed class, which
  is then refused. Giving a borrowed class back leaves its parts; `remove_root_from_contracts` gives back both
  (*recovered*, run). A version that an index link lends goes only by unlinking the index (*recovered*, read).
- `sever_link()` from either side ends the link and every loan on it, both ways; without a link it raises (*recovered*,
  run; the loans read).
- A failed borrow of one version takes back its loans, but not what the new loan let go of. A borrow of an index that
  fails part way keeps the index link and the versions lent so far (K2; *recovered*, run).
- A borrow that runs beside the lender's end can fail with an internal error (#657).
- A refusal of a borrowed class can outlive its loan, naming nothing; `validate_resolution()` clears it (K18;
  *recovered*, run).

**A whole index, and borrow all**

- A borrowed index follows the lender's notches and gets its later versions, each only when the link's permission and
  the lender's rules allow it; while the active one may not go, the borrower has nothing in its place (D33, D90, D94).
- A notch brings the new version, not its parts: its meld is refused until they're borrowed, but a cluster that brings
  parts brings them (*recovered*, run; the cluster read).
- Unlinking an index takes back only what the index brought; unlinking one that isn't linked does nothing
  (*recovered*, run; the first read).
- Borrow all lends what the lender owns, each spell with the asked permission or its own when that is lower. A blocked
  one stays out. A late bind reaches every borrower of all before it returns, and its error names whoever didn't get
  it. A spell transferred in is lent like a late bind. Borrow all is saved with the world (signed, #565; D94).
- Inside a bind window the lending runs at the window's end, and the binds of an aborted window are never lent (S8;
  *recovered*, run).
- So a part that the lender holds from a third conduit isn't brought, and the meld is refused until the borrower
  borrows it (*recovered*, run).
- Switching it on is all or nothing, and asking again with another permission is refused (*recovered*, read).
- While it's on, giving one of the lender's spells back by hand is refused, and the error says to stop borrowing all
  first (D92, note of 2026-12-30). So is it while a sharing cluster lends all of that conduit (#518).

**Blocks, whitelists and policies**

- Only the conduit that owns a spell blocks or whitelists it or its index (#569). Each is blocked, whitelisted or
  neither, never both (D94).
- A block takes the spell from every borrower at once, also from one that borrows all, and a meld there says that the
  lender blocks it. Blocks and whitelists move with a transfer and are saved. What a borrower gave up while a spell was
  blocked doesn't come back (#569). The lists of loans leave a held-back one out (*recovered*, run).
- For a class built with a blocked spell, the meld names that part as not visible, not as blocked (*recovered*, run).
- A `block_all` conduit that whitelists something can be linked for what it lends (#569). It borrows nothing by hand;
  in a sharing cluster it gets what the others own (D95).
- `set_new_policy` is for a root of a dynamic world. `block_all` can't be set while the conduit has a link or is in a
  cluster (#422); the other policies can. A change of policy takes nothing back: a loan made under `whitelist_all`
  stays. Leaving `block_all` gives held-back loans back and lends what is owed (*recovered*, run; the last read).

**Transfers**

- A transfer moves the whole index, parked versions too, with the same spell ids, to another live root of the same
  world (*recovered*, read).
- By default the stored objects move along, and a transfer closes nothing (D16), but for D72. Objects of a lineage, of
  a spell space and of a cluster stay where they are (*recovered*, read; the approved plan of wave 3, #497, says so).
- With `move_creations=False`, Melder never closes the active version's objects (D16). A parked version's objects stay
  with the old owner and end with it (*recovered*, run).
- It doesn't check that the new owner holds the parts: the new owner can't build the spell until it borrows or binds
  them (D16, stewardship and not a working setup) (*recovered*, run).
- `include_dependencies=True` moves the direct parts that the old owner owns, each as its own transfer, after the spell
  (K22). One that fails stays behind, and the call doesn't name it (K5; *recovered*, read).
- With `force_unshare=False`, a cluster's members keep the spell only when the new owner is a member too (D86, D87).
- A meld that takes a place while the spell is moving fails the transfer, which is taken back (*recovered*, read; the
  approved plan of wave 3, #497, says so).
- A failed transfer takes back what it can, and the error and an incident say what it couldn't (D16).
- It returns the plan made before the move, with the cluster members that don't have the spell afterward. Not promised:
  its other entries, which hold live objects and what the undo uses (*recovered*, run).
- While it runs, a meld at the old owner can fail with "No spell found", and the new owner can build the spell before
  the transfer has ended (#410) (*recovered*, run).
- A transfer, a late bind, an index move, an unblock, a whitelist or a policy change can raise after it stands, when a
  borrower can't be given what it's now owed. Not promised: an error type that tells this from a refusal (*recovered*,
  read).

**Queries**

- `get_initiated_conduits()` answers the links that this conduit made, `get_provider_conduits()` the links made to it,
  whoever lends; `get_links()` both. Their order isn't promised. `validate_received_contracts()` is False for a conduit
  with no link (*recovered*, run; what each query answers read).

## Details: ConduitCluster Auto-Sharing

- Creating, joining, leaving, deleting and refreshing need a dynamic world, and are refused where the world's switches
  refuse clusters; listing and getting aren't (*recovered*, read).
- A join is refused, and nothing changes, for a child, for a member already in, for a `block_all` conduit into a default
  cluster, and for a second cluster with a leader (*recovered*, run; the last read).
- A cluster's name isn't checked: an empty string or a number is taken. A taken name, a missing cluster and joining
  twice raise `ValueError`. Removing a conduit that isn't a member takes back what it shared by hand and unelects it
  if it leads; a refresh of one that is in no cluster does nothing. Removing the leader unelects it (*recovered*, run;
  the name, refresh and leader read).
- A member can't be switched to `block_all`; it leaves first. Only a sharing cluster takes a `block_all` conduit
  (*recovered*, run).
- Electing another leader needs `unelect_leader()` first. It waits for melds inside every member and holds new ones, up
  to 30 seconds; past that it raises and the leader stays. A leader's leave and its root's end unelect first with the
  same wait, and a root's end goes on past it (*recovered*, run; the root's end read).
- A leader from outside the cluster stays recorded after it has ended (*recovered*, run).
- `add_and_share_spell` and `remove_and_strip_spell` lend and take back member by member, each in a change of its own
  (*recovered*, read).
- Whether shared classes bring their parts (`set_auto_link_dependencies`) isn't saved: after a load they do again
  (*recovered*, read).
- A sharing cluster doesn't give a part that a member holds from outside it (*recovered*, run).
- The cluster object hands out its live member set and settings, and its internal steps have public names. Nothing
  checks what a program does with them (*recovered*, run). After a cluster has ended its calls say so, but reading its
  name or leader fails with an internal error (*recovered*, run).

## Evidence

Read at abcb2fc07 (source 0.2.8436). The source under `aether/` and `utilities/` is unchanged since d9e5b1b03, where
the first pass read it. Corrected on 2027-01-02 after `coverage/check_conduit_linking.md` (its runs are in
`design/break/conduit_linking/`). Runs are small scripts in the session's scratch folder: `design/coverage/conduit_1/`
and
`conduit_2/` (the readers' probes, run again in this pass unless said), `design/edit/conduit_linking/` (this pass) and
`design/conduit_linking/` (first pass). "c1 pNN" and "c2 pNN" below are the readers' probes. No test suite was run.

**Signed marks checked** against `decisions/INDEX.md`, the tickets named above, the signed patches
`518_cluster_shares_all`, `565_borrow_all`, `569_block_an_index` and `583_several_clusters` (row 10 and the link rule),
the plans of waves 2, 3 and 5 of #497 and of #419, task `2026-09-27_make_with_dispose_scopes...` and the epics of
2026-07-02, 2026-09-06, 2026-10-14 and 2026-11-07. Narrowed or unmarked:
- 2026-09-27 covers disposal failures only: "also when something fails" and "A teardown's failures" now say so.
- #549's yes covers the first sentence of the deletion bullet; the root's wait is marked recovered.
- "Only one thread ends a cluster" is a note of the build, not in the wave 5 plan: recovered, and corrected.

**Removed:** the two known differences on #604 (ward and cluster). #604 was built in 0.2.8406: a conduit's own stored
objects stay after every way a loan ends (p02 and p03 of this pass; c2 p34). A sharing cluster's own store is another
matter (open question 4). `decisions/INDEX.md` still says "Not built yet" for D90, D91, D92, D94, D95, D96 and D98,
which the code does.

**Architecture part**
- Rooms: `nexus/rift/command_system/capability_command_system.py` 73-77, 482-652; `codegen_command_system.py` 93.
- Cross-world: c1 p07h; `aetheric_frame/conduit_cloud.py` 1071-1131 and `conduit/conduit_cluster.py` 949-1084 check
  no world; `conduit_ward.py` 4813-4854.
- Switches: `conduit/conduit.py` 1785-1876, 7491-7501; `conduit_cloud.py` 384-409; c1 p04, p16.

**Conduit Runtime** (`aether/conduit/conduit.py` unless said)
- Job and children: 3009-3198; child refusals c1 p05. Upgrade from a child: c1 p10.
- `cleanup_spell`: 7088-7290; `spellbook/spellbook.py` 6256-6423.
- End order and logged faults: 657-745, 841-1002, 1175-1330; `conduit_ward.py` 340-463, 510-550.
- Pool: 389-400, 2791; `utilities/general_base/abstract_elastic_pool.py` 449-599; c1 p09.
- Pause and logger on reuse: c1 p01 case A, p20; second cleanup: p01 case B. Upgrade: 2672-2864,
  `conduit_ward.py` 763-821, `spellbook.py` 10950-10985; c1 p10.
- After the end: c1 p05; a pooled child: p01 case D. Past a root's end: c1 p02, p12, p13.
- Raising after the change: 6611-6633, 9430-9441; `conduit_ward.py` 923-932; `spellbook.py` 7130-7160.
- World's end only logs: `aetheric_frame/aetheric_frame.py` 364-425 (devops_1 p1, p2, not run again).
- Borrowed things and logger: 913-1002, 1175-1330, 875-909; `utilities/logger/safe_logger.py` 143-172; c1 p23.
- Known differences: D21 c1 p12, p22; D57 p13; D62 p02, p12; D59 415-422, 2660-2669, 2900-2908, 7358-7462.
- Details: pausing 5399-5441, 5680-5703, c1 p11, p24; hooks 2503-2551, 10348-10394, c1 p03; lookups 3341-3457,
  `spellbook.py` 3241-3320, c1 p17, p24; windows c1 p18, 8753-9501; scan c1 p08b; inside a meld 2767-2769,
  6564-6568, `conduit_cluster.py` 1654-1656, c1 p10, wave 2 plan of #497; prewarm, names 1611-1717, c1 p09;
  `cleanup_lesser_conduits` `conduit_ward.py` 510-550, c2 p23; switches 1785-1876, 7236-7240, c1 p04, p16.

**ConduitWard and Contracts** (`aether/conduit/conduit_ward/conduit_ward.py` unless said; `transfer` is
`transfer/transfer_of_ownership.py`)
- Job: 340-463; `link` 936-1035, 1057-1178; `sever_link` 1268-1452.
- After a move: transfer 723-919, `conduit_ward.py` 3924-3954. Both sides or neither: 1057-1178, 1295-1452.
- Threads: `conduit.py` 2998-3007, 7083-7085, 7088-7290, 9389-9441; `spellbook.py` 7130-7160; 5262-5303.
- Cleanup: 340-508.
- Known differences: D99 c2 p12 (late bind), p30 (`SpellContract`), 2033-2149, 5447-5640; D86 c2 p01, p02, transfer
  561-583; D98 c2 p18, 2418-2421, 4482-4540; queries c2 p20, 1549-1673; #410 c2 p24; D16 c2 p25; D30 c2 p31; D59
  3463-3571, transfer 2184-2256, 3219-3546.
- Borrowing: 2202-2472, 2475-2690, 5852-5986; `conduit.py` 8753-9501, 9854-9906; c2 p06, p07, p15, p18, p21, p26.
- Index and borrow all: 2692-2770, 2917-3043, 3678-3962; c2 p04, p05, p06.
- Blocks and policies: 860-932, 2064-2199, 3463-3661; c2 p21, p26.
- Transfers: transfer 330-346, 620-637, 698-719, 1127-1168, 2261-2346, 3622-3672; c2 p24, p25, p28.
- Queries: 1549-1673, 6552-6575; c2 p06.

**ConduitCluster Auto-Sharing** (`aether/conduit/conduit_cluster.py`; the cloud is `aetheric_frame/conduit_cloud.py`)
- Job, join, shares: 949-1084, 1767-1976; `conduit_ward.py` 4813-4947, 5447-5527; c1 p07b, c2 p33.
- Root's wait: 501-530. One thread and `delete_cluster`: 374-457, cloud 854-927 (devops_1 p17, not run again).
- What people see: c1 p07b; refresh 1735-1765, cloud 1229-1263.
- Threads and cleanup: 374-499, 606-695; cloud 183-254; `aetheric_frame.py` 364-425.
- Used by: `spellbook.py` 7130-7160; transfer 3219-3546.
- Known differences: foreign root c1 p07h, p07f, p07g, cloud 1071-1131, 1392-1436; hand share c1 p07c, 1801-1813; name
  prefix c2 p19, 2123-2157; store on leave p01 of this pass, 1192-1224; borders 1315-1513, cloud 1009-1014.
- Details: cloud 384-409, 807-852, 929-1016; join refusals c1 p07d, c2 p26; leader 1320-1397, 1583-1676, c1 p07d,
  p22; unelect limit c1 p21 (not run again); cluster object c1 p07d, p17; parts 4813-4947, c2 p33.
