# Meld and Creations: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **Meld Resolution Runtime** owns the way from a registered spell to a live object. It finds the spell that somebody
  asks for, decides whether it may run, runs a check that is owed, and then finds the object or builds it. It keeps
  what it has looked up, and no store of objects; that memory can keep an object that a caller passed (*recovered*,
  run).
- **Creations and SpellSpace** owns the live objects of each scope (a conduit, a spell space, a cluster) and ends them
  with that scope (D11, D57). A spell space is a short scope that a program opens, such as for one request
  (*recovered*, read).
- **Managed Spell Pools** owns the idle objects of each managed spell, in the root that owns the spell. It lends them,
  takes them back, and refuses or waits by the spell's mode (*recovered*, read). Whoever gets one gives it back (D43).

### Who may use what

- A program reaches an object through a conduit (`meld`, `purge`, the calls that only look, `managed_spell_meld`) or a
  spell space (`meld` and `purge` only). It gives a managed one back through `ReleaseManagedSpell` or a lease. It never
  holds a store or a pool (*recovered*, run).
- An object is built from a spell only inside Meld. A conduit files an object that was bound as it is (*recovered*,
  read).
- The code that SpellCompiler makes picks the store for what it builds. Meld picks it for `purge` and for the calls
  that only look, and asks SpellCompiler for checks and for the code that builds (*recovered*, read).
- The stores ask Meld for nothing. A spell space melds and purges through Meld, with a part of its own (*recovered*,
  read).
- A store is ended by the scope that owns it: conduit, spell space or cluster. A pool is ended by its root's store.
  ConduitWard moves objects and pools at a transfer (D16, D72) and lets go of objects for a new loan (D48). A cluster
  lets go of objects in its own store (*recovered*, read).

### What holds everywhere

- An object belongs to the scope that built it, and cleaning up its spell disposes nothing (D11). Binding the class
  again or a notch ends no object either (*recovered*, read). What a conduit keeps stays usable after a loan ends (D98).
- A change holds the melds that it has to at a gate, and adds nothing to their path. A new plan is put in at one
  spell's gate (D18). A notch and a leader's unelection hold whole conduits, so melds of other spells there wait too
  (*recovered*, run for a notch).
- A warm meld, one whose plan is ready, is tuned and stays fast: the meld path and its lock stay as they are (D18).
- What a scope holds ends once, in a fixed order, and nothing is left to the garbage collector (D57). *Not kept today*
  for some objects that are built while their scope ends, and after Ctrl+C in a disposal method (*recovered*, run).
- A disposal method that fails stops no other one, and the scope raises all failures together afterwards;
  `cleanup_lesser_conduits()` only logs them (*recovered*, run). When a whole world or the Aether ends, they are only
  logged (A1; *recovered*, read).

### Open questions: Meld and Creations

The questions that already stand there under "Meld" (1 to 5) and "Creations" (1 to 4) still hold. These are new, the
most important first.

1. **Does "before anything is built" cover the whole meld?** `Job(audit: Audit, mailer: Mailer)`, where `Mailer`, a
   `unique`, takes an unfilled `SpellContract`: `Audit` is built, then the meld is refused. D83 says that a meld which
   needs the contract raises before anything is built (bug M5). *Proposed:* yes, the whole meld.
2. **What does the end of a root owe a meld that is still building?** A worker builds a `unique_per_conduit` `Session`
   with `close` while the main thread calls `root.cleanup()`. In an automatic world nothing waits: the worker's meld
   fails, and a `Session` that takes nothing is never closed (bug M13). *Proposed:* no wait is added there (an
   automatic world has no gate, D4), but what the meld still builds is closed, and the meld raises Melder's own error.
   A dynamic world keeps its second (D21), with the same closing after it.
3. **Should a failing meld give back a lease that nobody will ever hold?** A pool with a limit of 1. A `many`
   `UnitOfWork` takes the managed `Session`; then another part of the same meld raises. The `UnitOfWork` is dropped,
   and the pool stays used up until the root ends (bug M3). *Proposed:* yes, when no scope keeps the object that took
   the lease. One that is kept gives it back by its own disposal.
4. **Do the `many` parts of a pooled object built with an `override` belong to it?** A child conduit melds `Session`
   with `override` and gives it back; its `Cursor` stays with the child, and closes when the child ends. The next
   lease gets that `Session`, with a closed `Cursor` (bug M4). *Proposed:* yes, the parts go into the pool with it, as
   the owner ruled for pooled objects on 2026-10-14.
5. **Should a meld refuse an `override` that it would ignore?** `Service(repo: Repo)`, where `Repo` (`unique`) holds a
   `many` `Conn` and exists: `override={"repo>conn>url": "test"}` leaves the old url, without a word. And
   `override={"__args__": [a], "repo": b}` takes `a` and drops `b` (bugs M6, M7). *Proposed:* refuse both, as D9
   refuses what is unclear. For an idle pooled object, build a new one instead, as the pool guide says.
