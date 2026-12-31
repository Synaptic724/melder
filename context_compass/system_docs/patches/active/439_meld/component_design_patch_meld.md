<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Meld

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/meld.md`, and the numbers below that begin with "canvas" are from there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Is the only way from a spell to a live object. It finds the spell that somebody asks for, decides whether
  it may run, runs a check that is owed, and builds the object or finds it. What a spell needs, and the code that
  builds it, come from SpellCompiler. Meld picks the store for the lifetime of a spell, and Creations keeps the
  objects in it.
- **Promises:**
  - Somebody asks by name, by class, by address, or by the id of an index, and gets the version that is active now.
    An id is exactly one version, and only the active one gets built (*published*). What isn't registered isn't
    found, and the meld raises (*recovered*). *Not kept today* when several threads meld by object at once: some
    fail with an internal error (#477).
  - A class gets that class, or another version of it (D53). *Not built yet* (canvas 2, #408).
  - The object has the lifetime of its spell: the same one again, or a new one (*published*). When several threads
    ask for the first time at the same moment, one of them builds it, and all of them get that one (*recovered*).
  - `override` gives the constructor other arguments, for this one object or for something inside it (*published*).
    They stay with what they built. When the object is there already, the meld is refused, because it can't be built
    again (*recovered*).
  - A check that is owed runs before anything is built (*published*). Its result doesn't depend on who melds first
    (*proposed*). Kept for a borrowed spell since 0.2.8390 (#580). From #602 a borrowed class is also judged by the
    parts that the borrower holds; its structure is still checked in the owner's Book. Refusing a missing part runs no
    pass, so it changes nothing that the owner or another borrower gets (melder_0 on #602).
  - What a constructor needs and nobody provides is said before anything is built (*published*).
  - Looking builds nothing: `has_live_creation` and `describe_live_creation_status` only say what is there
    (*published*). `meld_existing_spell` gives out what is there, or raises (the owner, 2026-04-12). *Not kept
    today* in a spell space, which has no door for these three, although its meld has them (run by melder_design_eng
    on 2026-12-25, #439).
  - `purge` ends what the caller's own scope may end, and nothing else. The binding stays, and the next meld builds
    again (*published*, the owner, 2026-09-20).
  - Hooks run around the meld that somebody asked for: some before, some after, and a spell's own hook for each new
    object. The conduit's hook for a new object can't be registered (canvas 12). When one of them fails, the meld
    fails (*recovered*).
- **What people see:**

| Case | What comes out |
| --- | --- |
| Nothing is registered under what was asked for | An error that names it. For a parked version, it also names its index and the way to go on |
| It's registered as a definition only | Refused. The value comes through `override` |
| Its check has failed | The report of the check. The first time, its first line names the incident (D25) |
| A parameter has no provider | Refused, and the error names the parameter, before anything is built |
| Another thread is binding it at this moment | Refused at once. Try again (D19) |
| It gets a new plan at this moment | The meld waits for that, and goes on |
| It's being handed over at this moment | Refused, and the error says so (*proposed*). *Today*, it looks like a broken spell (canvas 4) |
| It's made for a spell space, and is melded through a conduit | Refused, and the error says so. Built in every case since 0.2.8363 (#413) |
| A hook or a constructor fails | The meld raises, and names it. *Not kept today* for a constructor without parameters: its own error comes out, without the name of the spell (run, #439) |

- **Always holds:**
  - Nothing gets added between a meld and an object whose plan is ready (D18).
  - A meld waits for the spell that it needs, and for no change elsewhere (D17). *Not kept today:* one owed check
    slows down the whole Book (canvas 6, #342). While a notch holds its window open, melds of spells that it doesn't
    touch wait, too (run, #439). A notch that lands while a spell space runs its first check doesn't wait, and the
    meld in the space fails (#481).
  - As long as a meld uses a plan, nobody takes it away (the owner, 2026-09-26). *Not kept today* by a check of the
    whole Book, and by a transfer (canvas 16 and 18).
  - No meld waits without an end (D1: nothing is left stuck). *Not kept today* (canvas 16, #392).
  - What Melder finds out about a spell comes from the Book that owns it, and is the same for everybody who shares
    it (*proposed*). *Not kept today* (canvas 1).
- **Used by, and uses:** Used by Conduit, which has the public calls, and by Spellbook, Binding Pipeline,
  SpellCompiler and ConduitWard. Uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Creations
  and DevOps Control Plane. It writes marks on a spell ("Where the borders leak" in `hld.md`).
- **Threads** (D62, D63): any thread may meld through a conduit at the same time. A warm meld takes no lock. A spell
  that is built for the first time is prepared by one thread, and the others wait for it.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the spell calls it for its creation context when the spell is cleaned
  up, and the conduit for its caches when it ends. A second cleanup does nothing. It holds the creation context of
  each spell, and its lookup caches. They end with their spell or their conduit, and a cache holds no object after
  its scope has ended (*proposed*). *Not kept today:* the cleanup of a creation context swallows its errors (#439),
  and the lookup cache can grow past its limit (#477).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A conduit's door for melding | Its conduit | One for all. The warm path reads without a lock, and checks a counter first | With the conduit. It lets go of the Book's maps, its caches and its hooks, and ends no spell of the Book |
  | A spell space's door | The spell space | One thread | With the space |
  | A spell's creation context: how it's built, ready to run | The spell | One for all. Its first build is done by one thread | When the spell is cleaned up, or its plan is made anew |
  | What a door builds to check at a meld | The door | Shared by the door's melds | With the door |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #392, #408, #410. Without a ticket yet: canvas 1, 4, 5, 8 and 12, and
  what melder_design_eng found on 2026-12-25 (#439): a constructor that notches waits 30 seconds for itself
  (#473, near #295), a spell space without the three doors that look, and a transfer whose errors at both owners
  don't name it. The first of them matters most, because a borrower can break a spell of its lender without
  wanting to.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** `constructor_parameters.md` has what counts as "that class".
- **Why:** `decisions/INDEX.md`, D1, D17 to D19, D25, D33 to D35 and D53. The other decisions stand with their day
  under "How it works".
- **Still open:** 5 questions, at the end of `src_architecture_design.md`, under "Open questions: Meld".

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/meld.md` numbers them.

