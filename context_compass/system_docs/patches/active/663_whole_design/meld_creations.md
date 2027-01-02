# Meld and Creations: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **Meld Resolution Runtime** owns the way from a registered spell to a live object. It finds the spell that somebody
  asks for, decides whether it may run, runs a check that is owed, and then finds the object or builds it. It keeps
  what it has looked up, and no objects (*recovered*, read).
- **Creations and SpellSpace** owns the live objects of each scope (a conduit, a spell space, a cluster) and ends them
  with that scope (D11). A spell space is a short scope that a program opens, such as for one request (*recovered*,
  read).
- **Managed Spell Pools** owns the idle objects of each managed spell, in the root that owns the spell. It lends them,
  takes them back, and refuses or waits by the spell's mode (*recovered*, read). Whoever gets one gives it back (D43).

### Who may use what

- A program reaches an object through a conduit or a spell space (`meld`, `purge`, the calls that only look), and gives
  a managed one back through `ReleaseManagedSpell` or a lease. It never holds a store or a pool (*recovered*, read).
- Only Meld builds an object from a spell. A conduit files an object that was bound as it is (*recovered*, read).
- Meld picks the store for a lifetime, and asks SpellCompiler for checks and for the code that builds. Creations asks
  Meld for nothing (*recovered*, read).
- A store is ended by the scope that owns it: conduit, spell space or cluster. A pool is ended by its root's store.
  ConduitWard moves objects and pools at a transfer (D16, D72) and lets go of objects for a new loan (D48). A cluster
  lets go of objects in its own store (*recovered*, read).

### What holds everywhere

- An object belongs to the scope that built it, and cleaning up its spell disposes nothing (D11). Binding the class
  again or a notch ends no object either (*recovered*, read). What a conduit keeps stays usable after a loan ends (D98).
- A warm meld, one whose plan is ready, is tuned and stays fast. A change holds the melds that it has to through the
  spell's gate, and adds nothing to their path (D18).
- What a scope holds ends once, in a fixed order, and nothing is left to the garbage collector (D57). A disposal method
  that fails stops no other one, and all failures are raised together afterwards (*recovered*, run).

### Open questions: Meld and Creations

The questions that already stand there under "Meld" (1 to 5) and "Creations" (1 to 4) still hold. These are new.

1. **Should a spell space have the calls that only look?** Inside `with root.enter_spellspace() as space:` nobody can
   ask whether the request's `Session` is there: the space has no `has_live_creation`, and `root.has_live_creation`
   refuses a spell of a space. *Proposed:* the space gets `has_live_creation`, `describe_live_creation_status` and
   `meld_existing_spell`. `managed_spell_meld` stays on the conduit.
2. **Does Ctrl+C in a disposal method leave the rest open?** Two objects in a root, and the newer one's `close` raises
   `KeyboardInterrupt`. The older one is never closed, and a second `root.cleanup()` does nothing. *Proposed:* the
   others still get their turn, and then the interrupt goes on (D57).
3. **May a notch hold melds of spells that it doesn't move?** A child conduit that melds an unrelated `Clock` waits
   while `Store` is notched. D17 says that fixing one spell never stops the others. *Proposed:* it stays, and the design
   names the notch as the exception, because it moves a whole lineage of conduits at once.
4. **Are a pooled object's `many` objects the exception to D11?** A managed `Session` takes a `many` `Cursor` with
   `close`. It's built for a child conduit. The child ends, and the cursor stays open until the session's pool ends it.
   The Creations canvas records it as decided, and D11 doesn't say it. *Proposed:* yes, written into D11 as the one
   exception: they belong to the pooled object that uses them.

## For src_components_design.md

### Component: Meld Resolution Runtime

- **Signed off:** Not yet, but for the lines marked with a decision or a ticket.
- **Job:** the way from a registered spell to a live object. It finds the spell, decides whether it may run, runs a
  check that is owed, and finds the object or builds it. It registers nothing, keeps no objects (Creations), and doesn't
  decide what a spell needs or how it's built (SpellCompiler) (*recovered*, read).