6. **Should a failing constructor look the same for every class?** `Clock` takes nothing, and its `ValueError` comes
   out as it is. Give it a dependency, and the same raise arrives as `MeldExecutionError` (bug M11). *Proposed:*
   `MeldExecutionError`, chained from the cause, for every class, said in the release note (D60). The price: a program
   that catches the class's own error stops catching it.
7. **May a notch hold melds of spells that it doesn't move?** A child conduit that melds an unrelated `Clock` waits
   while `Store` is notched. D17 says that fixing one spell never stops the others. *Proposed:* it stays, and the design
   names the notch as the exception, because it moves a whole lineage of conduits at once.
8. **May a disposal or reset method be skipped without a word?** A bind names `close`, and the constructor sets
   `self.close`: the bind drops the name (bug M18). An `async def close` or `reset` is never awaited. *Proposed:* a
   named method that only the object has is kept and called (D54). An `async` one stays "not promised" until async
   comes (D46), and the guide says so.

## For src_components_design.md

### Component: Meld Resolution Runtime

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job** (*recovered*, read): the way from a registered spell to a live object. It decides which spell a request names,
  whether it may run now and which store a look or a purge reads, then finds the object or hands the building to the
  spell's plan. It registers nothing, keeps no objects (Creations) and doesn't decide how one is built (SpellCompiler).
- **Promises:**
  - By index id, a meld gets the version that the index has active; by name, class or address, the one active at that
    address (*recovered*, run). A `spell_id` is exactly one version, and an inactive one is never built (D88).
  - A class gets that class or a version of it (D53). What is bound under a spellframe or a binding name is reached that
    way, never by its class (D8). Several candidates are refused (D9), also a second one that sharing brought (D96).
  - A meld that needs what nobody provides is refused, and the error names it (D83, D93; a typed input: run, D9);
    `override` can hand it over. A `SpellContract` that nothing fills: a meld that needs it raises before anything is
    built, and names the class, the parameter and the contract (D83).
  - A recheck is lazy: a change marks the spell, and the next meld reads the mark (D35). It checks the parts, then the
    spell, before anything is built (*recovered*, read). Another thread's bind of it refuses the meld at once (D19).
  - A borrower of an index gets the owner's new version after a notch, checked at its own meld (D33). A borrowed spell
    is built only with parts that the borrower holds, unless the object is there or the part is passed (D99; only by
    name, *recovered*, run).
  - A kept object is built once, however many threads ask; its `many` parts may be built by each (*recovered*, run).
  - `override` gives constructor arguments, by name also for something inside. Once it exists, the melded object refuses
    every `override`, and a shared object inside refuses values for its own parameters. A managed spell builds a new
    object instead (*recovered*, run; D75).
  - Hooks run only for the spell melded itself. A managed spell's activation hooks run at every lend (signed,
    2026-10-16, epic `managed_spell_quantity`; the rest *recovered*, run). Only a conduit has the calls that look
    (`has_live_creation`, `describe_live_creation_status`, `meld_existing_spell`), and they build nothing.
  - `purge` ends only what the caller's scope may end: its own objects, a `unique` through the conduit that owns the
    spell, a lineage through its root, a cluster through its leader, and in a space its `many` and per-space objects.
    The next meld builds anew; a bound object is given again (*recovered*, run).
  - A warm meld is tuned and stays fast: the meld path and its lock stay as they are (D18).
  - Not promised: `async`, and a class check for `meld(an_object)`, which looks its class up by name (*recovered*, run).
