<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# tests_components_design.md: the checks for each part

It only has the checks of what the owner has signed off, and what is built. The others stand in the design
patches in `system_docs/patches/active/`, under "Its checks".

## C3 Components Catalog

### Component: Binding Pipeline (Bind, Spell, SpellIndex)

**Signed off:** by the owner on 2026-12-28 (#441).

For **"the same data gives the same id, and different data gives a different one"** (D6):

1. Two objects of one class, each at the head of a chain of 1,000 objects, that differ only in the last one. They
   get two ids, and both can be bound.
2. The same object is asked for at the top of the program, and from 500 calls deep. The id is the same.
3. Two objects that know each other, `a` and `b`. The id of `a` is the same, however often it's asked for, and
   whether or not `b` was read before.

For **"each thing is read once"** (the owner, 2026-12-25):

4. The chain from #409, in which each node knows the next one twice, with 18 and with 36 nodes. The second takes
   about twice as long.
5. Nine, and then 18 objects that all know each other. The number of things that are read grows with the references,
   and not without a bound.

For **"the same object registers once"** (D6), *open* for an object whose data has changed (canvas 10):

6. Bind a pool, and change its data. `check_if_bound` says yes. `ensure_bound` gives its id, and binds nothing. A
   bind under another name, and one in another Book of the same world, is refused, and the error names the spell.
   *Today* the first says no, and the second raises. A bind under another name, also in another Book, makes a second
   spell. A bind in another Book under the same name is refused, because the world has that address already, and the
   error names the spell that holds it (run, #441).

What stands as *today* in 7 was run by melder_design_eng on 2026-12-25, and holds (#441).

For **"different data gives a different id"** (D6), and **"a package counts with its version"**:

7. Bind two different `queue.Queue` objects under two names. Both can be bound, and each name gives its own queue.
   The same queue under a second name is refused. *Today*, the second queue is refused, because the object is said
   to be registered already (#462).
8. A class comes from an installed package that shares the first part of its name with others. An upgrade of its
   own package changes the id, and an upgrade of one of the others doesn't. As today since 0.2.8363 (#463).
9. Bind a class in two processes, and compare the ids. They're the same. Change a comment, and they stay the same.
   Change a method, and the id is another one. As today.

For **"an argument that `bind` doesn't know becomes metadata"** (*published*):

10. `bind(spell=Pool, existence="unique", disposal_method_name=["close"])`. It's bound, `disposal_method_name` is
    metadata of the spell, and `close` never runs. As today, because `bind` can't tell a typing error from metadata.

For **"what is bound under a Protocol has all public members that it asks for"** (the owner, 2026-12-25):

11. `Store` is built on `Closable`, which declares `close`. A class without `close` is bound under `Store`. It's
    refused, and the error names `close`. As today since 0.2.8363 (#461). The same goes for an object of that
    class, and for a version that is staged. A class that has `close` can be bound, as today.

For **"what can't become a spell is refused, and nothing of it is left"** (*published*):

12. A module, a Protocol, a class as the spellframe, an object with `many`, a lambda without a name, and a class of
    Melder's own. Each is refused with an error of its own. After that, the same address and the same class can be
    bound the right way. As today.

For **the hooks** (*published*):

13. A hook before the bind raises, and then one that gets the new spell. Both times, nothing is bound, and the same
    bind works without the hook. A hook after the bind raises. The spell is bound. As today.

For **"a scan binds what a module itself has marked"** (*published*):

14. A module has a marked class under two names, an unmarked subclass of it, and an object of it. One spell is
    bound. Then it also has a marked class that is imported from elsewhere. The scan is refused, and names it. As
    today.

For **"every version of an index has the spellframe and the binding name of its first one"** (D10):

15. Stage a version with another binding name, then one with another spellframe, and then a renamed class. All three
    are refused, and nothing has changed. Stage an edited class with the binding of the first. It works, and a notch
    to it doesn't move the address. Stage another class under the same spellframe and binding name, with another
    lifetime, and notch to it. Everybody who depends on the spell gets the other class. Clean up one parked version,
    and the others are still there. End the root, and all of them are gone. As today.

For **"what is built on a class is checked again when the class is bound another way"** (*recovered*):

16. `Report` is `unique` and takes a `Session`, which is `unique`, too. Meld it, clean `Session` up, and bind it
    with `unique_per_spell_space`. The next meld of `Report` is refused, and the error names both and their
    lifetimes. Bind `Session` as `unique` again, and `Report` can be melded. As today since 0.2.8363 (#471).

For **"only Melder changes a SpellIndex"** (D55):

17. Take the index of a spell, and try to make another version active there, to add one, and to take one out. None
    of it is possible from outside. The index can still be read. *Today*, all three work, and the Spellbook then
    says something else than the index (#465).

For **"an index always has an active version"** (D56):

18. An index has one active and two parked versions. Clean up the active one. It's refused, and the error says to
    notch to another one first. Notch, and clean it up. It works, and the other two are still there. Clean up the
    parked one, and then the last one. The index is gone. As today. Move a parked version out with
    `remove_from_spell_index`. *Today*, it's in an index of its own, which names it as active, while the Book has no
    active spell for that index (run, #441). What has to come out is still open.

For **"when something goes wrong in the middle of a scan, it raises, and what was bound stays"** (D13):

19. A module has marked A, B and C, and B can't be bound. The scan raises, and names B. A is bound, and C isn't. As
    today when B is a name that the module imports. When B is a marked function that is bound as `many`, or a marked
    lambda, the error names nothing (run, #441).

For **"two threads that bind the same thing get one spell"** (the owner, 2026-12-28):

20. Eight threads bind eight different classes of one Book at the same moment, 100 times. All eight are bound each
    time. Not run.
21. Eight threads bind the same class at the same moment. One gets the spell, seven are refused, and the Book has
    one spell. Not run.

For **"everything releases its references"** (D64):

22. Bind an object, keep only a weak reference to it, and clean the spell up. The weak reference is dead: nothing in
    Melder holds the object any more. The same at the end of the Book, without the cleanup. Not run.
23. Bind a class that is refused, and keep only a weak reference to it. It's dead after the error. Not run.

### Component: Spellbook Core (Binding and Conjure)

**Signed off:** by the owner on 2026-12-28 (#440).

What stands as *today* in 5 and 12 is from reading the code (#440). Nobody has run it yet. The check of a plan
from an earlier run stands under SpellCompiler.

For **"the same object registers once"** (D6, D7), and **"an address has one active spell in its world"**:

1. Two Books bind the same class at the same moment, on two threads. One of them has it, and the other one is
   refused. The one that has it cleans it up, and then the other one can bind it. As today.
2. Two Books of one world bind two classes at one address. The second one is refused, and the error names who has
   the address. In two worlds, both can. As today.
3. 16 threads call `ensure_bound` with the same class. One hears that it has bound it, the others that it was there,
   and all of them get the same id. As today.

For **"when a spell is broken, it raises the report, and there is no conduit"** (D5):

4. In a world that is set to dynamic, conjure a Book in which one spell has two providers for one parameter. It
   raises, and names both. Clean one of them up, and conjure again. It works. As today.
5. Make Nexus raise when it hears of the new conduit. *Today*, the call raises, a second one says that the Book
   has conjured already, and `book.conduit` has the conduit. What has to come out: it raises, the conduit stays,
   and both Nexus and the DevOps part know it (the owner, 2026-12-28).

For **"the first conjure settles which kind of world it is"** (D3):

6. The first Book conjures dynamic, and the second one says nothing. Both are dynamic. In another world, the first
   one conjures automatic, and the second one asks for dynamic. Both are automatic, and nothing raises. As today.

For **a late bind** (D13), and **windows** (*recovered*):

7. Bind something late that has two providers for one parameter. The call raises, the spell stays, broken, and an
   incident is open. Take one provider away, and meld it. It works, and the incident is closed. *Today*, the meld
   still raises the old report, and the incident stays open until `validate_resolution()` has run (run, #440).
8. One window binds A, B and C, and B raises. A stays, and C was never there. A has had no check until somebody
   melds it, or runs `validate_resolution()`. As today.
9. Two threads bind late, each in a window of its own, one right after the other. Each call reports on its own
   spell, and afterward no spell is marked as being bound. As today.

For **"retires one version"** (D15):

10. Clean up the only version of an index, a parked one, and an active one that has others parked beside it. The
    first two are gone, and the third is refused, and the error says how to go on. In an automatic world, all three
    are refused. As today.

For **the settings**:

12. Two Books are made in a world that shares one configuration, and the second one has a hook of its own. Both
    conjure. The second one says that it has taken over the shared settings, and that its own don't count. Its own
    configuration can still be read. *Today*, it says nothing, and its own is emptied.
13. Conjure with the Crystallizer active, after a bind that came before the settings were final. It's refused, says
    why, and the world isn't settled yet. As today.

For **"a cache that can't be read or written stops nothing"** (the owner, 2026-10-24):

17. Make the folder of the cache read-only, conjure, and meld. Both work, and the log has one line about it. Put
    a broken file there, and conjure again. It works. As today for a file that is broken as a whole. A file that
    is whole outside, and broken inside the part of one spell, is treated the same way since 0.2.8363 (#484).

For **"everything releases its references"** (D64):

19. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.

### Component: SpellCompiler and Validation Pipeline

**Signed off:** by the owner on 2026-12-29 (#464).

1. `Report` asks for `Storage`, which is another name for `SqlStorage`. `FileStorage` is bound as well. Conjure, and
   end the program. Let `Storage` mean `FileStorage`, and conjure again. `Report` gets a `FileStorage`.
2. Meld a class that takes a `SpellContract` with no provider, and one built on it: both raise
   `UnresolvedInputError`, naming the class, the parameter and the contract. With the value in the `override`,
   both are built.

**Signed off:** by the owner on 2026-12-30 (#408). `Work.Pool` and `Garden.Pool` are two classes, and `Store` asks
for `pool: Work.Pool`.

3. Only `Garden.Pool` is bound. The meld of `Store` raises `UnresolvedInputError`.
4. `Garden.Pool` is bound plainly, and `Work.Pool` under a binding name. Conjure refuses `Store`, and names the
   place.
5. `Work.Pool` is bound. A new version of it from another module is staged and notched. `Store` gets the new one.
6. As in 5, and then the old version is cleaned up. `Store` still gets the new one.
7. `Store` asks for `list[Work.Pool]`. Neither a `Garden.Pool` nor a function called `Pool` is in the list.
8. Two Protocols of one name. A consumer of one doesn't get what is bound under the other.
9. `Work.Pool` is imported only for the type checker. The name decides.
10. A borrower has pulled the lender's `Garden.Pool`. Its `Store` doesn't get it.
11. Only `Garden.Pool` is bound. `meld(Work.Pool)` and `purge(Work.Pool)` find nothing.
12. A warm meld takes as long as in the version before.

**Signed off:** by the owner on 2026-12-31 (#529, #387).

13. `Both` takes `Wide`, which breaks a lifetime rule. Check the Book. `Wide` has the broken-spell incident, and
    `Both`'s incident points to it.
14. `Speaker` takes the only `Greeter`, and `Show` takes `Speaker`. Clean the `Greeter` up. `Speaker` has a
    `validation_required` incident that names it, and `Show` has none. A check of `Speaker` closes it. An automatic
    world opens none.
### Component: ConduitWard and Contracts

**Signed off:** by the owner on 2026-12-29 (#519), 2026-12-30 (#552, #558) and 2026-12-31 (#598, #602, #603).

1. Transfer a managed spell without its objects while one is out. It's refused, and nothing has changed.
2. Give the object back, and transfer again. It goes through.
3. Transfer with the objects while one is out, and give it back. It goes into the moved pool.

For wave 3 of #497, with D71 and D72:

4. A borrower has two lenders, and one class for each. Sever one link. The next meld of the other class gives the
   same object as before.
5. The borrower has a link to A and one to B, and nothing is lent over the one to A. A pull from B with its
   dependencies is refused. Both links are still there, and nothing new is lent.
6. End a frame in which one conduit has borrowed from another. Each borrowed consumer is closed while what it uses is
   still open.
7. Transfer a spell to a child conduit. It's refused, and nothing has changed.
8. Transfer a spell to a root that holds one of its objects already. It's refused, and nothing has changed.
9. Transfer a managed spell back to a root whose pool was left behind and can't be leased from. It works, the idle
   objects of that pool are closed, and the arriving pool is used.

For what borrowers get after a transfer, with D86. One has pulled the active version, one a parked version, and one
has linked the index:

10. Transfer with `force_unshare=False`. All three hold it from the new owner, with the same permission, and hear
    of its next notch. What they had built stays.
11. The same, when the new owner can't lend to one of them. It's refused, that one is named, and nothing has
    changed.
12. Transfer with the default. None of the three has the spell any more.

For lookups by id, with D88:

13. A borrower holds a parked version. The lookups by its id and the lists give it, and a meld of it is refused.
    Asked for a version that it doesn't hold, the lookups give nothing, not the one that it holds.

For who holds a link, what a borrower holds and what it keeps, with D97 to D99:

14. Link by hand, borrow one spell, give it back. The link stays; `sever_link()` severs it.
15. Follow an index while no version of it may be lent, and give another loan on that link back. The link stays, and
    the next lendable version arrives.
16. Borrow a class that takes a part. It melds. With the part blocked the borrow is refused; borrowed alone
    (`link_dependencies=False`) the meld is refused and names the part.
17. Build something from a loan, then end the loan. What was stored is handed out, also into something new. A meld of
    the lent spell raises. Passed as an `override`, the held object builds the new one. In a share-everything cluster
    and for a `SpellContract` parameter this differs today (#604).


### Component: Creations and SpellSpace

**Signed off:** by the owner on 2026-12-29 (#459).

1. `limited_quantity` with 1: lease, lease once more with an `override`, and give both back. After that, a second
   lease at the same time is refused. With a limit of 2, three can be out one time after the same steps, and two once
   those are back.

### Component: Crystallizer

**Signed off:** by the owner on 2026-12-31 (#616, #625, #539).

1. Check a saved record that names a file outside the source roots, one of them on a network share. Neither is
   opened, the report names both, and both count as not checked.
2. Restore and graft a record whose module lies on a share outside the roots. The share isn't contacted, the saved
   copy isn't run, and the report names the setting that allows it.
3. Load a save whose manifest names another series. It's refused, both versions are named, and nothing is built. One
   that names another release of the series loads, and so does one without a manifest, which the report says.
4. Change a kept source inside a record, and load it. That source isn't run, and the report says so.
5. Save with a Nexus token required and set. The record holds no token; after a load every call that needs it is
   refused until the token is supplied.
6. Load a world from kept source where one module imports another inside a function. The second runs when the
   function first runs.

### Component: MutationResearch

**Signed off:** by the owner on 2026-12-29 (#402).

1. Make research unable to record a bind, and bind. The spell is bound, and the call raises and says so. A later
   bind works.
2. Stage a parent that isn't declared, and join the lane "default". Each is refused, and nothing changes.

### Component: AR Runtime Surface (Nexus, Rift, RiftSpace)

**Signed off:** by the owner on 2026-12-29 (#495), 2026-12-30 (#428, the token plan) and 2026-12-31 (#615).

1. End a room with `rift.cleanup()`, and then with the last room of a world that Nexus made. The name is free,
   and the world ends.
2. End a room while a thread is inside. It waits, and raises when the thread stays.
3. In a room linked to one world, ask each research command for a spell bound in another. Each is refused, and no
   list gives out its id.
4. Require a room token and set none. Creating a room and getting one are refused, with and without a token passed.

### Component: Nexus Descriptor And ACL Managers

**Signed off:** by the owner on 2026-12-29 (#423) and 2026-12-30 (the plan of the import repair).

1. Open a room, and change the rules without naming a set. The open room and a new one follow it at once.
2. Register a set of rules under the name of the world. It's refused, and the error says to leave the name out.
3. Lay a precision layer over the safe profile: room code still imports nothing. Allow one root that a profile
   doesn't list: room code imports that one only, and a refused root stays refused.

### Component: ConduitCluster Auto-Sharing

**Signed off:** by the owner on 2026-12-29 (#494), 2026-12-30 (#527, #559, #549) and 2026-12-31 (#598, #599).

1. End a cluster with `cluster.cleanup()`. Its members meld, its name is free, and nothing is left listed.
2. Call `delete_cluster` from inside a meld. It's refused, and the cluster is as before.
3. Lend through a cluster, and have two members share one spell by hand. A member leaves, or the cluster is
   deleted. A meld of a shared spell, or of what it needs, raises `KeyError`. What was shared by hand still melds.
4. Link two members by hand, so that only the cluster's loan is on the link. A leave and a deletion leave the link.
5. A link that the cluster made itself is gone once nothing is on it, after either. With a loan by hand on it, it
   stays until that loan is given back.
6. Transfer a shared spell to another member, with and without `force_unshare`. The members meld it from the new
   owner, and the cluster lists that one as who shares it.
7. Transfer it to a conduit outside the cluster. The members no longer have it, the old owner is off the list, and
   the report names them.
8. A leave, join, election or unelection beside a deletion is refused with a clear error, and changes nothing. One
   that started first finishes, and the deletion after it.
9. Save and load a world. A cluster's loan and a dependency's loan are taken back as before the save.
10. Join a second cluster. It's accepted, and a second one with a leader is refused. Electing a leader while a member
    is in another cluster with a leader is refused.
11. Leave a cluster without a leader. The object of the cluster with the leader is the same one afterward.
12. In a default cluster, share a spell by hand, add a version and notch to it, and bind a cluster spell later. The
    members have the new version and the later spell, which the shared list shows at once, and so has one that joins
    afterwards.
13. The same with `share_by="spell_ids"`. The members keep the version shared and can't meld it, also the later
    joiner; what the cluster shares by itself still arrives.
14. Stop sharing the spell. No member has it any more.

### Component: Aether Singleton (Global Runtime)

**Signed off:** by the owner on 2026-12-29 (#492).

1. Bind a class under a spellframe, end the Aether, and drop the class. Nothing of Melder holds it, and the plan
   caches are empty.

