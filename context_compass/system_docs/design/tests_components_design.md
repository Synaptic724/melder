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

For **"each thing is read once"** (the owner, 2026-12-25):

4. The chain from #409, in which each node knows the next one twice, with 18 and with 36 nodes. The second takes
   about twice as long. *Today* each further node doubles the time.
5. Nine, and then 18 objects that all know each other. The number of things that are read grows with the references,
   and not without a bound.

For **"the same object registers once"** (D6), *open* for an object whose data has changed (#409):

6. Bind a pool, and change its data. `check_if_bound` says yes. `ensure_bound` gives its id, and binds nothing. A
   bind under another name, and one in another Book of the same world, is refused, and the error names the spell.
   *Today* the first says no, the second raises, and the other two make a second spell.

What stands as *today* in 7, 8, 10 and 11 is from reading the code (#441). Nobody has run it yet.

For **"different data gives a different id"** (D6), and **"a package counts with its version"**:

7. Bind two different `queue.Queue` objects under two names. Both can be bound, and each name gives its own queue.
   The same queue under a second name is refused. *Today*, the second queue is refused, because the object is said
   to be registered already (#462).
8. A class comes from an installed package that shares the first part of its name with others. An upgrade of its own
   package changes the id, and an upgrade of one of the others doesn't. *Today*, it can be the other way around
   (#463).
9. Bind a class in two processes, and compare the ids. They're the same. Change a comment, and they stay the same.
   Change a method, and the id is another one. As today.

For **"an argument that `bind` doesn't know becomes metadata"** (*published*):

10. `bind(spell=Pool, existence="unique", disposal_method_name=["close"])`. It's bound, `disposal_method_name` is
    metadata of the spell, and `close` never runs. As today, because `bind` can't tell a typing error from metadata.

For **"what is bound under a Protocol has all public members that it asks for"** (the owner, 2026-12-25):

11. `Store` is built on `Closable`, which declares `close`. A class without `close` is bound under `Store`. It's
    refused, and the error names `close`. *Today*, it's bound (#461). The same goes for an object of that class, and
    for a version that is staged. A class that has `close` can be bound, as today.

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
    lifetimes. Bind `Session` as `unique` again, and `Report` can be melded. As today, by reading.

For **"only Melder changes a SpellIndex"** (D55):

17. Take the index of a spell, and try to make another version active there, to add one, and to take one out. None
    of it is possible from outside. The index can still be read. *Today*, all three work, and the Spellbook then
    says something else than the index (#465).

For **"an index always has an active version"** (D56):

18. An index has one active and two parked versions. Clean up the active one. It's refused, and the error says to
    notch to another one first. Notch, and clean it up. It works, and the other two are still there. Clean up the
    parked one, and then the last one. The index is gone. As today. Move a parked version out with
    `remove_from_spell_index`. *Today*, it's in an index of its own, which has no active version. What has to come
    out is still open.

For **"when something goes wrong in the middle of a scan, it raises, and what was bound stays"** (D13):

19. A module has marked A, B and C, and B can't be bound. The scan raises, and names B. A is bound, and C isn't. As
    today, by reading.

### Component: Spellbook

What stands as *today* in 5, 11, 12 and 14 to 16 is from reading the code (#440). Nobody has run it yet.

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
5. Make Nexus raise when it hears of the new conduit. *Today*, the call raises, a second one says that the Book has
   conjured already, and `book.conduit` has the conduit. What has to come out: the conduit is given back, or nothing
   of it is left (*proposed*).

For **"the first conjure settles which kind of world it is"** (D3):

6. The first Book conjures dynamic, and the second one says nothing. Both are dynamic. In another world, the first
   one conjures automatic, and the second one asks for dynamic. Both are automatic, and nothing raises. As today.

For **a late bind** (D13), and **windows** (*recovered*):

7. Bind something late that has two providers for one parameter. The call raises, the spell stays, broken, and an
   incident is open. Take one provider away, and meld it. It works, and the incident is closed. As today.
8. One window binds A, B and C, and B raises. A stays, and C was never there. A has had no check until somebody
   melds it, or runs `validate_resolution()`. As today.
9. Two threads bind late, each in a window of its own, one right after the other. Each call reports on its own
   spell, and afterward no spell is marked as being bound. As today.

For **"retires one version"** (D15):

10. Clean up the only version of an index, a parked one, and an active one that has others parked beside it. The
    first two are gone, and the third is refused, and the error says how to go on. In an automatic world, all three
    are refused. As today.

For **"a Book ends with its root"** (*proposed*), *open*:

11. End a Book whose root still lives. It's refused, and the root goes on melding. *Today*, the Book ends, and the
    next meld of the root fails with an internal error (run on 2026-12-24, #398).

For **the settings**:

12. Two Books are made in a world that shares one configuration, and the second one has a hook of its own. Both
    conjure. The second one says that it has taken over the shared settings, and that its own don't count. Its own
    configuration can still be read. *Today*, it says nothing, and its own is emptied.
13. Conjure with the Crystallizer active, after a bind that came before the settings were final. It's refused, says
    why, and the world isn't settled yet. As today.
14. `configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=["close"])` on a Book that
    was made without a configuration. *Today*, it raises, and the world is dynamic already. *Open,* until the owner
    has answered.

For **"a lookup that finds nothing gives back nothing"** (*proposed*):

15. Ask for something that isn't there, with each of the seven lookups. All of them give back `None`. *Today*, three
    of them raise. And go through `book.spells` while another thread binds. The loop ends without an error, and has
    what was there at its beginning. *Today*, it can raise.

For **a permission that changes** (*open*):

16. Lend a spell, and set `spell.permissions` to `block`. *Today*, that works. The borrower keeps the spell, and the
    record says the old permission.

For **"a cache that can't be read or written stops nothing"** (the owner, 2026-10-24):

17. Make the folder of the cache read-only, conjure, and meld. Both work, and the log has one line about it. Put a
    broken file there, and conjure again. It works. As today.

For **"a plan from an earlier run is only used when everything that it was made from is still the same"**
(*proposed*):

18. `Report` asks for `Storage`, which is another name for `SqlStorage`. `FileStorage` is bound as well. Conjure,
    and end the program. Let `Storage` mean `FileStorage`, and conjure again. `Report` gets a `FileStorage`.
    *Today*, by reading, it gets a `SqlStorage` (#464).

### Component: Conduit

What stands as *today* in 2, 5 to 10, 13 and 15 to 17 is from reading the code (#436). Nobody has run it yet.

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
   notch and the two moves go through.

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
    refused. Then a member leaves, and the owner notches back. The one that has left can't meld `Bus`. *Today*, it
    can.
16. A second cluster spell is bound when the cluster is already there. Every member can meld it. *Today*, only its
    owner can, until somebody refreshes the shares.
17. A fourth root joins, and is linked to one member only. The join raises at its end, and names the two that it
    can't share with. *Today*, it says nothing.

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

What stands as *today* in 13 to 19, 22, 25 to 27 is from reading the code (#437). Nobody has run it yet.

For **"with `read`, a borrower can only use what is there"** (*published*, not kept today):

13. The borrower pulls a `unique` and a `many` with `read`. Until the lender has built the `unique`, its meld at the
    borrower is refused, and the error names the permission. Then the borrower gets the lender's object. The `many`
    is refused every time. With `create`, all of it works. *Today*, all of it works with `read`, too. *Open,* until
    the owner has answered.

For **"an index link lends no version whose own permission is too small"** (*proposed*):

14. An index has an active version that was bound with `create`, and a parked one with `block`. The borrower links
    the index with `create`, and the lender notches to the second one. The borrower's next meld is refused, and the
    error says why. The lender's own meld works. After a notch back, the borrower can meld again. *Today*, it gets
    the blocked version.

For **"every borrower hears of a change at its lender"** (*proposed*):

15. One lender, and four borrowers by index link. The lender notches back and forth, while borrowers end and new
    ones link. After each notch, every borrower that is still there has the new version, and no notch fails with an
    internal error. *Today*, a notch can stop in the middle when a borrower ends.

For **"after a failed pull, nothing has changed"** (*recovered*, not kept today):

16. The borrower has a link to A and one to B, and nothing is lent yet. It pulls a spell from B with its
    dependencies, and one of those is blocked. The call is refused. Both links are still there, nothing is lent, and
    there is no new link. *Today*, both links are gone.
17. One version of an index was pulled with `read`. The borrower links the whole index with `create`. The call is
    refused. The version that was pulled is still lent, and nothing else of the index is. *Today*, a part of the
    index stays lent.

For **"an index link does the same as a pull"** (*proposed*):

18. The borrower links the index of a first lender, and melds a `unique` that is built on it. It ends that index
    link, and links the index of a second lender. The next meld gives a new object, built on the second lender's.
    *Today*, it's the old one.
19. One version is pulled by itself. Then its index is linked, and the index link ends again. The version that was
    pulled is still lent. *Today*, it's gone.

For **"whoever asks about a version gets the answer for that version"** (*proposed*). The borrower has pulled a
version, and the lender has notched to another one:

20. The check of the contract says that it's valid. The list of all borrowed spells comes without an error. Asking
    for the pulled version gives that version. *Today*, the first says no, the second raises, and the third gives
    the active version or nothing (run on 2026-10-18).
21. The borrower takes the pulled version back. A class that borrows something else still gives the same object.
    *Today*, it's a new one (run on 2026-10-18).

For **"when a parent ends, all its children end, and all failures are raised together"** (*published*):

22. Two children, each with an object whose `close` raises. End only the children. Both have ended, and one error
    has both failures. *Today*, the call says nothing, and only the log has them. When the parent itself ends, both
    are raised, as today.

For **what the borrowers get after a transfer** (*open*, until the owner has answered). Three borrowers: one has
pulled the active version, one a parked version, and one has linked the index:

23. Hand the spell over. None of the three borrows it any more, the next meld of each is refused, and the call names
    all three. *Today*, the second and the third stay with the old owner.
24. The same with `force_unshare=False`. All three borrow from the new owner now, in the same way and with the same
    permission, and hear of its next notch. *Today*, all three stay with the old owner.
25. The spell is shared in a cluster that both owners are in. With `force_unshare=False`, the members have it from
    the new owner afterward. *Today*, they stay with the old owner. Without that option, they've lost it, and the
    cluster still lists it under the old owner.

For **"after a failed transfer, everything is as it was"** (D16) and **"the call says what it has done"**
(*proposed*):

26. A transfer fails after the borrowers have lost the spell. Each one has it back with the permission that it had,
    and the share of a cluster still counts as one. One incident is open. *Today*, the permission is the spell's
    own, the share counts as a pull, and a second incident says that the transfer was completed.
27. `include_dependencies=True`, and one of the dependencies can't be moved. The spell has moved, and the call names
    the dependency that stayed. *Today*, nothing says so.

For **"a transfer marks every spell that it affects"** (*proposed*):

28. The moved spell is built on another one. The new owner lends it to a borrower, and then the other one is
    notched. The next meld at the borrower checks again. *Today*, it doesn't, until the moved spell is notched or
    bound again (from the record of 2026-10-16).

For **"two root conduits of the same dynamic world can link"** (*published*):

29. Link two conduits, and link them again. The second call changes nothing. Then link one to itself, to a child
    conduit, and to a conduit of another world. All three are refused, and nothing has changed. As today.

### Component: Meld

What stands as *today* in 1, 2, 5, 9, 10, 15 and 17 is from reading the code (#439). Nobody has run it yet. **Case 1
comes first,** because there a borrower breaks a spell of its lender.

For **"the result of a check doesn't depend on who melds first"** (*proposed*). A lender has `Report`, a `many` that
takes a `Store`, and a second version of `Store` is staged. A borrower has pulled `Report`, and nothing else:

1. Both meld `Report`. The lender notches `Store`. Then the borrower melds `Report`, and after it the lender. Both
   reports have the new store. *Today*, the borrower's meld says that nothing provides a `Store`, and then the
   lender's says so, too. When the lender melds first, both work.
2. `Report` takes a `list[Plugin]` instead. The borrower has a plugin of its own, and the lender binds one more. The
   borrower melds first. Both reports have exactly the plugins of the lender. *Today*, it's looked up at the
   borrower.

For **"a name, a class, an address and an index give the active version, and an id gives one version"**
(*published*):

3. Notch an index, and meld by name, by class, by address and by the id of the index. All four give the new version.
   A meld by the old id is refused, and the error names the index. As today.
4. Bind `Garden.Pool` only, and call `meld(Work.Pool)`. It's refused, and the error says that another class of that
   name is bound. *Today*, a `Garden.Pool` comes out (run on 2026-12-24, #408).
5. Two threads: one links a third conduit and severs it, again and again, and the other melds borrowed spells by
   name for the first time. Every meld gives its object. *Today*, one can end with an internal error.

For **"one of them builds it, and all of them get that one"** (*recovered*):

6. 16 threads meld the same `unique` for the first time. The constructor has run once, and all of them have that
   object. The same with a spell that they build inside another one. As today.

For **"`override` gives the constructor other arguments"** (*published*):

7. Meld a `unique` with an `override`, and then without one. It's the same object, with the arguments of the first
   meld. With an `override` again, it's refused, and the object is unchanged. As today.
8. A parameter has no provider, and the constructor needs something else as well. The meld is refused, names the
   parameter, and has built nothing. With the value in `override`, it works. As today.
9. Store arguments on a `unique` with `apply_mutation_override`, and meld it twice. *Today*, the second meld is
   refused. *Open,* until the owner has answered.

For **"a meld waits for the spell that it needs, and for no change elsewhere"** (D17), and **"no meld waits without
an end"** (D1):

10. One spell gets a new plan, and that is held up. A meld of another spell in the same Book goes through at once. A
    meld of the first one waits, and goes on afterward. *Today*, when the new plan comes from a transfer, the meld
    is refused as if the spell were broken.
11. A thread is building the context of `Show`, and another one runs `validate_resolution()`. The meld gives a
    `Show` or raises, and every later meld of `Show` works. *Today*, each later one waits for good (run on
    2026-12-22, #392).
12. A thread is in the middle of a bind, and another one melds that spell. It's refused at once, and works after the
    bind. The thread that binds can meld it meanwhile. As today.
13. A class whose constructor melds the class itself, while a check of it is owed. It raises at once, and says what
    is wrong. *Today*, it waits for 30 seconds (noted on 2026-09-26, #295).

For **"nothing gets added between a meld and an object whose plan is ready"** (D18):

14. Time a warm meld by name, by class and by id, in both kinds of world and in a spell space, before and after a
    change near this path, in turns on the same computer. None is slower. A loss goes to the owner as a number.

For **the hooks** (*recovered*):

15. A `unique` has an `activation` hook that raises the first time. Meld it twice. The first meld raises. *Today*,
    the second one gives out the object, and the hook hasn't run again. *Open,* until the owner has answered.
16. A `unique` with an `activation` hook is first built for another spell, and then melded itself. *Today*, the hook
    has never run (run on 2026-09-21). *Open,* until the owner has answered.

For **"looking builds nothing"** (*published*):

17. `has_live_creation` says no before the first meld, and yes afterward, and no constructor has run for it.
    `meld_existing_spell` raises before, and gives the same object afterward. A `many` is refused there. As today.
    With `spell="Report"`, all three find the spell of that name. *Today*, they don't. *Open.*

For **"`purge` ends what the caller's own scope may end"** (*published*):

18. A child conduit purges a spell that belongs to the whole lineage. It's refused, and the error names who can. The
    root purges it. `close` has run once, and the next meld builds a new one. As today.

For **"a conduit refuses a spell that is made for a spell space"** (*published*):

19. Meld it through a conduit, once while nothing is built on it, and once after something is. Both times, the error
    says that it takes a spell space. *Today*, the second one is an internal error (run on 2026-12-24, #413).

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
