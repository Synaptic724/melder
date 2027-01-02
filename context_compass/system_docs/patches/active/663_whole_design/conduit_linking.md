# Conduit and linking: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **Conduit Runtime (Normal and Lesser)** owns the scopes of a conjured world: a root conduit, its child conduits, the
  gates and the pools. It's the public door for melding and for changes of a running world (*recovered*, read).
- **ConduitWard and Contracts** owns the links between root conduits, what is lent over them, what a lender blocks,
  the move of a spell to a new owner, and each conduit's list of children (*recovered*, read).
- **ConduitCluster Auto-Sharing** owns named groups of roots that share spells while they are members, and keeps one
  object of each cluster spell for the whole group (*recovered*, read).

### Who may use what

- A program reaches a conjured world through a conduit, and clusters through the conduit cloud. It never holds a ward;
  every link, loan, block, policy and transfer call is a conduit's (*recovered*, read).
- Only a root conduit of a dynamic world changes structure. A child is refused, but for cleaning up a spell
  (*recovered*, run).
- Sharing is a pull: a conduit gets what it asked for, by a borrow or by joining a cluster. In a cluster, a hand share
  sends a spell to the other members (*recovered*, read). Borrow all is the borrower's call only (D92). A lender
  decides what may go (D94).
- A cluster lends and takes back only through the wards. A room can create, delete, join and leave clusters; it has no
  command to elect a leader or to share a spell by hand (*recovered*, read).
