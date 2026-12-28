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
- **Why:** `decisions/INDEX.md`, D11, D16, D43, D48 and D54. The other decisions stand with their tickets in the
  canvas.
- **Still open:** 5 questions, at the end of `src_architecture_design.md`, under "Open questions: Creations".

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
