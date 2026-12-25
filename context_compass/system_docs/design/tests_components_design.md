<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# tests_components_design.md: the checks for each part

The checks of a part are signed off together with its entry in `src_components_design.md`. None is yet.

Each promise of a part, with the case that shows whether it's kept, and what has to come out. The promises stand in
`src_components_design.md`. Which test does it is the developer's choice.

## C3 Components Catalog

### Component: SpellCompiler

The seven cases for #390 and the ten for #408 (D53) stand in `constructor_parameters.md`.

### Component: Binding Pipeline

For **"the same data gives the same id, and different data gives a different one"** (D6):

1. Two objects of one class, each at the head of a chain of 1,000 objects, that differ only in the last one. They
   get two ids, and both can be bound. *Today* the second bind is refused, from about 250 on.
2. The same object is asked for at the top of the program, and from 500 calls deep. The id is the same. *Today* it
   isn't, from about 150 objects on.
3. Two objects that know each other, `a` and `b`. The id of `a` is the same, however often it's asked for, and
   whether or not `b` was read before.

For **"time by the number of things"** (*proposed*):

4. The chain from #409, in which each node knows the next one twice, with 18 and with 36 nodes. The second takes
   about twice as long. *Today* each further node doubles the time.
5. Nine, and then 18 objects that all know each other. The number of things that are read grows with the references,
   and not without a bound.