- **Promises:**
  - A meld by name, class, address or index id gets the version that is active now (*recovered*, read). A `spell_id` is
    exactly one version, and an inactive one is never built (D88).
  - A class gets that class or a version of it (D53). What is bound under a spellframe or a binding name is reached that
    way, never by its class (D8). Several candidates are refused (D9), also a second one that sharing brought (D96).
  - A meld that needs what nobody provides raises before anything is built, and names it: a missing input, an unfilled
    `SpellContract`, a definition-only class. `override` can hand the value over (D9, D83, D93).
  - A borrower of an index gets the owner's new version after a notch, checked at its own meld (D33). A borrowed spell
    is built only with parts that the borrower holds, unless the object is there or the part is passed (D99).
  - A check that is owed runs before anything is built (D35). A broken spell raises the check's report (D13, D14), and
    in a dynamic world has an incident (D25). A spell that another thread is binding is refused at once (D19).
  - The object has its spell's lifetime. When several threads ask first at once, one builds it (*recovered*, read).
  - `override` gives a constructor other arguments, by name or by position, also for something inside. An object that is
    there already refuses it (*recovered*, run).
  - `has_live_creation`, `describe_live_creation_status` and `meld_existing_spell` build nothing (*recovered*, run).
  - `purge` ends only what the caller's own scope may end: its own objects, a `unique` through the conduit that owns the
    spell, a lineage through its root, a cluster through its leader (*recovered*, run).
  - A warm meld is tuned and stays fast: the meld path and its lock stay as they are (D18).