The *plan* of a spell is the code that Melder makes to build its object, and its *creation context* holds that code.
A meld is *warm* when the plan is ready. A spell is melded *itself* when somebody asks for it, and is *built for
another one* when a constructor needs it. A Book *owes a check* after a change, until the next meld or a call has
checked it.

### `Meld`

- **What it does:** Is what the two ways in have in common. It finds the spell that somebody asks for by name,
  class, address, id or index, and decides whether it may run. When a check is owed, it runs it, and then it hands
  over to the plan. It also says what is alive already, finds what a purge is about, and runs the hooks.
- **Why it's like that:**
  - *Nothing gets added to a warm meld* (D18). What has worked once is remembered, by id, by name or by class. It's
    used again for as long as one counter on the spell stands still. Reading the marks of the spell one by one made
    this step four times as slow with five threads.
  - *A check only runs when something has marked the spell.* A flag on the Book says that one is owed (D34), and the
    next meld runs it (D35). Since 2026-10-16, that goes for a `SpellContract`, too. Before, every meld looked at it
    again, for about 1.5 milliseconds (the owner).
  - *Before a plan is made, everything that it builds on gets its check first* (the owner, 2026-10-16). Before, a
    class two steps away from a notch was refused, or still got the old version.
  - *A class that was only built for another one gets its own check at its own first meld* (the owner, 2026-09-30).
    Before, that meld failed.
  - *A meld that meets a spell in the middle of another thread's bind is refused at once* (D19).
  - *Every check that fails has an incident, and the error names it* (D25).
  - *An id is one version, and only the active one gets built* (the owner, 2026-10-17). Whoever asks for a parked
    one hears which index it belongs to, and how to go on (#346).
  - *Asking only for an object that is there already is a call of its own,* `meld_existing_spell`, so that the fast
    way has no extra question (the owner, 2026-04-12). It refuses a `many`, because nobody could say which one is
    meant.
  - *A purge takes only what its own scope may end:* a lineage through its root, and a spell space only its own (the
    owner, 2026-09-20).
- **Who relies on it:** Everybody who melds, through a conduit or a spell space. Each of those has its own. A room
  uses it to run the checks that are owed.
- **What looks odd:**
  1. **A borrowed spell can lose what it builds on, for its owner, too.** After a change, the first meld looks up
     again what the constructor needs. It looks in the Book of the conduit that melds, and not in the one that owns
     the spell. A pull takes only the spell itself, unless somebody asks for more. So when the borrower is the
     first, what the constructor needs isn't in its Book, and its meld says that nothing provides it. Both share the
     result, so the owner's next meld then says the same, although everything is there. The later steps of the check
     use the owner's Book, and so does the check of whatever the spell builds on. A case: a lender notches something
     that a lent class needs, and then the borrower melds that class. *From reading, not run.* *Repaired in 0.2.8390
     (added 2026-12-30, #580).*
  2. **`meld(TheClass)` goes by the name of the class** (#408). Another class with that name is given out just the
     same. D53 has decided it, and it isn't built yet. *Run by melder_0 on 2026-12-24.*
  3. **One question never gets a yes.** Before it checks a spell, a meld asks change control whether the spell is
     marked as changed. Nothing in Melder sets that mark, only tests do. That was found on 2026-06-14, and again on
     2026-09-26. Whether to connect it or to take it out stands on #297.
  4. **While a spell is handed over, a meld of it is refused without the reason.** It looks like a broken spell. The
     code has a place for this case, and does there what it does for all the others. *From reading.*
  5. **A meld by name can fail while a link comes or goes.** For a spell that isn't in its own Book, a conduit goes
     through the list of its lenders, without a copy and without a lock. When another thread links or severs at that
     moment, the meld ends with an internal error. After the first time, the id is remembered, so it only concerns
     the first one, and one after a notch. In other places, the same was repaired on 2026-10-10 and 2026-10-11.
     *From reading, not run.*
  6. **One owed check slows down the melds of the whole Book** (#342). The flag belongs to the Book, and not to the
     spell. So a spell that stays broken keeps every other one off the fast way. The owner left it like that on
     2026-11-22, until there is a better sign.
  7. **In three calls, a text means something else.** In `meld` and `purge`, `spell="Report"` is a name, and an id
     has its own `spell_id`. In `has_live_creation`, `describe_live_creation_status` and `meld_existing_spell`, the
     same text is taken for an id, and isn't found. There, a name goes without the keyword. `meld` has been like
     that since 2026-08-30. No reason was found for the other three. *From reading.*
  8. **Arguments that are stored on a spell work only once.** `Spell.apply_mutation_override` sets arguments that
     every meld uses from then on. For a `unique`, the second meld is refused, because an object that is there can't
     be built with other arguments. It's the same with every lifetime that keeps its object. And when the spell is
     built for another one, nobody looks at them. No guide mentions the call. *From reading, not run.*
  9. **An object that somebody melds by stays in memory.** `meld(spell=report)` looks up the class of that object.
     The object itself goes into a list of up to 2,048 lookups, and stays there for as long as the conduit lives.
     The newer list, of 2026-09-27, was built so that this can't happen. *From reading.*
  10. **The hooks of a spell only run when it's melded itself.** When it's built for another one, none of them runs.
      A `unique` that was first built like that never gets its `activation` hook, because a later meld finds it
      there already. *Run on 2026-09-21* (epic `runtime_hook_lifecycle_and_adjustment`). Whether it's meant has been
      open since then, and the guide doesn't say it.
  11. **When an `activation` hook fails, the object stays.** The meld raises. The next one gives out the same
      object, and doesn't run the hook again. And a second thread can get the object while its hook is still
      running. *From reading, not run.*
  12. **One event can't be registered.** A meld tells the hooks of a conduit about three things. For the third, a
      new object, the registration refuses the name. *Run on 2026-09-21.*

### `ConduitMeld` and `SpellSpaceMeld`

- **What they do:** Each conduit has the first one, and each spell space the second. They differ in where an object
  is kept: in the store of the conduit, or in that of the spell space. Everything else comes from `Meld`.
- **Why they're like that:**
  - *A conduit refuses a spell that is made for a spell space.* It could build it, but then the object would live
    too long, and nobody would notice.
  - *In a dynamic world, a meld takes a ticket for the index before it looks at the plan,* and keeps it until the
    object is built. So nobody takes the plan away meanwhile (the owner, 2026-09-26). An automatic world needs none
    of that.
  - *Both write out the whole way instead of sharing it.* That is the price for a fast warm meld (D18).
- **Who relies on them:** `Conduit` and `SpellSpace`, and through them everybody.
- **What looks odd:**
  13. **A clear error only comes in some cases** (#413). When a spell for a spell space is melded through a
      conduit, the error says so only while nothing else is built on that spell. Otherwise it's an internal one.
      *Run by melder_0 on 2026-12-24.* *Repaired in 0.2.8363.*
  14. **The same steps stand in four places:** in both of these, in `Conduit.meld` and in `SpellSpace.meld`. Whoever
      changes one has to change all four, and the text of `Meld` says so. What speaks for leaving it: it's fast.
      Measuring other ways is #238, which is parked.

### `SpellMap` and `SpellContract`

- **What they do:** Somebody writes them as the default of a constructor's parameter, to say what has to come there.
  A `SpellMap` names a spell of its own world. A `SpellContract` says that the spell comes from another conduit,
  later. Both can bring arguments for whoever is built for them. They only say it, and do nothing themselves.
- **Why they're like that:**
  - *There are two of them, because they look in different places.* A `SpellMap` looks among what its world has. A
    `SpellContract` says that a link has to bring it. In an automatic world, that is an error, because no link can
    ever come. In a dynamic world, it waits.
  - *A `SpellMap` that finds nothing waits, too* (D9; the owner, 2026-11-16, #329). The order of the binds mustn't
    matter.
  - *With only a class, they reach a class that is bound without a spellframe and without a name,* as an annotation
    and `meld(TheClass)` do (the owner, 2026-11-07).
  - *The arguments are handed over as they are,* and never copied into a plan or a cache (2026-09-26).
- **Who relies on them:** People who write constructors. SpellCompiler reads them, and ConduitWard looks up which
  contracts a class has.
- **What looks odd:** Nothing.

### `CreationContext` and `CreationContextBuilder`

- **What they do:** The first one holds the functions that build one spell: with and without other arguments, and
  with and without word on whether the object is new. The second one puts it together. For a class, it takes what
  SpellCompiler has made. For an object that exists already, it writes three small functions that give out that
  object.
- **Why they're like that:**
  - *The first function is only a stand-in.* At its first call, it makes the real one and puts it in its own place.
    So nobody may keep the function, only the context.
  - *One function gives back nothing but the object.* Most melds have no hooks, and don't ask whether it's new.
  - *An object that exists already refuses other arguments.* It has been built.
- **Who relies on them:** `ConduitMeld` and `SpellSpaceMeld` call the functions. The cache of plans makes contexts,
  too.
- **What looks odd:**
  15. **Some of it only tests call:** `execute_no_hooks`, the part of `execute` for dynamic worlds, three of the
      factory's methods, a list in the factory that is filled and never read, and two properties of `SpellMap` and
      `SpellContract`. *From a search in the source.*

### `CreationContextFactory`

- **What it does:** Sees to it that a spell has one creation context. The first meld builds it, and the others wait
  for that. In a dynamic world, it also gets the gate of the spell's index.
- **Why it's like that:**
  - *One builds, and nobody else is held up.* The election is on the spell, so two different spells never wait for
    each other.
  - *When the building fails, the others are woken and hear why* (2026-09-26). Before, they would have waited for
    good.
- **Who relies on it:** The spell, which owns its context.
- **What looks odd:**
  16. **When the context is reset while somebody builds it, every later meld of that spell waits for good** (#392).
      It takes a check of the whole Book at that moment. *Run by melder_0 on 2026-12-22.* How a plan is replaced
      beside running melds is a talk that the owner takes up after the design docs.

### `CreationContextRebuild`

- **What it does:** Is the window in which one spell gets a new plan. It closes the gate of the spell's index, waits
  until the melds inside are through, lets the check do its work, puts the new context in place, and opens again.
  When the check fails, whoever waits hears why.
- **Why it's like that:**
  - *All conduits share the plan of a spell.* So a check for one of them could take it away from under another one.
    A test of that failed in 7 of 40 runs. The owner had turned this design down on 2026-09-05, and chose it on
    2026-09-26. The reason for turning it down isn't on record.
  - *Only this one spell is held up* (D17).
  - *First the window, and then the lock of the spell.* The other way around, the check would wait for a meld that
    waits for the check.
- **Who relies on it:** `Meld`, for every check that a meld runs in a dynamic world.
- **What looks odd:**
  17. **A class whose constructor melds the class itself can wait 30 seconds for itself** (#295). That takes a check
      that is owed at that moment. It was noted on 2026-09-26, and nobody has run it since.
  18. **Not every new plan comes through this window.** A transfer, the end of a root, and a check of the whole Book
      take the old one away without it. That is where #392 and #410 come from. A notch pauses every meld of its
      lineage instead, and so it holds up melds of spells that it doesn't touch (melder_design_eng, 2026-12-25,
      #439). Corrected on that day: a notch stood in the first list.

## Its checks

What stands as *today* in 1, 2, 5, 9, 10, 15 and 17 is from reading the code (#439). Nobody has run it yet. **Case 1
comes first,** because there a borrower breaks a spell of its lender.

For **"the result of a check doesn't depend on who melds first"** (*proposed*). A lender has `Report`, a `many` that
takes a `Store`, and a second version of `Store` is staged. A borrower has pulled `Report`, and nothing else:

1. Both meld `Report`. The lender notches `Store`. Then the borrower melds `Report`, and after it the lender. Both
   reports have the new store. *Today*, the borrower's meld says that nothing provides a `Store`, and then the
   lender's says so, too. When the lender melds first, both work.
2. `Report` takes a `list[Plugin]` instead. The borrower has a plugin of its own, and the lender binds one more. The
   borrower melds first. Both reports have exactly the plugins of the lender. *Today*, it's looked up at the
   borrower, and both melds raise that a dependency is missing. An incident opens, and the lender's `Report` stays
   broken until somebody repairs it (run, #439).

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

19. Meld it through a conduit, once while nothing is built on it, and once after something is. Both times, the
    error says that it takes a spell space. As today since 0.2.8363 (#413).

For **"everything releases its references"** (D64), *proposed*:

20. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