For **"the same object registers once"** (D6), *open* for an object whose data has changed (#409):

6. Bind a pool, and change its data. `check_if_bound` says yes. `ensure_bound` gives its id, and binds nothing. A
   bind under another name, and one in another Book of the same world, is refused, and the error names the spell.
   *Today* the first says no, the second raises, and the other two make a second spell.

### Component: ConduitWard

For **"a pull, a removal and a sever drop the objects that they concern, and don't dispose them"** (D48). A world
with a lender, a borrower, and a class of the borrower that takes something through a `SpellContract` and has
`close` as its disposal method:

1. Meld the class, then sever. `close` hasn't run, neither then nor after both conduits have ended. The next meld is
   refused.
2. Meld the class, then pull another version of what it takes. `close` hasn't run on the old object. The next meld
   gives a new one. When the borrower ends, `close` runs on the new one, once.

For **"they drop no other object"** (*proposed*, not kept today):

3. The borrower has two lenders, and one class for each. Sever one link. The next meld of the other class gives the
   same object as before.

For **"a transfer takes the stored objects along"** (D16):

4. Two roots, and a `unique` that is built already. Hand the spell back and forth, while several threads meld it at
   both roots. There is one object in the end, and it's closed once. No meld fails with an internal error, and a
   refused one says that the spell is being transferred. *Today* a second object can appear, and nobody closes it.
   Melds of the spell can also freeze for good.
5. As in 4, and the constructor of the `unique` creates a child conduit. Both the transfer and the meld come to an
   end. *Today* they can wait for each other forever.
6. A class at the new owner waits for the spell, and the spell arrives by a transfer. The next meld of the class
   works, as it does after a bind. *Today* it goes on raising `UnresolvedInputError`, until `validate_resolution()`
   has run.

For **"`block_all` takes part in no contract"** and **"`whitelist_all` lends every spell"** (*published*, not kept
today: #422). Two roots, A and B:

7. A has `block_all`. `A.link(B)` and `B.link(A)` are both refused, and each error names A and its policy. A can't
   join a cluster. With `default`, all three work. *Today*, only lending is refused.
8. A has `whitelist_all`, and `Vault` is bound there with `block`. B links, and pulls `Vault` with `create`. The
   meld at B gives A's `Vault`. With `default` at A, the pull is refused. *Today* it's refused both times.
9. B pulls a spell from A, and asks for `block`. It's refused, whatever policy A has. *Today*, B gets a blocked
   spell that way under `whitelist_all`, and can meld it.
10. A has `inbound_only`. `A.link(B)` is refused, and `B.link(A)` works. After that, both can borrow from each
    other. With `outbound_only`, it's the other way around. As today (#426).
11. A child conduit of the borrower has melded the class. Sever, link again, and pull again. The child conduit hands
    out the same object as before, and the borrower itself builds a new one. As today (D48).
12. The lender ends, and the borrower goes on. The borrower's object isn't closed, neither then nor at the
    borrower's end. As today (D48).

### Component: Creations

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

What stands as *today* in 14, 15 and 17 is from reading the code (#438). Nobody has run it yet.

For **"disposal methods are only looked for on a class"** (*published*):

10. Bind an object that exists already, name `close` at its bind, and end the root. `close` hasn't run, because the
    program ends such an object itself. That stays so, unless #214 changes it.

For **"the newest object ends first"** (*published*). `Report` is a `many` that is built on `Database`, a `unique`,
and both have `close`:

11. Meld `Report` twice, and end the scope. The second report is closed first, then the first one, and the database
    last. As today.
12. Meld `Report`, purge `Database`, meld `Report` again, and end the scope. The new report is closed before the new
    database. *Today*, it's the other way around. *Open,* until the owner has answered.
13. Meld `Report` with an `override` for its database, then without one, and end the scope. The second report is
    closed before the database that was built for it. *Today*, it's the other way around. *Open,* as 12.

For **"a transfer and a contract change treat every object alike"** (*proposed*):

14. A `unique` function returns a `dict`, and another one a list. Meld both, and hand both spells to another root.
    The new owner melds the same two objects. *Today*, it gets a second `dict`.
15. The function that returns a `dict` takes something through a `SpellContract`. Pull another version of that. The
    next meld calls the function again. *Today*, the old `dict` comes back.

For **"a `unique` has one object in its store at most"**:

16. Eight threads ask for the same `unique`, whose constructor takes a while. It ran once, and all eight have the
    same object. Meanwhile, a meld of another class in the same store goes through without waiting.
17. A `unique` function returns `None`. The first meld raises, and names the function. *Today*, the first one gives
    `None`, and the second one fails with an internal message, or calls the function again. *Open,* until the owner
    has answered.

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

### Component: Nexus

For **"a room learns what is withheld, and never what's inside"** (*published* for one world, *proposed* for every
call). `Store` and `Vault` stand in one file. The room may see `Store` with its class, and `Vault` is hidden:

1. Ask for what the room may see. `Store` is there, `Vault` isn't, and nothing says that something is missing.
2. Ask what is missing. `Vault` is named by its id, and nothing else about it comes out.
3. The same two calls over two worlds that have both. The answers are those for one world. *Today*, the permissions
   and the description of `Vault` come out.
4. Ask for the code of `Store`. It comes, also when its class is hidden, and nothing of `Vault` comes with it.
   *Today*, the whole file comes. In a room from which nothing is hidden, the whole file can be had, too.
5. Turn source code off for the room, and ask for the code of `Store`. The answer says that it's withheld. The same
   in all three kinds of room, and through every command that gives out code. *Today*, nothing can turn it off.

For **"a room reads one set of rules"** (D45) and **"a rule above closes everything below it"** (D50):

6. Open a room, and then hide `Store` without naming a set. It's gone from that room at once, and from the next one.
   *Today*, the change is accepted, and `Store` still shows (#423).
7. One world has two sets, and a Rift for each. Each room follows its own set. A Rift that names none follows
   "default". *Today*, no Rift can choose.
8. Hide the world. None of its conduits and spells shows, in any call. A rule that opens one of its spells is
   refused, and the error names both rules. *Today*, everything shows (#425).
9. Deny one method of `Store`. It stands in no list of members, neither for the class nor for its binding. The code
   of `Store` still comes, as long as nobody turns it off. *Today*, the method stands in all the lists (#425).

For **"what a rule hides from a room is out of reach for every call in that room"** (*proposed*), and **"a room
reaches only the worlds that it's linked to"** (*published*). The answers of *today* stand on #428:

10. `Vault` is hidden. Ask a command for its live object by its id. It's refused. *Today*, the room gets it.
11. Ask each research command for the code of `Vault`, and then for a spell in a world that the room isn't linked
    to. Both are refused, and no list gives out the id of the second one. *Today*, both come.
12. Take each ready-made profile, and close one spell for commands. It's accepted, and no command reaches that
    spell. *Today*, it's refused.
13. Turn source code off. The binding details of `Store` come without the first lines of the code, and without the
    path of its file. *Today*, both are always there.
14. Deny one attribute of `Store` for commands. No command reads or sets it, and the other attributes still work.
    *Today*, the rule does nothing.
15. Close live objects for a static room, with one policy. No call hands one out, neither by id nor by name, and
    there is nothing whose methods it could call. *Today*, no policy does that.
16. In a static room, call a method of an object that exists already. It works (D52). No command of that room
    creates an object or a link. As today.