- **What people see:** nothing bound as asked: `KeyError`, which for a parked version names its index. A spell of a
  space melded through a conduit: refused. A failing hook: `HookExecutionError`. A plan being replaced: the meld waits
  (D18). Inside when its root ends: one second (D21), then it fails. A constructor that melds its own spell while a new
  plan is owed waits 30 seconds (#295). What names no decision is *recovered*: space and hook run, the rest read.
- **Always holds:**
  - A plan is replaced only through the spell's gate: close, drain, replace, open. A meld's own rebuild waits 30
    seconds at most (D18). *Not kept today* by a transfer (#410).
  - Fixing one spell never stops the others (D17). One owed check puts every meld of its Book on the slower path (D34,
    #342).
  - In an automatic world nothing changes after conjure, and a meld takes no gate (D4).
  - A borrowed spell is checked against its owner's Book, whoever melds it first (*recovered*, read).
- **Threads** (D62, D63): one door for each conduit, used by all threads, and one for each spell space. A warm meld
  takes no lock. In a dynamic world a meld holds a ticket at the gate until its object is built. One thread makes a
  spell's plan ready; the others wait, and are told why when it fails (*recovered*, read).
- **Cleanup** (D57, D64): a door lets go of the Book's maps, its lookups and hooks, and ends no spell and no object. A
  meld after its cleanup raises (*recovered*, read).
  | What | Who ends it | When |
  | --- | --- | --- |
  | A conduit's door | The conduit | A root's end, or a child's end for good. A return to the pool keeps it |
  | A spell space's door | The spell space | When the space is destroyed. It keeps it while it lies in the pool |
  | A spell's plan, ready to run | The spell | When the spell is cleaned up, or the plan is made anew |
- **Used by, and uses:** used by Conduit and SpellSpace (the public calls), Spellbook, Binding Pipeline, SpellCompiler
  and ConduitWard. Uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Creations and DevOps Control
  Plane (*recovered*, read).
- **How we'll know:** a check each: version and id; class and address; refusal before building; borrower after a notch;
  broken and late-bound; one build by many threads; `override`; looking; purge rights; warm meld timed; rebuild beside.
- **Known differences:**
  - An object passed as `spell=` is remembered by the door, and a child conduit or spell space that goes back to its
    pool still keeps it (*recovered*, run), against D64. No ticket.
  - A transfer doesn't hold back running melds: one can build a second `unique` that nothing ends (#410).
  - Other parts write what is Meld's, and Meld writes marks on a spell (D59; `hld.md`, "Where the borders leak").
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`, as
  the whole system (D59, D61, D63).
- **Details:** how it works and the draft checks are in the patch folder `439_meld` (not signed off).
- **Why:** `decisions/INDEX.md`, D1, D8, D9, D17 to D19, D25, D33 to D35, D53, D88, D96 and D99.

### Component: Creations and SpellSpace

- **Signed off:** 2026-12-29, #459 and #476 (D43, D75), the first two promises. Other lines are signed where they name a
  decision or a ticket. The rest is a draft in `system_docs/patches/active/438_creations/`.
- **Job:** keeps the live objects of each scope and ends them with it. It doesn't decide whether an object gets built,
  or in which scope it belongs (*recovered*, read).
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
    objects that it was given (D11). So a `many` built for a `unique` from a child conduit closes with the child
    (*recovered*, run).
  - A scope that ends calls each kept object's disposal methods, once and in their order (D57). A failing one stops no
    other, and all failures are raised together as one `ExceptionGroup` (*recovered*, run).
  - The newest object ends first, so a dependency outlives its users (*recovered*, read). *Not kept today* when the
    dependency comes after its first user: by a purge, an `override`, a notch, a new plugin or a transfer (#470).
  - Disposal methods that a bind names are called, whatever was bound (D54). *Not kept today* for an object that exists
    already and for what a function returns (#460).
  - Child conduits and spaces end before their conduit's own objects, and a child used again starts empty. Leaving a
    space's `with` block closes what it keeps. A conduit that ends for good closes its spaces (*recovered*, read).
  - A class bound again another way gets new objects; the old ones keep their own disposal methods (*recovered*, read).
  - A transfer moves objects and disposes nothing (D16, but for D72), and is refused when a place is taken (D71).
  - When a loan ends, what the conduit keeps stays usable (D98). A new loan lets go, without disposal, of what was built
    on the `SpellContract` that it fills (D48).
- **What people see:** nothing when all goes well. A space that was left raises `SpellSpaceScopeError`, and an ended
  conduit says that it's cleaned. An object finished after its scope ended is closed and the meld raises, with an
  internal error when it has no disposal methods. A cluster spell without a leader is refused (*recovered*, read; the
  space and the conduit run).
- **Always holds:** a scope keeps at most one object of a `unique` kind, however many threads ask, and building or
  closing one object holds up no other (*recovered*, read). *Not kept today* for a `unique` function that returns
  `None`: it runs again, and that meld raises an internal error (#469).
- **Used by, and uses:** used by Meld and the code that SpellCompiler generates, which reads and writes a store
  directly; by Conduit, SpellSpace and ConduitCluster, which own stores; by ConduitWard and Binding Pipeline. Uses
  Binding Pipeline (lifetime, disposal methods, pool settings) and Managed Spell Pools (*recovered*, read).
- **Threads** (D62, D63): one store for each scope, used by all threads: a short lock for its records, and one for each
  place while its object is built. A space opened with `with` is its thread's own (*recovered*, read).
- **Cleanup** (D57, D64): a second cleanup does nothing, and an ended store takes nothing new (*recovered*, read).
  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A conduit's store | The conduit | A root: at its end, pools first, then objects. A child: emptied at each return |
  | A spell space and its store | The space; its conduit | Emptied when left; destroyed when the conduit ends |
  | A cluster's store | The cluster | When it's deleted, or with the world. A new leader keeps it |
  | A user's object | The store that keeps it | Its disposal methods run, then Melder lets go of it |
- **How we'll know:** a check each: every lifetime; a failing method at a scope's end; order after a purge; disposal
  names by kind of bind; cleanup of a spell; a reused scope; transfer and loan end; eight threads and one `unique`.
- **Known differences:** none for the first two promises. Elsewhere #460, #469 and #470. Ctrl+C in a disposal method
  leaves the rest open, and a second cleanup does nothing (*recovered*, run), against D57. No ticket.
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** the draft checks are in the patch folder `438_creations` (not signed off).
- **Why:** `decisions/INDEX.md`, D43 and D75. Built in Melder 0.2.8363. Also D11, D16, D48, D54, D57, D64, D71 and D98.

### Component: Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease)

- **Signed off:** Not yet, but for the lines marked with a decision or a ticket.
- **Job:** lends the objects of a `managed_spell_quantity` spell from one pool, and takes them back. It doesn't build
  them (a meld does), and it doesn't know who holds one (*recovered*, read).
- **Promises:**
  - Whoever gets one gives it back. Melder never takes one back by itself, and one that isn't given back keeps its place
    until its root ends (D43). The signed lines on giving back twice and on `override` stand under Creations.
  - That goes for an injected one too. The end of the scope of the object that holds it gives nothing back: that
    object's own disposal method has to (*recovered*, run).
  - `ReleaseManagedSpell().release(obj)` gives one back from anywhere. `managed_spell_meld` gives a lease, which gives
    back once, also when its `with` block ends with an error (*recovered*, read).
  - `elastic` never refuses. `limited_quantity` refuses at its limit, and `queue` waits no longer than the time that was
    set, before anything is built (*recovered*, read; the limit run).
  - A return runs the reset methods. When one raises, the object is destroyed, its place is freed, and the error comes
    out. Disposal methods run only when the pool destroys an object or ends (*recovered*, read).
  - A pool ends with the root that owns its spell: idle objects are closed, and so are the `many` objects built for any
    of its objects. An object that is out stays its holder's (*recovered*, run).
  - A link that ends leaves a managed spell its pool (signed, #404).
  - Binding the class again with other settings keeps the pool and its objects (*recovered*, read).
  - A managed spell isn't transferred without its objects while one is out (D74). A pool that was left behind is ended
    when its spell comes back (D72).
  - `purge` of a managed spell does nothing and returns 0, and `meld_existing_spell` refuses one (*recovered*, run).
- **What people see:** `ManagedSpellExhaustedError`, which says what to do (*recovered*, run). A release of something
  that no pool manages: `ValueError`. Several pools for one class: the error lists them, and `spell_id=` or `conduit=`
  picks (*recovered*, read). A release after the root has ended raises, and the object is the holder's (*recovered*,
  run). An object that the root keeps, whose disposal method gives a pooled one back, makes the root's end report a
  failure (*recovered*, read).
- **Always holds:**
  - With `limited_quantity` and `queue`, no more objects are alive than the limit, but for the one time of D75. A limit
    that was lowered leaves the living ones (*recovered*, read).
  - One pool for each managed version in its root. A release finds the pools of living roots only (*recovered*, read).
  - No lock of a pool is held while a constructor, a reset or a disposal method runs (*recovered*, read).
- **Used by, and uses:** used by the generated code, which takes objects and asks for a place; by Creations, which
  makes, moves and ends pools; by Conduit and Meld; and by programs through the calls above. Aether makes and ends the
  way back. Uses Binding Pipeline (the settings) and Utilities (*recovered*, read).
- **Threads** (D62, D63): one pool for all threads. Taking an idle object, and giving one back without reset methods,
  normally take no lock; `queue`, counting and trimming take a short one. One way back for the whole process, read
  without a lock. A lease is for one thread (*recovered*, read).
- **Cleanup** (D57, D64): a waiter of `queue` is woken and told that the pool is gone, and a pool lets go of its spell
  (*recovered*, read).

  | What | Who ends it | When, and what it lets go of |
  | --- | --- | --- |
  | A pool | The store of its root | First at the root's end: idle objects, newest first, then the rest's `many` parts |
  | A lease | Its holder | At `release()` or the block's end; it lets go of the object and the pool |
  | The way back | Aether | With Aether, after the worlds. It ends no pool |
- **How we'll know:** one check each for: give back and lend again; lease on error; each mode at its limit under eight
  threads; a raising reset; root end with one out; rebind; transfer with one out; an injected pooled object.
- **Known differences:** none.
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** the settings are in the guide "Managed spell pools: lease, release, reset".
- **Why:** `decisions/INDEX.md`, D43, D72, D74 and D75.

## Evidence

Paths are under `src/melder/`. Runs were made on 0.2.8431 with three throwaway scripts in the session scratchpad
(`design/meld_creations/probe.py`, `probe2.py`, `probe3.py`), named P1 to P3 below.

**Main parts, who may use what, everywhere**

- A notch or a rebind ends no object: `creations.py` class text; the owner's note on notches of
  2026-12-28 (no D number or ticket).
- Only Meld builds: `hld.md` section 3 (unsigned); a conduit filing bound objects: `src_components.md`, Creations,
  "`Conduit._register_to_creations`". Stores owned and ended: `aether/conduit/conduit.py:913-1002, 1175-1253`.
- Failures raised together: `aether/conduit/creations/creations.py:303-428`; P1 p6 (one `close` raised, the other ran,
  `ExceptionGroup`).

**Open questions**

- 1: no probes on a space (P2 p9: the space has none of the four calls; the root's probe raises "must be built from a
  spellspace" inside the block). 2: P2 p13. 3: `aether/conduit/conduit.py:6546-6599`; the wait was run on #439
  (design patch `439_meld`), not re-run. 4: P3 (Cursor not closed at the child's end, closed at the root's end).
- The old ones re-checked: hooks of a spell built for another one never ran (P1 p2); a failing activation hook leaves
  the object, no second run (P1 p2); `spell="Thing"` is read as an id by two of the three looking calls (P1 p1);
  `apply_mutation_override` still exists (read); #297, #469 and #470 are open; P1 p3 and P2 p11 reproduce #470 and #469.

**Meld Resolution Runtime**

- Job, finding and building: `aether/conduit/meld/conduit_meld.py:420-595`; `meld.py:1022-1146`.
- Id, parked, class: `meld.py:3476-3640`. One build: `creations/creations.py:587-636` and `Creations` threading text.
- `override`: `meld.py:3341-3410`; P1 p1. Looking: `conduit_meld.py:748-899`; P2 p14. Purge: `conduit_meld.py:217-298`;
  P1 p4. Space spell through a conduit: `conduit_meld.py:590-595`; P1 p5. Hook failure: `meld.py:3318-3338`; P1 p2.
- Gate, 30 s, ticket: `meld/creation_context/creation_context_rebuild.py:89-124`; `utilities/synchronization/
  creation_gate.py:740`; `meld.py:952-1020`; `conduit.py:5680-5713`; `spell_space/spell_space.py:821-845`.
- Root end: `conduit.py:1076-1127`. Self-meld wait: `src_components.md` 7044-7045 and #295, not run.
- Door cleanup: `meld.py:385-443`; `conduit.py:958-962, 1228-1232`. Lookup cache: `meld.py:896-924`; P2 p10 (weak
  reference alive after the child returned and after the space was left, dead after the root ended).

**Creations and SpellSpace**

- Lifetimes: `spellbook/existence/existence.py`; `conduit_meld.py:260-298`; `creations.py:70-200`.
- `many` of a `unique` from a child: P2 p8. Newest first: `creations.py:504-556`; #470 P1 p3.
- Order of scopes: `conduit.py:694-725, 1234-1253`; reused child empty: P1 p4. Spaces: `spell_space.py:250-309,
  361-395`; `conduit.py:1419-1489, 806-824`. Left space refuses: P1 p5.
- Late build: `creations.py:692-744`; the internal error without disposal methods is from #438, not re-run.
- Rebind: `creations.py:638-690`. Loan and transfer: `conduit_ward/conduit_ward.py:4482-4533`;
  `creations.py:1818-1961`. Bound object's `close` not called: P1 p7. `None` function: P2 p11. Interrupt: P2 p13.

**Managed Spell Pools**

- Modes: `creations/managed_spell_quantity.py:464-578`; P1 p5. Return and reset: `:580-638`. Cleanup: `:215-280`.
- Injected one not given back: P3. Root end with one out: P1 p5, P3. Rebind: `:908-1000` and `creations.py` 1179-1245.
- Lease: `managed_spell_lease.py:103-161`; `conduit.py:5870-5915` (only the conduit has `managed_spell_meld`).
- Release errors: `release_managed_spell.py:357-399, 515-580`; P1 p5, P3 (`ValueError` after the root's end).
- Purge 0 and `meld_existing_spell`: `creations.py:1473-1475`; P1 p5.
- Root-held consumer giving back in `close`: `src_components.md`, Managed Spell Pools, Failure Modes; not re-run.

**Not in the entries, for the architect**

- The signed entries of ConduitWard and ConduitCluster Auto-Sharing list #604 as a known difference. #604 is closed
  and built (0.2.8406).
- The signed line "Nothing is let go from the store of the cluster with the leader" (ConduitCluster Auto-Sharing) seems
  not to fit a cluster that shares everything: at a leave, its store lets go of the classes built with what was lent
  (`aether/conduit/conduit_cluster.py:1192-1224`, read, not run).
