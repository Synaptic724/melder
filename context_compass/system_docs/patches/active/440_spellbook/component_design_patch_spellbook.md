<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Spellbook

- **Signed off:** By the owner on 2026-12-28, as at commit b2b26cfc0 (#440): binding, conjure and late binds,
  cleanup, and lookups and settings, with what isn't kept today. Not part of it: what is kept for later, what looks
  odd, and the open questions.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/spellbook.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Holds the spells of one part of a program: the active ones, the parked ones, and those that it borrows.
  It opens and closes the windows in which something is bound, and conjures its one root conduit. When a conduit
  asks for it, it carries out a notch, a move between indexes and a cleanup. What a spell is, the Binding Pipeline
  decides, and whether it's right, SpellCompiler finds out.
- **Promises:**
  - `bind` registers one thing at one address with one lifetime, and gives back its id (*published*). The same
    object registers once (D6): once in the process by default, or once in each world when the Aether's
    configuration turns that off (`with_process_wide_unique_spell_ids(False)`), before the first world.
  - An address has one active spell in its world, and a second bind there is refused, and names it (the owner,
    2026-06-20).
  - `ensure_bound` binds what isn't registered yet, in one step, and says which of the two it was (*published*).
    *Not kept today* when two objects get the same id (#411, #462). Telling look-alikes apart is meant to be
    built at some point, through #462, and isn't worked out yet (the owner, 2026-12-28). What is registered can
    also stand in another Book, or in another world, as long as ids count for the whole process, as they do by
    default. When each world has ids of its own, `ensure_bound` binds it there again (run by melder_design_eng
    on 2026-12-25, #440).
  - `conjure` checks every spell once, and gives back the root (*published*). When a spell is broken, it raises
    the report, and there is no conduit (D5). The Book can conjure again once the cause is gone (*recovered*). A
    conjure that fails anywhere, also at its very end, raises (the owner, 2026-12-28). When only the very end
    fails, it raises and the conduit stays, and Nexus and the DevOps part are both told of it (the owner,
    2026-12-28). *Not kept today* when telling Nexus raises: the DevOps part isn't told then (read, not run).
  - The first conjure settles which kind of world it is, and every later one inherits that (D3).
  - In an automatic world, nothing can be bound after the conjure (D4). In a dynamic one, a late bind is registered
    first, and checked in the same call. When it fails, it stays, broken, and the call raises (D13).
  - Several binds can go into one window, and get their check at its end. When something raises in the middle, what
    was bound stays, and gets no check (the owner, 2026-12-20).
  - `cleanup_spell` retires one version, and leaves the others (the owner, 2026-12-25). It does that only in a
    dynamic world, and only where something can be bound (D15). The active version of several is refused, because an
    index always has one (D56). The error says to notch to another one first (*published*). A version that is alone
    goes together with its index, and a parked one can always go. It waits for a check that still holds the spell,
    for up to 10 seconds, and then goes ahead and logs it (*recovered*, #391).
  - A Book ends with its root, and all its spells end with it: the active ones, and every parked version (the
    owner, 2026-12-25). Whether it can end before it is kept for later, below (canvas 1).
- **What people see:** A call that isn't allowed here is refused with its reason, before anything has changed
  (*recovered*). *Not kept today* by `configure_aether_frame` (canvas 3), and by `bind_inactive` on the Book in
  an automatic world. It runs the caller's hooks and claims an id before it refuses, and then gives the id back
  (run, #440). How a lookup that finds nothing answers is kept for later, below: today four of the seven give
  back nothing. Three raise (canvas 6). When a Book takes over the settings that its world shares, it says so,
  and leaves alone what somebody else holds (*proposed*). *Not kept today* (canvas 2).
- **Always holds:**
  - The id, the address, the index and the mark for "active" never say different things about a spell (D1). *Not
    kept today* when somebody calls an index directly (canvas of the Binding Pipeline, 12).
  - No meld builds or hands out a parked version (the owner, 2026-06-20). A purge, and the calls that look for live
    objects by id, reach it on purpose.
  - An id belongs to one Book, from its bind until that Book gives it up (D7).
  - The settings of a Book are final from its conjure on (*published*). *Not kept today* for the Book's own bind
    hooks, which can still be added then (run, #440).
    - Each window checks exactly what it has bound itself (*recovered*). *Not kept today* after an interrupt inside
      a window: it stays open, and the next bind on that thread joins it without a check (#483).
  - A cache that can't be read or written stops nothing (the owner, 2026-10-24). *Not kept today* for a cache that
    is whole outside and broken inside the part of one spell: conjure raises, after the Book counts as conjured
    already (run, #440, #484).
- **Used by, and uses:** Used by AethericFrame, Conduit, ConduitWard, Meld, Binding Pipeline, SpellCompiler, DevOps
  Control Plane, Crystallizer and Nexus. Uses Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit,
  ConduitWard, Meld, DevOps Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and
  MutationResearch. It writes into Meld, Conduit, ConduitWard and its spells ("Where the borders leak" in `hld.md`).
  Aether only keeps the settings that a world shares, and calls nothing on a Book.
- **Threads** (D62, D63): any thread may use a Book, and it changes its own lists under its lock. A bind window
  belongs to the thread that opened it.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the end of its root ends the Book, and not before (*proposed*). A second
  cleanup does nothing. It holds its spells and their indexes, its windows, its plans, and its one root conduit.
  When the Book ends, its root ends first, then its spells and their indexes, and its own fields last (*proposed*).
  The settings that its world shares, it only lets go of. *Not kept today:* `cleanup()` takes the spells from under
  a root that goes on (canvas 1).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The Book | Its root conduit, which ends it when the root ends | One for all, with its own lock | When its root ends: everything below, and its logger last |
  | Its spells and their indexes, the parked versions too | The Book | See Binding Pipeline | Each spell, then its index, after the binder and the workers have ended |
  | What it has borrowed from other Books | The lender | One for all, under the Book's lock | The Book only clears its record |
  | Its open bind windows | The Book | One thread each: the one that opened it | When the window's session ends, or with the Book |
  | The worker threads that check and build | The Book | One pool for the Book | Before the spells. Each worker is told to stop, and waited for, up to 5 seconds. By reading, one that is still busy then goes on |
  | Its settings | The Book, unless its world shares one set | One for all | Ended with the Book. Shared ones are only let go of |
  | Its cache of plans | The Book | One for all | Ended with the Book |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #294 and #402. Without a ticket
  yet: canvas 1 to 4, 6, 7, 9 and 11. #388 may be the one for canvas 1. melder_design_eng found four more on
  2026-12-25 (#440): the broken part of a cache (#484), `bind_inactive` on the Book, the Book's own bind hooks after
  conjure, and conjure hooks that run while the Book is locked. Three tests pin the lookups that raise today (canvas
  6), and change with them. What a bind tells the others, and what happens when one of them fails, is question 1 on
  #398.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with their
  day under "How it works".
- **Still open:** 4 questions, at the end of `src_architecture_design.md`, under "Open questions: Spellbook".

## Kept for later

Good questions that aren't urgent. Each is to be thought through, and gets a ticket then (the owner, 2026-12-28).

1. **Ending a Book while its root lives.** Today `book.cleanup()` takes the spells from under the conduit, and
   its next meld fails with an internal error (canvas 1). Should the Book refuse, so that only the end of the
   root ends it?
2. **What a lookup that finds nothing does.** Of the Book's seven, four give back `None`, and three raise:
   `find_spell_index`, `find_spell_key` and `get_spell_permissions` (canvas 6). The library should answer this
   one way everywhere.

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/spellbook.md` numbers them.

A *Book* is a Spellbook. To *conjure* is to check all of its spells and make its root conduit. A bind after that is
a *late bind*. A *window* is what stands between the begin and the end of a change, and a Book can bind several
spells in one.

### `Spellbook`

- **What it does:** Keeps what was bound: the active spells, the parked ones, and those that are borrowed. It finds
  a spell by its id, its address or its index. It opens and closes the windows in which something is bound. It
  carries out a notch, a move between indexes and a cleanup, when a conduit asks for them. And it conjures once.
- **Why it's like that:**
  - *One Book has one root, and conjures once* (*published*). No decision with a day was found. Another root takes
    another Book.
  - *Conjure refuses a broken graph,* and there is no conduit then (D5). The first conjure settles which kind of
    world it is (D3).
  - *An address has one active spell in its whole world,* and the world keeps that list (the owner, 2026-06-20). So
    a name never means two things.
  - *Parked versions stand in a map of their own,* so that no meld ever meets one (the owner, 2026-06-20).
  - *An id is claimed at the bind,* in one step, so that of two Books that bind the same thing, one is refused (D7).
    `ensure_bound` binds something only when it isn't registered yet (2026-12-06, #358).
  - *A late bind is registered first, and checked in the same call.* When it fails, it stays, broken (D13). When
    something raises in the middle of a window, its spells stay, too, but nobody checks them, and nobody who waits
    for them is told. Whoever goes on runs `validate_resolution()` (the owner, 2026-12-20).
  - *A notch that fails its check stands* (D14), and the borrowers come along in the same step (D33).
  - *A spell is retired by one route* (D15).
  - *When the Crystallizer records, the settings have to be final before the first bind* (2026-07-05, epic
    `agent_object_persistence_loop`). Otherwise, the record would have spells that were bound under other settings.
- **Who relies on it:** Everybody who binds. Conduit, Meld, ConduitWard and a transfer work on its maps, and
  SpellCompiler reads them. Crystallizer, MutationResearch and Nexus hear from it what has changed.
- **What looks odd:**
  1. **`cleanup()` takes the spells away from under a root that goes on.** The next meld then fails with an internal
     error. *Run by melder_0 on 2026-12-24 (#398).* It's point 7 of "What doesn't match yet" in `hld.md`.
  2. **A Book can lose its settings without a word.** Several Books of a world can share one configuration, and the
     first one counts. A Book that was made before that takes the shared one over at its conjure. Its own is
     dropped, with its hooks, and is emptied, also for somebody else who still holds it. A Book that is made
     afterward with settings of its own is refused, and hears why. What speaks for leaving it: the example for this
     shows both, and says that the first one wins. *From reading.*
  3. **Two settings of `configure_aether_frame` can't be used.** It asks for `disposal` and `disposal_method_names`
     in every call. A Book that was made without a configuration has a value for both already, and they can only be
     set once. So whatever somebody passes raises, except `None`. And the settings of the world that stand before
     them in the same call have been changed by then. Found on 2026-08-01 (task
     `disposal_idempotency_default_seed`). It was closed on 2026-09-27, with the question to the owner still open.
  4. **A conjure that fails at its very end leaves a conduit behind.** The Book counts as conjured before Nexus and
     the DevOps part are told. When one of them raises, the caller gets the error and no conduit. A second
     `conjure()` says that it has been done already, and `book.conduit` has the conduit. *From reading, not run.*
     *Decided 2026-12-28:* it raises, and the conduit stays.
  5. **`inspect_spell` looks in the wrong world,** when the Book isn't in the one called "default" and the caller
     doesn't name it. Then it says that its own spell isn't bound. That happens only when each world has ids of its
     own. With the default, one registry for the whole process, it finds the id (run by melder_design_eng on
     2026-12-25, #440). The same default stands in a few calls of Conduit (#294). It never raises, so `None` can
     also mean that it didn't work. Its text says so.
  6. **When nothing is found, some calls raise, and others give back `None`.** `find_spell_index`, `find_spell_key`
     and `get_spell_permissions` raise. `find_spell_by_spell_id`, `get_spell_by_index_id`, `registered_spell_id` and
     `inspect_spell` don't. And some of them also look among what is borrowed. *From reading.*
     *Kept for later, 2026-12-28.*
  7. **`book.spells` is the live map.** Its text calls it immutable. Nobody can change it through that, but it
     changes by itself. So a loop over it ends with an error when somebody binds or cleans up meanwhile. *From
     reading.*
  8. **`with book:` only holds the lock of the Book.** It ends nothing. The owner said on 2026-07-20 that it's of no
     use to anybody, and the lesson about it was taken out. The call is still there, and the same goes for `with
     spell:`.
  9. **Three texts say something else than the code does.** `conjure` says that a bind after it needs a window that
     somebody opens first. `bind` opens its own. `SystemState` says that it's set on SpellbookConfiguration, and
     there it can't be. And `with_defaults` says that it can be called first and overridden later, which raises for
     the two settings of point 3. *From reading.*
  10. **Some of it only tests call:** six methods, and two marks for a link policy that nobody reads. *From a search
      in the source.*

### `BindWindow`

- **What it does:** Remembers for one window which spells it has bound, and which of them came after the conjure. At
  its end, exactly those get their check.
- **Why it's like that:** Each window has one of its own since 2026-12-15 (0.2.8335, #372). Before, the Book had one
  list for all of them. When a second window began while the first one was ending, it emptied that list. Then the
  first one's spells were never checked, and stayed marked for good.
- **Who relies on it:** `Spellbook`.
- **What looks odd:** Nothing.

### `Spell`

- **What it does:** Is one version of what was bound. It has the class, function or object itself, its address,
  lifetime, permission and hooks, whose it is, what it needs, and its creation context. It also has a mark for a
  check that is owed, and a counter that a warm meld looks at.
- **Why it's like that:**
  - *Everything that a meld needs stands in one place,* so that a warm one has little to look up (D18).
  - *Its own lock is the one under which a `unique` is built.* So two different spells never wait for each other.
  - *A direct `cleanup()` goes the same way as any other* (D15). Before 2026-11-30, it took the spell away without
    telling those who had borrowed it.
  - *A bind hook may still change the new spell,* before others can see it (2026-09-22). That is what the hook is
    for.
- **Who relies on it:** All parts. People get one from `find_spell_by_spell_id`, and in their hooks.
- **What looks odd:**
  11. **Its fields can be written at any time.** `spell.permissions = ...` on a spell that is in use works, and
      counts from then on. No check runs, no borrower is told, and the record keeps the old value. There is no call
      for that change. The text of `Spell` only says about the disposal methods that nobody may change them later.
      What speaks for leaving it: Python code is usually like that, and hooks need it at the beginning. *From
      reading.*
  12. **`timeout` and `retries` do nothing.** Every spell has them. The comments say that they limit how long a
      spell runs, and how often it's tried. Nobody reads them. *From a search in the source.*

### `SpellbookCreationSystem`

- **What it does:** Carries out a conjure from start to end: the settings become final, all spells are checked, the
  plans are made or loaded, the conduit is built, and the hooks run. It also has the runs that check one spell, one
  conduit or the whole Book later.
- **Why it's like that:**
  - *It took over what stood in `Spellbook.conjure` before.* A day or a reason beyond that wasn't found.
  - *Several threads share the work,* each with a handful of spells at once. One task for each spell took longer.
  - *Plans from an earlier run are only used when all of them still fit together.* Otherwise, all are made anew.
    Before 2026-09-26, a plan could name a spell that wasn't there any more.
  - *A file that can't be written stops nothing.* The plans are made again next time (the owner, 2026-10-24).
  - *The check of the whole Book and the check of one spell are two ways* (D36).
- **Who relies on it:** `Spellbook`, Meld, and `validate_resolution()`.
- **What looks odd:**
  13. **A spell that can't be taken over is only noted in the log.** At the end of a conjure, each spell is told
      whose it is. When that fails for one, the conjure goes on and gives back its conduit. Later, that spell can't
      be melded or purged, and only the purge says why. *From reading.* Hooks around a conjure that fail also only
      stand in the log, as with all hooks of a conduit (canvas of Conduit, 8).
  14. **Ten of its functions only tests call, or nobody.** Most of them are the single steps that were put together
      into one later. *From a search in the source.*
  18. **A plan from an earlier run can hand out the wrong class.** Say that a constructor asks for `Storage`, and
      that this is only another name for `SqlStorage`. Then somebody lets the name mean `FileStorage`, and both
      classes stay bound. All ids are the same, so the plan from before is used. The constructor gets a
      `SqlStorage`, and nothing says so. The part of the cache that knows who gets what looks at that, and the one
      with the finished plans doesn't (#464). *From reading, not run.*

### `SpellBinder`

- **What it does:** Collects the settings of one bind, step by step, and hands them to `Spellbook.bind` with
  `finalize()`. After that, it can be used for the next one.
- **Why it's like that:** It's the same bind, only easier to read. It doesn't keep the Book alive.
- **Who relies on it:** People who like that style. Three lessons and two guides show it.
- **What looks odd:** Nothing.

### `SpellbookConfiguration`

- **What it does:** Has the settings of a Book: which method names mean "clean yourself up", in which order they
  run, and how many threads check the spells. It also has the hooks for melds, conduits and links, and those for
  binds. At the conjure, it becomes final.
- **Why it's like that:**
  - *What counts for the whole world isn't in here,* but in the settings of the world (2026-05-16, epic
    `explicit_aetheric_frame_configuration_and_spellbook_local_config`).
  - *The defaults are the whole set, and final.* Somebody takes them, or sets values of their own (the owner,
    2026-08-01). That's why two settings can only be set once: a bind counts on them.
- **Who relies on it:** `Spellbook`, and the conduits for their hooks. The Crystallizer records it.
- **What looks odd:**
  15. **`disposal` does nothing.** It can be switched on and off, and nobody reads it. What counts are the method
      names. The guide says so.
  16. **One setting is for the compiler, and not for people:** `generalized_singleton_specialization_enabled`. It
      has no method of its own, and can only be set by that name. Noted on 2026-08-01, together with 3.

### `Existence`, `ManagedSpellMode`, `SystemState`, `SpellframeKind` and `SpellType`

- **What they do:** The words that a bind and a world use. The first three are chosen by people. The other two are
  worked out at the bind, and people can read them.
- **Why they're like that:**
  - *Functions and objects that exist already are always `unique`.* There is nothing to build anew for each scope.
  - *A spellframe is a word or a Protocol* (D8). Which of the two it was is written down, so that nobody has to
    guess it from the name later.
  - *Each value is its own name.* The old numbers can still be read, because older records have them.
- **Who relies on them:** Everybody who binds, and most parts.
- **What looks odd:** Nothing, except the text of `SystemState` (9).

### `ResolutionStyleMatrix`

- **What it does:** Is a table that says which kind of spell can have which lifetime, and which points of an agreed
  list for injection are supported.
- **Why it's like that:** So that the docs and the tests don't have to guess it from the code. A test compares it
  with the lists of kinds and lifetimes.
- **Who relies on it:** Two test files.
- **What looks odd:**
  17. **Nothing in Melder reads it.** The real rule stands in `Bind`. So the table can say something else than the
      code does, and the test only sees when a kind or a lifetime is missing. *From a search in the source.*

## Its checks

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

For **"a lookup that finds nothing gives back nothing"** (*open*, kept for later):

15. Ask for something that isn't there, with each of the seven lookups. All of them give back `None`. *Today*, three
    of them raise. And go through `book.spells` while another thread binds. The loop ends without an error, and has
    what was there at its beginning. *Today*, it can raise.

For **a permission that changes** (*open*):

16. Lend a spell, and set `spell.permissions` to `block`. *Today*, that works. The borrower keeps the spell, and the
    record says the old permission.

For **"a cache that can't be read or written stops nothing"** (the owner, 2026-10-24):

17. Make the folder of the cache read-only, conjure, and meld. Both work, and the log has one line about it. Put a
    broken file there, and conjure again. It works. As today for a file that is broken as a whole. A file that is
    whole outside, and broken inside the part of one spell, stops conjure today (run, #440, #484).

For **"a plan from an earlier run is only used when everything that it was made from is still the same"**
(*proposed*):

18. `Report` asks for `Storage`, which is another name for `SqlStorage`. `FileStorage` is bound as well. Conjure,
    and end the program. Let `Storage` mean `FileStorage`, and conjure again. `Report` gets a `FileStorage`.
    *Today*, by reading, it gets a `SqlStorage` (#464).

For **"everything releases its references"** (D64), *proposed*:

19. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
