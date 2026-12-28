<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Creations

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/creations.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Keeps the live objects of a scope, and ends them with it. A scope is a conduit, a spell space or a
  cluster. The pools of the managed spells stand beside the objects of a root. The store doesn't decide whether an
  object gets built, or in which scope it belongs. The pool of a managed spell does decide whether a meld gets an
  object, a new one, a refusal, or a wait.
- **Promises:**
  - When a scope ends, every object in its store gets its disposal methods, each once and in their order
    (*published*, D11). What its class takes, and from whom, makes no difference. The idle objects of a pool count,
    too. *Not kept today:* #403, and #404 for the idle object of a managed class that takes something through a
    `SpellContract` (run by melder_design_eng on 2026-12-25, #438).
  - The newest object ends first, so nothing is closed before the objects that were built on it (*published*, the
    owner's decision of 2026-08-01). *Not kept today* in five cases (canvas 3, #470).
  - When a disposal method fails, the others still run, and all the failures are raised together once the scope has
    ended (*published*, the owner's decision of 2026-09-27). *Not kept today* for an interrupt, such as Ctrl+C
    (canvas 6).
  - Disposal methods that a bind names are called, whatever was bound (D54). *Not built yet* for what a function
    returns and for an object that exists already (#460): today, they're only looked for on a class (*published*).
    Without names in the bind, the program ends those two itself. The names in a Book's configuration only count for
    a class (*published*).
  - An object stays with the scope that built it. Cleaning up its spell, binding the class again, and a notch end no
    object. A `many` object that was made for another one ends with its own scope, and not with that other one
    (D11).
  - A class that is bound again another way gets new objects. The old ones end with the disposal methods that they
    were bound with (the owner's decision of 2026-10-25).
  - A purge ends the objects of one spell at once, and the spell stays bound (*published*). Only the scope that owns
    them may do it: a conduit or a spell space for its own objects, the owner of the spell for a `unique`, the root
    of a lineage for the lineage, and the leader for a cluster (the owner's decision of 2026-09-20). Meld keeps that
    rule, and the store takes a purge from any part of Melder (#438).
  - A scope that is used again starts empty (*proposed*). *Not kept today* when something is still being built in it
    at its end (canvas 4).
  - A pooled object is lent, and it's the holder who gives it back (D43). Its reset methods run at each return, and
    its disposal methods only when the pool lets go of it (*published*). `elastic` never refuses, `limited_quantity`
    does at its limit, and `queue` waits, but never longer than the time that was set (*published*). What a wrong
    return does isn't said yet. *Not kept today:* the same object given back twice is lent to two holders (#476).
- **What people see:** Nothing, when all goes well. Otherwise one ExceptionGroup with every failure, once the scope
  has ended. A purge says how many objects it has ended. When an object is finished after its store has ended for
  good, it's closed, and its meld raises. *Not kept today* for an object without disposal methods: the meld fails
  with an internal error (run, #438). A pool that has nothing to lend raises `ManagedSpellExhaustedError`, and says
  what to do. A spell of a cluster can't be melded while the cluster has no leader, and the error says so. A `many`
  object without disposal methods isn't kept anywhere, so neither a purge nor a look at what is alive finds it
  (*published*).
- **Always holds:**
  - A `unique` of any kind has one object in its store at most, however many threads ask at the same moment.
  - Four things take an object out of a store: the end of its scope, a purge, a transfer (D16), and a contract
    change while the conduit goes on (D48). Nothing else does.
  - When the scope itself ends, no object leaves the store before its disposal methods have run. *Not kept today:*
    #403.
  - A transfer and a contract change treat every object alike, whatever its type is (*proposed*). *Not kept today*
    for a `dict` (canvas 1, #468).
  - Building one object, or closing it, holds up no other one (*recovered*).
  - With `limited_quantity` and `queue`, no more objects are alive than the limit allows. An object that was built
    with an `override` doesn't count (the owner's decision of 2026-10-16), and when somebody lowers the limit, those
    that are alive stay. Once such an object has come back, the limit counts again (*proposed*). *Not kept today*
    (canvas 10).
- **Used by, and uses:** Meld asks the store for objects through its methods, and purges through it. What
  SpellCompiler generates puts new objects in and reads them directly, because that is the fastest way, and so does
  Conduit when it files one. Conduit has a store for itself and one for each of its spell spaces, AethericFrame has
  one for each cluster, and they end them. Aether makes and ends the one way back into the pools. ConduitWard takes
  objects out, as its entry says. Uses Binding Pipeline, for the lifetime of a spell, its disposal methods and the
  settings of a pool, and Conduit, to know the root that somebody means.
- **Threads** (D62, D63): any thread may meld from one store at the same time.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the scope that owns the store calls it when the scope ends (D11), and
  the newest object ends first. A second cleanup does nothing. Ending what it holds is its job ("Promises", above).
  A store and a pool end after their objects, and a store that has ended takes nothing new in.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A store: the objects of one scope | The conduit, spell space or cluster that it belongs to | One for all, with its own lock | When its scope ends: the pools first, then the objects, newest first |
  | The objects in it | The store (D11) | They're the user's own | Each gets its disposal methods once, and the store lets go of it |
  | A pool of managed objects | The store of its root | One for all. Taking one that's ready, and giving one back, need no lock | With the store: its objects end, and the pool lets go of its spell. *Not kept today* (by reading): its other references stay until the pool itself is dropped |
  | A lease on a managed object | Whoever took it | One thread | When it's given back, it lets go of the object and the pool |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #403, #404, #468 (canvas 1), #469 (canvas 2), #470 (canvas 3), #458 (canvas
  5) and #459 (canvas 10). Canvas 4 has no ticket yet. Not built yet: D54 (#460). By reading, a managed pool keeps
  references after its cleanup (the table under "Cleanup").
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** The settings of a pool stand in the guide "Managed spell pools: lease, release, reset", which is
  published.
- **Why:** `decisions/INDEX.md`, D11, D16, D43, D48 and D54. The other decisions stand with their tickets under "How
  it works".
- **Still open:** 5 questions, at the end of `src_architecture_design.md`, under "Open questions: Creations".

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/creations.md` numbers them.

### `Creations`

- **What it does:** Keeps the live objects of one scope: a conduit, a spell space or a cluster. When the scope ends,
  it calls their disposal methods. It doesn't decide whether an object gets built, or in which scope it belongs.
- **Why it's like that:**
  - *Two records, one for finding an object and one for ending it.* A meld never pays for disposal, and an object
    without disposal methods costs nothing at the end.
  - *A place of its own for each way in which a class was bound.* Before 2026-10-25, a class that was cleaned up and
    bound again another way met what the old one had left there: its object, its list or its disposal methods (story
    `creations_store_slots_by_binding`, the owner's word).
  - *A lock for each place while its object is built, and a short one for the records.* Before 2026-09-25, a build
    held the whole store, and two threads could wait for each other forever (task
    `implement_creation_slot_build_guards`, the owner's word).
  - *The newest object ends first.* Before 2026-08-01, an object was closed after the things that it was built on
    (task `creations_disposal_reverse_order`, the owner's decision).
  - *Every disposal method runs, and all failures are raised together.* The owner's decision of 2026-09-27. Before,
    the first failure of an object ended its disposal (task `aggregate_creations_disposal_method_failures`).
  - *Cleaning up a spell leaves its objects alone* (D11). A `many` object ends with the scope that built it, and not
    with the object that it was made for (D11, 2026-10-24).
  - *Only the scope that owns an object may purge it.* The owner's decision of 2026-09-20 (epic
    `scope_aware_creation_purge`). Purging a managed spell does nothing and returns 0 (the owner, 2026-10-15).
  - *A root ends its pools before its other objects.* A pool is made at conjure, so it's older than the `unique`
    objects that its own objects hold. In the usual order, those would be closed first (epic
    `managed_spell_quantity`).
- **Who relies on it:**
  - Meld, and the code that SpellCompiler generates. They look up its private records directly, because nothing is
    faster.
  - Spell. When it gets an owner, it remembers the owner's store, and has the pool of a managed spell made there.
  - Conduit, SpellSpace and ConduitCluster. Each owns one, and ends it. A child conduit and a spell space go back to
    a pool, and only empty theirs.
  - ConduitWard. It takes objects out when a contract changes (D48), and carries them to the new owner at a transfer
    (D16).
  - People who use Melder, through `purge`, `has_live_creation` and `describe_live_creation_status`, and through
    what the README promises in "Teardown Is Part of Registration".
- **What looks odd:**
  1. **An object that is a `dict` stays where it is.** That is what a function may return, or a class that is built
     on `dict`. A transfer moves all other objects of a spell (D16). This one stays with the old owner, and the new
     one builds a second. After a contract change, it isn't let go either, so the next meld hands it out again. The
     check behind it comes from the time when a spell space kept its objects in the store of its conduit, in a
     `dict`. That ended on 2026-05-30, and only the check stayed. *Run by melder_0 on 2026-12-25 (#457).* It reaches
     further than read: a bound class that is built on `dict` gets a second object at the new owner, too, and each
     of the two is closed at the end of its own owner. The ticket is #468.
  2. **A `unique` function that returns `None` is called again.** For the store, nothing is there. The next meld
     calls the function once more. When it takes nothing from Melder, that meld then fails with "Key ... already
     exists in creations". When it does take something, it's called at every meld, and nothing says so. No decision
     about it was found. *Run by melder_0 on 2026-12-25 (#457).* The ticket is #469.
  3. **The order goes by the place, and not by the object.** A place keeps its rank from its first object. So in
     five cases, an object ends after what it was built on, although the README says that a dependency outlives it.
     Somebody purges the dependency and melds its user once more. Or the first meld gives the dependency with an
     `override`, and the second one builds it. Both were run on 2026-10-25 (S10 and S11, task
     `rebind_while_old_objects_are_alive_tests`). The other two were found on 2026-12-25 (#457): the dependency is
     notched to another version between two melds, or a second plugin is bound between two melds of a class that
     takes a list of plugins. melder_design_eng found the fifth on the same day (#438): a transfer moves a
     dependency into a store that holds its dependent already. A repair was proposed on that day, and what it costs
     a warm meld still had to be measured. That was done on 2026-12-25 (#457), and the figures stand with the first
     question about Creations, at the end of `../design/src_architecture_design.md`. The ticket is #470.
  4. **An object that is finished late can land with somebody else.** A child conduit goes back to its pool while
     another thread still builds an object in it. The object then lies in the store of whoever gets that conduit
     next. The owner was told on 2026-09-25. What speaks for leaving it: otherwise, the end of a scope has to wait
     for every constructor that is running, and that is how the lock from before 2026-09-25 worked. The text of the
     class asks the caller to stop the melds first. The guides for users don't.
  5. **A transfer throws away what the new owner already has.** When its store holds an object of the same spell,
     the one that arrives takes its place, and the old one isn't closed. Decided on 2026-10-14 for a
     `unique_per_conduit` (D16). But the same happens to `many` objects that the new owner has built itself, while
     it still borrowed the spell. They leave its store, and nobody closes them, not even when it ends. A `many`
     needs no place of its own, so nothing would have to go. Nobody has decided that. *Run by melder_design_eng on
     2026-12-25 (#438).* It has a ticket now, #458.
  6. **Ctrl+C while a scope ends leaves the rest open.** An interrupt inside a disposal method goes straight
     through. The store counts as ended by then, so a second `cleanup()` does nothing, and the objects that were
     still to come are never closed. What speaks for leaving it: an interrupt has to stop the program. *Run by
     melder_design_eng on 2026-12-25 (#438).*
  7. **How to end an object is written twice,** here and in `ManagedSpellQuantity`: each method once, in its order,
     also after a failure. The reason is in the code: the two modules would otherwise need each other. Both say the
     same today.
- **Known faults that reach this object, and start in others:** #403, an object that takes something through a
  `SpellContract` is taken out before the scope ends, and isn't closed. #404, a managed spell of that kind loses its
  pool. In both, ConduitWard takes them out, and the store does as it's told.

### `ConduitCreations`

- **What it does:** It's a `Creations` whose scope is a conduit. It adds nothing of its own.
- **Why it's like that:** It was made on 2026-05-29, and held the objects of the spell spaces, which still lay in
  the store of their conduit. A day later, the spell spaces got stores of their own, and its other methods moved
  into `Creations`. It stayed as a place for rules that only conduits have. None has come so far.
- **Who relies on it:** Conduit makes one for itself. Its name stands in error messages.
- **What looks odd:**
  8. **Its text gives a reason that isn't true any more.** It says that the class exists for the upgrade of a child
     conduit. Today, an upgrade keeps the store as it is. What speaks for leaving the class: it costs nothing. Only
     the text is wrong.

### `ClusterCreations`

- **What it does:** Stands between a meld and the store of its cluster. It hands that store out while the cluster
  has a leader, and refuses otherwise.
- **Why it's like that:**
  - Each root conduit has one, and its child conduits share it. So a meld doesn't have to find out which cluster
    it's in (epic `unique_per_conduit_cluster_team_store`, 2026-06-16).
  - Without a leader, such a spell can't be melded. That was agreed with the owner on the same day.
  - The store belongs to the cluster, and not to its leader (0.2.8237, epic `slotted_lifetime_ownership_fixes`,
    2026-10-14). Before, a change of the leader left the object behind, and a second one was built.
  - It has no lock, because a leader is only taken away once the running melds are through.
- **Who relies on it:** Meld, for every `unique_per_conduit_cluster` spell. ConduitCluster switches it on and off. A
  purge asks it who the leader is.
- **What looks odd:**
  9. **Two of its methods are only called by tests:** `get_creation` and `add_creation`. A meld takes the store, and
     works with that. Nothing was found that speaks for keeping them, and nobody is harmed by them.

### `ManyDisposalBucket`

- **What it does:** One note for all `many` objects of one binding in a store: the list with the objects, and the
  disposal methods that count for all of them.
- **Why it's like that:** Before 2026-10-01, each object had a note of its own. Registering took 25 to 45 % of the
  time of such a meld, and that was the largest saving that had been measured (story `many_registration_trim`,
  chosen by the owner). The list is the store's own one and no copy, so the two can't contradict each other.
- **Who relies on it:** Only `Creations`.
- **What looks odd:** Nothing.

### `ManagedSpellQuantity`

- **What it does:** The pool of one managed spell. It keeps the idle objects, knows how many are alive, and decides
  what happens when none is free. By its mode, one gets built, the meld is refused, or it waits.
- **Why it's like that:** All of it is from the epic `managed_spell_quantity`, with the owner's decisions of
  October.
  - It's for objects that cost more to build than to lend. A logger took 74 to 82 microseconds to build, and about 9
    to lend again.
  - It lives in the store of the root, and ends with it (2026-10-14).
  - Nobody records who holds an object, and none comes back by itself (D43).
  - Its settings aren't part of the spell's id (2026-10-17). So binding the class again with other settings keeps
    the pool and all of its objects.
  - The `many` objects that were built for a pooled object end with it, and not with their scope (2026-10-14, and
    kept on 2026-10-24). Otherwise they'd be closed while the pooled object still works with them.
  - It never builds an object itself. The generated code does, once a place is reserved. So everything that belongs
    to a build stays in one place: what is built for the object, an `override`, and a failure.
- **Who relies on it:** The generated code takes an idle object without any lock. `Creations` makes the pool, ends
  it, and hands it on at a transfer. `ReleaseManagedSpell` puts objects back. People who use Melder read about it in
  `docs/intermediate/managed-spells.md`.
- **What looks odd:**
  10. **An object that was built with an `override` goes into the pool when it's given back.** So the next holder
      gets an object with somebody else's values. It isn't counted either, so a pool can hold more than its limit.
      Decided on 2026-10-16: whoever uses an `override` there does it on purpose. What isn't on record is that the
      limit stays wrong afterwards. When such an object comes back, the pool ends another one that was counted. From
      then on, two objects can be out at a limit of 1. *Run by melder_design_eng on 2026-12-25 (#438).* That has a
      ticket now, #459. The guide for users says neither.
  11. **`owner_conduit_id` names the root that made the pool.** After a transfer, that isn't the owner any more.
      `describe` shows it next to `holding_conduit_id`, which is right. What speaks for leaving it: its text says
      so.
  12. **When a root ends, it also closes what was built for a pooled object that is still out,** and the holder
      still has that object. The owner looked at it on 2026-10-19 and found it right: a root cleans up what it
      holds, and nothing else (task `correct_root_teardown_docs_wording`).

### `ReleaseManagedSpell`

- **What it does:** Gives an object back to the pool that it came from. It finds the pool by the class of the
  object.
- **Why it's like that:** Giving back needs no conduit, and doesn't go through Aether (the owner, 2026-10-13). There
  is one for the whole process, and Aether makes it and ends it (the owner, 2026-10-15). It doesn't check whether an
  object was lent, because Melder trusts whoever gives it back (D43).
- **Who relies on it:** Everybody who uses managed spells. `Creations` tells it which pools there are.
- **What looks odd:** Nothing. When a class has several pools, the one of the active version gets the object. When
  that doesn't settle it, the call raises, lists the pools, and says how to pick one.

### `ManagedSpellLease`

- **What it does:** Holds one lent object together with its way back. `with` gives it back when the block ends, also
  after an error, and never twice.
- **Why it's like that:** It's the shortest way to borrow and give back (the owner, 2026-10-14, looked at again and
  kept on 2026-10-16). It's a class and no generator, because a generator took about 600 nanoseconds more for each
  use (measured on 2026-10-14).
- **Who relies on it:** Everybody who calls `managed_spell_meld` or `ReleaseManagedSpell().managed(...)`.
- **What looks odd:**
  13. **Its text speaks of "S5",** a step of the plan from October. The call that it announces has been there since
      0.2.8245. Only the text is out of date.

## Its checks

For **"when a scope ends, every object in its stores gets its disposal methods"** (D11). A world with a lender, a
borrower, and a class of the borrower that takes something through a `SpellContract` and has `close` as its disposal
method. Nobody severs anything:

1. Meld the class, end the borrower, and then the lender. `close` has run once. The same for `unique`, `many` and
   `unique_per_conduit`. *Today* it never runs, and no error says so.
2. Two lenders, one class for each, and a third class that is built on the first one. End the borrower. All three
   are closed, once each, and the one that was built last comes first.
3. In case 1, `close` uses what the class has borrowed. It works, because the lender still lives.
4. In case 2, one `close` raises. The other two still run, and the failure is in the ExceptionGroup.
5. In case 1, purge the class before the end. `close` has run once, and not again at the end.
6. The class is bound as a managed spell, after the pull. Lease an object, give it back, and end the borrower.
   `close` has run once.
7. The object was made in a child conduit. As today: it's closed when the child ends.
8. The world has no links. Everything is as it is today.
9. The borrower has two lenders, and one class for each. The first lender ends, and then the borrower. The object
   that was built on the first lender isn't closed. That is meant (D48). The class that borrows from the second
   lender still gives the same object in between, and that one is closed at the borrower's end (*proposed*, #405).
   *Today*, that object is dropped, too.

What stands as *today* in 14, 15 and 17 was run by melder_0 and melder_design_eng on 2026-12-25 (#457, #438).

For **"disposal methods that a bind names are called, whatever was bound"** (D54):

10. Bind an object that exists already, name `close` at its bind, and end the root. `close` has run once, whether
    somebody has melded the object or not. The same goes for one that was staged as another version, and for what a
    function has returned to a meld. *Today*, it never runs (#460). Then bind them without a name. `close` hasn't
    run, because the program ends such an object itself. As today.

For **"the newest object ends first"** (*published*). `Report` is a `many` that is built on `Database`, a `unique`,
and both have `close`:

11. Meld `Report` twice, and end the scope. The second report is closed first, then the first one, and the database
    last. As today.
12. Meld `Report`, purge `Database`, meld `Report` again, and end the scope. The new report is closed before the new
    database. *Today*, it's the other way around. *Open,* until the owner has answered.
13. Meld `Report` with an `override` for its database, then without one, and end the scope. The second report is
    closed before the database that was built for it. *Today*, it's the other way around. *Open,* as 12. The same
    goes for three more cases, run on 2026-12-25 (#457, #438): `Database` is notched to another version between the
    two melds of `Report`, a `Desk` that takes `list[IPlugin]` is melded once more after a second plugin was bound,
    or a transfer moves `Database` into a store that holds a `Report` built on it already. *Today*, the database of
    the new version, the second plugin, or the moved database is closed first.

For **"a transfer and a contract change treat every object alike"** (*proposed*):

14. A `unique` function returns a `dict`, and another one a list. Meld both, and hand both spells to another root.
    The new owner melds the same two objects. *Today*, it gets a second `dict`, and so it does for a class that is
    built on `dict`. One of them is closed at the old owner's end, and the other at the new owner's (run on
    2026-12-25, #457).
15. The function that returns a `dict` takes something through a `SpellContract`. Pull another version of that. The
    next meld calls the function again. *Today*, the old `dict` comes back (run on 2026-12-25, #457).

For **"a `unique` has one object in its store at most"**:

16. Eight threads ask for the same `unique`, whose constructor takes a while. It ran once, and all eight have the
    same object. Meanwhile, a meld of another class in the same store goes through without waiting.
17. A `unique` function returns `None`. The first meld raises, and names the function. *Today*, the first one gives
    `None`, and the second one fails with an internal message, or calls the function again (run on 2026-12-25,
    #457). *Open,* until the owner has answered.

For **"only the scope that owns the objects may purge them"** (the owner, 2026-09-20):

18. A child conduit purges a `unique`, a lineage object, and the object of a cluster. Each is refused, and the error
    names who may do it. The objects are still there, and open.

For **"a class that is bound again another way gets new objects"** (the owner, 2026-10-25):

19. A `many` is bound with `close`, melded, cleaned up, bound again with `shutdown`, and melded. At the end, the
    first object has seen `close` only, and the second one `shutdown` only. As today.

For **the pools** (*published*):

20. `limited_quantity` with 2: eight threads lease and give back for a while. Never more than two are alive, and a
    refused one hears it before anything was built.
21. `queue` with 1: one holder never gives back. The other one waits for the time that was set, and not longer, and
    then it's refused.
22. End the root while one object is lent. The idle ones are closed. The lent one isn't, and giving it back raises.
23. `limited_quantity` with 1: lease, lease once more with an `override`, and give both back. After that, a second
    lease at the same time is refused. *Today*, two are out.

For **"an object ends with the scope that built it"** at a transfer (D11):

24. A conduit borrows a `many` with `close`, and builds two objects. Then the spell is handed to it, together with
    an object of the old owner. End the new owner. All three are closed. *Today*, only the one that arrived is.
    *Open,* until the owner has answered.

For **"everything releases its references"** (D64), *proposed*:

25. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