- **What people see** (*recovered*, run, but for what is marked): nothing bound as asked: `KeyError`, which for a parked
  version names its index. A spell that needs a space, through a conduit: refused. A failing hook: `HookExecutionError`.
  A broken spell: the check's report, and in a dynamic world an incident (D25). A plan being replaced: the meld waits
  (D18). A root that ends: a dynamic world waits one second at most for melds inside (D21), an automatic one none, and a
  meld still running then fails. A constructor melding its own spell while a new plan is owed raises after 30 s (#295).
- **Always holds:**
  - In a dynamic world a plan is replaced only through the spell's gate: close, drain, replace, open, waiting 30 seconds
    at most for the melds inside (D18). A plan's own forms swap without the gate at its first meld (*recovered*, read).
  - Fixing one spell never stops the others (D17). One owed check puts every meld of its Book on the slower path (D34,
    #342).
  - In an automatic world nothing changes after conjure, and a meld takes no gate (D4).
  - A borrowed spell is checked against its owner's Book, whoever melds it first (*recovered*, read).
- **Threads** (D62, D63): Meld has one part for each conduit, used by all threads, and one for each spell space. A warm
  meld takes no build lock. In a dynamic world a meld is counted at a gate until its object is built. A thread waits,
  without a limit, for another's build of the same object, for a plan being made and at a held gate. Nothing runs beside
  the caller (*recovered*, read).
- **Cleanup** (D57, D64): the part of Meld that serves a conduit or space lets go of the Book's maps and hooks, ends no
  spell and no object, and raises when used after (*recovered*, read).
  | What | Who ends it | When |
  | --- | --- | --- |
  | A conduit's part of Meld | The conduit | A root's end, or a child's end for good. A return to the pool keeps it |
  | A space's part of Meld | The spell space | When the space is destroyed. It keeps it while it lies in the pool |
  | A spell's plan | The spell | When the spell is cleaned up, or the plan is made anew |
- **Used by, and uses:** used by Conduit and SpellSpace (the public calls), Spellbook, Binding Pipeline, SpellCompiler
  and ConduitWard; Conduit runs its checks through it. Uses Aether, AethericFrame, Spellbook, Binding Pipeline,
  SpellCompiler, Creations, Managed Spell Pools, DevOps Control Plane and Utilities (*recovered*, read).
- **How we'll know:** a check each: version and address; refusal; borrowing; broken and late-bound; one build;
  `override`; looking and purge; hooks; warm meld timed; rebuild; root end during a meld; a spell bound elsewhere.
- **Known differences:** (the ids are those of `bug_report.md`)
  - D83: a refusal for what nobody provides can come after other parts were built (M5).
  - D53: two classes of one name made by `type()` count as one class (M20), and a class named before it's defined is
    matched by name (B23).
  - D8: after a spell is removed and bound elsewhere, a meld that had looked it up still finds it at the old one (M17).
  - D35, D62: a bind that lands while a class is checked can be lost (B1), and a meld can be refused as broken when
    nothing is (B2). A fault that only the plan step finds raises an internal error and passes the next check (B22).
  - D18: melds queued behind a rebuild can wait past 30 seconds (B34); a whole Book's check waits 30, not one (read).
  - D21: a `unique` that is being built holds its root's end until its constructor returns (M14).
  - D17: a notch holds new melds of other spells on the roots that it seals (#439).
  - A transfer holds back no running meld: one can build a second `unique` that nothing ends (#410; B5).
  - D64: an object passed as `spell=` stays remembered, also in a scope back in its pool (M8).
  - D62: two threads can both make one spell's plan; if one fails first, melds of it can wait for good (B26).
  - D57: what serves a spell's melds once its plan is ready, and a plan built twice, are never ended (B19).
  - D83, D9: with the specialization setting (off by default), a missing input below a class melded once can pass: the
    constructor gets the `SpellContract` or `SpellMap` itself (M2).
  - A managed object lent into another class runs no activation hook; the epic records the yes for every meld from the
    pool (run; S15).
  - D59, D61: four places apply the warm-meld rule, conduit and space reach into Meld's private parts, and Meld reads
    private data of spells and Books (read). Writes across this border: `hld.md`, "Where the borders leak".
  - A scope or spell space ended while a meld builds in it can give that object to its next user (F1, F52).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`, as
  the whole system (D59, D61, D63); the spell's gate for a new plan (D18).
- **Details:** "Details: Meld Resolution Runtime" below; the draft checks are in the patch folder `439_meld`.
- **Why:** `decisions/INDEX.md`, D1, D4, D8, D9, D17 to D19, D21, D25, D33 to D35, D53, D83, D88, D93, D96 and D99.

### Component: Creations and SpellSpace

- **Signed off:** 2026-12-29, #459 and #476 (D43, D75), the first two promises. Other lines are signed where they name a
  decision or are marked *signed*. The rest is a draft in `system_docs/patches/active/438_creations/`.
- **Job:** keeps the live objects of each scope and ends them with it, in a fixed order. It doesn't decide whether an
  object gets built, or where. A spell space decides when its scope begins and ends, builds nothing itself, and melds
  through its own part of Meld (*recovered*, read).
- **Promises:**
  - Whoever gets a managed object gives it back, once. Melder trusts that: it keeps no record of who holds one, so
    an object that is given back twice can be lent to two holders (D43).
  - An object that was built with an `override` doesn't count against the limit while it's out. Once it's back, the
    pool can lend out more than its limit one time. When those come back, the surplus is closed, and the limit holds
    again (D75).
  - Each lifetime has one place (*recovered*, read):

    | Lifetime | The same object for | Kept and ended by |
    | --- | --- | --- |
    | `many` | nobody | the scope that melded it, when it has disposal methods; else not kept |
    | `unique_per_conduit` | one conduit | that conduit |
    | `unique_per_spell_space` | one spell space | that space, which alone can meld it |
    | `unique_per_conduit_lineage` | a root and its child conduits | the root |
    | `unique_per_conduit_cluster` | a cluster with a leader (signed, #598) | the cluster |
    | `unique` | every conduit that has the spell | the root that owns the spell |
    | `managed_spell_quantity` | its holder, until given back | the pool of the root that owns the spell |

  - An object belongs to the scope that built it: cleaning up its spell disposes nothing, and no object owns the `many`
    objects that it was given (D11). So a `many` built for a `unique` from a child closes with the child, and one built
    in a space closes with the space, though a longer-lived object holds it (*recovered*, run).
  - The exception: a `many` built for a pooled object belongs to it, and the pool ends it (signed, 2026-10-14, epic
    `managed_spell_quantity`). The parts of an `override` build stay with the scope that built it (*recovered*, run).
  - A scope that ends calls each kept object's disposal methods once, in a fixed order (D57): the bind's, with no
    arguments. A failing one stops no other, and all failures are raised together as one `ExceptionGroup`;
    `cleanup_lesser_conduits()` only logs them (*recovered*, run).
  - The newest object ends first, so a dependency outlives its users; a root ends its pools first (*recovered*, run).
    *Not kept today* when the dependency comes after its first user: a purge, an `override`, a notch, a new plugin or a
    transfer (#470).
  - Disposal methods that a bind names are called, whatever was bound (D54). *Not kept today* for an object that exists
    already, for what a function returns (#460), and for a name that only the object has (*recovered*, run).
  - A root's end ends its children and all its spaces, also those other threads hold, then its own objects. A child's
    return ends its children and empties its store. Leaving a space's block closes what it keeps (*recovered*, read).
  - A class bound again another way gets new objects, and the old ones keep their own disposal methods. A managed spell
    keeps its pool, whose objects take the newest binding's methods (*recovered*, run).
  - A transfer moves objects and disposes nothing (D16, but for D72), and is refused when a place is taken (D71).
  - When a loan ends, what the conduit keeps stays usable (D98). A new loan lets go, without disposal, of what was built
    on the `SpellContract` that it fills (D48).
- **What people see:** nothing when all goes well. A space that was left or closed refuses `meld` and `purge` with
  `SpellSpaceScopeError` until its pool hands it out again (F54). Leaving a space's `with` block out of order or on
  another thread raises the same error; `cleanup()` there raises nothing. A conduit that has ended for good says that
  it's cleaned, but `enter_spellspace()` and the contract calls fail with an internal error (K7). An object finished
  after its root ended is closed and the meld raises, mostly with an internal error (see Known differences). A cluster
  spell without a leader is refused (*recovered*, run).
- **Always holds:** a scope keeps at most one object of a `unique` kind, however many threads ask, and building or
  closing one object holds up no other (*recovered*, read). *Not kept today* for a `unique` function that returns
  `None`: it runs again, and that meld raises an internal error (#469).
- **Used by, and uses:** used by Meld and the code that SpellCompiler makes, which reads a store's records and place
  locks (that layout is promised to it), by Conduit, SpellSpace and ConduitCluster (they own stores), ConduitWard and
  Binding Pipeline. Uses Binding Pipeline, Managed Spell Pools, and Meld for a space's melds (*recovered*, read).
- **Threads** (D62, D63): one store for each scope, used by all threads: a short lock for its records, and one for each
  place while its object is built (a `unique` uses its spell's lock). One stack of open spaces for each thread. A space
  opened with `with` is for the thread that opened it (*recovered*, read).
- **Cleanup** (D57, D64): ending a store twice does nothing, and an ended store takes nothing new (*recovered*, read).
  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A conduit's store | The conduit | A root: at its end, pools first, then objects. A child: emptied at each return |
  | A spell space and its store | The space; its conduit | Emptied when left; destroyed when trimmed, or with the conduit |
  | A cluster's store | The cluster | When it's deleted, or with the world. A new leader keeps it |
  | A user's object | The store that keeps it | Its disposal methods run, then it's let go of; not yet for all (#460) |
- **How we'll know:** a check each: every lifetime; a failing method; order after a purge; disposal names by kind of
  bind; cleanup of a spell; a reused scope; a space left out of order; transfer and loan end; eight threads, one object.
- **Known differences:** none for the first two promises. Elsewhere #460, #469 and #470, above, and:
  - D57: an object of a class that takes nothing (`many`, per conduit or per lineage) that is built while its root ends
    is never closed (M13).
  - D57: Ctrl+C in a disposal method leaves the rest open, and a second cleanup does nothing (M9).
  - D54: a disposal name that only the object has is dropped at the bind (M18).
  - D64: with the specialization setting, after `purge` of a `unique`, a class melded before can go on handing out the
    purged, closed object (M1).
  - D59: the store takes apart the key that the Binding Pipeline makes, and takes a spell's private lock; a conduit and
    a space write each other's records of open spaces (read). No ticket.
  - A space ended, left or returned beside a meld can hand its objects to the next user (F1, F2, F52, F53, F54).
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** "Details: Creations and SpellSpace" below; the draft checks are in the patch folder `438_creations`.
- **Why:** `decisions/INDEX.md`, D43 and D75, built in Melder 0.2.8363. Also D11, D16, D48, D54, D57, D64, D71, D98.

### Component: Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** lends the objects of a `managed_spell_quantity` spell from one pool, and takes them back. It decides
  whether a lease is served, refused or waits, and when an idle object is closed. It doesn't build them (a meld does),
  and it doesn't know who holds one (*recovered*, read).
- **Promises:**
  - Whoever gets one gives it back. Melder never takes one back by itself, and one that isn't given back keeps its place
    until its root ends (D43). The signed lines on giving back twice and on `override` stand under Creations.
  - One injected into a constructor is a lease that its holder keeps for its life (signed, 2026-10-14, epic
    `managed_spell_quantity`). The end of that holder's scope gives nothing back: the holder's disposal method has to
    (*recovered*, run).
  - What it leased for an object that then wasn't built, or that another meld built first, Melder gives back itself:
    nobody got it (*recovered*, run; the second read).
  - `ReleaseManagedSpell().release(obj)` gives one back from anywhere. `managed_spell_meld` gives a lease, which gives
    back once, also when its `with` block ends with an error (*recovered*, read).
  - `elastic` never refuses; its limit, 256 unless set, is the most idle objects kept. `limited_quantity` refuses at its
    limit, and `queue` waits no longer than the set time. That comes before anything is built when the managed spell is
    what is melded; as a part of another, after that one's other parts (*recovered*, run).
  - A return runs the reset methods. When one raises, the object is destroyed, its place is freed, and the error comes
    out. Disposal methods run only when the pool destroys an object or ends (*recovered*, read). Not promised: an `async
    def` reset isn't awaited (*recovered*, run).
  - A pool ends with the root that owns its spell: idle objects are closed, and so are the `many` parts built for its
    objects, but not those of one built with an `override`. An object that is out stays its holder's (*recovered*, run).
  - A link that ends leaves a managed spell its pool (signed, #404).
  - Notching or cleaning up the spell destroys nothing; the pool keeps its objects until its root ends (signed,
    2026-10-14, epic `managed_spell_quantity`). Binding the class again with other settings keeps the pool and its
    objects (*recovered*, read).
  - A managed spell isn't transferred without its objects while one is out (D74). A pool that was left behind is ended
    when its spell comes back (D72).
  - A conduit's `purge` of a managed spell does nothing and returns 0, a space refuses it, and `meld_existing_spell`
    refuses one (*recovered*, run).
- **What people see:** `ManagedSpellExhaustedError`, which says what to do (*recovered*, run). A release of what no pool
  manages: `ValueError`. Several pools for one class: the active version's takes it; when that doesn't settle it, the
  error lists them, and `spell_id=` or `conduit=` picks (*recovered*, read). A release after the root has ended raises,
  and the object is the holder's. A root's own object whose disposal method gives a pooled one back makes the root's end
  report a failure (*recovered*, run).
- **Always holds:**
  - With `limited_quantity` and `queue`, the limit holds for the objects that the pool counts. Not counted: one built
    with an `override` while it's out (D75), and one given back that the pool never built (*recovered*, run). A limit
    that was lowered leaves the living ones (*recovered*, read).
  - One pool for each managed version in its root. A release finds the pools of living roots only. No lock of a pool is
    held while a constructor, a reset or a disposal method runs (*recovered*, read).
- **Used by, and uses:** used by the code that SpellCompiler makes, which takes idle objects and asks for a place; by
  Creations, which makes, moves and ends pools; by Conduit and Meld; and by programs through the calls above. Aether
  makes and ends the way back. Uses Binding Pipeline (the settings) and Utilities (*recovered*, read).
- **Threads** (D62, D63): one pool for all threads. Taking an idle object, and giving one back without reset methods,
  normally take no lock; `queue`, counting and trimming take a short one. One way back for the whole process, read
  without a lock. A lease is for one thread (*recovered*, read).
- **Cleanup** (D57, D64): a waiter of `queue` is woken: in an automatic world it's told that the pool is gone, in a
  dynamic one it gets an internal error (*recovered*, run). A pool lets go of its spell (*recovered*, read).
  | What | Who ends it | When, and what it lets go of |
  | --- | --- | --- |
  | A pool | The store of its root | First at the root's end: idle objects, newest first, then the others' `many` parts |
  | A lease | Its holder | At `release()` or the block's end; it lets go of the object and the pool |
  | The way back | Aether | With Aether, after the worlds; a program's `cleanup()` ends it early. It ends no pool |
- **How we'll know:** a check each: give back and lend again; lease on error; each mode at its limit under eight
  threads; a raising reset; root end with one out; rebind; transfer with one out; an injected pooled object.
- **Known differences:**
  - A lease taken for a `many` object that no scope keeps is never given back when its meld then fails; a limited pool
    stays used up (M3; open question 3).
  - A pooled object built with an `override` can be lent again with parts that are already closed (M4).
  - A managed spell space ended from another thread is lent to two requests, and one gets the other's object (F2).
  - Any code can end the way back with `ReleaseManagedSpell().cleanup()`, and then every release raises (run; M27).
  - D59: the code that SpellCompiler makes takes idle objects out of the pool itself, a write that `hld.md`, "Where the
    borders leak", doesn't list (read). No ticket.
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** "Details: Managed Spell Pools" below; the settings are in the guide "Managed spell pools: lease,
  release, reset".
- **Why:** `decisions/INDEX.md`, D43, D72, D74 and D75; the epic `managed_spell_quantity`.

## Details: Meld Resolution Runtime

**Naming a spell** (*recovered*, run; open question Meld 3)
- In `meld` and `purge` a text passed as `spell` is a name, and an id goes as `spell_id=`. In the calls that only look,
  a text passed as `spell=` is an id, and a positional text is a name.
- `spell_index_id=` stands alone, with `override` at most: `ValueError` beside another selector, `TypeError` when it
  isn't text. A `spell_id` given to `purge` or to a look also reaches a parked version and a borrowed copy.

**`override`** (*recovered*, run)
- A dictionary, or a list or tuple that fills the melded class's positional parameters in order. A key is a parameter
  of the melded class, a path `a>b>c` into what it builds, `*name` (exactly one place in the whole graph) or `**name`
  (every place of that name). An empty dictionary counts as none, an empty list as one. Another type raises `TypeError`.
- A parameter that is given a value builds nothing for itself. A value for a `many` part below a shared object that
  exists does nothing. A value handed into a shared object that the meld builds stays in it.
- In a class that Melder fills or pools, a key that reaches nothing raises `MeldExecutionError`, and a position beats a
  path, a path `*name`, and `*name` `**name`, without a word. A class that Melder fills no parameter of and doesn't pool
  hands unknown names to its constructor, and refuses a position with a name for the same parameter. A starred key that
  fits nothing raises `MeldExecutionError` in every class.
- The dictionary isn't copied: don't change it while the meld runs. The first meld with a new set of keys compiles for
  it, and other new sets of that class wait (read).
- A plain built-in type such as `str` is never injected. Left out, with no default, it fails with Python's `TypeError`.

**Looks and hooks** (*recovered*, run)
- A look counts every binding's objects of the spell in that store, so it can say live while `meld_existing_spell`,
  which reads this binding only, finds none. A `many` without disposal methods never counts; a pool counts idle and lent
  ones. `meld_existing_spell` refuses a `many` and a managed spell, and raises `ValueError` when nothing is there. The
  looks run no check and no hook, so the answer can be old at once. `meld_existing_spell` takes the conduit's gate in
  a dynamic world, so `disable_meld()` holds it; the other two take none. Not promised: the word that says where the
  object is kept.
- A definition-only registration: `meld` and `meld_existing_spell` raise `MeldExecutionError`; the other looks answer
  it.
- The order of hooks: the spell's `pre`, the conduit's before-resolve, the build, `activation` for a new object, the
  spell's `post`, the conduit's after-resolve. A conduit has these two only, and no activation event. Hooks registered
  on a conduit are its own, unless a normal root registers them shared; a space takes its conduit's when it opens, and a
  child or space back in its pool drops its own. A failing activation hook leaves the object, and doesn't run again
  (open questions Meld 1 and 2).

**Failures and waits** (*recovered*; run, but for what says "read")
- A failing constructor gives its own error when the class takes nothing injected and isn't pooled; else it gives
  `MeldExecutionError`, chained from it (M11). Ctrl+C passes through as it is. What the meld built before stays.
- In a dynamic world the meld that finds a class broken names its incident; later melds don't. A `KeyError` also says
  when the lender blocks the version.
- A meld of a spell that is being transferred can raise `SpellbookValidationError` without saying why (read; #410).
- A root that is ending refuses a new meld. In a dynamic world a meld through one of its children, or of a spell
  borrowed from it, raises `RuntimeError` "CreationGate is closed." (read).
- A meld made from inside a meld, on the same thread, gets through a gate that a change has closed while it waits for
  the outer one. One handed to another thread and waited for doesn't: it waits until the change gives up, after 30
  seconds.
- A chain of shared objects, each needing the next, takes a Python call for each link at its first build: past about
  1,000 links it raises `RecursionError` at that meld (#574).
- A meld that had to build a plan can write the Book's plan file before it returns; a write that the system refuses is
  logged and doesn't fail the meld (read for the refusal).
- Not promised: the order in which two parts of one object are built.

## Details: Creations and SpellSpace

- A space comes from its conduit's pool: `enter_spellspace()` for a `with` block, `create_spellspace()` for one that the
  program closes with `cleanup()`. Closing hands it back. Spaces nest on a thread and are left innermost first. A space
  from `create_spellspace()` used in `with` raises at the block's end and closes nothing (*recovered*, run).
- Not promised: anything through a reference that is kept after the space ended.
- A disposal method that fails at the block's end doesn't keep the space: it goes back, and the `ExceptionGroup` comes
  out with the block's own error as its context (*recovered*, run).
- When a conduit ends for good, the spaces that other threads hold close their objects at once and refuse further use;
  each is taken apart when its thread leaves the block (*recovered*, read).
- In a dynamic world a space's meld is counted at the root conduit's gate: a notch waits for it, and the root's
  `disable_meld()` holds it. A child's `disable_meld()` doesn't hold the child's spaces (*recovered*, run).
- A space that is never left or closed keeps its objects until its conduit ends. A destroyed one refuses `meld` and
  `purge` with the cleaned error; its `id` stays readable. Its promised calls are `meld`, `purge`, `cleanup`, `id`,
  `owner_conduit_id` and `with` (*recovered*, read).
- A build that fails leaves the `many` objects with disposal methods that it had built in the melding scope; they end
  with it, and each new try records more. When two melds race for a shared part, the loser's `many` parts stay in its
  scope (*recovered*, run).

## Details: Managed Spell Pools

- Only a class can be managed. The mode is `elastic` unless set; `limited_quantity` and `queue` need a limit, `queue` a
  timeout too; each reset name must be a method of the class (*recovered*, read).
- An `elastic` pool trims only when something is given back, the oldest idle object first; with no give-back, what is
  idle stays until its root ends. When a trim fails, the give-back raises, though its own object was taken back
  (*recovered*, run).
- `managed(obj)` gives a lease on an object already taken; `release_all(objects)` gives each back and raises all
  failures together; `describe(cls)` lists each pool: mode, limit, counts, settings, the root that holds it and whether
  its version is active (*recovered*, run).
- Every parameter that asks for a managed spell gets an object of its own, also within one meld. So a class that asks
  for more than a limit allows can't be built; `queue` waits out its whole time first (*recovered*, run;
  `limited_quantity` read).
- An `override` on the pooled class's own parameters builds a new object, also when one is idle; given back, it's lent
  like any other, with the values inside (D75). One that only reaches a `many` part inside it does nothing when an idle
  object is there (*recovered*, run).
- A new loan that fills a pooled class's `SpellContract` drops its idle objects without disposing them; their places are
  free again, and their `many` parts wait for the pool's end (D48; *recovered*, read).
- A managed spell whose owner root's store is gone raises `MeldExecutionError` (*recovered*, read).
- Not promised: a give-back while the root ends, which can return while nobody closes the object (*recovered*, run); one
  lease released from two threads, which can give it back twice (read); the registry's `register` and `unregister`.

## Evidence

Corrected on 2027-01-02 after `coverage/check_meld_creations.md` (its runs are in `design/break/meld_creations/`).

Paths are under `src/melder/`. `C` is `aether/conduit`, `SC` is `aether/spellbook/spell_compiler`, `CG` is
`SC/codegen_creation_system`. Runs were made on 0.2.8431 to 0.2.8436; no code of these parts changed in between.
Probes lie in the session scratchpad under `design/`: `P` is `meld_creations/probe*.py`, `m1` and `m2` are
`coverage/meld_1` and `meld_2`, `c1` and `c2` are `coverage/creation_code_1` and `_2`, `s` is
`coverage/sync_and_containers`, `e` is `edit/meld_creations`.

**Architecture and open questions**
- Who reaches what: `C/spell_space/spell_space.py` 206-220, 637-993 has `meld` and `purge` only; `C/conduit.py`
  5790-5915, 5917-6160.
- Store picking: `CG/shared_assets/site_plan_lowering.py` 2057-2092; `C/meld/conduit_meld.py` 260-298, 848-899.
- Transfer and loans: `C/conduit_ward/conduit_ward.py` 4482-4540; `C/creations/creations.py` 1818-1961.
- Notch holds gates: `aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/`
  `notch_transaction_strategy.py` 278-337. World end logs only: `aether/aetheric_frame/aetheric_frame.py` 388-404.
- Questions: 1: c1 p5, c2 `probe_shared_missing`. 2: e `p_rootend.py`; `C/conduit.py` 1076-1127. 3: c1 p16, p7.
  4: m1 p24, c1 p9; the ruling in the epic `managed_spell_quantity` (2026-10-14). 5: c1 p1, p16; c2 `probe_both2`.
  6: c2 `probe_errors`. 7: s p10; `C/conduit.py` 6546-6599; #439. 8: m1 p6, p17;
  `aether/spellbook/bind/bind.py` 820-838, 985-1016.

**Meld Resolution Runtime**
- Finding and versions: `C/meld/conduit_meld.py` 420-595; `C/meld/meld.py` 896-924, 3476-3640; m2 `probe_cache*.py`,
  two of them run again.
- Classes: `C/meld/meld.py` 3556-3598; `aether/spellbook/bind/spell_index.py` 650-652;
  `utilities/helpers/general_helpers.py` 325-345; m1 p14, p21.
- Missing inputs: `CG/shared_assets/site_plan_lowering.py` 1763-1851; `SC/spell_requirements_finder/`
  `spell_requirements_finder.py` 1445-1468; c1 p5, p17.
- Checks and borrowing: `C/meld/meld.py` 1022-1146, 1783-1992, 2185-2216; m2 `probe_borrow.py`, `probe_incident.py`.
- One build: `C/creations/creations.py` 587-636; m1 p10, p26; c1 p11. `override`: `C/meld/meld.py` 3341-3410;
  `CG/shared_assets/override_key_resolver.py` 138-334; `site_plan_override_runtime.py` 197-315;
  `C/meld/creation_context/creation_context_builder.py` 204-232; m1 p4, p20; c1 p1, p8; c2 `probe_override`.
- Hooks: `C/meld/conduit_meld.py` 702-741; `C/meld/meld.py` 3184-3338, 4041-4097; `aether/spellbook/configuration/`
  `spellbook_configuration.py` 116-119; m1 p5, p22; m2 `probe_hooks*.py`.
- Looks and purge: `C/meld/conduit_meld.py` 150-298, 748-1178; `C/meld/spellspace_meld.py` 226-244;
  `C/creations/creations.py` 1374-1584; m1 p1, p4, p16, p22; m2 `probe_purge*.py`. `async`: m1 p17, p18.
- Errors: `CG/shared_assets/site_plan_lowering.py` 2206-2209; c2 `probe_errors*`; `C/meld/meld.py` 1520-1590, 3641-3726.
  Root end: `C/conduit.py` 1076-1127; `utilities/synchronization/creation_gate_controller.py` 898-966; e `p_rootend.py`;
  s p4, p5. Self-meld: m2 `probe_selfmeld.py` (30.0 s). Plan file: `aether/spellbook/spellbook.py` 1316-1363; m2
  `probe_disk.py`. Recursion: #574.
- Gates and plans: `C/meld/creation_context/creation_context_rebuild.py` 89-189; `utilities/synchronization/`
  `creation_gate.py` 476-544, 740-795; `C/meld/creation_context/creation_context_factory.py` 349-390;
  `utilities/synchronization/counter_switch.py` 118-150, 298-341; s p6, p10, p13, p14. Forms swap:
  c2 `probe_threads`.
- Threads: `C/conduit.py` 5680-5703; `C/spell_space/spell_space.py` 794-845; `C/creations/creations.py` 998-1016.
- Cleanup: `C/meld/meld.py` 332, 385-443; `C/conduit.py` 958-962, 1228-1232.
- Known differences: double plan and stuck plan: s p2, p3, p14. Specialization: c2 `probe_specialize_contract`,
  `probe_specialize_spellmap`; `CG/strategies/generalized/compilers/generalized_manifest_no_overrides_compiler.py`
  1283-1286, 1405-1416. Warm rule: `C/conduit.py` 5616-5667; `C/spell_space/spell_space.py` 745-809.

**Creations and SpellSpace**
- Lifetimes: `aether/spellbook/existence/existence.py`; `C/meld/conduit_meld.py` 260-298; `C/creations/creations.py`
  70-200. `many` parts: P2 p8; m1 p24; `CG/shared_assets/site_plan_lowering.py` 1661-1674, 2057-2072.
- Disposal: `C/creations/creations.py` 303-428, 504-556; P1 p6, p3. Names: `aether/spellbook/bind/bind.py` 820-838,
  985-1016; P1 p7; m1 p6.
- Order of scopes: `C/conduit.py` 694-746, 774-824, 1175-1253, 1419-1489; `C/spell_space/spell_space.py` 250-309,
  361-395. Rebind: `C/creations/creations.py` 1231-1244; `C/creations/managed_spell_quantity.py` 963-965.
- What people see: `C/spell_space/spell_space.py` 564-593; `C/spell_space/spell_space_thread_state.py` 219-248;
  e `p_rootend.py`, `p_rootend_nodisp.py`; P1 p5. One object: `C/creations/creations.py` 587-636.
- Threads and cleanup: `C/spell_space/spell_space.py` 250-309, 493-533; `C/spell_space/spell_space_pool.py` 333-363;
  `C/creations/creations.py` 303-378, 2004-2062.
- Known: s p12 and e `p_rootend.py` (root end); P2 p13 and `C/creations/creations.py` 415-427 (Ctrl+C); c1 p10 and c2
  `probe_specialize` (purge); `C/creations/creations.py` 638-690, 1470-1498; `C/conduit.py` 1604-1609.

**Managed Spell Pools**
- Modes and counts: `C/creations/managed_spell_quantity.py` 464-578, 806-831; `aether/spellbook/bind/bind.py`
  1427-1454, 1508-1559; m1 p2, p23. Return and reset: `C/creations/managed_spell_quantity.py` 580-638; m1 p17.
- Lease and give back: `C/creations/managed_spell_lease.py` 103-161; `C/conduit.py` 5870-5915;
  `CG/shared_assets/site_plan_lowering.py` 1843-1847, 1878-1927, 2030-2043; c1 p6, p7, p16; m1 p25.
- Pool end and idle: `C/creations/managed_spell_quantity.py` 215-280, 640-676, 908-995; m1 p6, p13, p24; P3.
- Errors: `C/creations/release_managed_spell.py` 357-399, 544-580; P1 p5, P3; m1 p13. Purge:
  `C/creations/creations.py` 1473-1475; `C/meld/spellspace_meld.py` 234-239; P1 p5.
- Known: `CG/shared_assets/site_plan_lowering.py` 1920-1927, 1971, 1988; c1 p7.
