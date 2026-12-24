<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# tests_components_design.md: the checks for each part

**Draft, 2026-12-24.** Each promise of a part, with the case that shows whether it's kept, and what has to come out.
The promises stand in `src_components_design.md`. Which test does it is the developer's choice.

## C3 Components Catalog

### Component: SpellCompiler

The seven cases for #390 stand in `constructor_parameters.md`, at the end.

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

### Component: Creations

For **"when a scope ends, every object in its stores gets its disposal methods"** (D11). The same world, and nobody
severs anything:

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

*Open,* until the owner has answered on #403:

9. The borrower has two lenders, and one class for each. The first lender ends, and then the borrower. *Proposed:*
   both objects are closed at the borrower's end, once each. The class that borrows from the second lender still
   gives the same object in between. *Today* neither is closed, and the second class gives a new object.

For **"disposal methods are only looked for on a class"** (*published*):

10. Bind an object that exists already, name `close` at its bind, and end the root. `close` hasn't run, because the
    program ends such an object itself. That stays so, unless #214 changes it.
