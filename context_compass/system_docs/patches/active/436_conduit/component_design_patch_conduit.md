<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Conduit

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/conduit.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Is the scope in which objects are resolved, and the public door to a conjured world. It opens child
  conduits and spell spaces, and ends them. It checks whether a call is allowed here at all, and passes it on to the
  part that does the work. The clusters have an entry of their own, "ConduitCluster Auto-Sharing", in
  `component_design_patch_conduit_cluster_auto_sharing.md`. Their checks stand at the end of this file.
- **Promises:**
  - One Spellbook has one root, and a root has one Spellbook (*published*). A child shares the one of its root.
  - A child resolves everything that its root can. Only a root changes the structure: it binds, links, notches and
    hands over. Cleaning up a spell also works through a child (*recovered*).
  - When a scope ends, its children end first, then its spell spaces, and then its own objects. All of it ends, also
    when something fails, and the failures are raised together (*published*, the owner, 2026-09-27). *Not kept
    today* for a spell space that another thread has opened with `with`: it ends only when that thread leaves it,
    and a meld in it meanwhile fails with an internal error (run by melder_design_eng on 2026-12-25, #474). `with`
    does the same as `cleanup()` (*published*).
  - Ending a root is final. A child goes back to a pool, and is used again (*recovered*). Whoever gets it next gets
    it empty, without the objects, the name and the hooks of the one before (*recovered*). *Not kept today:* a
    pooled child can get itself as its own child (#480). *Not kept today* when something still works in it (canvas
    1, and 4 of the canvas of Creations).
  - A child can have a name. It's unique in its world, and gone when the scope ends (*published*).
  - An upgrade makes a root of a child. Its id and its objects stay, and its new Spellbook is empty (*published*).
  - A spell space is a scope for one request. What was resolved for it ends with it (*published*). A spell space
    that has ended refuses every call (the owner, 2026-09-27). *Not kept today:* a notch that lands while a spell
    space runs its first check doesn't wait for it (#481).
- **What people see:** After its end, a scope refuses every call, and says so. *Not kept today* by a child in its
  pool (canvas 1), and on a root or a child that has ended, by `enter_spellspace()` and the calls about contracts,
  which fail with an internal error (run, #436). A call that needs a root, a dynamic world, or something that was
  switched off is refused with that reason, before anything has started. *Not kept today* for a notch and an index
  move on a child: the error is an internal one (canvas 7). A change that meets another one gets in after it, or is
  refused after a while, and the error names who holds the place (D23).
- **Always holds:**
  - A child never outlives its parent (*recovered*).
  - What was switched off for a world is off for every call (*published*). *Not kept today:* the switch that refuses
    every change after conjure lets a notch and an index move through (canvas 2), and the switch for changes of
    contracts refuses nothing (#482).
  - A pause holds the whole lineage: the conduit, its children and their spell spaces (*proposed*). *Not kept
    today:* `disable_meld()` holds only the one conduit (canvas 3), and nothing holds a spell space (canvas 20). In
    an automatic world, there is no pause (D4), so `disable_meld()` raises there and says so (*proposed*). *Today*,
    it closes the gate that every conduit has, and that changes nothing there.
  - A change that was begun gets ended, whatever comes out of it (*proposed*). *Not kept today* for an interrupt
    (canvas 4).
  - Opening a scope waits for no other work (*proposed*). *Not kept today* during a scan (canvas 6).
  - Nothing gets added to a warm meld (D18).
- **Used by, and uses:** Used by everybody who uses Melder, and by AethericFrame, Spellbook, ConduitWard, Creations,
  Crystallizer and Nexus. Uses AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, ConduitWard, Meld,
  Creations, DevOps Control Plane, Transaction Admission Plane, Crystallizer and Nexus. It writes into ConduitWard
  and Meld ("Where the borders leak" in `hld.md`). Aether only reads one of its fields.
- **Threads** (D62, D63): any thread may meld through a conduit, open child conduits under it and end it. A spell
  space belongs to the thread that entered it.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the scope above it, or the program that opened it, calls it when the
  scope ends, by `cleanup()` or by leaving its `with` block. A root is ended by the program. A second cleanup does
  nothing. It holds its children, its spell spaces, its store, its ward and its gate. The order stands under
  "Promises": its children, its spell spaces, its own objects, and its fields last. Its ward ends only after its
  store, so that what a borrower built is disposed while its links are still there (*proposed*). *Not kept today:*
  the ward ends first, which is the cause of #403 (run by melder_design_eng, #485). What it borrows from its root or
  its world, it only lets go of.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A conduit | The conduit above it, or the program that opened it. The program, for a root | One for all. It has its own lock, and a gate that admits melds | When its scope ends. A child goes back to its root's pool. A root is torn down, and ends its Book |
  | Its child conduits | Their parent | One for all, each | With their parent, before its spell spaces and objects |
  | The pool of idle child conduits | The root | One for all | When the root ends |
  | Its spell spaces | Their conduit | One thread each: the one that entered it | When its block ends, or with its conduit. It goes back to the pool |
  | The pool of idle spell spaces, and the list of live ones | The conduit | One for all | With the conduit |
  | Which spaces each thread is in | The conduit | One on each thread | A space leaves it when its block ends. All of it goes with the conduit |
  | Its gate | The conduit | One for all | First, when the conduit ends |
  | Its store, its door for melding and its ward | The conduit | See Creations, Meld and ConduitWard | In the conduit's teardown |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #403 (under "Cleanup"). Without a ticket yet: canvas 1 to 4, 6, 7, 9 and 20.
  A hook of a conduit, a link or a contract that fails is only written to the log (canvas 8). The rule that "After
  an error", in section 5 of `hld.md`, proposes would cover it. melder_design_eng found two more on 2026-12-25
  (#436): a spell space that another thread holds open (#474), and a cleanup through a child that records no
  initiator.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Exception to structured concurrency: the end of a root gives the melds inside it one second, and goes on (D21).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D4, D18, D21, D23 and D27. The other decisions stand with their tickets under "How
  it works".
- **Still open:** 4 questions, at the end of `src_architecture_design.md`, under "Open questions: Conduit".

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/conduit.md` numbers them.

A *root* is the conduit that a Spellbook conjures, and a *child* is one that is made under it. The code calls them
normal and lesser. A *gate* lets melds in, counts them, and can be closed.

### `Conduit`

- **What it does:** Is the scope in which spells are melded. It has the way to resolve a spell, the store for its
  objects, and the gate. A root owns its Spellbook and ends with it. A child shares the Spellbook of its root. And
  it's the public door for nearly everything that somebody does with a conjured world: melding, binding later,
  notching, linking, handing a spell over, opening scopes, and watching with hooks.
- **Why it's like that:**
  - *A child goes back to a pool when it ends, and is used again.* Building a new one for each request took too long
    (2026-05-24, epic `reusable_lesser_runtime_pooling`). So `cleanup()` ends a root for good, and only empties a
    child. `permanent_cleanup()` ends a child for good. How many stay in the pool follows the demand since
    2026-10-12.
  - *Children end before their parent.* That is the one job of the link between the two. Turned down: hanging all
    children on the root (the owner, 2026-07-02, epic `flatten_lesser_conduit_ownership_to_root_star`).
  - *`with` ends a scope,* as `using` does in .NET, and every end finishes before it raises (the owner, 2026-09-27,
    0.2.8203). Before, `with` only held a lock.
  - *A root closes its gates first, and then gives the melds inside one second* (D21).
  - *In a dynamic world, a meld takes its ticket before it looks at the gate.* Before 2026-07-12, a pause could
    begin without seeing it.
  - *A notch pauses the conduits that it touches,* so that no check ends up on the wrong version (the owner,
    2026-07-12). Since 0.2.8275 (2026-10-25), that includes the borrowers.
  - *A child can have a name,* so that others find it. It's unique in its world, it's only given at creation, and
    it's gone at the end of the scope (the owner, 2026-09-22, epic `named_lesser_conduit_discovery`).
  - *An upgrade keeps the objects and the id, and starts with an empty Spellbook.* The new root has no parent, and
    inherits no spells (the owner, 2026-09-22).
  - *`cleanup_spell` isn't a transaction* (D2). It works where a spell can be bound, and nowhere else (the owner,
    2026-11-30).
  - *The quick ways of `meld` are written out in four places,* each with a note to keep them in step. That is the
    price for a fast warm meld (D18).
  - *Conduit offers no DevOps calls of its own.* Agents reach them through their room (D27).
- **Who relies on it:**
  - Everybody who uses Melder. It's what `conjure()` returns.
  - Spellbook makes the root, and wires it. AethericFrame knows the roots and the names of the children. Meld,
    Creations and ConduitWard belong to it.
  - Nexus shows it, and its rooms call it. The Crystallizer records the roots and the named children, and builds
    them again through the public calls.
- **What looks odd:**
  1. **A child conduit can still be used after it has gone back to its pool.** `meld` doesn't look whether the
     conduit has been returned. A spell space refuses that since 0.2.8203. For a conduit, it was noted on 2026-09-27
     and left as it was, because `Conduit.meld` has to stay the fastest path (D18, task
     `make_with_dispose_scopes_and_finish_pool_returns`).
  2. **The master switch doesn't stop a notch.** `disable_all_transactions_after_conjure` refuses every new change
     once the world is live. That is what its text says. A bind, a link, a cluster and a transfer ask it.
     `notch_spell`, `add_to_spell_index` and `remove_from_spell_index` don't. A version that was staged before
     conjure can still be notched in, in a world that was meant to be locked. *From reading, not run.*
  3. **`disable_meld()` stops less than it says.** Its text speaks of the whole lineage. It closes the gate of this
     one conduit. Its children go on, and so do its spell spaces. *From reading.* And in an automatic world, it does
     nothing at all, and doesn't say so. *Run by melder_0 on 2026-12-24 (#398).*
  4. **An interrupt leaves a change open.** `with conduit.transaction(...)`, and every call that opens a change
     itself, ends the change when an error comes out. They only look for ordinary errors, and Ctrl+C isn't one. Then
     the claims of the change stay, and whoever needs the same place later waits 30 seconds and is refused. What
     speaks for leaving it: Ctrl+C mostly ends the program. *From reading, not run.*
  5. **Some changes open their own window, and others want one.** Pulling one spell, linking an index and unlinking
     it work by themselves. Pulling several spells, and taking back one, several or a root, only work inside `with
     borrower.transaction("link", conduits=[...])`. The error says so. No reason was found. *From reading.*
  6. **A scan holds up new scopes.** `scan` keeps the lock of the conduit as long as it runs. Whoever wants a child
     conduit from it, or a link, waits until all of the module is bound. A bind doesn't hold that lock. *From
     reading, not run.*
  7. **On a child conduit, a notch fails with an internal error.** `bind`, `link` and a transfer say that only a
     root can do that. `notch_spell` and the two index moves say "identity must not be None". *From reading.*
  8. **A hook that fails only stands in the log.** That goes for all hooks of conduits, links and contracts. A bind
     hook that fails is raised. It belongs to question 1 on #398. And the hook at the end of a cleanup gets a
     conduit that answers nothing any more, not even its id. *From reading.*
  9. **A new link policy isn't recorded.** Nexus hears of it. The Crystallizer doesn't, so a checkpoint made
     afterward has the old one, and there is no change record either (D26, and point 8 of "What doesn't match yet"
     in `hld.md`).
  10. **A faster shape of `meld` waits for an answer.** Melding by the id of an index made every other warm meld 6
      to 11 ns slower. The owner accepted that on 2026-11-28 (#346). In the same place, a split was proposed that
      would win back more than that, an estimated 12 to 22 ns a call. It changes how a spell is melded by its id, so
      it waits for the owner.
  11. **It's the largest class of Melder.** It has about 9,000 lines and 80 public names, and most of them only pass
      the call on. Whether a dynamic and an automatic conduit should be two classes stands on #381.
  12. **Some of it nobody calls,** or it can't work any more: four private methods, and a branch for a kind of stack
      that doesn't exist any more. A root can be given a name once, but conjure has always done that already, so the
      setter can only raise.

### `ConduitPool`

- **What it does:** Keeps the ended child conduits of one root, and hands them out again. When none is there, the
  root builds a new one.
- **Why it's like that:** It belongs to the root, so that it ends with it. It keeps at least 20, at most 256, and
  lets go again when it gets quiet (2026-10-12, epic `melder_services_and_pools`). Before, it always kept 20.
- **Who relies on it:** Only `Conduit`.
- **What looks odd:**
  19. **Its text calls it a scaffold** for something that isn't built yet. It has been in use since May 2026.

### `SpellSpace` and `SpellSpacePool`

- **What they do:** A `SpellSpace` is a scope for one request. `with conduit.enter_spellspace() as space:` opens it,
  and its objects end with the block. It has a store and a way to resolve spells of its own. Spell spaces can lie
  inside each other, and end in the opposite order. The pool keeps ended ones, to use them again.
- **Why they're like that:**
  - *It has its own store* since 2026-05-30. Before, its objects lay in the store of the conduit, and had to be
    sorted out at the end.
  - *A space that was given back refuses everything* (the owner, 2026-09-27). The owner's condition was that it
    costs nothing, and it was measured.
  - *The way into it and out of it is written for speed,* because it's used once for every request. So some steps
    stand in two places, with a note to keep them in step.
- **Who relies on them:** Whoever binds something as `unique_per_spell_space`, and web requests or jobs above all.
  The end of a conduit ends the spaces that are still open.
- **What looks odd:**
  20. **A meld in a spell space doesn't stop at the gate of its conduit.** In a dynamic world, a meld through a
      conduit takes a ticket there. Through a spell space, it doesn't. It only takes one at the spell itself, and
      only when its check is through. So a notch doesn't wait for a check that is running in a spell space, although
      its pause is there for exactly that (2026-07-12). *From reading, not run.*

### `SpellSpaceThreadState` and `_SpellSpaceLocal`

- **What they do:** Remember, for each thread, which spell spaces of a conduit are open, in their order.
- **Why they're like that:** Two threads can work in the same conduit, each in its own request. With one list for
  each thread, no lock is needed. What was there before was a `ContextVar` for each conduit. Async will need
  something else, and gets it with a conduit of its own (D46).
- **Who relies on them:** `Conduit`, `SpellSpace`, and Spellbook at an upgrade.
- **What looks odd:**
  21. **Four of their methods are only called by tests:** `set`, `push`, `pop` and `clear_current_thread`. `Conduit`
      writes to the list directly, because that is faster.

### The states of a conduit

`ConduitState` is text since 2026-11-01, and was a number before. Old records with the numbers can still be read.

| State | What it means | What comes next |
| --- | --- | --- |
| `normal` | A root: it has a Spellbook, and can link | It ends for good |
| `lesser` | A child | It goes back to the pool, becomes a root, or ends for good |
| `pooled_lesser` | A child in the pool, without a parent | It's handed out again, or ends for good |
| `CLEANED` | It has ended for good | Nothing |

## Its checks

melder_design_eng ran every case on 2026-12-25 (#436). Each *today* holds, except the second half of 15.

For **"when a scope ends, its children end first, then its spell spaces, and then its own objects"** (*published*):

1. A root, a child, a grandchild, and a spell space in the child. Each has an object with `close`, and the one of
   the grandchild raises. End the root. The objects end in this order: grandchild, spell space, child, root. Each
   `close` has run once, and one error has the failure. As today.

For **"whoever gets a child next gets it empty"** (*proposed*) and **"after its end, a scope refuses every call"**:

2. End a child, and meld through the old reference. It's refused, and the error says that the scope has ended.
   *Today*, it works. *Open,* until the owner has answered.
3. End a child twice, and open two new ones. They are two different conduits, and neither has an object, a name or a
   hook of the first one. As today.
4. Open a child with a name. Others find it by that name, and a second one with the same name is refused. After its
   end, nobody finds it, and the name is free. As today.

For **"what was switched off for a world is off for every call"** (*published*):

5. A dynamic world refuses every change after conjure, and a second version was staged before. After conjure, a
   bind, a link, a transfer, a notch and both index moves are refused, and each error names the switch. *Today*, the
   notch and the two moves go through, and the errors of the others say that it's disabled for the posture of the
   world, without the name of the switch. Only `cleanup_spell` names it.

For **"a pause holds the whole lineage"** (*proposed*):

6. `disable_meld()` on a root, and then a meld on the root, on a child, and in a spell space, each on a thread of
   its own. All three wait, and all three go on after `enable_meld()`. *Today*, only the first one waits. In an
   automatic world, `disable_meld()` raises. *Today*, it does nothing (run on 2026-12-24).
7. A spell is being checked in a spell space, and another thread notches its index. The notch waits until the check
   is through, and the result stands with the version that was checked. *Today*, it doesn't wait.

For **"a change that was begun gets ended"** (*proposed*):

8. An interrupt comes out of `with conduit.transaction("link", ...)`. Another thread links the same two conduits
   right afterward, and it works at once. *Today*, it waits for 30 seconds, and is refused.

For **"opening a scope waits for no other work"** (*proposed*):

9. A scan binds a module, and a bind hook in it takes two seconds. Meanwhile, another thread opens children from the
   same conduit without waiting. *Today*, it waits until the scan is through.

For **"only a root changes the structure"** (*recovered*):

10. Bind, link, notch, move a version, and hand a spell over, each on a child. Each is refused, and the error says
    that it takes a root. *Today*, the notch and the moves say "identity must not be None".

For **"an upgrade makes a root of a child"** (*published*):

11. A child has melded a `unique_per_conduit`, and is upgraded. It's the same conduit with the same id, its object
    is still there, and nothing of the old root can be melded through it. When the upgrade fails, it's a child
    again, with everything that it had. As today.

For **"a spell space is a scope for one request"** (*published*):

12. One spell space inside another on one thread, and one more on another thread. Each has an object of its own, and
    each ends with its block, also when the block raises. Afterward, a meld through any of them is refused. As
    today.

For **ConduitCluster Auto-Sharing.** Three linked roots are in a cluster with a leader. One of them owns `Bus`, a
cluster spell that takes a `Config`:

13. All three meld the same `Bus`. With another leader, it's still the same one. Delete the cluster. Its `close` has
    run once, and neither `Bus` nor `Config` can be melded through what the cluster had lent. *Today*, `Config`
    still can.
14. A member leaves the cluster. It can't meld `Bus` any more, and what it had pulled by itself is still lent. As
    today.
15. The owner notches `Bus` to another version. The next meld of each member gives the new version. *Today*, it's
    refused. Then a member leaves, and the owner notches back. The one that has left can't meld `Bus`, as today, and
    nothing is lent to it any more. *Today*, it can still meld `Config`, which was lent along with `Bus`, and its
    contract for `Bus` comes back at the notch (run, #436).
16. A second cluster spell is bound when the cluster is already there. Every member can meld it. *Today*, only its
    owner can, until somebody refreshes the shares.
17. A fourth root joins, and is linked to one member only. The join raises at its end, and names the two that it
    can't share with. *Today*, it says nothing.

For **"everything releases its references"** (D64), *proposed*:

18. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