- Forbidden: a link, loan or transfer between two worlds (signed, the owner, 2026-11-07); a link to a child; a
  transfer to a child (#478).

### What holds everywhere

- Links, loans and transfers stay inside one world (signed, the owner, 2026-11-07). So does a cluster (*recovered*,
  read).
- What a world's settings switch off is refused before anything starts, but for question 6 (*recovered*, read).

### Open questions: Conduit and linking

1. **May a leaving member take an object out of a cluster's store?** A cluster that shares everything has a leader.
   `a`'s `Bus`, unique per cluster, takes `b`'s `Config`. `b` leaves. The store drops the `Bus`, nothing ever closes it,
   and the next meld of `Bus` raises. The signed line says that nothing is let go from that store. *Proposed:* the
   signed line holds, as for a conduit's own objects (D98).
2. **May a conduit that isn't a member lead a cluster, or share into it?** Today `elect_leader` takes any root of the
   world, and `add_and_share_spell` takes a spell of a non-member. *Proposed:* both are refused.
3. **Should a default cluster say what it couldn't share?** Two unlinked members join, both calls return, and with a
   leader elected `b`'s meld of `a`'s cluster spell raises `KeyError`. *Proposed:* the join raises and names them, as a
   sharing cluster does.
4. **What should a link made after both joined share?** In a default cluster, nothing until a refresh. In a sharing
   cluster, a pair whose policies refused the link stays unshared after they open and link, and a refresh does nothing.
   *Proposed:* the refresh shares, in both kinds.
5. **What does `disable_meld()` hold?** On a root: its melds and every spell space below it, not its children's melds.
   On a child: its melds, not its spaces'. In an automatic world: nothing. *Proposed:* the whole lineage below the
   conduit, and an error in an automatic world.
6. **Should the switch that refuses every change after conjure stop a notch?** Today it refuses a bind and a link, and
   lets `notch_spell` and the index moves through. *Proposed:* it refuses them too, and names the switch.

*For the architect, not design text.* Already listed, now answered: ConduitCluster 1 (D100, #599), ConduitWard 2
(D97, #598). Still open: Conduit 1 to 4, ConduitWard 1 and 3, Ownership Transfer 1.

## For src_components_design.md

### Component: Conduit Runtime (Normal and Lesser)

- **Signed off:** Not yet, but for the lines marked with a decision or a ticket.
- **Job:** the scope in which spells are melded, and the public door to a conjured world. A root is what a conjure
  returns; a child is opened under it. It checks that a call is allowed here and hands the work to the part that does
  it. It doesn't decide who may borrow (ConduitWard) or how an object is built (Meld) (*recovered*, read).
- **Promises:**
  - One Spellbook has one root. A child shares it, so it resolves what its root can (*recovered*, read).
  - After conjure, a Book's structure changes only in a dynamic world (D4). Only a root makes such a change, but a
    child can clean a spell up (*recovered*, run).
  - `notch_spell` makes another version active, and the borrowers of the index move with it (D33). A version that
    fails its check stays active, and the call raises (D14).
  - `cleanup_spell` retires one spell, where the world allows binding, after every loan of it has ended (D15).
  - When a scope ends, its children end first, then its spell spaces, then its own objects. All of it ends, also when
    something fails, and the failures are raised together. `with conduit:` does what `cleanup()` does (signed, the
    owner, 2026-09-27; children first also 2026-07-02, epic `flatten_lesser_conduit_ownership_to_root_star`).
  - Ending a root is final. A child goes back to its root's pool and is handed out again without the objects, name and
    hooks of the one before. The pool keeps at least 20 and at most 256 (*recovered*, read).
  - A child can have a name, unique in its world, given at creation and gone with the scope (signed, the owner, epic
    `named_lesser_conduit_discovery`).
  - `upgrade_to_normal` makes a childless child a root: same id and objects, an empty Spellbook (*recovered*, run).
  - The end of a root waits one second at most for the melds inside, and goes on (D21).
  - No change here adds anything to a warm meld (D18). A conduit has no DevOps calls: agents use their room (D27).
  - A hook of a conduit, link or contract that raises is logged, and the call goes on (*recovered*, read).
- **What people see:**
  - A call that needs a root, a dynamic world or a switched-off feature raises before anything changes. On a child,
    `notch_spell` and the index moves fail with "identity must not be None" instead (*recovered*, run).
  - After the end, calls raise "Conduit has already been cleaned", but `enter_spellspace()` and the contract calls
    fail with an internal error (*recovered*, run).
  - A child back in its pool still melds through an old reference. It opens no child, and `link()` to it returns
    `False` (*recovered*, run).
  - A teardown's failures arrive as one error group, after the scope has ended (signed, the owner, 2026-09-27).
- **Always holds:** a child never outlives its parent (signed, the owner, 2026-07-02), and an object belongs to the
  scope that built it (D11). `disable_meld()` holds less than the lineage: see question 5 (*recovered*, run).
- **Threads** (D62, D63): one object for all. Any thread may meld, open children or end it; a lock guards changes, and
  a meld doesn't take it. In a dynamic world a meld holds a ticket at the conduit's gate, and a spell space's meld at
  its root's. A spell space belongs to the thread that entered it. `upgrade_to_normal` expects no other thread to use
  the conduit meanwhile (*recovered*, read).
- **Cleanup** (D57, D64): a second call does nothing. What is borrowed (the world, configuration, gate controller,
  Nexus; for a child also its root's Spellbook, pool and cluster view) is only let go of (*recovered*, read).

  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A root | The program or its world | Clusters, gates (D21), ward and children, spaces, objects, Book |
  | A child | Itself, or its parent at its end | Children, spaces, objects, then the root's pool |
  | Idle children | The root | At the root's end |
  | Spell spaces and their pool | Their conduit | At the end of their block, or with the conduit |
  | Gate, door, ward, store | The conduit | In its teardown |

- **Used by, and uses:** used by programs, rooms, Spellbook, AethericFrame, ConduitCluster, ConduitWard and
  Crystallizer. Uses Spellbook, Meld, Creations, ConduitWard, the admission plane, DevOps, Crystallizer,
  MutationResearch and Nexus (*recovered*, read).
- **How we'll know:** a check each: child resolves; root-only refusals; end order and failures; reused child; name
  freed; upgrade; root end with a meld inside; pause; after-end errors; warm meld timed.
- **Known differences:**
  - It writes ConduitWard's and Meld's data (D59; `hld.md`, "Where the borders leak"). No ticket.
  - `remove_from_spell_index` leaves the moved version parked alone in an index of its own (D56). No ticket.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`, as
  the whole system (D59, D61, D63). Exception: the end of a root waits only one second (D21).
- **Details:** how it works and the draft checks are in the patch folder `436_conduit` (not signed off).
- **Why:** `decisions/INDEX.md`, D4, D11, D14, D15, D18, D21, D27 and D33.

### Component: ConduitWard and Contracts

- **Signed off:** 2026-12-29: D71, D72, D74 (#519) and the plan of wave 3 of #497. 2026-12-30: D86 (#552, with
  #557) and D88 (#558). 2026-12-31: D97 (#598), D98 (#588, #603) and D99 (#602). These are the lines below. The rest
  of the entry is a draft in
  `system_docs/patches/active/437_conduit_ward/`, and isn't signed off yet.
- **Job:** says who borrows which spell from whom, moves a spell to a new owner, and holds a conduit's children. It
  builds no object and closes none (*recovered*, read).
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
  - A link joins two roots of one dynamic world; `link()` on a link that's there makes it the program's. A borrow
    needs a link first (*recovered*, read).
  - A borrow takes one version, a whole index that follows the lender (D33), or everything, asked by the borrower only
    (D92) and including what is bound later; ending it returns what only it brought (signed, #565).
  - A lender blocks a version or an index, at the bind or later. Every borrower loses it at once and has it back when
    the block comes off (signed, #569; D90, D91). The narrower setting wins between `block_all`, `whitelist_all`, a
    spell and its index (D94). `inbound_only` and `outbound_only` only say who may start a link (*recovered*, read).
  - When sharing gives a class two providers, its next meld raises and names both (D96).
  - `read` is checked when the loan is made; the borrower then builds as with `create` (*recovered*, read).
  - A failed borrow of one version takes back what it added. A borrow of an index can fail part way and leave it
    partly lent (*recovered*, run).
- **What people see:** a refused transfer raises before anything changes. For an object that is out, it says how many
  are out. For borrowers that the new owner can't lend to, it names each of them. A meld of a borrowed class is
  refused, naming the part, while the borrower doesn't hold one that it would be built with.
  - A transfer returns its plan, and doesn't name a dependency that stayed behind. `cleanup_lesser_conduits()` only
    logs a child's failure. A borrow beside the lender's end can fail with an internal error, #657 (*recovered*, read).
- **Always holds:** a link is there for both sides or for neither (*recovered*, read). A version that is cleaned up
  leaves every loan first (D15).
- **Threads** (D62, D63): one ward for each conduit and one record for each link, each with a lock; two wards are locked
  in one order. Changes are ordered by the admission plane (D23), and melds run beside them (*recovered*, read).
- **Cleanup** (D57, D64): only its conduit ends a ward: it severs the links, ends the children, leaves its parent's
  list, empties its lists and lets go of the borrowed logger last. A link ends by the rules of its holders (D97),
  a loan with its link, a transfer's helper before its call returns. A borrowed spell is only let go of. A second
  cleanup does nothing (*recovered*, read).
- **Used by, and uses:** used by Conduit, Spellbook, ConduitCluster, AethericFrame, Aether, Crystallizer and Nexus.
  Uses Conduit, Spellbook, Creations, the admission plane, DevOps, Crystallizer and Nexus (*recovered*, read).
- **How we'll know:** a check each: link holders; borrowed parts; after a loan; each way to borrow; blocks and
  policies; two providers; each transfer refusal; lookups by id; a failed borrow.
- **Known differences:**
  - A meld beside a transfer can build a second `unique` that nothing ends, against D16 (#410).
  - At a world's end, an object in a cluster's store is closed after its lender (noted on #403, which is closed).
  - A transfer writes two Spellbooks and a spell's owner (D59). No ticket.
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** `sdd_links.md`, and the patch folder `437_conduit_ward` (not signed off).
- **Why:** `decisions/INDEX.md`, D43, D48, D71, D72, D74, D86, D88, D97, D98 and D99, and the plan of wave 3 on
  #497. Built in Melder
  0.2.8360, and 0.2.8373 for the borrowers of a transfer, and 0.2.8380 for lookups by id. D97 is in 0.2.8400, D99 in
  0.2.8401.

### Component: ConduitCluster Auto-Sharing

- **Signed off:** 2026-12-29, #494 (D79), the lines on ending a cluster, approved with the plan of wave 5 of
  #497. 2026-12-30, #527 (D85), the line on what goes back, and #559 (D87), the line on a transfer, and #549 (D89),
  the line on a deletion. 2026-12-31, #598: the lines on several clusters and on links (D97, D98),
  and #599, the lines on how a cluster shares (D100). The rest is a
  draft in `system_docs/patches/active/436_conduit/`, and isn't signed off yet.
- **Job:** lets a named group of roots of one world share spells while they are members, and keeps one object of each
  cluster spell for the group. It builds no object itself (*recovered*, read).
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
    logged.
  - `cluster.cleanup()` does all that `delete_cluster` does. A call that is refused changes nothing.
  - Only one thread ends a cluster: another cleanup or delete returns meanwhile.
  - A default cluster shares its members' `unique_per_conduit_cluster` spells over links that are there, and makes
    none (*recovered*, run). With `share_everything=True` it links members as their policies allow and gives each all
    that the others don't block; a `block_all` conduit may join it (D95). In it, one spell isn't shared, stripped or
    given back by itself (signed, #518).
  - A saved world keeps the cluster's kind and members, and a load shares again; a room creates a default one (signed,
    #518). Electing another leader needs `unelect_leader()` first, which waits for melds inside (*recovered*, read).
- **What people see:** without a leader, a meld of a cluster spell raises (*recovered*, run). A sharing cluster's join
  that couldn't give something raises and names it, and the conduit is a member all the same (signed, #518). A default
  one says nothing (*recovered*, run). A link made between two members after both joined shares nothing until
  `refresh_cluster_shares_for_conduit`, which does nothing in a sharing cluster (*recovered*, run).
- **Always holds:** a root that ends leaves its clusters first, and the cluster's objects belong to the cluster, not to
  a member (signed, the owner, 2026-10-14). The leader and a hand share need not come from a member (*recovered*, run).
- **Threads** (D62, D63): one object for all, with one lock. Join, leave, election and unelection are each one change
  over every member. A deletion waits for them, and is refused from inside one, or from inside a meld while one runs.
  The store is used from any thread (*recovered*, read).
- **Cleanup** (D57, D64): `delete_cluster`, `cluster.cleanup()` (D79) or the world ends it. In order: the leader steps
  down, members give back, it leaves the cloud's list, and the store ends last, with its failures raised together. At a
  world's end the roots end first, then the clusters, with no giving back. A member's view of the store is shut when
  it leaves. A second call does nothing (*recovered*, read).
- **Used by, and uses:** used by programs through the conduit cloud, rooms, AethericFrame (which owns them), a root
  at its end and Crystallizer. Uses Conduit, ConduitWard, Creations, the admission plane, DevOps and Crystallizer
  (*recovered*, read).
- **How we'll know:** a check each: each kind's shares; both settings after a notch and a later bind; leave and
  deletion; transfer; one leader; deletion beside a change; what a join reports; save and load.
- **Known differences:**
  - In a sharing cluster with a leader, a member's leave drops a shared object that was built with its spell, and
    nothing closes it, against the line on the store of the cluster with the leader (run on 0.2.8431). No ticket.
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** the patch folders `436_conduit`, `518_cluster_shares_all` and `583_several_clusters`.
- **Why:** `decisions/INDEX.md`, D79, D85, D87, D89, D95, D96, D97, D98 and D100.
  Built in Melder 0.2.8367, 0.2.8372, 0.2.8375, 0.2.8380, 0.2.8400, 0.2.8402, 0.2.8409 and 0.2.8415.

## Evidence

Read at d9e5b1b03 (source 0.2.8431). Runs were small throwaway scripts on that source, in the scratch folder
`design/conduit_linking/` (`probe1.py` to `probe13.py`). No test suite was run.

**Removed from the signed entries (architect to confirm).** Both "Known differences" lines on #604 are out of date:
#604 was built in 0.2.8406 (b4e83bc34). By reading, `_drop_built_with` no longer lets go of a conduit's own store, and
every loan's end calls `_invalidate_contract_consumers(let_go=False)`. Not rerun here. In `decisions/INDEX.md`,
D90, D91, D92, D94, D95, D96 and D98 still say "Not built yet" for things that the code does.

**Conduit Runtime** (`aether/conduit/conduit.py` unless said)
- Root only, child calls: run (probe1, probe8); `link` 6312, `notch_spell` 6516-6535 (no root check).
- Cleanup order: `_prepare_for_pool` 657-745, `_cleanup_normal_conduit` 1175-1330, `_cleanup_lesser_conduit` 913-1002.
- Pool sizes: 20 and 256 in `__init__` 226-436; `conduit_pool.py` 108-165.
- After the end, child in the pool, `link()` to it: run (probe1, probe8).
- `disable_meld`: 5421-5441; run (probe2, probe3). Space meld takes the root's gate: `spell_space.py` 830-835.
- Upgrade: 2672-2864; run (probe8). Hooks: `_fire_conduit_hooks` 10348-10394.
- Master switch: run (probe3): bind and link refused, notch went through.
- Owner's word: tasks `2026-09-27_make_with_dispose_scopes...`, epics `2026-07-02_flatten...`, `2026-09-06_named...`.

**ConduitWard and Contracts** (`aether/conduit/conduit_ward/conduit_ward.py` unless said)
- `_link` 936-1035 (takes both marks off), `_create_new_contract` 1057-1178, `_set_new_policy` 860-932.
- Policies and permissions: `_check_spell_if_eligible` 2064-2149, `_permission_for_version` 2151-2199. No other place
  in `aether/` compares `Permissions.read` with a meld.
- Failed borrow: `_add_spell_to_contract` 2202-2472 rolls back; `_add_index_to_contract` 2627-2638 loops with no
  rollback. Run (probe13): a version held with `read`, the index borrowed with `create`: refused, index link left.
- Give-back and holders: `_remove_spell_from_contract` 5852-5985, `_link_ends` 4594-4624; run (probe8).
- Cleanup: 340-426, `_held_without_links` 466-493. Child cleanup logs only: 510-550.
- Transfer: 6363-6450; `transfer/transfer_of_ownership.py` `execute` 723-919, dependencies swallowed 3622-3672.
- Cross-world: epic `2026-11-07_spellframe_hides_the_concrete_class`, line 190.
- Borrow all, blocks: 3678-3841, 3463-3610; signed patches `565_borrow_all`, `569_block_an_index`.

**ConduitCluster Auto-Sharing** (`aether/conduit/conduit_cluster.py`)
- Join and silent shares: `handle_join` 949-1046, `share_to_borrower` 1956-1969 (swallows errors),
  `add_and_share_spell` 1767-1813 (same, and no membership check). Run (probe4, probe7).
- Late link: run (probe4 default, probe10 sharing). `refresh_member_shares` 1752-1754 returns for a sharing cluster.
- Non-member leader: `bind_elected_leader` 1320-1397; run (probe9).
- Store drop on leave: `_take_back_from_leaver` 1192-1224; run (probe5, probe6): `close` never ran, also after the
  cluster's deletion and the leader's end.
- World's end order: `aetheric_frame.py` 392-419; run (probe12): `Desk`, then the lender's `Config`, then the store's
  `Bus`.
- Refusals and leadership: `aetheric_frame/conduit_cloud.py` 384-409, 962-1131. Deletion: 374-457, 606-695.
